"""List modules in the catalog."""

from __future__ import annotations

import argparse

from alycante.cli._env import get_cli_env
from alycante.cli.modules._format import print_catalog
from alycante.exceptions import AlycanteError
from alycante.modules.installation import list_module_catalog


def add_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser(
        "list",
        aliases=["l"],
        help="List all modules and their installation state",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output the catalog as JSON",
    )
    parser.set_defaults(handler=run)


def run(args: argparse.Namespace) -> int:
    try:
        env = get_cli_env()
        catalog = list_module_catalog(env)
    except AlycanteError as exc:
        print(f"Error: {exc}", flush=True)
        return 1

    print_catalog(catalog, as_json=args.json)
    return 0
