"""Load addon manifests and register their ORM models, controllers, and menus."""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from alycante.exceptions import AlycanteError
from alycante.orm.inheritance import InheritanceMode, classify_model
from alycante.orm.models import Model, ModelRegistry, registry as default_registry

_LOADED_PREFIX = "alycante.loaded_addons"
_dotenv_loaded = False


def _project_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent


def _ensure_dotenv_loaded() -> None:
    global _dotenv_loaded
    if _dotenv_loaded:
        return
    env_file = _project_root() / ".env"
    if env_file.is_file():
        load_dotenv(env_file)
    _dotenv_loaded = True


def _resolve_env_path(raw: str | None, default: str) -> Path:
    value = (raw or default).strip()
    path = Path(value)
    if not path.is_absolute():
        path = _project_root() / path
    return path.resolve()


def get_addons_root() -> Path:
    """Return the primary addons directory configured by ``ALYCANTE_ADDONS_PATH``."""
    _ensure_dotenv_loaded()
    path = _resolve_env_path(os.getenv("ALYCANTE_ADDONS_PATH"), "alycante/addons")
    if not path.is_dir():
        raise AlycanteError(f"Addons path does not exist: {path}")
    return path


def get_custom_addons_root() -> Path | None:
    """Return the custom addons directory when configured and present."""
    _ensure_dotenv_loaded()
    raw = os.getenv("CUSTOM_ADDONS_PATH", "").strip()
    if not raw:
        return None
    path = _resolve_env_path(raw, "addons")
    if not path.is_dir():
        return None
    return path


def get_addons_roots() -> list[Path]:
    """Return addon search roots in priority order."""
    roots = [get_addons_root()]
    custom = get_custom_addons_root()
    if custom is not None and custom not in roots:
        roots.append(custom)
    return roots


def get_addon_root(addon_name: str) -> Path:
    """Return the filesystem root for an addon slug."""
    for root in get_addons_roots():
        addon_root = root / addon_name
        if (addon_root / "__manifest__.py").is_file():
            return addon_root
    roots = ", ".join(str(root) for root in get_addons_roots())
    raise AlycanteError(
        f"Addon {addon_name!r} has no __manifest__.py under configured addons paths: {roots}."
    )


def _addon_module_name(addon_name: str, folder: str, stem: str | None = None) -> str:
    if stem:
        return f"{_LOADED_PREFIX}.{addon_name}.{folder}.{stem}"
    return f"{_LOADED_PREFIX}.{addon_name}.{folder}"


def _load_python_module(file_path: Path, module_name: str) -> Any:
    if not file_path.is_file():
        raise AlycanteError(f"Addon module file not found: {file_path}")

    spec = importlib.util.spec_from_file_location(module_name, file_path)
    if spec is None or spec.loader is None:
        raise AlycanteError(f"Cannot load addon module {module_name!r} from {file_path}.")

    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _read_manifest(addon_name: str) -> dict[str, Any]:
    manifest_path = get_addon_root(addon_name) / "__manifest__.py"
    if not manifest_path.is_file():
        raise AlycanteError(f"Addon {addon_name!r} has no __manifest__.py.")

    module_name = f"{_LOADED_PREFIX}.{addon_name}._manifest"
    module = _load_python_module(manifest_path, module_name)
    manifest = getattr(module, "manifest", None)
    if manifest is None:
        raise AlycanteError(
            f"Addon {addon_name!r} manifest must define a ``manifest`` dict."
        )
    if not isinstance(manifest, dict):
        raise AlycanteError(f"Addon {addon_name!r} manifest must be a dict.")
    return manifest


def _list_available_addons() -> list[str]:
    seen: set[str] = set()
    for root in get_addons_roots():
        if not root.is_dir():
            continue
        for entry in root.iterdir():
            if entry.is_dir() and (entry / "__manifest__.py").is_file():
                seen.add(entry.name)
    return sorted(seen)


def _resolve_addon_load_order(addon_names: list[str]) -> list[str]:
    ordered: list[str] = []
    visited: set[str] = set()

    def visit(name: str) -> None:
        if name in visited:
            return
        visited.add(name)
        manifest = _read_manifest(name)
        for dependency in manifest.get("depends", []):
            if dependency not in addon_names:
                raise AlycanteError(
                    f"Addon {name!r} depends on {dependency!r}, "
                    f"which is not in the load set {addon_names!r}."
                )
            visit(dependency)
        ordered.append(name)

    for addon_name in addon_names:
        visit(addon_name)
    return ordered


def discover_addons(addon_names: list[str] | None = None) -> list[str]:
    """Discover addons under ``ALYCANTE_ADDONS_PATH`` and resolve load order."""
    available = _list_available_addons()
    if not available:
        roots = ", ".join(str(root) for root in get_addons_roots())
        raise AlycanteError(
            f"No addons found under configured addons paths ({roots}); "
            "expected subdirs with __manifest__.py."
        )

    if addon_names is None:
        return _resolve_addon_load_order(available)

    requested = list(addon_names)
    expanded: set[str] = set()
    stack = list(requested)
    while stack:
        name = stack.pop()
        if name in expanded:
            continue
        if name not in available:
            roots = ", ".join(str(root) for root in get_addons_roots())
            raise AlycanteError(
                f"Addon {name!r} is not available under configured addons paths: {roots}."
            )
        expanded.add(name)
        for dependency in _read_manifest(name).get("depends", []):
            if dependency not in expanded:
                stack.append(dependency)

    return _resolve_addon_load_order(sorted(expanded))


