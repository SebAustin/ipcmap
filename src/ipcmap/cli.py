"""Command line for ipcmap."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from ipcmap import __version__

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_UNREADABLE = 2

DEFAULT_CAPTURE_SECONDS = 5


class _Parser(argparse.ArgumentParser):
    """An argument parser whose usage errors exit with EXIT_UNREADABLE."""

    def error(self, message: str) -> None:
        self.print_usage(sys.stderr)
        self.exit(EXIT_UNREADABLE, f"{self.prog}: error: {message}\n")


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="ipcmap",
        description=(
            "Map message passing between processes from a kernel trace "
            "recorded on a QNX 8.0 target."
        ),
    )
    parser.add_argument(
        "--version", action="version", version=f"ipcmap {__version__}"
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="command")

    analyze = commands.add_parser(
        "analyze", help="turn a trace into a report of the map and its findings"
    )
    analyze.add_argument("trace", help="trace text produced by traceprinter")

    capture = commands.add_parser(
        "capture", help="record a trace on a running target and copy it to the host"
    )
    capture.add_argument(
        "--seconds",
        type=int,
        default=DEFAULT_CAPTURE_SECONDS,
        help=f"how long to record (default: {DEFAULT_CAPTURE_SECONDS})",
    )
    return parser


def _not_implemented(command: str) -> int:
    print(f"ipcmap: {command} is not implemented yet", file=sys.stderr)
    return EXIT_UNREADABLE


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return _not_implemented(args.command)
