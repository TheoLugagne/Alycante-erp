"""Bridge between Django and the Alycante custom ORM."""

from __future__ import annotations

from django.conf import settings

from alycante import bootstrap
from alycante.http.env import set_env_provider
from alycante.orm.environments import Environment

_env: Environment | None = None
_bootstrapping = False


def is_bootstrapping() -> bool:
    """True while the initial ``get_env()`` bootstrap is in progress."""
    return _bootstrapping


def get_base_env() -> Environment:
    """Return the shared bootstrapped ORM environment (uid defaults to 1)."""
    global _env, _bootstrapping
    if _env is not None:
        return _env
    if _bootstrapping:
        raise RuntimeError(
            "get_env() called recursively during bootstrap. "
            "Defer URL or env access until bootstrap completes."
        )
    _bootstrapping = True
    try:
        _env = bootstrap(init_db=settings.ALYCANTE_INIT_DB)
        return _env
    finally:
        _bootstrapping = False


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
