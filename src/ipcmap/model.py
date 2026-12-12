"""The result of analysing one Trace: the Map and its Findings.

This model is the only thing the Report and the terminal summary read.
Everything in it is immutable.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


def thread_title(tid: int, name: str) -> str:
    """For example: T2 sampler, or just T2 for a thread with no name."""
    return f"T{tid} {name}".rstrip()


class FindingKind(Enum):
    INVERSION = "inversion"
    BLOCKED_CYCLE = "blocked-cycle"


@dataclass(frozen=True)
class ThreadRef:
    """Identifies one thread on the Target."""

    pid: int
    tid: int


EdgeKey = tuple[ThreadRef, int]
"""A Client thread and the pid of the Server process it sent to."""


@dataclass(frozen=True)
class Thread:
    tid: int
    name: str
    priority: int | None = None
    """The priority the thread held for most of the Trace."""
    priority_range: tuple[int, int] | None = None
    """Its lowest and highest priority, if it spent real time at more than
    one. With Inheritance on, a Server ranges from its own priority up to
    its Clients'."""


@dataclass(frozen=True)
class Process:
    pid: int
    name: str
    threads: tuple[Thread, ...] = ()


@dataclass(frozen=True)
class WaitStats:
    """How long a Client waited, over the messages on one Edge."""

    count: int = 0
    total_us: int = 0
    worst_us: int = 0


@dataclass(frozen=True)
class Edge:
    """A Client thread sent at least one message to a Server process."""

    client: ThreadRef
    server_pid: int
    message_count: int
    send_wait: WaitStats = WaitStats()
    """From the Client sending to the Server receiving."""
    reply_wait: WaitStats = WaitStats()
    """From the Server receiving to its reply."""
    blocked: WaitStats = WaitStats()
    """Blocked Time: the whole wait of each answered message."""
    unanswered: int = 0
    """Messages that never got a reply within the Trace."""

    @property
    def key(self) -> EdgeKey:
        return (self.client, self.server_pid)


@dataclass(frozen=True)
class Segment:
    """A stretch of time a thread spent in one state."""

    start_us: int
    end_us: int
    state: str
    """One of the STATE_ names below."""


STATE_RUNNING = "running"
STATE_READY = "ready"
STATE_SEND_BLOCKED = "send"
STATE_REPLY_BLOCKED = "reply"
STATE_RECEIVE_BLOCKED = "receive"
STATE_OTHER = "other"
STATE_ENDED = "ended"


@dataclass(frozen=True)
class TimelineRow:
    thread: ThreadRef
    segments: tuple[Segment, ...]


@dataclass(frozen=True)
class Timeline:
    """What the threads in a Finding were doing, as evidence for it.

    Times are microseconds from the start of the Trace.
    """

    start_us: int
    end_us: int
    rows: tuple[TimelineRow, ...]
    highlights: tuple[tuple[int, int], ...] = ()
    """The stretches of time the Finding is about."""


@dataclass(frozen=True)
class Finding:
    kind: FindingKind
    summary: str
    threads: tuple[ThreadRef, ...]
    edges: tuple[EdgeKey, ...] = ()
    """The Edges this Finding runs along, for highlighting on the Map."""
    facts: tuple[tuple[str, str], ...] = ()
    """Named details, in the order to show them."""
    evidence: Timeline | None = None


@dataclass(frozen=True)
class Analysis:
    trace_name: str
    processes: tuple[Process, ...]
    edges: tuple[Edge, ...]
    findings: tuple[Finding, ...] = ()
    duration_seconds: float | None = None
    is_complete: bool = True
    only: tuple[str, ...] = ()
    """If not empty, the Map was limited to Edges between these programs."""

    def __post_init__(self) -> None:
        known = self._known_threads()
        pids = {process.pid for process in self.processes}
        if len(pids) != len(self.processes):
            raise ValueError("two processes share the same pid")
        for edge in self.edges:
            _check_edge(edge, pids, known)
        edge_keys = {edge.key for edge in self.edges}
        for finding in self.findings:
            for ref in finding.threads:
                if ref not in known:
                    raise ValueError(f"finding refers to unknown thread {ref}")
            for key in finding.edges:
                if key not in edge_keys:
                    raise ValueError(f"finding refers to unknown edge {key}")

    def _known_threads(self) -> frozenset[ThreadRef]:
        return frozenset(
            ThreadRef(process.pid, thread.tid)
            for process in self.processes
            for thread in process.threads
        )

    def process(self, pid: int) -> Process:
        for process in self.processes:
            if process.pid == pid:
                return process
        raise KeyError(pid)

    def thread(self, ref: ThreadRef) -> Thread:
        for thread in self.process(ref.pid).threads:
            if thread.tid == ref.tid:
                return thread
        raise KeyError(ref)

    @property
    def message_count(self) -> int:
        return sum(edge.message_count for edge in self.edges)


def _check_edge(edge: Edge, pids: set[int], known: frozenset[ThreadRef]) -> None:
    if edge.client not in known:
        raise ValueError(f"edge refers to unknown client thread {edge.client}")
    if edge.server_pid not in pids:
        raise ValueError(f"edge refers to unknown server process {edge.server_pid}")
    if edge.message_count < 1:
        raise ValueError("an edge needs at least one message")
