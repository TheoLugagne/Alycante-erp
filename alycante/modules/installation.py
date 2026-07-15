"""Module installation state synced with ``core.module`` records."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from alycante.exceptions import AlycanteError
from alycante.modules.registry import (
    _list_available_addons,
    _read_manifest,
    addons_from_env,
    discover_addons,
    load_addon,
    reload_addon,
)
from alycante.orm.models import Recordset

if TYPE_CHECKING:
    from alycante.orm.environments import Environment

CORE_SLUG = "core"
STATE_INSTALLED = "installed"
STATE_UNINSTALLED = "uninstalled"


def _discoverable_addon_names() -> list[str]:
    """Return addon slugs allowed by ``ALYCANTE_ADDONS`` (or all on disk)."""
    return discover_addons(addons_from_env())


def _get_module_by_slug(env: Environment, slug: str) -> Recordset:
    modules = env["core.module"].search([("slug", "=", slug)], limit=1)
    if not modules:
        raise AlycanteError(f"Module {slug!r} is not registered in core.module.")
    return modules


def _get_installation(env: Environment, module: Recordset) -> Recordset:
    return env["core.module.installation"].search(
        [("module_id", "=", module.id)],
        limit=1,
    )


def _manifest_version(slug: str) -> str | None:
    version = _read_manifest(slug).get("version")
    return version if isinstance(version, str) else None


def _set_module_state(env: Environment, slug: str, state: str, **extra_vals: Any) -> None:
    module = _get_module_by_slug(env, slug)
    installation = _get_installation(env, module)
    vals: dict[str, Any] = {
        "state": state,
        "is_enabled": state == STATE_INSTALLED,
        **extra_vals,
    }
    if installation:
        installation.write(vals)
    else:
        env["core.module.installation"].create({"module_id": module.id, **vals})


def _module_slug_from_installation(env: Environment, installation: Recordset) -> str:
    installation.ensure_one()
    rows = installation.read(["module_id"])
    module_id = rows[0]["module_id"]
    module_rows = env["core.module"].browse(module_id).read(["slug"])
    if not module_rows:
        raise AlycanteError(f"Installation {installation.id} references missing module.")
    return module_rows[0]["slug"]


def _is_addon_code_loaded(env: Environment, slug: str) -> bool:
    prefix = f"{slug}."
    return any(name.startswith(prefix) for name, _ in env.registry.items())


def _apply_installed_addon_views(env: Environment, slug: str) -> None:
    from alycante.modules.registry import _django_configured

    if _django_configured():
        from alycante.http.binding import refresh_addon_pages_and_menus

        refresh_addon_pages_and_menus(slug, env=env)
    else:
        from alycante.http.pages import load_addon_into_view_registries

        load_addon_into_view_registries(slug, env=env, overlay_db=True)

    from alycante.modules.metadata_sync import sync_metadata

    sync_metadata(env, [slug])


def _remove_installed_addon_views(slug: str) -> None:
    from alycante.modules.registry import _django_configured

    if _django_configured():
        from alycante.http.binding import unregister_addon_views

        unregister_addon_views(slug)
    else:
        from alycante.http.pages import unregister_addon_from_view_registries

        unregister_addon_from_view_registries(slug)


def _rebuild_view_registries(env: Environment, addon_names: list[str]) -> None:
    from alycante.modules.registry import _django_configured

    if _django_configured():
        from alycante.http.binding import rebind_pages_and_menus

        rebind_pages_and_menus(addon_names, env=env)
        _refresh_django_urls()
    else:
        from alycante.http.pages import load_view_registries

        load_view_registries(addon_names, env=env)

    from alycante.modules.metadata_sync import sync_metadata

    sync_metadata(env, addon_names)


def _refresh_django_urls() -> None:
    try:
        from api.urls import refresh_urlpatterns
    except ImportError:
        return
    refresh_urlpatterns()


def _load_manifest_data(
    env: Environment,
    slug: str,
    manifest: dict[str, Any],
    *,
    upgrade: bool = False,
) -> None:
    data_files = manifest.get("data") or []
    if not data_files:
        return
    if not isinstance(data_files, list):
        raise AlycanteError(f"Addon {slug!r} manifest 'data' must be a list.")

    if slug == CORE_SLUG:
        from alycante.modules.metadata_sync import sync_models_and_fields

        sync_models_and_fields(env, [CORE_SLUG])

    try:
        from alycante.modules.data_loader import load_manifest_data_file
    except ImportError:
        raise AlycanteError(
            f"Addon {slug!r} declares data files but data_loader is not available."
        ) from None

    for data_path in data_files:
        if not isinstance(data_path, str) or not data_path.strip():
            raise AlycanteError(
                f"Addon {slug!r} manifest 'data' entries must be non-empty strings."
            )
        load_manifest_data_file(env, slug, data_path.strip(), upgrade=upgrade)


def _load_install_data(env: Environment, slug: str, manifest: dict[str, Any]) -> None:
    _load_manifest_data(env, slug, manifest, upgrade=False)


def _core_seed_data_missing(env: Environment) -> bool:
    """Return whether core default seed records have not been loaded yet."""
    if "core.users" not in env.registry:
        return False
    return not env["core.users"].search([], limit=1)


def _prepare_and_load_install_data(
    env: Environment,
    slug: str,
    manifest: dict[str, Any],
) -> None:
    """Load manifest seed files during install."""
    _load_manifest_data(env, slug, manifest, upgrade=False)


def _run_post_upgrade_hooks(env: Environment, slug: str) -> None:
    """Run addon-specific logic after schema sync and data reload on upgrade."""
    if slug != CORE_SLUG:
        return
    from alycante.addons.core.models.users import CoreUsers

    CoreUsers.upgrade_plain_text_passwords(env)


def sync_available_modules(env: Environment) -> None:
    """Upsert ``core.module`` rows for every addon directory with a manifest."""
    Module = env["core.module"]
    for slug in _list_available_addons():
        manifest = _read_manifest(slug)
        name = manifest.get("name") or slug
        version = manifest.get("version")
        if not isinstance(name, str) or not name.strip():
            raise AlycanteError(f"Addon {slug!r} manifest must define a string 'name'.")
        if version is not None and not isinstance(version, str):
            raise AlycanteError(f"Addon {slug!r} manifest 'version' must be a string.")

        existing = Module.search([("slug", "=", slug)], limit=1)
        vals = {"name": name.strip(), "version": version}
        if existing:
            existing.write(vals)
        else:
            Module.create({"slug": slug, **vals})


def _ensure_default_parameters(env: Environment) -> None:
    """Create the default ``core.parameters`` row when the model exists."""
    if "core.parameters" not in env.registry:
        return
    Parameters = env["core.parameters"]
    if Parameters.search([], limit=1):
        return

    model_cls = env.registry["core.parameters"]
    defaults: dict[str, Any] = {}
    for name, field in model_cls._fields.items():
        if name == "id":
            continue
        default = field.get_default()
        if default is not None:
            defaults[name] = default
    Parameters.create(defaults)


def ensure_core_installed(env: Environment) -> None:
    """Guarantee ``core`` has an installation row in the ``installed`` state."""
    core_module = env["core.module"].search([("slug", "=", CORE_SLUG)], limit=1)
    if not core_module:
        raise AlycanteError(
            f"Core module {CORE_SLUG!r} is missing; call sync_available_modules() first."
        )

    installation = _get_installation(env, core_module)
    if installation:
        row = installation.read(["state", "installed_version"])[0]
        if row["state"] == STATE_INSTALLED:
            if row.get("installed_version"):
                _ensure_default_parameters(env)
                if _core_seed_data_missing(env):
                    _prepare_and_load_install_data(
                        env, CORE_SLUG, _read_manifest(CORE_SLUG)
                    )
                return
            version = _manifest_version(CORE_SLUG)
            if version:
                installation.write({"installed_version": version})
            _ensure_default_parameters(env)
            if _core_seed_data_missing(env):
                _prepare_and_load_install_data(
                    env, CORE_SLUG, _read_manifest(CORE_SLUG)
                )
            return

    version = _manifest_version(CORE_SLUG)
    extra: dict[str, Any] = {}
    if version:
        extra["installed_version"] = version
    _set_module_state(env, CORE_SLUG, STATE_INSTALLED, **extra)
    _ensure_default_parameters(env)
    _prepare_and_load_install_data(env, CORE_SLUG, _read_manifest(CORE_SLUG))


def get_installed_addon_names(env: Environment) -> list[str]:
    """Return installed addon slugs; ``core`` is always included."""
    installations = env["core.module.installation"].search(
        [("state", "=", STATE_INSTALLED)]
    )
    if not installations:
        slugs = [CORE_SLUG]
        return discover_addons(slugs)

    rows = installations.read(["module_id"])
    module_ids = [row["module_id"] for row in rows]
    module_rows = env["core.module"].browse(module_ids).read(["slug"])
    slugs = [row["slug"] for row in module_rows]
    if CORE_SLUG not in slugs:
        slugs.append(CORE_SLUG)
    return discover_addons(slugs)


def get_startup_addon_names(env: Environment) -> list[str]:
    """Return addon slugs to load at startup: installed modules within the discoverable set."""
    installations = env["core.module.installation"].search(
        [("state", "=", STATE_INSTALLED)]
    )
    slugs = [_module_slug_from_installation(env, inst) for inst in installations]
    if CORE_SLUG not in slugs:
        slugs.append(CORE_SLUG)
    discoverable = set(_discoverable_addon_names())
    return discover_addons([slug for slug in slugs if slug in discoverable])


def install_module(env: Environment, slug: str) -> None:
    """Install *slug*: load code, views, optional data, and mark installed."""
    if slug == CORE_SLUG:
        manifest = _read_manifest(CORE_SLUG)
        from alycante.orm.tables import sync_registry

        sync_registry(env.registry, env.cr)
        if _core_seed_data_missing(env):
            _prepare_and_load_install_data(env, slug, manifest)
        ensure_core_installed(env)
        _apply_installed_addon_views(env, slug)
        return

    discoverable = _discoverable_addon_names()
    if slug not in discoverable:
        raise AlycanteError(
            f"Addon {slug!r} is not discoverable under the configured addons path."
        )

    installed = get_installed_addon_names(env)
    if slug in installed:
        return

    manifest = _read_manifest(slug)
    for dependency in manifest.get("depends", []):
        if dependency not in installed:
            raise AlycanteError(
                f"Cannot install {slug!r}: dependency {dependency!r} is not installed."
            )

    if not _is_addon_code_loaded(env, slug):
        load_addon(slug, env.registry, _loaded=set(installed))

    from alycante.orm.tables import init_registry

    init_registry(env.registry, env.cr)
    _prepare_and_load_install_data(env, slug, manifest)
    version = manifest.get("version")
    extra: dict[str, Any] = {}
    if isinstance(version, str):
        extra["installed_version"] = version
    _set_module_state(env, slug, STATE_INSTALLED, **extra)
    _apply_installed_addon_views(env, slug)


def upgrade_module(env: Environment, slug: str) -> None:
    """Upgrade *slug*: reload code, sync schema, reload data, and update installed version."""
    discoverable = _discoverable_addon_names()
    if slug not in discoverable:
        raise AlycanteError(
            f"Addon {slug!r} is not discoverable under the configured addons path."
        )

    installed = get_installed_addon_names(env)
    if slug not in installed:
        raise AlycanteError(f"Module {slug!r} is not installed.")

    manifest = _read_manifest(slug)
    for dependency in manifest.get("depends", []):
        if dependency not in installed:
            raise AlycanteError(
                f"Cannot upgrade {slug!r}: dependency {dependency!r} is not installed."
            )

    other_installed = {name for name in installed if name != slug}
    reload_addon(slug, env.registry, _loaded=other_installed)

    from alycante.orm.tables import sync_registry

    sync_registry(env.registry, env.cr)
    _load_manifest_data(env, slug, manifest, upgrade=True)
    _run_post_upgrade_hooks(env, slug)

    version = manifest.get("version")
    extra: dict[str, Any] = {}
    if isinstance(version, str):
        extra["installed_version"] = version
    _set_module_state(env, slug, STATE_INSTALLED, **extra)
    env.clear_cache()
    _apply_installed_addon_views(env, slug)


def _backfill_installed_version(
    env: Environment,
    slug: str,
    module: Recordset,
    installation_row: dict[str, Any],
    *,
    discoverable: bool,
) -> str | None:
    """Persist manifest version once when installed but ``installed_version`` is empty."""
    installed_version = installation_row.get("installed_version")
    if installed_version:
        return installed_version

    state = installation_row.get("state", STATE_UNINSTALLED)
    if slug == CORE_SLUG:
        state = STATE_INSTALLED
    if state != STATE_INSTALLED or not discoverable:
        return None

    version = _manifest_version(slug)
    if not version:
        return None

    installation = _get_installation(env, module)
    if installation:
        installation.write({"installed_version": version})
    else:
        env["core.module.installation"].create(
            {
                "module_id": module.id,
                "state": STATE_INSTALLED,
                "is_enabled": True,
                "installed_version": version,
            }
        )
    return version


def list_module_catalog(
    env: Environment,
    *,
    sync_available: bool = True,
) -> list[dict[str, Any]]:
    """Return all ``core.module`` rows with installation state and manifest metadata."""
    if sync_available:
        sync_available_modules(env)
    discoverable = set(_discoverable_addon_names())
    manifest_cache: dict[str, dict[str, Any]] = {}

    def manifest_for(slug: str) -> dict[str, Any]:
        cached = manifest_cache.get(slug)
        if cached is not None:
            return cached
        if slug in discoverable:
            cached = _read_manifest(slug)
        else:
            cached = {}
        manifest_cache[slug] = cached
        return cached

    installations_by_module_id: dict[int, dict[str, Any]] = {}
    for installation in env["core.module.installation"].search([]):
        rows = installation.read(["module_id", "state", "is_enabled", "installed_version"])
        installations_by_module_id[rows[0]["module_id"]] = rows[0]

    catalog: list[dict[str, Any]] = []
    for module in env["core.module"].search([], order="slug asc"):
        rows = module.read(["slug", "name", "version"])
        row = rows[0]
        slug = row["slug"]
        installation = installations_by_module_id.get(module.id, {})
        state = installation.get("state", STATE_UNINSTALLED)
        if slug == CORE_SLUG:
            state = STATE_INSTALLED

        is_discoverable = slug in discoverable
        installed_version = installation.get("installed_version")
        if (
            not installed_version
            and state == STATE_INSTALLED
            and is_discoverable
            and sync_available
        ):
            installed_version = _backfill_installed_version(
                env,
                slug,
                module,
                installation,
                discoverable=is_discoverable,
            )
        elif not installed_version and state == STATE_INSTALLED and is_discoverable:
            installed_version = _manifest_version(slug)

        depends: list[str] = []
        if is_discoverable:
            raw_depends = manifest_for(slug).get("depends", [])
            if isinstance(raw_depends, list):
                depends = [dep for dep in raw_depends if isinstance(dep, str)]

        catalog.append(
            {
                "slug": slug,
                "name": row["name"],
                "version": row.get("version"),
                "installed_version": installed_version,
                "state": state,
                "is_enabled": (
                    True
                    if slug == CORE_SLUG
                    else bool(installation.get("is_enabled", False))
                ),
                "depends": depends,
                "discoverable": is_discoverable,
            }
        )

    return catalog


def module_action_catalog(env: Environment, slug: str) -> dict[str, Any]:
    """Return the updated module entry and full catalog after an install action."""
    catalog = list_module_catalog(env, sync_available=False)
    entry = next((item for item in catalog if item["slug"] == slug), None)
    if entry is None:
        raise AlycanteError(f"Module {slug!r} is not registered in core.module.")
    return {"entry": entry, "catalog": catalog}


def _installed_dependents(env: Environment, slug: str) -> list[str]:
    """Return installed addon slugs that declare *slug* in ``depends``."""
    installed = get_installed_addon_names(env)
    dependents: list[str] = []
    for name in installed:
        if name == slug:
            continue
        raw_depends = _read_manifest(name).get("depends", [])
        if isinstance(raw_depends, list) and slug in raw_depends:
            dependents.append(name)
    return dependents


def uninstall_module(env: Environment, slug: str) -> None:
    """Drop module tables, mark *slug* uninstalled, and rebuild registries."""
    if slug == CORE_SLUG:
        raise AlycanteError("The core module cannot be uninstalled.")

    installed = get_installed_addon_names(env)
    if slug not in installed:
        raise AlycanteError(f"Module {slug!r} is not installed.")

    dependents = _installed_dependents(env, slug)
    if dependents:
        joined = ", ".join(repr(name) for name in dependents)
        raise AlycanteError(
            f"Cannot uninstall {slug!r}: installed module(s) depend on it: {joined}."
        )

    if not _is_addon_code_loaded(env, slug):
        load_addon(
            slug,
            env.registry,
            _loaded={name for name in installed if name != slug},
        )

    from alycante.orm.tables import drop_addon_tables

    drop_addon_tables(env.registry, env.cr, slug)
    env.registry.unregister_prefix(f"{slug}.")
    env.clear_cache()

    _set_module_state(env, slug, STATE_UNINSTALLED, installed_version=None)

    from alycante.modules.metadata_sync import purge_addon_metadata

    purge_addon_metadata(env, slug)
    _remove_installed_addon_views(slug)


__all__ = [
    "CORE_SLUG",
    "ensure_core_installed",
    "get_installed_addon_names",
    "get_startup_addon_names",
    "install_module",
    "list_module_catalog",
    "module_action_catalog",
    "sync_available_modules",
    "uninstall_module",
    "upgrade_module",
]
