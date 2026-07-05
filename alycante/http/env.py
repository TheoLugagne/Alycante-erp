"""Environment provider hook for HTTP views (set by Django on startup)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Callable

if TYPE_CHECKING:
    from alycante.orm.environments import Environment

_provider: Callable[[], Environment] | None = None


def set_env_provider(provider: Callable[[], Environment]) -> None:
    global _provider
    _provider = provider


def get_env() -> Environment:
    if _provider is None:
        raise RuntimeError(
            "No ORM environment provider registered. "
            "Call alycante.http.env.set_env_provider() at startup."
        )
    return _provider()


def reset_env_provider() -> None:
    global _provider
    _provider = None
