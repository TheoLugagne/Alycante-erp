"""Window occurrence endpoint for calendar events."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from rest_framework.request import Request
from rest_framework.response import Response

from alycante.addons.calendar.models.Event import Event
from alycante.addons.calendar.models.occurrences import as_utc
from alycante.exceptions import AccessError, AlycanteError, MissingError, ValidationError
from alycante.http.env import get_env
from alycante.http.routing import route
from alycante.http.views import AuthenticatedAPIView, orm_error_response

_DATETIME_KEYS = ("occurrence_start", "date_start", "date_stop", "recurrence_origin")


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    return as_utc(value).strftime("%Y-%m-%dT%H:%M:%SZ")


def _serialize(row: dict[str, Any]) -> dict[str, Any]:
    payload = dict(row)
    for key in _DATETIME_KEYS:
        payload[key] = _iso(payload.get(key))
    return payload


@route(
    "calendar/events/occurrences/",
    name="calendar.events.occurrences",
    module="calendar",
    methods=("GET",),
)
class CalendarOccurrencesView(AuthenticatedAPIView):
    """Expand ``calendar.event`` rows, including series, for ``?start=&end=``."""

    def get(self, request: Request) -> Response:
        try:
            rows = Event._calendar_occurrences(
                get_env(),
                request.query_params.get("start"),
                request.query_params.get("end"),
            )
            return Response([_serialize(row) for row in rows])
        except (ValidationError, MissingError, AccessError, AlycanteError) as exc:
            return orm_error_response(exc)
