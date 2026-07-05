"""Django middleware for the Alycante ORM connection."""

from __future__ import annotations

from typing import Callable

from django.http import HttpRequest, HttpResponse


class AlycanteTransactionMiddleware:
    """Reset the thread-local PostgreSQL transaction before each request."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        from alycante.http.env import get_env

        get_env().cr.rollback()
        try:
            return self.get_response(request)
        finally:
            get_env().cr.rollback()


__all__ = ["AlycanteTransactionMiddleware"]
