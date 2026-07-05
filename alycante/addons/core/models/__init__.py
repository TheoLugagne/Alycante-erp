"""Core metadata models for modules, models, fields, UI, and permissions."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from alycante.models import Model
from alycante.fields import fields, UniqueRule

from .users import User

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
            ("detail", "Detail"),
            ("custom", "Custom"),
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
    is_customized = fields.Boolean(default=False)

    @classmethod
    def _on_write(cls, recordset: Recordset, vals: dict[str, Any]) -> None:
        global _in_core_page_write_hook

        if _in_core_page_write_hook:
            return

        env = recordset.env
        try:
            _in_core_page_write_hook = True
            if not vals.get("is_customized"):
                recordset.write({"is_customized": True})
            _rebind_after_page_change(env)
        finally:
            _in_core_page_write_hook = False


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


class CorePermission(Model):
    _name = "core.permission"
    _table = "core_permission"
    _description = "Permission"

    name = fields.Char(required=True)
    codename = fields.Char(required=True, index=True)


class CoreModelAccess(Model):
    _name = "core.model.access"
    _table = "core_model_access"
    _description = "Model Access"

    name = fields.Char(required=True)
    model_id = fields.Many2One("core.model", required=True, index=True)
    group_name = fields.Char()
    perm_read = fields.Boolean(default=True)
    perm_write = fields.Boolean(default=False)
    perm_create = fields.Boolean(default=False)
    perm_unlink = fields.Boolean(default=False)


__all__ = [
    "CoreField",
    "CoreMenuEntry",
    "CoreModel",
    "CoreModelAccess",
    "CoreModule",
    "CoreModuleInstallation",
    "CorePage",
    "CorePermission",
    "User",
]
