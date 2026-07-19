"""Django middleware for the Alycante ORM connection."""

from __future__ import annotations

from typing import Callable

from django.http import HttpRequest, HttpResponse
from django.utils import translation

from alycante.http.locale_utils import (
    default_language_from_parameters,
    normalize_language_code,
)


class AlycanteLocaleMiddleware:
    """Activate locale from ``Accept-Language`` or instance parameters."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        accept_language = request.META.get("HTTP_ACCEPT_LANGUAGE", "").strip()
        if accept_language:
            primary = accept_language.split(",", 1)[0].strip()
            resolved = normalize_language_code(primary)
            if resolved:
                translation.activate(resolved)
        else:
            translation.activate(default_language_from_parameters())

        try:
            return self.get_response(request)
        finally:
            translation.deactivate()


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


__all__ = ["AlycanteLocaleMiddleware", "AlycanteTransactionMiddleware"]
