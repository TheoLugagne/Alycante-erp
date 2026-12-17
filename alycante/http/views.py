"""Reusable DRF views backed by the Alycante ORM."""

from __future__ import annotations

import json
from typing import Any, ClassVar

from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from alycante.exceptions import AccessError, AlycanteError, MissingError, ValidationError
from alycante.http.auth import get_request_uid
from alycante.http.env import get_env
from alycante.http.locale_utils import default_language_from_parameters
from alycante.http.metadata import get_model_class, introspect_model_fields_payload
from alycante.i18n import _
from alycante.orm.domains import DOMAIN_OPERATORS


def _search_domain_balanced(domain: list[Any]) -> bool:
    """Accept an implicit AND of leaves, or a prefix AND/OR expression."""
    if not any(term == "&" or term == "|" for term in domain):
        return all(isinstance(term, tuple) and len(term) == 3 for term in domain)

    stack = 0
    for term in reversed(domain):
        if term == "&" or term == "|":
            if stack < 2:
                return False
            stack -= 1
            continue
        if isinstance(term, tuple) and len(term) == 3:
            stack += 1
            continue
        return False
    return stack == 1


def _wrap_search_value(operator: str, value: Any) -> Any:
    """Add LIKE wildcards unless the value already contains one."""
    if operator in {"ilike", "like"} and isinstance(value, str):
        if "%" not in value and "_" not in value:
            return f"%{value}%"
    return value


def orm_error_response(exc: Exception) -> Response:
    if isinstance(exc, AccessError):
        return Response({"error": str(exc)}, status=status.HTTP_403_FORBIDDEN)
    if isinstance(exc, ValidationError):
        return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    if isinstance(exc, MissingError):
        return Response({"error": str(exc)}, status=status.HTTP_404_NOT_FOUND)
    if isinstance(exc, AlycanteError):
        return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    raise exc


class PublicAPIView(APIView):
    authentication_classes: list = []
    permission_classes: list = []


