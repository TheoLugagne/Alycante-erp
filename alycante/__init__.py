"""Alycante — modular SaaS framework with a custom ORM."""

from __future__ import annotations

import sys
from typing import Any

from alycante.modules.registry import load_addon, load_addons
from alycante.orm.environments import Environment
from alycante.orm.models import ModelRegistry
from alycante.orm.tables import sync_registry
from alycante.sql_db import db_connect, rollback_open_transaction, terminate_stale_backends


def _clear_stale_schema_locks(cr: Any) -> None:
    killed = terminate_stale_backends(cr)
    if killed:
        print(
            f"Alycante: terminated {killed} stale PostgreSQL session(s).",
            file=sys.stderr,
            flush=True,
        )


def _django_configured() -> bool:
    try:
        from django.conf import settings

        return settings.configured
    except ImportError:
        return False


def bootstrap(
    addons: list[str] | None = None,
    uid: int = 1,
    context: dict[str, Any] | None = None,
    *,
    init_db: bool = True,
) -> Environment:
    """Load addons, connect to PostgreSQL, and return a ready ORM environment.

    When *addons* is omitted, only ``core`` plus DB-installed modules within the
    ``ALYCANTE_ADDONS`` discoverable set are loaded. Pass an explicit list to
    override (for example in tests or scripts).
    """
    cr = db_connect()
    try:
        if init_db:
            _clear_stale_schema_locks(cr)

        if addons is not None:
            registry = load_addons(addons)
            if init_db:
                sync_registry(registry, cr)
            env = Environment(cr, uid=uid, context=context, registry=registry, su=True)
            from alycante.http.pages import load_view_registries
            from alycante.modules.metadata_sync import sync_metadata

            load_view_registries(addons, env=env)
            sync_metadata(env, addons)
            return env

        from alycante.modules.installation import (
            CORE_SLUG,
            ensure_core_installed,
            get_startup_addon_names,
            sync_available_modules,
        )

        load_http = _django_configured()
        registry = ModelRegistry()
        load_addon(CORE_SLUG, registry, load_http=load_http)
        if init_db:
            sync_registry(registry, cr)

        env = Environment(cr, uid=uid, context=context, registry=registry, su=True)
        sync_available_modules(env)
        ensure_core_installed(env)

        addon_names = get_startup_addon_names(env)
        loaded: set[str] = {CORE_SLUG}
        for addon_name in addon_names:
            if addon_name not in loaded:
                load_addon(
                    addon_name,
                    registry,
                    load_http=load_http,
                    _loaded=loaded,
                )

        if init_db:
            sync_registry(registry, cr)

        if load_http:
            from alycante.http.binding import bind_pages_and_menus

            bind_pages_and_menus(addon_names, env=env)
        else:
            from alycante.http.pages import load_view_registries

            load_view_registries(addon_names, env=env)

        from alycante.modules.metadata_sync import sync_metadata

        sync_metadata(env, addon_names)

        return env
    finally:
        rollback_open_transaction(cr)


__all__ = [
    "Environment",
    "ModelRegistry",
    "bootstrap",
]
