"""Request-local development tracing. Only controlled labels and booleans belong here."""

import logging
from contextlib import contextmanager
from contextvars import ContextVar
from time import monotonic

_current = ContextVar("routing_trace", default=None)
logger = logging.getLogger("uvicorn.error")


def record(**fields):
    timing = _timings.get()
    if timing is not None:
        if fields.get("retrieval"):
            timing["retrieval"] = True
        if fields.get("classification"):
            timing["classification"] = True
    trace = _current.get()
    if trace is not None:
        trace.update(fields)


@contextmanager
def trace_turn(detector):
    trace = dict(
        model_version=getattr(detector, "version", "unavailable"),
        inference=False,
        scope="not_run",
        family="not_run",
        prediction="none",
        fallback=None,
        intent="incident",
        retrieval=False,
        sources=[],
    )
    token = _current.set(trace)
    try:
        yield trace
    finally:
        logger.debug("ARAN turn %s", trace)
        _current.reset(token)


# One local object per synchronous turn. Never collect prompts or identifiers.

_timings = ContextVar("turn_timings", default=None)


@contextmanager
def measure_turn():
    timings = {}
    token = _timings.set(timings)
    try:
        yield timings
    finally:
        _timings.reset(token)


def mark_path(path):
    timings = _timings.get()
    if timings is not None:
        timings["path"] = path


@contextmanager
def measure(stage):
    started = monotonic()
    try:
        yield
    finally:
        timings = _timings.get()
        if timings is not None:
            timings[stage] = timings.get(stage, 0) + round((monotonic() - started) * 1000)


def inference_stats(result, *, verification):
    """Allow only bounded numeric counters, never provider text or prompts."""
    timing = _timings.get()
    if timing is None:
        return
    prefix = "verify" if verification else "draft"
    for field, label, divisor in (
        ("prompt_eval_count", "prompt_tokens", 1),
        ("eval_count", "output_tokens", 1),
        ("load_duration", "load_ms", 1_000_000),
        ("prompt_eval_duration", "prefill_ms", 1_000_000),
        ("eval_duration", "decode_ms", 1_000_000),
    ):
        value = result.get(field)
        if type(value) is int and 0 <= value <= 180_000 * divisor:
            timing[f"{prefix}_{label}"] = value // divisor


def guidance_stats(*, exact, drafted, attached):
    """Separate a model echo from composed prose and reviewed additions."""
    timing = _timings.get()
    if timing is not None:
        timing.update(
            exact_supports=exact,
            drafted_sections=drafted,
            attached_sections=attached,
        )
