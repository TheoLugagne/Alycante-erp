"""Custom list API for editor slash commands."""

from __future__ import annotations

from typing import Any, ClassVar

from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response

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
    "action_type",
    "content_html",
    "content_markdown",
    "content_text",
    "action_key",
    "editor_scope",
    "active",
]

_CONTENT_TYPES = frozenset({"all", "html", "markdown", "text"})
_EDITOR_SCOPES = frozenset({"document", "workspace"})
_WORKSPACE_ACTION_KEYS = frozenset({
    "embedded_database",
    "wikilink",
    "workspace_callout",
    "workspace_task_list",
    "workspace_toggle",
})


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

        editor_scope = request.query_params.get("editor_scope", "document")
        if editor_scope not in _EDITOR_SCOPES:
            raise ValidationError(
                _(
                    "Invalid editor_scope %(editor_scope)r; "
                    "expected one of: document, workspace."
                )
                % {"editor_scope": editor_scope}
            )

        domain.append(("active", "=", True))
        domain.append(("target_content_type", "in", [content_type, "all"]))
        if editor_scope == "document":
            domain.append(("editor_scope", "=", "document"))
        return domain

    def get(self, request: Request) -> Response:
        response = super().get(request)
        if response.status_code != status.HTTP_200_OK:
            return response

        content_type = request.query_params.get("target_content_type")
        editor_scope = request.query_params.get("editor_scope", "document")
        if not content_type or editor_scope != "document":
            return response

        filtered = [
            row
            for row in response.data
            if row.get("action_key") not in _WORKSPACE_ACTION_KEYS
        ]
        return Response(filtered)
