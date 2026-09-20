"""Custom HTTP endpoints for workspace navigation and page actions."""

from __future__ import annotations

import html
import json
import re
from datetime import datetime, timezone
from typing import Any

from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response

from alycante.addons.workspace.access import can_manage_workspace
from alycante.exceptions import AccessError, AlycanteError, MissingError, ValidationError
from alycante.http.auth import get_request_uid
from alycante.http.env import get_env
from alycante.http.routing import route
from alycante.http.views import AuthenticatedAPIView, orm_error_response
from alycante.i18n import _

TREE_FIELDS = ("id", "name", "icon", "parent_id", "sequence")
PAGE_SUMMARY_FIELDS = ("id", "name", "icon", "parent_id")
DOCUMENT_COPY_FIELDS = (
    "name",
    "content_type",
    "content_html",
    "content_markdown",
    "content_text",
    "icon",
    "workspace_id",
    "sequence",
)
PROPERTY_DEFINITION_FIELDS = (
    "id",
    "name",
    "property_type",
    "options",
    "sequence",
)
PROPERTY_VALUE_FIELDS = (
    "id",
    "property_id",
    "value_text",
    "value_number",
    "value_date",
    "value_bool",
    "value_user_id",
)
RECENT_PAGE_LIMIT = 3
TEMPLATE_FIELDS = (
    "id",
    "name",
    "description",
    "is_default",
    "is_global",
    "source_document_id",
)
TEMPLATE_READ_FIELDS = TEMPLATE_FIELDS + ("workspace_id",)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _current_user_id(request: Request) -> int:
    uid = get_request_uid(request)
    assert uid is not None
    return uid


def _parse_json_field(raw: Any, default: Any) -> Any:
    if raw in (None, ""):
        return default
    if isinstance(raw, (list, dict)):
        return raw
    if not isinstance(raw, str):
        raise ValidationError(_("Invalid JSON payload."))
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValidationError(_("Invalid JSON payload.")) from exc


def _serialize_tree_node(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "icon": row.get("icon"),
        "parent_id": row.get("parent_id"),
        "sequence": row.get("sequence"),
        "children": [],
    }


def _build_tree(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    nodes: dict[int, dict[str, Any]] = {}
    for row in rows:
        node = _serialize_tree_node(row)
        nodes[int(row["id"])] = node

    roots: list[dict[str, Any]] = []
    for row in rows:
        node = nodes[int(row["id"])]
        parent_id = row.get("parent_id")
        if parent_id is None or int(parent_id) not in nodes:
            roots.append(node)
            continue
        nodes[int(parent_id)]["children"].append(node)

    def _sort_nodes(items: list[dict[str, Any]]) -> None:
        items.sort(key=lambda item: (item.get("sequence") or 0, item["id"]))
        for item in items:
            _sort_nodes(item["children"])

    _sort_nodes(roots)
    return roots


def _get_workspace(env: Any, workspace_id: int) -> Any:
    workspace = env["workspace.workspace"].browse(workspace_id).exists()
    if not workspace:
        raise MissingError(
            _("Workspace %(workspace_id)r not found.") % {"workspace_id": workspace_id}
        )
    return workspace


def _get_document(env: Any, document_id: int) -> Any:
    document = env["document.document"].browse(document_id).exists()
    if not document:
        raise MissingError(
            _("Document %(document_id)r not found.") % {"document_id": document_id}
        )
    return document


def _ensure_document_in_workspace(document: Any, workspace_id: int) -> None:
    rows = document.read(["workspace_id"])
    doc_workspace_id = rows[0].get("workspace_id")
    if doc_workspace_id is None or int(doc_workspace_id) != int(workspace_id):
        raise MissingError(_("Document does not belong to this workspace."))


def _workspace_pages(env: Any, workspace_id: int) -> Any:
    return env["document.document"].search(
        [
            ("workspace_id", "=", int(workspace_id)),
            ("is_template", "=", False),
        ],
        order="sequence asc, id asc",
    )


def _workspace_templates(env: Any, workspace_id: int) -> Any:
    return env["workspace.template"].search(
        [
            "|",
            ("workspace_id", "=", int(workspace_id)),
            ("is_global", "=", True),
        ],
        order="is_default desc, is_global desc, name asc, id asc",
    )


def _serialize_template_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "description": row.get("description"),
        "is_default": bool(row.get("is_default")),
        "is_global": bool(row.get("is_global")),
    }


