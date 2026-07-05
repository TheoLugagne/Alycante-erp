"""CLI commands for Alycante module management."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence


def main(argv: Sequence[str] | None = None) -> int:
    from alycante.cli.modules.__main__ import main as _main

    return _main(list(argv) if argv is not None else None)


__all__ = ["main"]
