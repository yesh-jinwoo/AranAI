"""Bounded local inference. No redirects, proxy, tools, cookies or streaming to the client."""

import http.client
import json
import socket
from threading import BoundedSemaphore, Timer
from time import monotonic
from urllib.parse import urlsplit

from app.agent.diagnostics import inference_stats, measure


class GenerationError(Exception):
    """Only controlled reason codes travel to application diagnostics."""


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise GenerationError("invalid_output")
        result[key] = value
    return result


def _reject_constant(_):
    raise GenerationError("invalid_output")


def decode_reply(raw, *, verification):
    """Accept a single complete assistant JSON object, never tool requests."""

    def parse(value):
        return json.loads(
            value, object_pairs_hook=_unique_object, parse_constant=_reject_constant
        )

    result = parse(raw)
    if not isinstance(result, dict) or result.get("error"):
        raise GenerationError("invalid_output")
    inference_stats(result, verification=verification)
    if result.get("done") is not True or result.get("done_reason") not in (
        None,
        "stop",
    ):
        raise GenerationError("incomplete")
    message = result.get("message")
    if (
        not isinstance(message, dict)
        or message.get("role") != "assistant"
        or message.get("tool_calls")
        or message.get("function_call")
        or not isinstance(message.get("content"), str)
    ):
        raise GenerationError("invalid_output")
    content = parse(message["content"])
    if not isinstance(content, dict):
        raise GenerationError("invalid_output")
    # Reject lone surrogates even when encoded as JSON escape sequences.
    json.dumps(content, ensure_ascii=False, allow_nan=False).encode("utf-8")
    return content


def wire_data(data):
    """Keep reviewed support first for Ollama prefix reuse. Never cache replies."""
    if data.get("task") != "guidance":
        return data
    sources = data["supports"]
    public = [{"ref": s["ref"], "text": s["text"]} for s in sources]
    rest = {k: v for k, v in data.items() if k not in ("language", "supports")}
    hints = {s["ref"]: s["preserve"] for s in sources if "preserve" in s}
    if hints:
        rest["preserve"] = hints
    return {"language": data["language"], "supports": public, **rest}


class Ollama:
    def __init__(self, settings):
        self.settings = settings
        self.slots = BoundedSemaphore(settings.llm_concurrency)
        self.url = urlsplit(settings.ollama_url)
        # One waiter per inference slot, sharing the original request deadline.
        self.waiters = BoundedSemaphore(settings.llm_concurrency)

    def reserve(self, deadline):
        """Acquire a slot for the full generation + validation pair."""
        with measure("queue_ms"):
            if deadline <= monotonic():
                return False
            if self.slots.acquire(blocking=False):
                return True
            if not self.waiters.acquire(blocking=False):
                return False
            try:
                remaining = max(0, deadline - monotonic())
                # Allow a full checklist turn ahead while reserving at least
                # 40% for this request. Never extend the inference deadline.
                return self.slots.acquire(timeout=min(27, remaining * 0.6))
            finally:
                self.waiters.release()

    def infer(self, system, data, schema, deadline, tokens):
        with measure("validation_ms" if "candidate" in data else "generation_ms"):
            return self._request(system, data, schema, deadline, tokens)

    def _request(self, system, data, schema, deadline, tokens):
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise GenerationError("timeout")
        connection = http.client.HTTPConnection(
            self.url.hostname, self.url.port or 80, timeout=remaining
        )
        payload = dict(
            model=self.settings.ollama_model,
            stream=False,
            keep_alive=f"{self.settings.llm_keep_alive_seconds}s",
            format=schema,
            messages=[
                dict(role="system", content=system),
                dict(
                    role="user",
                    content=json.dumps(
                        wire_data(data), ensure_ascii=False, separators=(",", ":")
                    ),
                ),
            ],
            options=dict(
                temperature=0,
                num_ctx=self.settings.llm_context,
                num_predict=tokens,
                num_thread=self.settings.llm_threads,
            ),
        )

        def cancel():
            sock = connection.sock
            if sock is not None:
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

        timer = Timer(remaining, cancel)
        timer.daemon = True
        timer.start()
        try:
            connection.request(
                "POST",
                "/api/chat",
                json.dumps(payload).encode(),
                {"Content-Type": "application/json"},
            )
            response = connection.getresponse()
            if response.status != 200:
                raise GenerationError("provider_unavailable")
            raw = response.read(32769)
            if len(raw) > 32768 or monotonic() >= deadline:
                raise GenerationError("response_limit")
            return decode_reply(raw, verification="candidate" in data)
        except TimeoutError:
            raise GenerationError("timeout") from None
        except (ValueError, TypeError, KeyError, UnicodeError, RecursionError):
            raise GenerationError("invalid_output") from None
        except (OSError, http.client.HTTPException):
            raise GenerationError(
                "timeout" if monotonic() >= deadline else "provider_unavailable"
            ) from None
        finally:
            timer.cancel()
            connection.close()
