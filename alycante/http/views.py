"""Reusable DRF views backed by the Alycante ORM."""

from __future__ import annotations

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


class ModelListCreateView(AuthenticatedAPIView):
    model_name: ClassVar[str]
    fields: ClassVar[list[str] | None] = None
    search_filters: ClassVar[dict[str, tuple[str, str]]] = {}
    order: ClassVar[str | None] = "id desc"

    def build_search_domain(self, request: Request) -> list[Any]:
        domain: list[Any] = []

        for param, (field_name, operator) in self.search_filters.items():
            value = request.query_params.get(param)
            if value:
                if operator in {"ilike", "like"}:
                    value = f"%{value}%"
                domain.append((field_name, operator, value))

        return domain

    def get(self, request: Request) -> Response:
        env = get_env()
        Model = env[self.model_name]
        try:
            domain = self.build_search_domain(request)
            records = Model.search(domain, order=self.order)
            field_names = self.fields
            if field_names is None:
                field_names = [
                    name
                    for name, field in Model._fields.items()
                    if name != "id" and field.store
                ]
            return Response(records.read(field_names, expand_relational=True))
        except (ValidationError, MissingError, AccessError, AlycanteError) as exc:
            return orm_error_response(exc)

    def post(self, request: Request) -> Response:
        env = get_env()
        Model = env[self.model_name]
        try:
            record = Model.create(request.data)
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
