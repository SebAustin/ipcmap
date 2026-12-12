"""Words and classifications shared by the Map drawing and the page."""

from __future__ import annotations

from ipcmap import model
from ipcmap.model import Analysis, Edge, FindingKind, Thread, ThreadRef, WaitStats
from ipcmap.units import format_duration

KIND_LABELS = {
    FindingKind.INVERSION: "Inversion",
    FindingKind.BLOCKED_CYCLE: "Blocked Cycle",
}


def thread_label(analysis: Analysis, ref: ThreadRef) -> str:
    """For example: control_loop / T2 sampler (pid 4102, priority 40)."""
    process = analysis.process(ref.pid)
    thread = analysis.thread(ref)
    details = f"pid {ref.pid}"
    if priority_words(thread):
        details += f", priority {priority_words(thread)}"
    return f"{process.name} / {thread_title(thread)} ({details})"


def priority_words(thread: Thread) -> str:
    """For example: 40, or 8–40 for a thread whose priority changed. Empty if unknown."""
    if thread.priority_range is not None:
        low, high = thread.priority_range
        return f"{low}–{high}"
    return "" if thread.priority is None else str(thread.priority)


def thread_title(thread: Thread) -> str:
    """For example: T2 sampler, or just T2 for a thread with no name."""
    return model.thread_title(thread.tid, thread.name)


def thread_kinds(analysis: Analysis, ref: ThreadRef) -> tuple[FindingKind, ...]:
    """The kinds of Finding this thread is part of, in a fixed order."""
    found = {f.kind for f in analysis.findings if ref in f.threads}
    return tuple(kind for kind in FindingKind if kind in found)


def edge_kinds(analysis: Analysis, edge: Edge) -> tuple[FindingKind, ...]:
    """The kinds of Finding that run along this Edge."""
    found = {f.kind for f in analysis.findings if edge.key in f.edges}
    return tuple(kind for kind in FindingKind if kind in found)


def kind_classes(kinds: tuple[FindingKind, ...]) -> str:
    return " ".join(kind.value for kind in kinds)


def kind_words(kinds: tuple[FindingKind, ...]) -> str:
    return ", ".join(KIND_LABELS[kind] for kind in kinds)


NO_VALUE = "–"


def wait_words(stats: WaitStats) -> str:
    """For example: 968.4 ms total, 30.6 ms worst."""
    if stats.count == 0:
        return NO_VALUE
    return f"{format_duration(stats.total_us)} total, {format_duration(stats.worst_us)} worst"


def duration_or_dash(stats: WaitStats, microseconds: int) -> str:
    return format_duration(microseconds) if stats.count else NO_VALUE
