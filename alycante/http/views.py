"""Reusable DRF views backed by the Alycante ORM."""

from __future__ import annotations

from typing import Any, ClassVar

from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from alycante.exceptions import AlycanteError, MissingError, ValidationError
from alycante.http.env import get_env
from alycante.http.metadata import get_model_class, introspect_model_fields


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


class HealthView(PublicAPIView):
    def get(self, request: Request) -> Response:
        env = get_env()
        model_names = sorted(name for name, _ in env.registry.items())
        return Response({"status": "ok", "models": model_names})


class ModelListCreateView(PublicAPIView):
    model_name: ClassVar[str]
    fields: ClassVar[list[str] | None] = None
    search_filters: ClassVar[dict[str, tuple[str, str]]] = {}
    order: ClassVar[str | None] = "id desc"

    def get(self, request: Request) -> Response:
        env = get_env()
        Model = env[self.model_name]
        domain: list[Any] = []

        for param, (field_name, operator) in self.search_filters.items():
            value = request.query_params.get(param)
            if value:
                if operator in {"ilike", "like"}:
                    value = f"%{value}%"
                domain.append((field_name, operator, value))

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
            raise MissingError(f"Record {record_id!r} not found on {self.model_name!r}.")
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
        return Response(introspect_model_fields(model_cls))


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
                {"error": "Request body must include an 'ids' list."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            ids = [int(record_id) for record_id in ids_payload]
        except (TypeError, ValueError):
            return Response(
                {"error": "Each id in 'ids' must be an integer."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(env[model_name].browse(ids).name_get())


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
        from alycante.modules.installation import (
            STATE_INSTALLED,
            install_module,
            list_module_catalog,
        )

        env = get_env()
        try:
            install_module(env, slug)
        except AlycanteError as exc:
            return orm_error_response(exc)

        for entry in list_module_catalog(env):
            if entry["slug"] == slug:
                return Response(entry, status=status.HTTP_200_OK)

        return Response({"slug": slug, "state": STATE_INSTALLED})


class ModuleUninstallView(PublicAPIView):
    def post(self, request: Request, slug: str) -> Response:
        from alycante.modules.installation import (
            STATE_UNINSTALLED,
            list_module_catalog,
            uninstall_module,
        )

        env = get_env()
        try:
            uninstall_module(env, slug)
        except AlycanteError as exc:
            return orm_error_response(exc)

        for entry in list_module_catalog(env):
            if entry["slug"] == slug:
                return Response(entry, status=status.HTTP_200_OK)

        return Response({"slug": slug, "state": STATE_UNINSTALLED})


class ModuleUpgradeView(PublicAPIView):
    def post(self, request: Request, slug: str) -> Response:
        from alycante.modules.installation import (
            STATE_INSTALLED,
            list_module_catalog,
            upgrade_module,
        )

        env = get_env()
        try:
            upgrade_module(env, slug)
        except AlycanteError as exc:
            return orm_error_response(exc)

        for entry in list_module_catalog(env):
            if entry["slug"] == slug:
                return Response(entry, status=status.HTTP_200_OK)

        return Response({"slug": slug, "state": STATE_INSTALLED})
