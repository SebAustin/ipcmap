"""What happened in a Trace, read off its events in one pass.

This is the layer between the raw events and the Map: it pairs each send
with its receive and its reply into an Exchange, and keeps every thread's
history of states and priorities.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Collection
from dataclasses import dataclass

from ipcmap.model import ThreadRef, thread_title
from ipcmap.trace import Event, Trace

RUNNING = "THRUNNING"
READY = "THREADY"
SEND_BLOCKED = "THSEND"
REPLY_BLOCKED = "THREPLY"
DEAD = "THDEAD"

_CLIENT_BLOCKED = frozenset({SEND_BLOCKED, REPLY_BLOCKED})
_THREAD_ENDED = frozenset({DEAD, "THDESTROY"})
_REPLIES = frozenset({"REPLY_MESSAGE", "MSG_ERROR"})
_CHANNEL_CREATE = "CHANNEL_CREATE"
# _NTO_CHF_FIXED_PRIORITY: the channel flag that turns Inheritance off.
_FIXED_PRIORITY_FLAG = 0x0001
_MICROSECONDS = 1_000_000
UNKNOWN_PROCESS = "unknown"


@dataclass(frozen=True)
class Exchange:
    """One message from a Client thread to a Server process.

    Times are in clock cycles. A time that never came is None.
    """

    client: ThreadRef
    server_pid: int
    sent: int
    client_priority: int | None = None
    received: int | None = None
    receiver: ThreadRef | None = None
    replied: int | None = None
    client_ended: int | None = None

    @property
    def is_answered(self) -> bool:
        return self.replied is not None

    def closed_at(self, trace_end: int) -> int:
        """When the Client stopped waiting: reply, its own end, or Trace end."""
        for time in (self.replied, self.client_ended):
            if time is not None:
                return time
        return trace_end


@dataclass(frozen=True)
class StateChange:
    time: int
    state: str
    priority: int | None


@dataclass(frozen=True)
class Activity:
    trace_name: str
    start: int
    end: int
    cycles_per_second: int
    is_complete: bool
    exchanges: tuple[Exchange, ...]
    states: dict[ThreadRef, tuple[StateChange, ...]]
    process_names: dict[int, str]
    thread_names: dict[ThreadRef, str]
    receivers: frozenset[ThreadRef]
    inheritance_off: frozenset[int]
    """Processes seen creating a channel with Inheritance off."""

    def microseconds(self, cycles: int) -> int:
        """A span of clock cycles as microseconds."""
        return round(cycles * _MICROSECONDS / self.cycles_per_second)

    def cycles(self, microseconds: int) -> int:
        """A span of microseconds as clock cycles."""
        return microseconds * self.cycles_per_second // _MICROSECONDS

    def process_name(self, pid: int) -> str:
        return self.process_names.get(pid, UNKNOWN_PROCESS)

    def thread_label(self, thread: ThreadRef) -> str:
        """For example: control_loop / T2 sampler."""
        title = thread_title(thread.tid, self.thread_names.get(thread, ""))
        return f"{self.process_name(thread.pid)} / {title}"

    def pids_named(self, names: Collection[str]) -> frozenset[int]:
        """The processes running one of the programs in `names`."""
        return frozenset(pid for pid, name in self.process_names.items() if name in names)

    def since_start(self, time: int) -> int:
        """A timestamp as microseconds from the start of the Trace."""
        return self.microseconds(time - self.start)


def read_activity(trace: Trace) -> Activity:
    reader = _Reader()
    for event in trace.events:
        reader.note(event)
    end = trace.events[-1].time
    return Activity(
        trace_name=trace.name,
        start=trace.events[0].time,
        end=end,
        cycles_per_second=trace.cycles_per_second,
        is_complete=trace.is_complete,
        exchanges=tuple(sorted(reader.all_exchanges(), key=lambda x: x.sent)),
        states={ref: tuple(changes) for ref, changes in reader.states.items()},
        process_names=reader.process_names(),
        thread_names=reader.thread_names,
        receivers=frozenset(reader.receivers),
        inheritance_off=frozenset(reader.inheritance_off),
    )


@dataclass(frozen=True)
class _Send:
    time: int
    server_pid: int
    rcvid: str


class _Reader:
    def __init__(self) -> None:
        self.states: dict[ThreadRef, list[StateChange]] = {}
        self.thread_names: dict[ThreadRef, str] = {}
        self.receivers: set[ThreadRef] = set()
        self.inheritance_off: set[int] = set()
        self._closed: list[Exchange] = []
        self._open: dict[ThreadRef, Exchange] = {}
        self._client_of: dict[tuple[int, str], ThreadRef] = {}
        self._unclaimed: dict[int, _Send] = {}
        self._running: dict[int, ThreadRef] = {}
        self._names: dict[int, str] = {}
        self._parents: dict[int, int] = {}

    def note(self, event: Event) -> None:
        if event.cls == "THREAD":
            self._note_thread(event)
        elif event.cls == "COMM":
            self._note_message(event)
        elif event.cls == "PROCESS":
            self._note_process(event)
        elif event.cls == "KER_CALL" and event.name.startswith(_CHANNEL_CREATE):
            self._note_channel(event)

    def all_exchanges(self) -> list[Exchange]:
        return self._closed + list(self._open.values())

    def process_names(self) -> dict[int, str]:
        """Name per pid. A process with no name of its own takes its parent's."""
        names = dict(self._names)
        for pid in self._parents:
            ancestor = pid
            seen: set[int] = set()
            while ancestor not in self._names and ancestor not in seen:
                seen.add(ancestor)
                ancestor = self._parents.get(ancestor, ancestor)
            if ancestor in self._names:
                names.setdefault(pid, self._names[ancestor])
        return names

    def _note_process(self, event: Event) -> None:
        fields = event.fields
        if event.name == "PROCCREATE_NAME":
            self._names[int(fields["pid"])] = fields["name"].rsplit("/", 1)[-1]
        elif event.name == "PROCCREATE":
            self._parents[int(fields["pid"])] = int(fields["ppid"])
        elif event.name == "PROCTHREAD_NAME":
            ref = ThreadRef(int(fields["pid"]), int(fields["tid"]))
            self.thread_names[ref] = fields.get("name", "")

    def _note_channel(self, event: Event) -> None:
        creator = self._running.get(event.cpu)
        flags = event.fields.get("flags", "0")
        if creator is not None and int(flags, 16) & _FIXED_PRIORITY_FLAG:
            self.inheritance_off.add(creator.pid)

    def _note_thread(self, event: Event) -> None:
        fields = event.fields
        if "pid" not in fields or "tid" not in fields:
            return
        ref = ThreadRef(int(fields["pid"]), int(fields["tid"]))
        priority = int(fields["priority"]) if "priority" in fields else None

        if event.name in _THREAD_ENDED:
            self._record(ref, StateChange(event.time, DEAD, priority))
            self._end_client(ref, event.time)
            return
        if priority is None:
            return  # THCREATE and the like: not a state the thread is in
        self._record(ref, StateChange(event.time, event.name, priority))
        if event.name == RUNNING:
            self._running[event.cpu] = ref
        elif event.name in _CLIENT_BLOCKED and event.cpu in self._unclaimed:
            # Early in a Trace, before this CPU's running thread is known,
            # a send is recognised by its Client blocking right after it.
            self._claim(event.cpu, ref, priority)

    def _record(self, ref: ThreadRef, change: StateChange) -> None:
        history = self.states.setdefault(ref, [])
        if history and history[-1].state == DEAD and change.state == DEAD:
            return
        history.append(change)

    def _note_message(self, event: Event) -> None:
        fields = event.fields
        if event.name == "SND_MESSAGE":
            self._unclaimed[event.cpu] = _Send(
                event.time, int(fields["pid"]), fields.get("rcvid", "")
            )
            # The Client is whichever thread is running on this CPU. If that
            # is not known yet, the send waits for a thread to block on it.
            if event.cpu in self._running:
                self._claim(event.cpu, self._running[event.cpu], None)
        elif event.name == "REC_MESSAGE":
            self._note_receive(event)
        elif event.name in _REPLIES and "pid" in fields and "tid" in fields:
            client = ThreadRef(int(fields["pid"]), int(fields["tid"]))
            exchange = self._open.pop(client, None)
            if exchange is not None:
                self._closed.append(dataclasses.replace(exchange, replied=event.time))

    def _note_receive(self, event: Event) -> None:
        server_pid = int(event.fields["pid"])
        rcvid = event.fields.get("rcvid", "")
        receiver = self._running.get(event.cpu)
        if receiver is not None and receiver.pid == server_pid:
            self.receivers.add(receiver)
        else:
            receiver = None

        client = self._client_of.get((server_pid, rcvid))
        exchange = self._open.get(client) if client is not None else None
        if exchange is not None and exchange.received is None:
            self._open[exchange.client] = dataclasses.replace(
                exchange, received=event.time, receiver=receiver
            )

    def _claim(self, cpu: int, client: ThreadRef | None, priority: int | None) -> None:
        """Open an Exchange for the send waiting on this CPU."""
        send = self._unclaimed.pop(cpu)
        if client is None:
            return
        if priority is None:
            history = self.states.get(client)
            priority = history[-1].priority if history else None
        abandoned = self._open.pop(client, None)
        if abandoned is not None:
            self._closed.append(abandoned)
        self._open[client] = Exchange(client, send.server_pid, send.time, priority)
        self._client_of[(send.server_pid, send.rcvid)] = client

    def _end_client(self, client: ThreadRef, time: int) -> None:
        exchange = self._open.pop(client, None)
        if exchange is not None:
            self._closed.append(dataclasses.replace(exchange, client_ended=time))
