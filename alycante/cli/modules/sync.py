"""Sync discoverable addons into core.module records."""

from __future__ import annotations

import argparse

from alycante.cli._env import get_cli_env
from alycante.exceptions import AlycanteError
from alycante.modules.installation import sync_available_modules


def add_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser(
        "sync",
        aliases=["s"],
        help="Register or update core.module rows from addon manifests on disk",
    )
    parser.set_defaults(handler=run)


def run(args: argparse.Namespace) -> int:
    try:
        env = get_cli_env()
        sync_available_modules(env)
    except AlycanteError as exc:
        print(f"Error: {exc}", flush=True)
        return 1

    print("Module catalog synced.")
    return 0
