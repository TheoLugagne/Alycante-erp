"""Reusable DRF views backed by the Alycante ORM."""

from __future__ import annotations

from typing import Any, ClassVar

from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from alycante.exceptions import AlycanteError, MissingError, ValidationError
from alycante.http.auth import get_request_uid
from alycante.http.env import get_env
from alycante.http.locale_utils import default_language_from_parameters
from alycante.http.metadata import get_model_class, introspect_model_fields_payload
from alycante.i18n import _


def orm_error_response(exc: Exception) -> Response:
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

        env = get_env()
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
        env = get_env()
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
        env = get_env()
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


class ModelListCreateView(PublicAPIView):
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
        except ValidationError as exc:
            return orm_error_response(exc)

        records = Model.search(domain, order=self.order)
        field_names = self.fields
        if field_names is None:
            field_names = [
                name
                for name, field in Model._fields.items()
                if name != "id" and field.store
            ]
        return Response(records.read(field_names, expand_relational=True))

    def post(self, request: Request) -> Response:
        env = get_env()
        Model = env[self.model_name]
        try:
            record = Model.create(request.data)
            field_names = self.fields
            if field_names is None:
                field_names = [
                    name
                    for name, field in Model._fields.items()
                    if name != "id" and field.store
                ]
            rows = record.read(field_names, expand_relational=True)
            return Response(rows[0], status=status.HTTP_201_CREATED)
        except (ValidationError, MissingError) as exc:
            return orm_error_response(exc)


class ModelDetailView(PublicAPIView):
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
        field_names = self.fields
        if field_names is None:
            field_names = [
                name
                for name, field in record._model._fields.items()
                if name != "id" and field.store
            ]
        return record.read(field_names, expand_relational=True)[0]

    def get(self, request: Request, record_id: int) -> Response:
        try:
            return Response(self._read_record(self._get_record(record_id)))
        except MissingError as exc:
            return orm_error_response(exc)

    def patch(self, request: Request, record_id: int) -> Response:
        try:
            record = self._get_record(record_id)
            record.write(request.data)
            return Response(self._read_record(record))
        except (ValidationError, MissingError) as exc:
            return orm_error_response(exc)

    def delete(self, request: Request, record_id: int) -> Response:
        try:
            self._get_record(record_id).unlink()
            return Response(status=status.HTTP_204_NO_CONTENT)
        except MissingError as exc:
            return orm_error_response(exc)


class ModelUnlinkView(PublicAPIView):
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
        except (ValidationError, MissingError) as exc:
            return orm_error_response(exc)


class MenuListView(PublicAPIView):
    def get(self, request: Request) -> Response:
        from alycante.http.menu import menu_registry

        return Response(menu_registry.as_tree())


class PageListView(PublicAPIView):
    def get(self, request: Request) -> Response:
        from alycante.http.pages import page_registry

        return Response(page_registry.as_dicts())


class StyleListView(PublicAPIView):
    def get(self, request: Request) -> Response:
        from alycante.http.styles import style_registry

        return Response(style_registry.as_dicts())


class ModelFieldsView(PublicAPIView):
    def get(self, request: Request, model_name: str) -> Response:
        env = get_env()
        try:
            model_cls = get_model_class(env.registry, model_name)
        except MissingError as exc:
            return orm_error_response(exc)
        return Response(introspect_model_fields_payload(model_cls))


class ModelOnchangeView(PublicAPIView):
    def post(self, request: Request, model_name: str) -> Response:
        env = get_env()
        try:
            model_cls = get_model_class(env.registry, model_name)
        except MissingError as exc:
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
        except (ValidationError, MissingError, AlycanteError) as exc:
            return orm_error_response(exc)


class ModelNameGetView(PublicAPIView):
    def post(self, request: Request, model_name: str) -> Response:
        env = get_env()
        try:
            Model = get_model_class(env.registry, model_name)
        except MissingError as exc:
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

        return Response(env[model_name].browse(ids).name_get())


class ModelReadView(PublicAPIView):
    def post(self, request: Request, model_name: str) -> Response:
        from alycante.orm.commands import _comodel_read_field_names, read

        env = get_env()
        try:
            model_cls = get_model_class(env.registry, model_name)
        except MissingError as exc:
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
        return Response(read(recordset, field_names, expand_relational=True))


class ModuleListView(PublicAPIView):
    def get(self, request: Request) -> Response:
        from alycante.modules.installation import list_module_catalog

        env = get_env()
        try:
            return Response(list_module_catalog(env))
        except AlycanteError as exc:
            return orm_error_response(exc)


class ModuleInstallView(PublicAPIView):
    def post(self, request: Request, slug: str) -> Response:
        from alycante.modules.installation import install_module, module_action_catalog

        env = get_env()
        try:
            install_module(env, slug)
            return Response(module_action_catalog(env, slug), status=status.HTTP_200_OK)
        except AlycanteError as exc:
            return orm_error_response(exc)


class ModuleUninstallView(PublicAPIView):
    def post(self, request: Request, slug: str) -> Response:
        from alycante.modules.installation import module_action_catalog, uninstall_module

        env = get_env()
        try:
            uninstall_module(env, slug)
            return Response(module_action_catalog(env, slug), status=status.HTTP_200_OK)
        except AlycanteError as exc:
            return orm_error_response(exc)


class ModuleUpgradeView(PublicAPIView):
    def post(self, request: Request, slug: str) -> Response:
        from alycante.modules.installation import module_action_catalog, upgrade_module

        env = get_env()
        try:
            upgrade_module(env, slug)
            return Response(module_action_catalog(env, slug), status=status.HTTP_200_OK)
        except AlycanteError as exc:
            return orm_error_response(exc)
