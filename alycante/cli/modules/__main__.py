"""Module management CLI: list, sync, install, uninstall, upgrade."""

from __future__ import annotations

import argparse
import sys

from alycante.cli.modules import help as help_cmd, install, list as list_cmd, sync, uninstall, upgrade

_COMMAND_SHORTCUTS = {
    "-h": "help",
    "-l": "list",
    "-s": "sync",
    "-i": "install",
    "-d": "uninstall",
    "-u": "upgrade",
}


def _expand_command_shortcuts(argv: list[str]) -> list[str]:
    if not argv:
        return argv
    expanded = _COMMAND_SHORTCUTS.get(argv[0])
    if expanded is None:
        return argv
    return [expanded, *argv[1:]]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="alycante-modules",
        description="Manage Alycante addon modules from the command line.",
    )
    subparsers = parser.add_subparsers(
        dest="command",
        required=True,
        metavar="COMMAND",
    )

    list_cmd.add_parser(subparsers)
    sync.add_parser(subparsers)
    install.add_parser(subparsers)
    uninstall.add_parser(subparsers)
    upgrade.add_parser(subparsers)
    help_cmd.add_parser(subparsers)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(_expand_command_shortcuts(list(sys.argv[1:] if argv is None else argv)))
    return int(args.handler(args))


if __name__ == "__main__":
    sys.exit(main())
