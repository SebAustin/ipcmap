"""Words and classifications shared by the Map drawing and the page."""

from __future__ import annotations

from ipcmap.model import Analysis, Edge, FindingKind, Thread, ThreadRef

KIND_LABELS = {
    FindingKind.INVERSION: "Inversion",
    FindingKind.BLOCKED_CYCLE: "Blocked Cycle",
}


def thread_label(analysis: Analysis, ref: ThreadRef) -> str:
    """For example: control_loop / T2 sampler (pid 4102, priority 40)."""
    process = analysis.process(ref.pid)
    thread = analysis.thread(ref)
    details = f"pid {ref.pid}"
    if thread.priority is not None:
        details += f", priority {thread.priority}"
    return f"{process.name} / {thread_title(thread)} ({details})"


def thread_title(thread: Thread) -> str:
    """For example: T2 sampler, or just T2 for a thread with no name."""
    return f"T{thread.tid} {thread.name}".rstrip()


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
