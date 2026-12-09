"""Request-local development tracing. Only controlled labels and booleans belong here."""

from contextvars import ContextVar
from contextlib import contextmanager
import logging

_current = ContextVar("routing_trace", default=None)
logger = logging.getLogger("uvicorn.error")


def record(**fields):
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
