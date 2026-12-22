import contextvars
from typing import Any

# ContextVar is async-safe and thread-safe. It keeps variables scoped to the current execution context.
_request_context: contextvars.ContextVar[dict[str, Any] | None] = (
    contextvars.ContextVar("request_context", default=None)
)


def set_logging_context(**kwargs: Any) -> None:
    """Sets contextual values for the current request scope."""
    ctx = (_request_context.get() or {}).copy()
    ctx.update(kwargs)
    _request_context.set(ctx)


def get_logging_context() -> dict[str, Any]:
    """Retrieves the current logging context."""
    return _request_context.get() or {}


def clear_logging_context() -> None:
    """Clears the logging context."""
    _request_context.set({})
