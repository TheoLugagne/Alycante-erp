"""Uninstall a module."""

from __future__ import annotations

import argparse

from alycante.cli._env import get_cli_env
from alycante.cli.modules._format import print_entry
from alycante.exceptions import AlycanteError
from alycante.modules.installation import list_module_catalog, uninstall_module


def add_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser(
        "uninstall",
        aliases=["d"],
        help="Uninstall a module by slug",
    )
    parser.add_argument("slug", help="Addon slug to uninstall")
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output the updated module entry as JSON",
    )
    parser.set_defaults(handler=run)


def run(args: argparse.Namespace) -> int:
    try:
        env = get_cli_env()
        uninstall_module(env, args.slug)
        entry = next(
            (item for item in list_module_catalog(env) if item["slug"] == args.slug),
            {"slug": args.slug, "state": "uninstalled"},
        )
    except AlycanteError as exc:
        print(f"Error: {exc}", flush=True)
        return 1

    if args.json:
        print_entry(entry, as_json=True)
    else:
        print(f"Uninstalled module {args.slug!r}.")
        print_entry(entry)
    return 0
