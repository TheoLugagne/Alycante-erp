"""Bridge between Django and the Alycante custom ORM."""

from __future__ import annotations

import sys
import threading
from pathlib import Path

from django.conf import settings

from alycante import bootstrap
from alycante.http.env import set_env_provider
from alycante.orm.environments import Environment

_env: Environment | None = None
_bootstrapping = False
_env_lock = threading.RLock()

# Django management commands that must not open the Alycante ORM.
# ``migrate`` in particular runs AppConfig.ready() and URL checks; bootstrapping
# there fights Django for the same PostgreSQL database (schema ALTER vs migrate).
_SKIP_ORM_BOOTSTRAP_COMMANDS = frozenset(
    {
        "migrate",
        "makemigrations",
        "showmigrations",
        "sqlmigrate",
        "squashmigrations",
    }
)


def should_bootstrap_orm() -> bool:
    """Return whether this process should load addons and sync Alycante tables."""
    for arg in sys.argv[1:]:
        if arg.startswith("-"):
            continue
        return Path(arg).name not in _SKIP_ORM_BOOTSTRAP_COMMANDS
    return True


def is_bootstrapping() -> bool:
    """True while the initial ``get_env()`` bootstrap is in progress."""
    return _bootstrapping


def get_base_env() -> Environment:
    """Return the shared bootstrapped ORM environment (uid defaults to 1)."""
    global _env, _bootstrapping
    if _env is not None:
        return _env
    with _env_lock:
        if _env is not None:
            return _env
        if not should_bootstrap_orm():
            raise RuntimeError(
                "Alycante ORM bootstrap is skipped for this Django command "
                f"(argv={sys.argv[1:3]!r})."
            )
        if _bootstrapping:
            raise RuntimeError(
                "get_env() called recursively during bootstrap. "
                "Defer URL or env access until bootstrap completes."
            )
        _bootstrapping = True
        try:
            print(
                "Alycante: loading addons and syncing schema "
                "(first request may take a moment)...",
                file=sys.stderr,
                flush=True,
            )
            _env = bootstrap(init_db=settings.ALYCANTE_INIT_DB)
            print("Alycante ORM ready.", file=sys.stderr, flush=True)
        except Exception:
            print(
                "Alycante ORM bootstrap failed.",
                file=sys.stderr,
                flush=True,
            )
            from alycante.sql_db import rollback_open_transaction

            rollback_open_transaction()
            raise
        finally:
            _bootstrapping = False
        try:
            from api.urls import refresh_urlpatterns

            refresh_urlpatterns()
        except ImportError:
            pass
        return _env


def get_env() -> Environment:
    """Return the ORM environment scoped to the current request session user."""
    from alycante.http.auth import env_for_uid, get_request_uid
    from alycante.http.request_context import get_current_request

    base = get_base_env()
    request = get_current_request()
    if request is None:
        return base
    return env_for_uid(base, get_request_uid(request))


def reset_env() -> None:
    """Clear the cached environment (useful in tests)."""
    global _env
    _env = None


set_env_provider(get_env)
