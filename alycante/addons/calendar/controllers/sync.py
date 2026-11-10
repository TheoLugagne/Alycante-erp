"""Manual ICS sync for one calendar source."""

from __future__ import annotations

from rest_framework.request import Request
from rest_framework.response import Response

from alycante.addons.calendar.models.sync import sync_source
from alycante.exceptions import AccessError, AlycanteError, MissingError, ValidationError
from alycante.http.env import get_env
from alycante.http.routing import route
from alycante.http.views import AuthenticatedAPIView, orm_error_response


@route(
    "calendar/sources/<int:source_id>/sync/",
    name="calendar.sources.sync",
    module="calendar",
    methods=("POST",),
)
class CalendarSourceSyncView(AuthenticatedAPIView):
    """Download ``calendar.source`` and upsert the events that belong to it."""

    def post(self, request: Request, source_id: int) -> Response:
        try:
            result = sync_source(get_env(), int(source_id))
            return Response(result)
        except (ValidationError, MissingError, AccessError, AlycanteError) as exc:
            return orm_error_response(exc)
