"""Show CLI usage."""

from __future__ import annotations

import argparse
import sys


def add_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser(
        "help",
        aliases=["h"],
        help="Show usage for all commands or one command",
    )
    parser.add_argument(
        "target",
        nargs="?",
        metavar="COMMAND",
        help="Command to describe (e.g. list, install, l, -i)",
    )
    parser.set_defaults(handler=run)


def run(args: argparse.Namespace) -> int:
    from alycante.cli.modules.__main__ import _expand_command_shortcuts, build_parser

    parser = build_parser()
    if args.target is None:
        parser.print_help()
        return 0

    target = _expand_command_shortcuts([args.target])[0]
    for action in parser._actions:
        if not isinstance(action, argparse._SubParsersAction):
            continue
        subparser = action.choices.get(target)
        if subparser is not None:
            subparser.print_help()
            return 0

    print(f"Unknown command {args.target!r}.", file=sys.stderr)
    parser.print_help()
    return 1
