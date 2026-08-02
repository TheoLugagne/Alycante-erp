"""Custom list API for editor slash commands."""

from __future__ import annotations

from typing import Any, ClassVar

from rest_framework.request import Request

from alycante.exceptions import ValidationError
from alycante.http.routing import route
from alycante.http.views import ModelListCreateView
from alycante.i18n import _

_EDITOR_FIELDS = [
    "sequence",
    "title",
    "description",
    "keywords",
    "target_content_type",
    "action_key",
    "active",
]

_CONTENT_TYPES = frozenset({"all", "html", "markdown", "text"})


@route(
    "document/slash/commands/",
    name="document.slash.command.list",
    module="document",
    methods=("GET", "POST"),
)
class SlashCommandListView(ModelListCreateView):
    model_name = "document.slash.command"
    fields: ClassVar[list[str]] = list(_EDITOR_FIELDS)
    search_filters: ClassVar[dict[str, tuple[str, str]]] = {
        "title": ("title", "ilike"),
        "action_key": ("action_key", "ilike"),
        "keywords": ("keywords", "ilike"),
    }
    order = "sequence asc, id asc"

    def build_search_domain(self, request: Request) -> list[Any]:
        domain = super().build_search_domain(request)
        content_type = request.query_params.get("target_content_type")
        if not content_type:
            return domain

        if content_type not in _CONTENT_TYPES:
            raise ValidationError(
                _(
                    "Invalid target_content_type %(content_type)r; "
                    "expected one of: all, html, markdown, text."
                )
                % {"content_type": content_type}
            )

        domain.append(("active", "=", True))
        domain.append(("target_content_type", "in", [content_type, "all"]))
        return domain