def _content_values_from_template(
    env: Any,
    template_row: dict[str, Any],
    *,
    fallback_content_type: str,
) -> tuple[dict[str, Any], int | None]:
    source_document_id = template_row.get("source_document_id")
    if source_document_id is None:
        raise ValidationError(_("Template source document is required."))

    source = _get_document(env, int(source_document_id))
    source_row = source.read(["is_template", *DOCUMENT_COPY_FIELDS])[0]
    if not source_row.get("is_template"):
        raise ValidationError(_("Template source documents must be marked as templates."))

    content_values = {
        "content_type": source_row.get("content_type") or fallback_content_type,
        "content_html": source_row.get("content_html"),
        "content_markdown": source_row.get("content_markdown"),
        "content_text": source_row.get("content_text"),
        "icon": source_row.get("icon"),
    }
    return content_values, int(source_document_id)


def _page_summary(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "icon": row.get("icon"),
        "parent_id": row.get("parent_id"),
    }


def _property_definition_payload(row: dict[str, Any]) -> dict[str, Any]:
    options = _parse_json_field(row.get("options"), None)
    return {
        "id": row["id"],
        "name": row["name"],
        "property_type": row["property_type"],
        "options": options,
        "sequence": row.get("sequence"),
    }


def _extract_property_value(property_type: str, row: dict[str, Any] | None) -> Any:
    if row is None:
        return None
    if property_type == "number":
        return row.get("value_number")
    if property_type == "date":
        value = row.get("value_date")
        if isinstance(value, datetime):
            return value.date().isoformat()
        return value
    if property_type == "checkbox":
        return row.get("value_bool")
    if property_type == "user":
        return row.get("value_user_id")
    return row.get("value_text")


def _value_fields_for_property(property_type: str, value: Any) -> dict[str, Any]:
    cleared = {
        "value_text": None,
        "value_number": None,
        "value_date": None,
        "value_bool": None,
        "value_user_id": None,
    }
    if value is None or value == "":
        return cleared

    if property_type == "number":
        cleared["value_number"] = float(value)
        return cleared
    if property_type == "date":
        cleared["value_date"] = value
        return cleared
    if property_type == "checkbox":
        cleared["value_bool"] = bool(value)
        return cleared
    if property_type == "user":
        cleared["value_user_id"] = int(value)
        return cleared

    cleared["value_text"] = str(value)
    return cleared


def _markdown_to_html(content: str) -> str:
    lines = content.splitlines()
    html_parts: list[str] = []
    paragraph: list[str] = []

    def flush_paragraph() -> None:
        if not paragraph:
            return
        text = html.escape("\n".join(paragraph))
        html_parts.append(f"<p>{text.replace(chr(10), '<br>')}</p>")
        paragraph.clear()

    heading_pattern = re.compile(r"^(#{1,6})\s+(.*)$")
    for line in lines:
        heading_match = heading_pattern.match(line)
        if heading_match:
            flush_paragraph()
            level = len(heading_match.group(1))
            html_parts.append(
                f"<h{level}>{html.escape(heading_match.group(2))}</h{level}>"
            )
            continue
        if not line.strip():
            flush_paragraph()
            continue
        paragraph.append(line)

    flush_paragraph()
    if not html_parts:
        return "<p></p>"
    return "".join(html_parts)


