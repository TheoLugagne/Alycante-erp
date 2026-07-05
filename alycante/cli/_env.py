"""Shared ORM environment bootstrap for CLI commands."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from alycante.orm.environments import Environment


def _init_db_enabled() -> bool:
    raw = os.getenv("ALYCANTE_INIT_DB", "True")
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def get_cli_env(*, init_db: bool | None = None) -> Environment:
    """Return a bootstrapped ORM environment for CLI use (no Django HTTP binding)."""
    from alycante import bootstrap

    if init_db is None:
        init_db = _init_db_enabled()
    return bootstrap(init_db=init_db)
