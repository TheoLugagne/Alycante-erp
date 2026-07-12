"""Django middleware for the Alycante ORM connection."""

from __future__ import annotations

from typing import Callable

from django.http import HttpRequest, HttpResponse


class AlycanteTransactionMiddleware:
    """Bind the active request and reset the ORM transaction per HTTP call."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        from alycante.http.env import get_env
        from alycante.http.request_context import set_current_request

        set_current_request(request)
        get_env().cr.rollback()
        try:
            return self.get_response(request)
        finally:
            get_env().cr.rollback()
            set_current_request(None)


__all__ = ["AlycanteTransactionMiddleware"]
