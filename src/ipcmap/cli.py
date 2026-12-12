"""Command line for ipcmap."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from pathlib import Path

from ipcmap import __version__
from ipcmap.analyze import analyze
from ipcmap.report import write_report
from ipcmap.summary import render_summary
from ipcmap.trace import TraceError, read_trace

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

    analyze_parser = commands.add_parser(
        "analyze", help="turn a trace into a report of the map and its findings"
    )
    analyze_parser.add_argument(
        "trace", type=Path, help="trace text produced by traceprinter (may be .gz)"
    )
    analyze_parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="where to write the report (default: <trace name>.report.html)",
    )
    analyze_parser.add_argument(
        "--only",
        type=_program_names,
        default=(),
        metavar="NAMES",
        help="comma-separated program names: keep only the edges between them",
    )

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


def _program_names(value: str) -> tuple[str, ...]:
    return tuple(name.strip() for name in value.split(",") if name.strip())


def _fail(message: str) -> int:
    print(f"ipcmap: {message}", file=sys.stderr)
    return EXIT_UNREADABLE


def _run_analyze(trace_path: Path, output: Path | None, only: tuple[str, ...]) -> int:
    try:
        trace = read_trace(trace_path)
    except TraceError as error:
        return _fail(str(error))

    analysis = analyze(trace, only=only)
    report_path = output if output is not None else Path(f"{trace.name}.report.html")
    try:
        write_report(analysis, report_path)
    except OSError as error:
        return _fail(f"cannot write {report_path}: {error.strerror}")

    sys.stdout.write(render_summary(analysis))
    print(f"\n  Report: {report_path}")
    return EXIT_FINDINGS if analysis.findings else EXIT_OK


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "analyze":
        return _run_analyze(args.trace, args.output, args.only)
    return _fail(f"{args.command} is not implemented yet")
