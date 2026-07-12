"""Per-request context for resolving ORM user id from the active HTTP request."""

from __future__ import annotations

from contextvars import ContextVar

from django.http import HttpRequest

_current_request: ContextVar[HttpRequest | None] = ContextVar(
    "alycante_current_request",
    default=None,
)


def set_current_request(request: HttpRequest | None) -> None:
    _current_request.set(request)


def get_current_request() -> HttpRequest | None:
    return _current_request.get()


__all__ = [
    "get_current_request",
    "set_current_request",
]