class AuthenticatedAPIView(PublicAPIView):
    """Require a valid session for an active ``core.users`` record."""

    def dispatch(self, request, *args, **kwargs):
        auth_error = self._authentication_error(request)
        if auth_error is not None:
            request = self.initialize_request(request, *args, **kwargs)
            self.request = request
            self.headers = self.default_response_headers
            return self.finalize_response(request, auth_error, *args, **kwargs)
        return super().dispatch(request, *args, **kwargs)

    def _authentication_error(self, request: Request) -> Response | None:
        uid = get_request_uid(request)
        if uid is None:
            return Response(
                {"error": _("Authentication required.")},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        env = get_env().sudo()
        user = env["core.users"].browse(uid).exists()
        if not user:
            return Response(
                {"error": _("Authentication required.")},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        rows = user.read(["is_active"])
        if not rows or rows[0].get("is_active") is not True:
            return Response(
                {"error": _("Authentication required.")},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        return None


class SuperuserAPIView(AuthenticatedAPIView):
    """Require an authenticated superuser session."""

    def _authentication_error(self, request: Request) -> Response | None:
        auth_error = super()._authentication_error(request)
        if auth_error is not None:
            return auth_error

        uid = get_request_uid(request)
        assert uid is not None
        env = get_env().sudo()
        user = env["core.users"].browse(uid).exists()
        assert user is not None

        rows = user.read(["is_superuser"])
        if not rows or rows[0].get("is_superuser") is not True:
            return Response(
                {"error": _("Superuser access required.")},
                status=status.HTTP_403_FORBIDDEN,
            )
        return None


class HealthView(PublicAPIView):
    def get(self, request: Request) -> Response:
        env = get_env()
        model_names = sorted(name for name, _ in env.registry.items())
        return Response({"status": "ok", "models": model_names})


class BootstrapView(PublicAPIView):
    """Expose instance defaults needed before the SPA boots."""

    def get(self, request: Request) -> Response:
        env = get_env().sudo()
        payload: dict[str, Any] = {
            "default_language": default_language_from_parameters(),
            "application_name": "Alycante",
            "dark_mode": False,
        }
        if "core.parameters" in env.registry:
            Parameters = env["core.parameters"]
            record = Parameters.search([], limit=1)
            if record:
                rows = record.read(["application_name", "dark_mode"])
                if rows:
                    row = rows[0]
                    if row.get("application_name"):
                        payload["application_name"] = row["application_name"]
                    payload["dark_mode"] = bool(row.get("dark_mode"))
        return Response(payload)


def _strip_readonly_create_values(env: Any, model: Any, data: Any) -> Any:
    """Drop readonly fields from client payloads; sudo environments keep them."""
    if getattr(env, "su", False) is True:
        return data
    model_cls = getattr(model, "_model", model)
    model_fields = getattr(model_cls, "_fields", {})
    if not isinstance(model_fields, dict):
        return data

    def clean(item: Any) -> Any:
        if not hasattr(item, "keys") or not hasattr(item, "items"):
            return item
        return {
            name: value
            for name, value in item.items()
            if getattr(model_fields.get(name), "readonly", False) is not True
        }

    if isinstance(data, (list, tuple)):
        return type(data)(clean(item) for item in data)
    return clean(data)


class ModelListCreateView(AuthenticatedAPIView):
    model_name: ClassVar[str]
    fields: ClassVar[list[str] | None] = None
    search_filters: ClassVar[dict[str, tuple[str, str]]] = {}
    order: ClassVar[str | None] = "id desc"

    def build_search_domain(self, request: Request) -> list[Any]:
        raw_domain = request.query_params.get("domain")
        if raw_domain is not None and raw_domain.strip():
            return self._domain_from_param(raw_domain)

        domain: list[Any] = []

        for param, (field_name, operator) in self.search_filters.items():
            value = request.query_params.get(param)
            if value:
                if operator in {"ilike", "like"}:
                    value = f"%{value}%"
                domain.append((field_name, operator, value))

        return domain

    def _domain_from_param(self, raw: str) -> list[Any]:
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValidationError(_("Search domain must be a JSON list.")) from exc
        if not isinstance(parsed, list):
            raise ValidationError(_("Search domain must be a JSON list."))

        domain: list[Any] = []
        for term in parsed:
            if term == "&" or term == "|":
                domain.append(term)
                continue
            if (
                not isinstance(term, (list, tuple))
                or len(term) != 3
                or not isinstance(term[0], str)
                or not isinstance(term[1], str)
            ):
                raise ValidationError(
                    _("Search domain terms must be [field, operator, value].")
                )
            field_name, operator, value = term
            if field_name not in self.search_filters:
                raise ValidationError(
                    _("Field %(field)s is not searchable on this list.")
                    % {"field": field_name}
                )
            if operator not in DOMAIN_OPERATORS:
                raise ValidationError(
                    _("Operator %(operator)s is not allowed on %(field)s.")
                    % {"operator": operator, "field": field_name}
                )
            domain.append((field_name, operator, _wrap_search_value(operator, value)))
        if not _search_domain_balanced(domain):
            raise ValidationError(_("Search domain must join conditions with AND or OR."))
        return domain

    def get(self, request: Request) -> Response:
        env = get_env()
        Model = env[self.model_name]
        try:
            domain = self.build_search_domain(request)
            records = Model.search(domain, order=self.order)
            field_names = _list_read_field_names(
                Model,
                self.fields,
                _fields_query_names(request),
            )
            return Response(records.read(field_names, expand_relational=True))
        except (ValidationError, MissingError, AccessError, AlycanteError) as exc:
            return orm_error_response(exc)

    def post(self, request: Request) -> Response:
        env = get_env()
        Model = env[self.model_name]
        try:
            record = Model.create(
                _strip_readonly_create_values(env, Model, request.data)
            )
            field_names = _with_owner_read_fields(self.fields, Model)
            rows = record.read(field_names, expand_relational=True)
            return Response(rows[0], status=status.HTTP_201_CREATED)
        except (ValidationError, MissingError, AccessError, AlycanteError) as exc:
            return orm_error_response(exc)


class ModelDetailView(AuthenticatedAPIView):
    model_name: ClassVar[str]
    fields: ClassVar[list[str] | None] = None
    id_url_kwarg: ClassVar[str] = "record_id"

    def _get_record(self, record_id: int):
        env = get_env()
        Model = env[self.model_name]
        record = Model.browse(record_id)
        existing = record.exists()
        if not existing:
            raise MissingError(_("Record %(record_id)r not found on %(model_name)r.") % {
                "record_id": record_id,
                "model_name": self.model_name,
            })
        return existing

    def _read_record(self, record) -> dict[str, Any]:
        field_names = _with_owner_read_fields(self.fields, record._model)
        return record.read(field_names, expand_relational=True)[0]

    def get(self, request: Request, record_id: int) -> Response:
        try:
            return Response(self._read_record(self._get_record(record_id)))
        except (MissingError, AccessError, AlycanteError) as exc:
            return orm_error_response(exc)

    def patch(self, request: Request, record_id: int) -> Response:
        try:
            record = self._get_record(record_id)
            record.write(request.data)
            return Response(self._read_record(record))
        except (ValidationError, MissingError, AccessError, AlycanteError) as exc:
            return orm_error_response(exc)

    def delete(self, request: Request, record_id: int) -> Response:
        try:
            self._get_record(record_id).unlink()
            return Response(status=status.HTTP_204_NO_CONTENT)
        except (MissingError, AccessError, AlycanteError) as exc:
            return orm_error_response(exc)


class ModelUnlinkView(AuthenticatedAPIView):
    model_name: ClassVar[str]

    def post(self, request: Request) -> Response:
        ids_payload = request.data.get("ids")
        if not isinstance(ids_payload, list):
            return Response(
                {"error": _("Request body must include an 'ids' list.")},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not ids_payload:
            return Response(
                {"error": _("Request body must include at least one id.")},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            ids = [int(record_id) for record_id in ids_payload]
        except (TypeError, ValueError):
            return Response(
                {"error": _("Each id in 'ids' must be an integer.")},
                status=status.HTTP_400_BAD_REQUEST,
            )

        env = get_env()
        Model = env[self.model_name]
        recordset = Model.browse(ids)
        existing = recordset.exists()
        existing_ids = list(existing._ids)
        if len(existing_ids) != len(ids):
            missing = [record_id for record_id in ids if record_id not in existing_ids]
            return orm_error_response(
                MissingError(
                    _("Records %(missing)r not found on %(model_name)r.")
                    % {"missing": missing, "model_name": self.model_name}
                )
            )

        try:
            existing.unlink()
            return Response(status=status.HTTP_204_NO_CONTENT)
        except (ValidationError, MissingError, AccessError, AlycanteError) as exc:
            return orm_error_response(exc)


PUBLIC_PAGE_IDS = frozenset({"core.auth.login", "core.auth.register"})
OWNER_FORM_FIELDS = ("user_id", "group_id")


def _stored_field_names(model: Any) -> list[str]:
    return [
        name
        for name, field in model._fields.items()
        if name != "id" and field.store
    ]


def _with_owner_read_fields(field_names: list[str] | None, model: Any) -> list[str]:
    """Keep page field lists, but always return owner FKs after form save/load."""
    names = list(field_names) if field_names is not None else _stored_field_names(model)
    model_fields = getattr(model, "_fields", {}) or {}
    for name in OWNER_FORM_FIELDS:
        if name in model_fields and name not in names:
            names.append(name)
    return names


def _fields_query_names(request: Request) -> list[str]:
    """Parse a comma-separated or repeated ``fields`` query parameter."""
    names: list[str] = []
    seen: set[str] = set()
    for raw in request.query_params.getlist("fields"):
        if not isinstance(raw, str):
            continue
        for part in raw.split(","):
            name = part.strip()
            if not name or name in seen:
                continue
            seen.add(name)
            names.append(name)
    return names


def _is_real_model_field(model: Any, name: str) -> bool:
    if name == "id":
        return False
    return name in (getattr(model, "_fields", {}) or {})


def _list_read_field_names(
    model: Any,
    page_fields: list[str] | None,
    requested: list[str],
) -> list[str]:
    """Return page fields plus any extra real model fields named in the query."""
    names = list(page_fields) if page_fields is not None else _stored_field_names(model)
    seen = set(names)
    for name in requested:
        if name in seen or not _is_real_model_field(model, name):
            continue
        names.append(name)
        seen.add(name)
    return names


def _allowed_page_ids(env: Any) -> set[str]:
    from alycante.http.pages import page_registry
    from alycante.orm.access import has_access

    allowed: set[str] = set()
    for page in page_registry.items():
        if not page.model:
            allowed.add(page.page_id)
            continue
        if has_access(env, page.model, "read"):
            allowed.add(page.page_id)
    return allowed


def _append_owner_fields(payload: dict[str, Any], env: Any, model_name: str) -> None:
    from alycante.orm.access import eligible_group_ids, eligible_user_ids

    fields = list(payload.get("fields") or [])
    specs = list(payload.get("field_specs") or [])
    spec_names = {
        spec.get("name")
        for spec in specs
        if isinstance(spec, dict) and isinstance(spec.get("name"), str)
    }
    user_ids = eligible_user_ids(env, model_name)
    group_ids = eligible_group_ids(env, model_name)
    owner_specs = {
        "user_id": {"name": "user_id", "domain": [("id", "in", user_ids)]},
        "group_id": {"name": "group_id", "domain": [("id", "in", group_ids)]},
    }
    for field_name in OWNER_FORM_FIELDS:
        if field_name not in fields:
            fields.append(field_name)
        if field_name not in spec_names:
            specs.append(owner_specs[field_name])
    payload["fields"] = fields
    payload["field_specs"] = specs


def _page_payload_for_env(page: Any, env: Any, *, authenticated: bool) -> dict[str, Any] | None:
    from alycante.orm.access import has_access

    if not authenticated:
        if page.page_id not in PUBLIC_PAGE_IDS:
            return None
        return page.as_dict()

    if page.model:
        if not has_access(env, page.model, "read"):
            return None
        payload = page.as_dict()
        create_allowed = page.create is not False
        delete_allowed = page.delete is not False
        payload["create"] = create_allowed and has_access(env, page.model, "create")
        payload["write"] = has_access(env, page.model, "write")
        payload["delete"] = delete_allowed and has_access(env, page.model, "unlink")
        if page.type == "form":
            _append_owner_fields(payload, env, page.model)
        return payload

    payload = page.as_dict()
    payload.setdefault("write", True)
    return payload


def _filter_menu_tree(nodes: list[dict[str, Any]], allowed_page_ids: set[str]) -> list[dict[str, Any]]:
    filtered: list[dict[str, Any]] = []
    for node in nodes:
        children = _filter_menu_tree(list(node.get("children") or []), allowed_page_ids)
        page_id = node.get("page_id")
        if page_id:
            if page_id not in allowed_page_ids:
                continue
            item = dict(node)
            item["children"] = children
            filtered.append(item)
            continue
        if children:
            item = dict(node)
            item["children"] = children
            filtered.append(item)
    return filtered


class MenuListView(AuthenticatedAPIView):
    def get(self, request: Request) -> Response:
        from alycante.http.menu import menu_registry

        env = get_env()
        allowed = _allowed_page_ids(env)
        return Response(_filter_menu_tree(menu_registry.as_tree(), allowed))


class PageListView(PublicAPIView):
    def get(self, request: Request) -> Response:
        from alycante.http.pages import page_registry

        uid = get_request_uid(request)
        env = get_env()
        authenticated = uid is not None
        pages: list[dict[str, Any]] = []
        for page in page_registry.items():
            payload = _page_payload_for_env(page, env, authenticated=authenticated)
            if payload is not None:
                pages.append(payload)
        return Response(pages)


class StyleListView(PublicAPIView):
    def get(self, request: Request) -> Response:
        from alycante.http.styles import style_registry

        return Response(style_registry.as_dicts())


_COLUMN_ORDER = "sequence asc, id asc"


class PageListColumnsView(AuthenticatedAPIView):
    """Read and replace the shared column layout for a list page."""

    def get(self, request: Request, page_id: str) -> Response:
        try:
            return Response(_read_page_columns(page_id))
        except (ValidationError, MissingError, AccessError, AlycanteError) as exc:
            return orm_error_response(exc)

    def put(self, request: Request, page_id: str) -> Response:
        try:
            return Response(_replace_page_columns(page_id, request.data))
        except (ValidationError, MissingError, AccessError, AlycanteError) as exc:
            return orm_error_response(exc)


def _list_page(page_id: str) -> Any:
    from alycante.http.pages import page_registry

    try:
        page = page_registry.get(page_id)
    except AlycanteError as exc:
        raise MissingError(_("Page %(page_id)r not found.") % {"page_id": page_id}) from exc
    if page.type != "list" or not page.model:
        raise ValidationError(_("Columns are only available for list pages."))
    return page


def _require_page_read(env: Any, model_name: str) -> None:
    from alycante.orm.access import check_access

    check_access(env, model_name, "read")


def _core_page_record(env: Any, page_id: str) -> Any:
    return env.sudo()["core.page"].search([("page_id", "=", page_id)], limit=1)


def _column_payload(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    payload: list[dict[str, Any]] = []
    for row in rows:
        sequence = row.get("sequence")
        payload.append(
            {
                "id": row.get("id"),
                "field_name": row.get("field_name"),
                "is_hidden": bool(row.get("is_hidden")),
                "sequence": int(sequence) if isinstance(sequence, int) else 0,
                "from_definition": bool(row.get("from_definition")),
            }
        )
    return payload


def _read_column_rows(columns: Any, page_db_id: int) -> list[dict[str, Any]]:
    records = columns.search([("page_id", "=", page_db_id)], order=_COLUMN_ORDER)
    if not records:
        return []
    return _column_payload(
        records.read(["field_name", "is_hidden", "sequence", "from_definition"])
    )


def _read_page_columns(page_id: str) -> list[dict[str, Any]]:
    page = _list_page(page_id)
    env = get_env()
    _require_page_read(env, page.model)
    page_record = _core_page_record(env, page_id)
    if not page_record:
        return []
    return _read_column_rows(env.sudo()["core.page.list.column"], page_record.id)


def _parse_column_payload(payload: Any) -> list[dict[str, Any]]:
    if not isinstance(payload, list):
        raise ValidationError(_("Request body must be a list of columns."))

    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in payload:
        if not isinstance(item, dict):
            raise ValidationError(
                _("Each column must include 'field_name', 'is_hidden', and 'sequence'.")
            )
        field_name = item.get("field_name")
        is_hidden = item.get("is_hidden")
        sequence = item.get("sequence")
        if not isinstance(field_name, str) or not field_name.strip():
            raise ValidationError(_("Column 'field_name' must be a non-empty string."))
        if type(is_hidden) is not bool:
            raise ValidationError(_("Column 'is_hidden' must be a boolean."))
        if type(sequence) is not int:
            raise ValidationError(_("Column 'sequence' must be an integer."))
        field_name = field_name.strip()
        if field_name in seen:
            raise ValidationError(
                _("Column field %(field_name)r is duplicated.") % {"field_name": field_name}
            )
        seen.add(field_name)
        items.append(
            {
                "field_name": field_name,
                "is_hidden": is_hidden,
                "sequence": sequence,
            }
        )
    return items


def _is_user_column_field(model_cls: Any, field_name: str) -> bool:
    """Stored model fields other than ``id`` and one2many may be user columns."""
    if field_name == "id":
        return False
    field = model_cls._fields.get(field_name)
    if field is None or not field.store:
        return False
    return getattr(field, "_type", None) != "one2many"


def _replace_page_columns(page_id: str, payload: Any) -> list[dict[str, Any]]:
    page = _list_page(page_id)
    env = get_env()
    _require_page_read(env, page.model)
    page_record = _core_page_record(env, page_id)
    if not page_record:
        raise MissingError(_("Page %(page_id)r is not available.") % {"page_id": page_id})

    items = _parse_column_payload(payload)
    model_cls = get_model_class(env.registry, page.model)
    declared = set(page.fields)
    for item in items:
        field_name = item["field_name"]
        from_definition = field_name in declared
        if not from_definition and not _is_user_column_field(model_cls, field_name):
            raise ValidationError(
                _("Field %(field_name)r cannot be added as a list column.")
                % {"field_name": field_name}
            )
        item["from_definition"] = from_definition

    columns = env.sudo()["core.page.list.column"]
    page_db_id = page_record.id
    existing = columns.search([("page_id", "=", page_db_id)])
    by_name: dict[str, Any] = {}
    if existing:
        for row in existing.read(["field_name"]):
            field_name = row.get("field_name")
            row_id = row.get("id")
            if not isinstance(field_name, str) or not field_name or row_id is None:
                continue
            by_name[field_name] = columns.browse(int(row_id))

    desired = {item["field_name"] for item in items}
    for field_name, record in by_name.items():
        if field_name not in desired:
            record.unlink()

    for item in items:
        vals = {
            "is_hidden": item["is_hidden"],
            "sequence": item["sequence"],
            "from_definition": item["from_definition"],
        }
        record = by_name.get(item["field_name"])
        if record is None:
            columns.create(
                {
                    "page_id": page_db_id,
                    "field_name": item["field_name"],
                    "user_id": None,
                    "group_id": None,
                    **vals,
                }
            )
        else:
            record.write(vals)

    return _read_column_rows(columns, page_db_id)


class ModelFieldsView(AuthenticatedAPIView):
    def get(self, request: Request, model_name: str) -> Response:
        from alycante.orm.access import check_access, eligible_group_ids, eligible_user_ids

        env = get_env()
        try:
            check_access(env, model_name, "read")
            model_cls = get_model_class(env.registry, model_name)
        except (MissingError, AccessError, AlycanteError) as exc:
            return orm_error_response(exc)
        payload = introspect_model_fields_payload(model_cls)
        user_ids = eligible_user_ids(env, model_name)
        group_ids = eligible_group_ids(env, model_name)
        for field in payload["fields"]:
            if field.get("name") == "user_id":
                field["domain"] = [("id", "in", user_ids)]
            elif field.get("name") == "group_id":
                field["domain"] = [("id", "in", group_ids)]
        return Response(payload)


class ModelOnchangeView(AuthenticatedAPIView):
    def post(self, request: Request, model_name: str) -> Response:
        from alycante.orm.access import check_access

        env = get_env()
        try:
            check_access(env, model_name, "read")
            model_cls = get_model_class(env.registry, model_name)
        except (MissingError, AccessError, AlycanteError) as exc:
            return orm_error_response(exc)

        field_name = request.data.get("field")
        if not isinstance(field_name, str) or not field_name:
            return Response(
                {"error": _("Request body must include a non-empty 'field' string.")},
                status=status.HTTP_400_BAD_REQUEST,
            )

        values_payload = request.data.get("values")
        if not isinstance(values_payload, dict):
            return Response(
                {"error": _("Request body must include a 'values' object.")},
                status=status.HTTP_400_BAD_REQUEST,
            )

        record_id_payload = request.data.get("record_id")
        record_id: int | None
        if record_id_payload is None:
            record_id = None
        else:
            try:
                record_id = int(record_id_payload)
            except (TypeError, ValueError):
                return Response(
                    {"error": _("'record_id' must be an integer when provided.")},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        if field_name not in model_cls._fields:
            return Response(
                {"error": _("Unknown field %(field_name)r on model %(model_name)r.") % {
                    "field_name": field_name,
                    "model_name": model_name,
                }},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            from alycante.orm.onchange import run_onchange

            patch = run_onchange(
                env,
                model_name,
                field_name,
                values_payload,
                record_id=record_id,
            )
            return Response({"values": patch})
        except (ValidationError, MissingError, AccessError, AlycanteError) as exc:
            return orm_error_response(exc)


class ModelNameGetView(AuthenticatedAPIView):
    def post(self, request: Request, model_name: str) -> Response:
        from alycante.orm.access import check_access

        env = get_env()
        try:
            check_access(env, model_name, "read")
            get_model_class(env.registry, model_name)
        except (MissingError, AccessError, AlycanteError) as exc:
            return orm_error_response(exc)

        ids_payload = request.data.get("ids")
        if not isinstance(ids_payload, list):
            return Response(
                {"error": _("Request body must include an 'ids' list.")},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            ids = [int(record_id) for record_id in ids_payload]
        except (TypeError, ValueError):
            return Response(
                {"error": _("Each id in 'ids' must be an integer.")},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            return Response(env[model_name].browse(ids).name_get())
        except (AccessError, AlycanteError) as exc:
            return orm_error_response(exc)


class ModelReadView(AuthenticatedAPIView):
    def post(self, request: Request, model_name: str) -> Response:
        from alycante.orm.access import check_access
        from alycante.orm.commands import _comodel_read_field_names, read

        env = get_env()
        try:
            check_access(env, model_name, "read")
            model_cls = get_model_class(env.registry, model_name)
        except (MissingError, AccessError, AlycanteError) as exc:
            return orm_error_response(exc)

        ids_payload = request.data.get("ids")
        if not isinstance(ids_payload, list):
            return Response(
                {"error": _("Request body must include an 'ids' list.")},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            ids = [int(record_id) for record_id in ids_payload]
        except (TypeError, ValueError):
            return Response(
                {"error": _("Each id in 'ids' must be an integer.")},
                status=status.HTTP_400_BAD_REQUEST,
            )

        fields_payload = request.data.get("fields")
        field_names: list[str] | None
        if fields_payload is None:
            field_names = None
        elif isinstance(fields_payload, list) and all(
            isinstance(name, str) and name.strip() for name in fields_payload
        ):
            field_names = [name.strip() for name in fields_payload]
        else:
            return Response(
                {"error": _("'fields' must be a list of non-empty strings when provided.")},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if field_names is None:
            field_names = _comodel_read_field_names(model_cls)

        recordset = env[model_name].browse(ids)
        try:
            return Response(read(recordset, field_names, expand_relational=True))
        except (AccessError, AlycanteError) as exc:
            return orm_error_response(exc)


class ModuleListView(AuthenticatedAPIView):
    def get(self, request: Request) -> Response:
        from alycante.modules.installation import list_module_catalog
        from alycante.orm.access import check_access

        env = get_env()
        try:
            check_access(env, "core.module", "read")
            return Response(list_module_catalog(env))
        except (AccessError, AlycanteError) as exc:
            return orm_error_response(exc)


class ModuleInstallView(AuthenticatedAPIView):
    def post(self, request: Request, slug: str) -> Response:
        from alycante.modules.installation import install_module, module_action_catalog
        from alycante.orm.access import check_access

        env = get_env()
        try:
            check_access(env, "core.module", "write")
            install_module(env, slug)
            return Response(module_action_catalog(env, slug), status=status.HTTP_200_OK)
        except (AccessError, AlycanteError) as exc:
            return orm_error_response(exc)


class ModuleUninstallView(AuthenticatedAPIView):
    def post(self, request: Request, slug: str) -> Response:
        from alycante.modules.installation import module_action_catalog, uninstall_module
        from alycante.orm.access import check_access

        env = get_env()
        try:
            check_access(env, "core.module", "unlink")
            uninstall_module(env, slug)
            return Response(module_action_catalog(env, slug), status=status.HTTP_200_OK)
        except (AccessError, AlycanteError) as exc:
            return orm_error_response(exc)


class ModuleUpgradeView(AuthenticatedAPIView):
    def post(self, request: Request, slug: str) -> Response:
        from alycante.modules.installation import module_action_catalog, upgrade_module
        from alycante.orm.access import check_access

        env = get_env()
        try:
            check_access(env, "core.module", "write")
            upgrade_module(env, slug)
            return Response(module_action_catalog(env, slug), status=status.HTTP_200_OK)
        except (AccessError, AlycanteError) as exc:
            return orm_error_response(exc)