def addons_from_env() -> list[str] | None:
    """Return addon names from ``ALYCANTE_ADDONS``, or ``None`` to load all."""
    _ensure_dotenv_loaded()
    raw = os.getenv("ALYCANTE_ADDONS", "").strip()
    if not raw:
        return None
    return [item.strip() for item in raw.split(",") if item.strip()]


def _iter_addon_module_files(
    addon_name: str,
    folder: str,
    *,
    all_modules: bool = False,
) -> list[tuple[Path, str]]:
    target_dir = get_addon_root(addon_name) / folder
    if not target_dir.is_dir():
        return []

    init_file = target_dir / "__init__.py"
    if init_file.is_file() and not all_modules:
        return [(init_file, _addon_module_name(addon_name, folder))]

    modules: list[tuple[Path, str]] = []
    for path in sorted(target_dir.glob("*.py")):
        if path.stem.startswith("_"):
            continue
        modules.append((path, _addon_module_name(addon_name, folder, path.stem)))

    return modules


def _register_module_models(module: Any, registry: ModelRegistry) -> None:
    for value in vars(module).values():
        if (
            isinstance(value, type)
            and issubclass(value, Model)
            and value is not Model
            and getattr(value, "_name", None)
        ):
            if classify_model(value) is InheritanceMode.extension:
                continue
            registry.register(value)


def _import_model_modules(addon_name: str, registry: ModelRegistry) -> None:
    module_files = _iter_addon_module_files(addon_name, "models")
    if not module_files:
        return

    previous_registry = Model._registry
    previous_addon = Model._loading_addon
    Model._registry = registry
    Model._loading_addon = addon_name
    try:
        for file_path, module_name in module_files:
            module = _load_python_module(file_path, module_name)
            _register_module_models(module, registry)
    finally:
        Model._registry = previous_registry
        Model._loading_addon = previous_addon


def _import_controller_modules(addon_name: str) -> None:
    for file_path, module_name in _iter_addon_module_files(
        addon_name, "controllers", all_modules=True
    ):
        _load_python_module(file_path, module_name)


def _django_configured() -> bool:
    try:
        from django.conf import settings

        return settings.configured
    except ImportError:
        return False


def _purge_addon_modules(addon_name: str) -> None:
    prefix = f"{_LOADED_PREFIX}.{addon_name}."
    for key in [name for name in sys.modules if name.startswith(prefix)]:
        del sys.modules[key]


def reload_addon(
    addon_name: str,
    registry: ModelRegistry | None = None,
    *,
    load_http: bool | None = None,
    _loaded: set[str] | None = None,
) -> ModelRegistry:
    """Reload *addon_name* in-process: unregister models/routes, purge imports, re-import."""
    if load_http is None:
        load_http = _django_configured()

    target_registry = registry or default_registry
    loaded = _loaded if _loaded is not None else set()

    target_registry.unregister_prefix(f"{addon_name}.")
    if load_http:
        from alycante.http.registry import route_registry

        route_registry.unregister_module(addon_name)
    _purge_addon_modules(addon_name)
    loaded.discard(addon_name)

    return load_addon(
        addon_name,
        target_registry,
        load_http=load_http,
        _loaded=loaded,
    )


def load_addon(
    addon_name: str,
    registry: ModelRegistry | None = None,
    *,
    load_http: bool | None = None,
    _loading: set[str] | None = None,
    _loaded: set[str] | None = None,
) -> ModelRegistry:
    """Import *addon_name* models, controllers, and menus into *registry*."""
    if load_http is None:
        load_http = _django_configured()

    target_registry = registry or default_registry
    loading = _loading if _loading is not None else set()
    loaded = _loaded if _loaded is not None else set()

    if addon_name in loaded:
        return target_registry

    if addon_name in loading:
        raise AlycanteError(f"Circular addon dependency involving {addon_name!r}.")
    loading.add(addon_name)

    manifest = _read_manifest(addon_name)
    for dependency in manifest.get("depends", []):
        load_addon(
            dependency,
            target_registry,
            load_http=load_http,
            _loading=loading,
            _loaded=loaded,
        )

    _import_model_modules(addon_name, target_registry)
    if load_http:
        _import_controller_modules(addon_name)
    loading.remove(addon_name)
    loaded.add(addon_name)
    target_registry.resolve_inheritance()
    return target_registry


def load_addons(
    addon_names: list[str] | None = None,
    registry: ModelRegistry | None = None,
    *,
    load_http: bool | None = None,
) -> ModelRegistry:
    """Load addons from ``ALYCANTE_ADDONS_PATH`` and return the model registry."""
    from alycante.http.menu import menu_registry
    from alycante.http.registry import route_registry

    if load_http is None:
        load_http = _django_configured()

    if load_http:
        route_registry.clear()
        menu_registry.clear()

    names = discover_addons(addon_names)
    target_registry = registry or ModelRegistry()
    loaded: set[str] = set()
    for addon_name in names:
        load_addon(addon_name, target_registry, load_http=load_http, _loaded=loaded)
    if load_http:
        from alycante.http.binding import bind_pages_and_menus

        bind_pages_and_menus(names)
    return target_registry


__all__ = [
    "addons_from_env",
    "discover_addons",
    "get_addon_root",
    "get_addons_root",
    "get_addons_roots",
    "get_custom_addons_root",
    "load_addon",
    "load_addons",
    "reload_addon",
]
