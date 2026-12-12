"""Turns a Trace into the model the Report is drawn from."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Collection

from ipcmap.model import Analysis, Edge, EdgeKey, Process, Thread, ThreadRef
from ipcmap.trace import Event, Trace

UNKNOWN_PROCESS = "unknown"

# Thread states a Client enters as its send takes effect.
_CLIENT_BLOCKED = frozenset({"THSEND", "THREPLY"})


def analyze(trace: Trace, only: Collection[str] = ()) -> Analysis:
    """Build the Map from a Trace.

    With `only`, the Map keeps just the Edges whose Client and Server are
    both programs named in it.
    """
    observed = _Observations()
    for event in trace.events:
        observed.note(event)
    observed.finish(trace.events[-1].time)

    names = observed.process_names()
    counts = {
        key: count
        for key, count in observed.messages.items()
        if _is_wanted(key, names, only)
    }
    pids = {ref.pid for ref, _ in counts} | {server for _, server in counts}
    shown = {ref for ref, _ in counts} | {r for r in observed.receivers if r.pid in pids}

    processes = tuple(
        Process(
            pid,
            names.get(pid, UNKNOWN_PROCESS),
            tuple(
                Thread(ref.tid, observed.thread_names.get(ref, ""), observed.priority(ref))
                for ref in sorted(shown, key=lambda r: r.tid)
                if ref.pid == pid
            ),
        )
        for pid in sorted(pids)
    )
    edges = tuple(
        Edge(client, server, count)
        for (client, server), count in sorted(
            counts.items(), key=lambda item: (item[0][0].pid, item[0][0].tid, item[0][1])
        )
    )
    first, last = trace.events[0].time, trace.events[-1].time
    return Analysis(
        trace_name=trace.name,
        processes=processes,
        edges=edges,
        duration_seconds=(last - first) / trace.cycles_per_second,
        is_complete=trace.is_complete,
        only=tuple(only),
    )


def _is_wanted(key: EdgeKey, names: dict[int, str], only: Collection[str]) -> bool:
    if not only:
        return True
    client, server = key
    return names.get(client.pid) in only and names.get(server) in only


class _Observations:
    """Everything read off the events of one Trace, in a single pass."""

    def __init__(self) -> None:
        self.messages: Counter[EdgeKey] = Counter()
        self.receivers: set[ThreadRef] = set()
        self.thread_names: dict[ThreadRef, str] = {}
        self._names: dict[int, str] = {}
        self._parents: dict[int, int] = {}
        self._running: dict[int, ThreadRef] = {}
        self._unclaimed_send: dict[int, int] = {}
        self._priority_since: dict[ThreadRef, tuple[int, int]] = {}
        self._time_at_priority: dict[ThreadRef, Counter[int]] = defaultdict(Counter)

    def note(self, event: Event) -> None:
        if event.cls == "THREAD":
            self._note_thread_state(event)
        elif event.cls == "COMM":
            self._note_message(event)
        elif event.cls == "PROCESS":
            self._note_process(event)

    def finish(self, end_time: int) -> None:
        for cpu in list(self._unclaimed_send):
            self._claim_for_running_thread(cpu)
        for ref, (since, priority) in self._priority_since.items():
            self._time_at_priority[ref][priority] += end_time - since

    def process_names(self) -> dict[int, str]:
        """Name per pid. A process with no name of its own takes its parent's."""
        names = dict(self._names)
        for pid in self._parents:
            ancestor = pid
            seen = set()
            while ancestor not in self._names and ancestor not in seen:
                seen.add(ancestor)
                ancestor = self._parents.get(ancestor, ancestor)
            if ancestor in self._names:
                names.setdefault(pid, self._names[ancestor])
        return names

    def priority(self, ref: ThreadRef) -> int | None:
        """The priority the thread held for most of the Trace."""
        spent = self._time_at_priority.get(ref)
        if not spent:
            return None
        return max(spent, key=lambda priority: (spent[priority], priority))

    def _note_process(self, event: Event) -> None:
        fields = event.fields
        if event.name == "PROCCREATE_NAME":
            self._names[int(fields["pid"])] = fields["name"].rsplit("/", 1)[-1]
        elif event.name == "PROCCREATE":
            self._parents[int(fields["pid"])] = int(fields["ppid"])
        elif event.name == "PROCTHREAD_NAME":
            ref = ThreadRef(int(fields["pid"]), int(fields["tid"]))
            self.thread_names[ref] = fields.get("name", "")

    def _note_thread_state(self, event: Event) -> None:
        fields = event.fields
        if "pid" not in fields or "tid" not in fields:
            return
        ref = ThreadRef(int(fields["pid"]), int(fields["tid"]))
        if "priority" in fields:
            self._note_priority(ref, event.time, int(fields["priority"]))
        if event.name == "THRUNNING":
            self._running[event.cpu] = ref
        elif event.name in _CLIENT_BLOCKED and event.cpu in self._unclaimed_send:
            # A send is followed, on the same CPU, by its Client blocking.
            self.messages[(ref, self._unclaimed_send.pop(event.cpu))] += 1

    def _note_priority(self, ref: ThreadRef, time: int, priority: int) -> None:
        previous = self._priority_since.get(ref)
        if previous is not None:
            since, old_priority = previous
            self._time_at_priority[ref][old_priority] += time - since
        self._priority_since[ref] = (time, priority)

    def _note_message(self, event: Event) -> None:
        if event.name == "SND_MESSAGE":
            if event.cpu in self._unclaimed_send:
                self._claim_for_running_thread(event.cpu)
            self._unclaimed_send[event.cpu] = int(event.fields["pid"])
        elif event.name == "REC_MESSAGE":
            receiver = self._running.get(event.cpu)
            if receiver is not None and receiver.pid == int(event.fields["pid"]):
                self.receivers.add(receiver)

    def _claim_for_running_thread(self, cpu: int) -> None:
        """Attribute a send whose Client never showed as blocked."""
        server = self._unclaimed_send.pop(cpu)
        client = self._running.get(cpu)
        if client is not None:
            self.messages[(client, server)] += 1
