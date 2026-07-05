"""Addon discovery, model loading, and installation state."""

from alycante.modules.installation import (
    ensure_core_installed,
    get_installed_addon_names,
    get_startup_addon_names,
    install_module,
    list_module_catalog,
    sync_available_modules,
    uninstall_module,
    upgrade_module,
)
from alycante.modules.registry import addons_from_env, discover_addons, get_addon_root, get_addons_root, get_addons_roots, get_custom_addons_root, load_addon, load_addons

__all__ = [
    "addons_from_env",
    "discover_addons",
    "ensure_core_installed",
    "get_addon_root",
    "get_addons_root",
    "get_addons_roots",
    "get_custom_addons_root",
    "get_installed_addon_names",
    "get_startup_addon_names",
    "install_module",
    "list_module_catalog",
    "load_addon",
    "load_addons",
    "sync_available_modules",
    "uninstall_module",
    "upgrade_module",
]
