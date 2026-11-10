"""Core metadata models for modules, models, fields, UI, and permissions."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from alycante.exceptions import AlycanteError, ValidationError
from alycante.i18n import _
from alycante.models import Model
from alycante.fields import fields, UniqueRule

from .users import CoreUsers
from .groups import CoreGroups
from .parameters import CoreParameters

if TYPE_CHECKING:
    from alycante.orm.models import Recordset


_in_core_page_write_hook = False


def _rebind_after_page_change(env: Any) -> None:
    from alycante.modules.metadata_sync import is_syncing_metadata

    if is_syncing_metadata():
        return

    from alycante.http.binding import rebind_pages_and_menus
    from alycante.modules.installation import get_startup_addon_names

    addon_names = get_startup_addon_names(env)
    rebind_pages_and_menus(addon_names, env=env)

    try:
        from api.urls import refresh_urlpatterns
    except ImportError:
        return
    refresh_urlpatterns()


class CoreModule(Model):
    _name = "core.module"
    _table = "core_module"
    _description = "Module"

    slug = fields.Char(required=True, index=True)
    name = fields.Char(required=True)
    version = fields.Char()


class CoreModuleInstallation(Model):
    _name = "core.module.installation"
    _table = "core_module_installation"
    _description = "Module Installation"

    module_id = fields.Many2One("core.module", required=True, index=True)
    state = fields.Selection(
        [
            ("uninstalled", "Uninstalled"),
            ("installed", "Installed"),
            ("to_remove", "To Remove"),
        ],
        default="uninstalled",
    )
    installed_version = fields.Char()
    is_enabled = fields.Boolean(default=True)


class CoreModel(Model):
    _name = "core.model"
    _table = "core_model"
    _description = "Model"

    name = fields.Char(required=True, index=True)
    table = fields.Char()
    description = fields.Char()
    module_id = fields.Many2One("core.module", index=True)


class CoreField(Model):
    _name = "core.field"
    _table = "core_field"
    _description = "Field"

    name = fields.Char(required=True)
    model_id = fields.Many2One("core.model", required=True, index=True)
    field_type = fields.Char(required=True)
    string = fields.Char()
    required = fields.Boolean(default=False)
    readonly = fields.Boolean(default=False)
    store = fields.Boolean(default=True)
    index = fields.Boolean(default=False)
    related_model_id = fields.Many2One("core.model", index=True)
    selection_options = fields.Text()


class CorePage(Model):
    _name = "core.page"
    _table = "core_page"
    _description = "Page"

    page_id = fields.Char(required=True, index=True, rules=[UniqueRule()])
    name = fields.Char(required=True)
    page_type = fields.Selection(
        [
            ("list", "List"),
            ("form", "Form"),
            ("kanban", "Kanban"),
            ("calendar", "Calendar"),
        ],
        required=True,
    )
    path = fields.Char()
    addon = fields.Char(index=True)
    component = fields.Char()
    model_id = fields.Many2One("core.model", index=True)
    action = fields.Char()
    fields_config = fields.Text()
    search_config = fields.Text()
    actions_config = fields.Text()
    api_prefix = fields.Char()
    api_route = fields.Char()

    @classmethod
    def _on_write(cls, recordset: Recordset, vals: dict[str, Any]) -> None:
        global _in_core_page_write_hook

        if _in_core_page_write_hook:
            return

        env = recordset.env
        try:
            _in_core_page_write_hook = True
            _rebind_after_page_change(env)
        finally:
            _in_core_page_write_hook = False


class CorePageListColumn(Model):
    _name = "core.page.list.column"
    _table = "core_page_list_column"
    _description = "Page List Column"

    page_id = fields.Many2One(
        "core.page",
        required=True,
        ondelete="cascade",
        index=True,
    )
    field_name = fields.Char(required=True)
    is_hidden = fields.Boolean(default=False)
    sequence = fields.Integer(default=0)
    from_definition = fields.Boolean(default=False)

    @classmethod
    def _validate_unique_pair(
        cls,
        env: Any,
        page_id: Any,
        field_name: Any,
        exclude_id: int | None = None,
    ) -> None:
        if page_id is None or page_id is False or not field_name:
            return

        existing = env[cls._name].search(
            [
                ("page_id", "=", int(page_id)),
                ("field_name", "=", field_name),
            ],
            limit=1,
        )
        if existing and (exclude_id is None or existing.id != int(exclude_id)):
            raise ValidationError(_("This field is already a column on the page."))

    def create(self, vals: dict[str, Any]) -> Recordset:
        self._validate_unique_pair(
            self.env,
            vals.get("page_id"),
            vals.get("field_name"),
        )
        return super().create(vals)

    @classmethod
    def _on_write(cls, recordset: Recordset, vals: dict[str, Any]) -> None:
        if "page_id" not in vals and "field_name" not in vals:
            return

        rows = recordset.read(["page_id", "field_name"])
        for row in rows:
            page_id = vals.get("page_id", row.get("page_id"))
            field_name = vals.get("field_name", row.get("field_name"))
            cls._validate_unique_pair(
                recordset.env,
                page_id,
                field_name,
                exclude_id=row.get("id"),
            )


class CoreMenuEntry(Model):
    _name = "core.menu.entry"
    _table = "core_menu_entry"
    _description = "Menu Entry"

    entry_id = fields.Char(required=True, index=True)
    name = fields.Char(required=True)
    addon = fields.Char(index=True)
    parent_entry_id = fields.Char(index=True)
    page_id = fields.Many2One("core.page", index=True)
    sequence = fields.Integer(default=10)


class CoreModelAccess(Model):
    _name = "core.model.access"
    _table = "core_model_access"
    _description = "Model Access"

    name = fields.Char(required=True, readonly=True, unique=True)
    model_name = fields.Char(index=True)
    model_id = fields.Many2One("core.model", required=True, index=True)
    group_name = fields.Char(index=True)
    group_id = fields.Many2One("core.groups", required=True, index=True)
    perm_read = fields.Boolean(default=True)
    perm_write = fields.Boolean(default=False)
    perm_create = fields.Boolean(default=False)
    perm_unlink = fields.Boolean(default=False)

    def create(self, vals: dict[str, Any]) -> Recordset:
        if "model_name" in vals:
            model = self.env["core.model"].search([("name", "=", vals["model_name"])], limit=1)
            if not model:
                raise AlycanteError(f"Model {vals['model_name']!r} not found.")
            vals["model_id"] = model.id
        elif vals.get("model_id") and "model_name" not in vals:
            model = self.env["core.model"].browse(int(vals["model_id"])).exists()
            if model:
                rows = model.read(["name"])
                if rows:
                    vals["model_name"] = rows[0]["name"]

        if "group_name" in vals:
            groups = self.env["core.groups"].search([("name", "=", vals["group_name"])], limit=1)
            if not groups:
                raise AlycanteError(f"Group {vals['group_name']!r} not found.")
            vals["group_id"] = groups.id
        elif vals.get("group_id") and "group_name" not in vals:
            groups = self.env["core.groups"].browse(int(vals["group_id"])).exists()
            if groups:
                rows = groups.read(["name"])
                if rows:
                    vals["group_name"] = rows[0]["name"]

        if not vals.get("name"):
            model_name = vals.get("model_name")
            group_name = vals.get("group_name")
            if model_name and group_name:
                vals["name"] = f"{group_name}.{model_name}"
        return super().create(vals)

__all__ = [
    "CoreField",
    "CoreMenuEntry",
    "CoreModel",
    "CoreModelAccess",
    "CoreModule",
    "CoreModuleInstallation",
    "CorePage",
    "CorePageListColumn",
    "CoreUsers",
    "CoreGroups",
    "CoreParameters",
]