def _html_to_markdown(content: str) -> str:
    text = re.sub(r"(?is)<h1[^>]*>(.*?)</h1>", r"# \1\n\n", content)
    text = re.sub(r"(?is)<h2[^>]*>(.*?)</h2>", r"## \1\n\n", text)
    text = re.sub(r"(?is)<h3[^>]*>(.*?)</h3>", r"### \1\n\n", text)
    text = re.sub(r"(?is)<h4[^>]*>(.*?)</h4>", r"#### \1\n\n", text)
    text = re.sub(r"(?is)<h5[^>]*>(.*?)</h5>", r"##### \1\n\n", text)
    text = re.sub(r"(?is)<h6[^>]*>(.*?)</h6>", r"###### \1\n\n", text)
    text = re.sub(r"(?is)<br\s*/?>", "\n", text)
    text = re.sub(r"(?is)</p\s*>", "\n\n", text)
    text = re.sub(r"(?is)<li[^>]*>", "- ", text)
    text = re.sub(r"(?is)</li>", "\n", text)
    text = re.sub(r"(?is)<[^>]+>", "", text)
    text = html.unescape(text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _duplicate_name(name: str) -> str:
    base = (name or "Untitled").strip() or "Untitled"
    return f"{base} (Copy)"


def _copy_property_values(env: Any, source_document_id: int, target_document_id: int) -> None:
    PropertyValue = env["workspace.property.value"]
    values = PropertyValue.search([("document_id", "=", int(source_document_id))])
    if not values:
        return

    rows = values.read(PROPERTY_VALUE_FIELDS)
    for row in rows:
        PropertyValue.create(
            {
                "document_id": int(target_document_id),
                "property_id": row["property_id"],
                "value_text": row.get("value_text"),
                "value_number": row.get("value_number"),
                "value_date": row.get("value_date"),
                "value_bool": row.get("value_bool"),
                "value_user_id": row.get("value_user_id"),
            }
        )


def _duplicate_document(
    env: Any,
    document: Any,
    *,
    parent_id: int | None,
    include_children: bool,
) -> Any:
    Document = env["document.document"]
    rows = document.read(list(DOCUMENT_COPY_FIELDS))
    source = rows[0]

    created = Document.create(
        {
            **{field: source.get(field) for field in DOCUMENT_COPY_FIELDS},
            "name": _duplicate_name(str(source.get("name") or "")),
            "parent_id": parent_id,
            "is_template": False,
        }
    )
    _copy_property_values(env, int(source["id"]), int(created.id))

    if include_children:
        children = Document.search(
            [("parent_id", "=", int(source["id"]))],
            order="sequence asc, id asc",
        )
        for child in children:
            _duplicate_document(
                env,
                child,
                parent_id=int(created.id),
                include_children=True,
            )

    return created


def _document_properties_payload(env: Any, document_id: int) -> dict[str, Any]:
    document = _get_document(env, document_id)
    doc_row = document.read(["workspace_id"])[0]
    workspace_id = doc_row.get("workspace_id")
    if workspace_id is None:
        return {"properties": []}

    definitions = env["workspace.property.definition"].search(
        [("workspace_id", "=", int(workspace_id))],
        order="sequence asc, id asc",
    )
    definition_rows = definitions.read(list(PROPERTY_DEFINITION_FIELDS))
    values = env["workspace.property.value"].search(
        [("document_id", "=", int(document_id))]
    )
    value_rows = {
        int(row["property_id"]): row
        for row in values.read(list(PROPERTY_VALUE_FIELDS))
    }

    properties = []
    for definition in definition_rows:
        value_row = value_rows.get(int(definition["id"]))
        properties.append(
            {
                "definition": _property_definition_payload(definition),
                "value": _extract_property_value(
                    definition["property_type"],
                    value_row,
                ),
                "value_id": value_row["id"] if value_row else None,
            }
        )
    return {"properties": properties}


def _embedded_fields_config(raw: Any) -> list[str]:
    parsed = _parse_json_field(raw, [])
    if isinstance(parsed, list):
        return [str(name) for name in parsed if str(name).strip()]
    if isinstance(parsed, dict):
        fields_payload = parsed.get("fields")
        if isinstance(fields_payload, list):
            return [str(name) for name in fields_payload if str(name).strip()]
    raise ValidationError(_("Embedded database fields_config must be a JSON list."))


class WorkspaceMixin:
    def _handle(self, handler):
        try:
            return handler()
        except (ValidationError, MissingError, AccessError, AlycanteError) as exc:
            return orm_error_response(exc)


@route(
    "workspace/workspaces/<int:workspace_id>/tree/",
    name="workspace.api.tree",
    module="workspace",
)
class WorkspaceTreeView(AuthenticatedAPIView, WorkspaceMixin):
    def get(self, request: Request, workspace_id: int) -> Response:
        def handler() -> Response:
            env = get_env()
            _get_workspace(env, workspace_id)
            pages = _workspace_pages(env, workspace_id)
            rows = pages.read(list(TREE_FIELDS))
            return Response({"tree": _build_tree(rows)})

        return self._handle(handler)


@route(
    "workspace/workspaces/<int:workspace_id>/graph/",
    name="workspace.api.graph",
    module="workspace",
)
class WorkspaceGraphView(AuthenticatedAPIView, WorkspaceMixin):
    def get(self, request: Request, workspace_id: int) -> Response:
        def handler() -> Response:
            env = get_env()
            _get_workspace(env, workspace_id)
            pages = _workspace_pages(env, workspace_id)
            page_rows = pages.read(PAGE_SUMMARY_FIELDS)
            page_ids = {int(row["id"]) for row in page_rows}

            Link = env["workspace.link"]
            links = Link.search([("source_id", "in", list(page_ids))])
            link_rows = links.read(["source_id", "target_id", "link_type"])

            nodes = [
                {
                    "id": row["id"],
                    "name": row["name"],
                    "icon": row.get("icon"),
                }
                for row in page_rows
            ]
            edges = [
                {
                    "source": row["source_id"],
                    "target": row["target_id"],
                    "link_type": row["link_type"],
                }
                for row in link_rows
                if int(row["source_id"]) in page_ids and int(row["target_id"]) in page_ids
            ]
            return Response({"nodes": nodes, "edges": edges})

        return self._handle(handler)


@route(
    "workspace/workspaces/<int:workspace_id>/sidebar/",
    name="workspace.api.sidebar",
    module="workspace",
)
class WorkspaceSidebarView(AuthenticatedAPIView, WorkspaceMixin):
    def get(self, request: Request, workspace_id: int) -> Response:
        def handler() -> Response:
            env = get_env()
            _get_workspace(env, workspace_id)
            uid = _current_user_id(request)

            pages = _workspace_pages(env, workspace_id)
            page_rows = pages.read(list(TREE_FIELDS))
            page_ids = {int(row["id"]) for row in page_rows}
            page_by_id = {int(row["id"]): row for row in page_rows}

            favorites = env["workspace.favorite"].search(
                [("user_id", "=", uid)],
                order="id desc",
            )
            favorite_rows = [
                _page_summary(page_by_id[int(row["document_id"])])
                for row in favorites.read(["document_id"])
                if int(row["document_id"]) in page_ids
            ]

            recent_views = env["workspace.page.view"].search(
                [("user_id", "=", uid)],
                order="last_viewed desc",
                limit=RECENT_PAGE_LIMIT * 4,
            )
            recents: list[dict[str, Any]] = []
            seen_recent: set[int] = set()
            for row in recent_views.read(["document_id", "last_viewed"]):
                document_id = int(row["document_id"])
                if document_id not in page_ids or document_id in seen_recent:
                    continue
                seen_recent.add(document_id)
                summary = _page_summary(page_by_id[document_id])
                summary["last_viewed"] = row.get("last_viewed")
                recents.append(summary)
                if len(recents) >= RECENT_PAGE_LIMIT:
                    break

            return Response(
                {
                    "tree": _build_tree(page_rows),
                    "favorites": favorite_rows,
                    "recents": recents,
                    "can_manage": can_manage_workspace(env, workspace_id),
                }
            )

        return self._handle(handler)


@route(
    "workspace/workspaces/<int:workspace_id>/templates/",
    name="workspace.api.templates",
    module="workspace",
)
class WorkspaceTemplatesView(AuthenticatedAPIView, WorkspaceMixin):
    def get(self, request: Request, workspace_id: int) -> Response:
        def handler() -> Response:
            env = get_env()
            _get_workspace(env, workspace_id)

            templates = _workspace_templates(env, workspace_id)
            rows = templates.read(list(TEMPLATE_FIELDS))
            return Response({"templates": [_serialize_template_row(row) for row in rows]})

        return self._handle(handler)


@route(
    "workspace/documents/<int:document_id>/backlinks/",
    name="workspace.api.backlinks",
    module="workspace",
)
class WorkspaceBacklinksView(AuthenticatedAPIView, WorkspaceMixin):
    def get(self, request: Request, document_id: int) -> Response:
        def handler() -> Response:
            env = get_env()
            _get_document(env, document_id)

            links = env["workspace.link"].search(
                [("target_id", "=", int(document_id))],
                order="id asc",
            )
            if not links:
                return Response({"backlinks": []})

            link_rows = links.read(["source_id", "link_type"])
            source_ids = [int(row["source_id"]) for row in link_rows]
            documents = env["document.document"].browse(source_ids).exists()
            doc_rows = {
                int(row["id"]): row
                for row in documents.read(["id", "name", "icon", "workspace_id"])
            }

            backlinks = []
            for link in link_rows:
                source = doc_rows.get(int(link["source_id"]))
                if source is None:
                    continue
                backlinks.append(
                    {
                        "id": source["id"],
                        "name": source["name"],
                        "icon": source.get("icon"),
                        "workspace_id": source.get("workspace_id"),
                        "link_type": link["link_type"],
                    }
                )
            return Response({"backlinks": backlinks})

        return self._handle(handler)


@route(
    "workspace/documents/<int:document_id>/properties/",
    name="workspace.api.properties",
    module="workspace",
    methods=("GET", "PATCH"),
)
class WorkspacePropertiesView(AuthenticatedAPIView, WorkspaceMixin):
    def get(self, request: Request, document_id: int) -> Response:
        def handler() -> Response:
            env = get_env()
            _get_document(env, document_id)
            return Response(_document_properties_payload(env, document_id))

        return self._handle(handler)

    def patch(self, request: Request, document_id: int) -> Response:
        def handler() -> Response:
            payload = request.data
            if not isinstance(payload, dict):
                raise ValidationError(_("Invalid request body."))

            values_payload = payload.get("values")
            if not isinstance(values_payload, list):
                raise ValidationError(_("Request body must include a 'values' list."))

            env = get_env()
            document = _get_document(env, document_id)
            doc_row = document.read(["workspace_id"])[0]
            workspace_id = doc_row.get("workspace_id")
            if workspace_id is None:
                raise ValidationError(_("Document is not attached to a workspace."))

            PropertyDefinition = env["workspace.property.definition"]
            PropertyValue = env["workspace.property.value"]
            definition_ids = {
                int(row["id"])
                for row in PropertyDefinition.search(
                    [("workspace_id", "=", int(workspace_id))]
                ).read(["id"])
            }

            for item in values_payload:
                if not isinstance(item, dict):
                    raise ValidationError(_("Each value entry must be an object."))
                property_id = item.get("property_id")
                if property_id is None:
                    raise ValidationError(_("Each value entry must include property_id."))
                try:
                    property_id_int = int(property_id)
                except (TypeError, ValueError) as exc:
                    raise ValidationError(_("property_id must be an integer.")) from exc
                if property_id_int not in definition_ids:
                    raise ValidationError(
                        _("Unknown property %(property_id)r for this workspace.")
                        % {"property_id": property_id_int}
                    )

                definition = PropertyDefinition.browse(property_id_int).exists()
                assert definition is not None
                property_type = definition.read(["property_type"])[0]["property_type"]
                value = item.get("value")
                existing = PropertyValue.search(
                    [
                        ("document_id", "=", int(document_id)),
                        ("property_id", "=", property_id_int),
                    ],
                    limit=1,
                )

                if value is None or value == "":
                    if existing:
                        existing.unlink()
                    continue

                field_values = _value_fields_for_property(property_type, value)
                if existing:
                    existing.write(field_values)
                else:
                    PropertyValue.create(
                        {
                            "document_id": int(document_id),
                            "property_id": property_id_int,
                            **field_values,
                        }
                    )

            return Response(_document_properties_payload(env, document_id))

        return self._handle(handler)


@route(
    "workspace/documents/<int:document_id>/move/",
    name="workspace.api.move",
    module="workspace",
    methods=("POST",),
)
class WorkspaceMoveView(AuthenticatedAPIView, WorkspaceMixin):
    def post(self, request: Request, document_id: int) -> Response:
        def handler() -> Response:
            payload = request.data
            if not isinstance(payload, dict):
                raise ValidationError(_("Invalid request body."))

            env = get_env()
            document = _get_document(env, document_id)
            doc_row = document.read(["workspace_id"])[0]
            workspace_id = doc_row.get("workspace_id")

            write_values: dict[str, Any] = {}
            if "parent_id" in payload:
                parent_id = payload.get("parent_id")
                if parent_id is not None:
                    parent = _get_document(env, int(parent_id))
                    parent_row = parent.read(["workspace_id"])[0]
                    if workspace_id is None or parent_row.get("workspace_id") != workspace_id:
                        raise ValidationError(
                            _("Parent page must belong to the same workspace.")
                        )
                write_values["parent_id"] = parent_id

            if "sequence" in payload:
                sequence = payload.get("sequence")
                if sequence is not None:
                    try:
                        write_values["sequence"] = int(sequence)
                    except (TypeError, ValueError) as exc:
                        raise ValidationError(_("sequence must be an integer.")) from exc
                else:
                    write_values["sequence"] = 10

            if not write_values:
                raise ValidationError(_("Nothing to update."))

            document.write(write_values)
            row = document.read(list(TREE_FIELDS))[0]
            return Response(_serialize_tree_node(row))

        return self._handle(handler)


@route(
    "workspace/documents/<int:document_id>/duplicate/",
    name="workspace.api.duplicate",
    module="workspace",
    methods=("POST",),
)
class WorkspaceDuplicateView(AuthenticatedAPIView, WorkspaceMixin):
    def post(self, request: Request, document_id: int) -> Response:
        def handler() -> Response:
            payload = request.data if isinstance(request.data, dict) else {}
            include_children = bool(payload.get("include_children"))

            env = get_env()
            document = _get_document(env, document_id)
            source_row = document.read(["parent_id"])[0]
            duplicate = _duplicate_document(
                env,
                document,
                parent_id=source_row.get("parent_id"),
                include_children=include_children,
            )
            row = duplicate.read(list(TREE_FIELDS))[0]
            return Response(_serialize_tree_node(row), status=status.HTTP_201_CREATED)

        return self._handle(handler)


@route(
    "workspace/documents/<int:document_id>/convert/",
    name="workspace.api.convert",
    module="workspace",
    methods=("POST",),
)
class WorkspaceConvertView(AuthenticatedAPIView, WorkspaceMixin):
    def post(self, request: Request, document_id: int) -> Response:
        def handler() -> Response:
            env = get_env()
            document = _get_document(env, document_id)
            row = document.read(
                ["content_type", "content_html", "content_markdown", "content_text"]
            )[0]
            content_type = row.get("content_type")

            if content_type == "markdown":
                markdown = row.get("content_markdown") or ""
                document.write(
                    {
                        "content_type": "html",
                        "content_html": _markdown_to_html(str(markdown)),
                        "content_markdown": None,
                        "content_text": None,
                    }
                )
            elif content_type == "html":
                html_content = row.get("content_html") or ""
                document.write(
                    {
                        "content_type": "markdown",
                        "content_markdown": _html_to_markdown(str(html_content)),
                        "content_html": None,
                        "content_text": None,
                    }
                )
            else:
                raise ValidationError(
                    _("Only markdown and html documents can be converted.")
                )

            updated = document.read(
                ["id", "name", "content_type", "content_html", "content_markdown"]
            )[0]
            return Response(updated)

        return self._handle(handler)


@route(
    "workspace/workspaces/<int:workspace_id>/pages/",
    name="workspace.api.create_page",
    module="workspace",
    methods=("POST",),
)
class WorkspaceCreatePageView(AuthenticatedAPIView, WorkspaceMixin):
    def post(self, request: Request, workspace_id: int) -> Response:
        def handler() -> Response:
            payload = request.data
            if not isinstance(payload, dict):
                raise ValidationError(_("Invalid request body."))

            env = get_env()
            _get_workspace(env, workspace_id)

            name = str(payload.get("name") or _("Untitled")).strip() or _("Untitled")
            parent_id = payload.get("parent_id")
            if parent_id is not None:
                parent = _get_document(env, int(parent_id))
                _ensure_document_in_workspace(parent, workspace_id)

            content_type = payload.get("content_type") or "markdown"
            if content_type not in {"markdown", "html", "text"}:
                raise ValidationError(_("Unsupported content_type."))

            template_id = payload.get("template_id")
            if template_id is None:
                raise ValidationError(_("A page template is required."))

            create_values: dict[str, Any] = {
                "name": name,
                "workspace_id": int(workspace_id),
                "parent_id": parent_id,
                "content_type": content_type,
                "content_markdown": "" if content_type == "markdown" else None,
                "content_html": "" if content_type == "html" else None,
                "content_text": "" if content_type == "text" else None,
            }

            template_source_document_id: int | None = None
            template = env["workspace.template"].browse(int(template_id)).exists()
            if not template:
                raise MissingError(_("Template not found."))
            template_row = template.read(list(TEMPLATE_READ_FIELDS))[0]
            if not template_row.get("is_global") and int(template_row["workspace_id"]) != int(
                workspace_id
            ):
                raise ValidationError(_("Template does not belong to this workspace."))

            template_content, template_source_document_id = _content_values_from_template(
                env,
                template_row,
                fallback_content_type=content_type,
            )
            create_values.update(template_content)

            document = env["document.document"].create(create_values)
            if template_source_document_id is not None:
                _copy_property_values(
                    env,
                    template_source_document_id,
                    int(document.id),
                )

            row = document.read(list(TREE_FIELDS))[0]
            return Response(_serialize_tree_node(row), status=status.HTTP_201_CREATED)

        return self._handle(handler)


@route(
    "workspace/documents/<int:document_id>/favorite/",
    name="workspace.api.favorite",
    module="workspace",
    methods=("POST",),
)
class WorkspaceFavoriteView(AuthenticatedAPIView, WorkspaceMixin):
    def post(self, request: Request, document_id: int) -> Response:
        def handler() -> Response:
            env = get_env()
            _get_document(env, document_id)
            uid = _current_user_id(request)

            Favorite = env["workspace.favorite"]
            existing = Favorite.search(
                [
                    ("user_id", "=", uid),
                    ("document_id", "=", int(document_id)),
                ],
                limit=1,
            )
            if existing:
                existing.unlink()
                return Response({"is_favorite": False})

            Favorite.create({"user_id": uid, "document_id": int(document_id)})
            return Response({"is_favorite": True})

        return self._handle(handler)


@route(
    "workspace/documents/<int:document_id>/view/",
    name="workspace.api.view",
    module="workspace",
    methods=("POST",),
)
class WorkspacePageViewView(AuthenticatedAPIView, WorkspaceMixin):
    def post(self, request: Request, document_id: int) -> Response:
        def handler() -> Response:
            env = get_env()
            _get_document(env, document_id)
            uid = _current_user_id(request)
            now = _utcnow()

            PageView = env["workspace.page.view"]
            existing = PageView.search(
                [
                    ("user_id", "=", uid),
                    ("document_id", "=", int(document_id)),
                ],
                limit=1,
            )
            if existing:
                existing.write({"last_viewed": now})
            else:
                PageView.create(
                    {
                        "user_id": uid,
                        "document_id": int(document_id),
                        "last_viewed": now,
                    }
                )

            return Response({"last_viewed": now.isoformat()})

        return self._handle(handler)


@route(
    "workspace/embedded-databases/<int:embedded_database_id>/records/",
    name="workspace.api.embedded_records",
    module="workspace",
)
class WorkspaceEmbeddedRecordsView(AuthenticatedAPIView, WorkspaceMixin):
    def get(self, request: Request, embedded_database_id: int) -> Response:
        def handler() -> Response:
            env = get_env()
            embed = env["workspace.embedded.database"].browse(
                embedded_database_id
            ).exists()
            if not embed:
                raise MissingError(
                    _("Embedded database %(embedded_database_id)r not found.")
                    % {"embedded_database_id": embedded_database_id}
                )

            embed_row = embed.read(
                ["model_name", "view_type", "fields_config", "domain", "sequence"]
            )[0]
            model_name = embed_row.get("model_name")
            if not model_name or model_name not in env.registry:
                raise ValidationError(_("Target model is not available."))

            field_names = _embedded_fields_config(embed_row.get("fields_config"))
            domain = _parse_json_field(embed_row.get("domain"), [])
            if not isinstance(domain, list):
                raise ValidationError(_("Embedded database domain must be a JSON list."))

            Model = env[model_name]
            records = Model.search(domain, order="id desc")
            if field_names:
                payload = records.read(field_names, expand_relational=True)
            else:
                payload = records.read(expand_relational=True)

            return Response(
                {
                    "embedded_database_id": embedded_database_id,
                    "model_name": model_name,
                    "view_type": embed_row.get("view_type"),
                    "records": payload,
                }
            )

        return self._handle(handler)
