"""Reads the text that QNX's traceprinter produces from a kernel Trace.

The format, taken from Traces recorded on a QNX 8.0 Target:

    TRACEPRINTER version 1.02
     -- HEADER FILE INFORMATION --
      TRACE_CYCLES_PER_SEC:: 62500000
     -- KERNEL EVENTS --
    t:0x1857f62bf CPU:00 THREAD          :THREPLY   pid:1130521 tid:2 priority:40 policy:1
    t:0x18567bd47 CPU:01 SYSTEM          :MAPNAME_64
                           pid:1130523
                          name:/data/demo/control_loop

An event is one line starting with its timestamp. Its fields are either on
that line or on the indented lines that follow it.

What each event means is decoded in ipcmap.events.
"""

from __future__ import annotations

import gzip
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

from ipcmap.events import EventError, KernelEvent, decode

_EVENT = re.compile(r"^t:0x([0-9a-f]+) CPU:(\d+) (\S+)\s*:(\S+)\s*(.*)$")
_INLINE_FIELD = re.compile(r"(\S+?):(\S+)")
_BUFFER_SEQUENCE = re.compile(r"sequence = (\d+)")
_FIRST_LINE = "TRACEPRINTER"
_CLOCK_RATE = "TRACE_CYCLES_PER_SEC::"
_GZIP_MAGIC = b"\x1f\x8b"
_NAME_SUFFIXES = (".gz", ".txt", ".log")
_SNIFF_BYTES = 512


class TraceError(Exception):
    """The input cannot be read as a Trace."""


@dataclass(frozen=True, slots=True)
class _Line:
    """One event as traceprinter wrote it, before it is decoded."""

    time: int
    cpu: int
    cls: str
    name: str
    fields: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Trace:
    name: str
    cycles_per_second: int
    start: int
    """Timestamp of the first event recorded, in clock cycles."""
    end: int
    """Timestamp of the last event recorded."""
    events: tuple[KernelEvent, ...]
    """The events ipcmap uses, in the order recorded."""
    is_complete: bool


def read_trace(path: Path) -> Trace:
    """Read a Trace from traceprinter text, optionally gzip-compressed."""
    try:
        with path.open("rb") as raw:
            start = raw.read(_SNIFF_BYTES)
    except OSError as error:
        raise TraceError(f"cannot read {path}: {error.strerror}") from error

    is_gzip = start.startswith(_GZIP_MAGIC)
    if not is_gzip and b"\x00" in start:
        raise TraceError(
            f"{path} is a binary trace file. Convert it to text on the target "
            "with traceprinter first: traceprinter -f FILE > trace.txt"
        )
    opener = gzip.open if is_gzip else open
    with opener(path, "rt", encoding="utf-8", errors="replace") as handle:
        return parse_trace(handle, _trace_name(path))


def _trace_name(path: Path) -> str:
    name = path.name
    while name.lower().endswith(_NAME_SUFFIXES):
        name = name[: name.rindex(".")]
    return name or path.name


def parse_trace(lines: Iterable[str], name: str) -> Trace:
    """Read a Trace from lines of traceprinter text.

    Raises TraceError for anything that cannot be read as a Trace, including
    an event ipcmap uses that is not written the way traceprinter writes it.
    """
    reader = _LineReader(lines)
    first = next((line for line in reader if line.strip()), None)
    if first is None:
        raise TraceError(f"{name} is empty")
    if not first.startswith(_FIRST_LINE):
        raise TraceError(f"{name} is not traceprinter output: it should start with '{_FIRST_LINE}'")

    cycles_per_second = 0
    events: list[_Line] = []
    last_sequence: dict[int, int] = {}
    has_gap = False
    current: _Line | None = None

    for line in reader:
        match = _EVENT.match(line)
        if match is not None:
            time, cpu, cls, event_name, rest = match.groups()
            current = _Line(
                int(time, 16), int(cpu), cls, event_name, dict(_INLINE_FIELD.findall(rest))
            )
            events.append(current)
            if cls == "CONTROL" and event_name == "BUFFER":
                has_gap = _note_buffer(current.cpu, rest, last_sequence) or has_gap
        elif current is not None and line[:1].isspace():
            key, separator, value = line.strip().partition(":")
            if separator:
                current.fields[key] = value
        elif _CLOCK_RATE in line:
            cycles_per_second = _clock_rate(line, name)

    if reader.was_cut_short and events:
        events.pop()  # the last event may be missing fields
    if not events:
        raise TraceError(f"{name} has no events in it")
    if cycles_per_second <= 0:
        raise TraceError(f"{name} does not state its clock rate ({_CLOCK_RATE})")

    return Trace(
        name=name,
        cycles_per_second=cycles_per_second,
        start=events[0].time,
        end=events[-1].time,
        events=tuple(_decoded(events, name)),
        is_complete=not (reader.was_cut_short or has_gap),
    )


def _decoded(lines: Iterable[_Line], name: str) -> Iterator[KernelEvent]:
    for line in lines:
        try:
            event = decode(line.time, line.cpu, line.cls, line.name, line.fields)
        except EventError as error:
            raise TraceError(
                f"{name} has a {line.cls} {line.name} event at t:{line.time:#x} "
                f"that cannot be read: {error}"
            ) from error
        if event is not None:
            yield event


def _clock_rate(line: str, name: str) -> int:
    value = line.partition(_CLOCK_RATE)[2].strip()
    if not value.isdigit():
        raise TraceError(f"{name} has an unreadable clock rate: {value!r}")
    return int(value)


def _note_buffer(cpu: int, rest: str, last_sequence: dict[int, int]) -> bool:
    """Record a buffer's sequence number. True if one before it is missing."""
    match = _BUFFER_SEQUENCE.search(rest)
    if match is None:
        return False
    sequence = int(match.group(1))
    previous = last_sequence.get(cpu)
    last_sequence[cpu] = sequence
    return previous is not None and sequence != previous + 1


class _LineReader:
    """Yields lines, noting whether the input stopped before its end."""

    def __init__(self, lines: Iterable[str]) -> None:
        self._lines = iter(lines)
        self.was_cut_short = False

    def __iter__(self) -> Iterator[str]:
        return self

    def __next__(self) -> str:
        try:
            line = next(self._lines)
        except EOFError:
            # A gzip file that ends before its end-of-stream marker.
            self.was_cut_short = True
            raise StopIteration from None
        self.was_cut_short = not line.endswith("\n")
        return line
