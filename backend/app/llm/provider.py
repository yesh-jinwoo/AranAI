"""Bounded local inference. No redirects, proxy, tools, cookies or streaming to the client."""

import http.client
import json
import socket
import logging
from threading import BoundedSemaphore, Timer
from time import monotonic
from urllib.parse import urlsplit


class GenerationError(Exception):
    """Only controlled reason codes travel to application diagnostics."""


class Ollama:
    def __init__(self, settings):
        self.settings = settings
        self.slots = BoundedSemaphore(settings.llm_concurrency)
        self.url = urlsplit(settings.ollama_url)

    def infer(self, system, data, schema, deadline, tokens):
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
                dict(role="user", content=json.dumps(data, ensure_ascii=False)),
            ],
            options=dict(
                temperature=0,
                num_ctx=self.settings.llm_context,
                num_predict=tokens,
                num_thread=self.settings.llm_threads,
            ),
        )

        def cancel():
            if connection.sock is not None:
                try:
                    connection.sock.shutdown(socket.SHUT_RDWR)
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
            result = json.loads(raw)
            logging.getLogger("uvicorn.error").debug(
                "Local inference prompt_tokens=%d output_tokens=%d",
                int(result.get("prompt_eval_count", 0)),
                int(result.get("eval_count", 0)),
            )
            if not result["done"] or result.get("done_reason") == "length":
                raise GenerationError("incomplete")
            message = result["message"]
            if not isinstance(message, dict) or message.get("tool_calls"):
                raise GenerationError("invalid_output")
            return json.loads(message["content"])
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
