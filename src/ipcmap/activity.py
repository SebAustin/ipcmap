"""What happened in a Trace, read off its events in one pass.

This is the layer between the kernel events and the Map: it pairs each send
with its receive and its reply into an Exchange, and keeps every thread's
history of states and priorities.
"""

from __future__ import annotations

import dataclasses
from collections import Counter
from collections.abc import Collection, Sequence
from dataclasses import dataclass

from ipcmap.events import (
    ChannelCreated,
    KernelEvent,
    MessageReceived,
    MessageReplied,
    MessageSent,
    ProcessCreated,
    ProcessNamed,
    ThreadNamed,
    ThreadState,
)
from ipcmap.model import (
    STATE_ENDED,
    STATE_REPLY_BLOCKED,
    STATE_RUNNING,
    STATE_SEND_BLOCKED,
    ThreadRef,
    thread_title,
)
from ipcmap.trace import Trace

_CLIENT_BLOCKED = frozenset({STATE_SEND_BLOCKED, STATE_REPLY_BLOCKED})
_MICROSECONDS = 1_000_000
# A priority a thread held for less than this share of its time is left out
# of its range: a new thread runs briefly at its creator's priority.
_BRIEF_SHARE = 0.01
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
class _StateChange:
    time: int
    state: str
    priority: int | None


@dataclass(frozen=True)
class StateSpan:
    """A thread stayed in one state, at one priority, from `start` to `end`.

    Times are in clock cycles. `state` is one of the model's STATE_ names.
    """

    start: int
    end: int
    state: str
    priority: int | None
    """None only for a thread that ended."""


@dataclass(frozen=True)
class Activity:
    trace_name: str
    start: int
    end: int
    cycles_per_second: int
    is_complete: bool
    exchanges: tuple[Exchange, ...]
    history: dict[ThreadRef, tuple[StateSpan, ...]]
    """Every thread's states in order. Each lasts until the next one starts,
    and the last one until the end of the Trace."""
    process_names: dict[int, str]
    thread_names: dict[ThreadRef, str]
    receivers: frozenset[ThreadRef]
    inheritance_off: frozenset[int]
    """Processes seen creating a channel with Inheritance off."""

    def spans(self, thread: ThreadRef) -> tuple[StateSpan, ...]:
        """The states `thread` was in, in order. Empty for a thread never seen."""
        return self.history.get(thread, ())

    def usual_priority(self, thread: ThreadRef) -> int | None:
        """The priority `thread` held for most of the Trace."""
        spent = self._time_at_each_priority(thread)
        if not spent:
            return None
        return max(spent, key=lambda priority: (spent[priority], priority))

    def priority_range(self, thread: ThreadRef) -> tuple[int, int] | None:
        """The lowest and highest priority `thread` spent real time at.

        None if it kept to one priority, apart from brief moments.
        """
        spent = self._time_at_each_priority(thread)
        total = sum(spent.values())
        held = [priority for priority, time in spent.items() if time >= _BRIEF_SHARE * total]
        if len(held) < 2:
            return None
        return min(held), max(held)

    def _time_at_each_priority(self, thread: ThreadRef) -> Counter[int]:
        spent: Counter[int] = Counter()
        for span in self.spans(thread):
            if span.priority is not None:
                spent[span.priority] += span.end - span.start
        return spent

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
    return Activity(
        trace_name=trace.name,
        start=trace.start,
        end=trace.end,
        cycles_per_second=trace.cycles_per_second,
        is_complete=trace.is_complete,
        exchanges=tuple(sorted(reader.all_exchanges(), key=lambda x: x.sent)),
        history={ref: _spans(changes, trace.end) for ref, changes in reader.states.items()},
        process_names=reader.process_names(),
        thread_names=reader.thread_names,
        receivers=frozenset(reader.receivers),
        inheritance_off=frozenset(reader.inheritance_off),
    )


def _spans(changes: Sequence[_StateChange], trace_end: int) -> tuple[StateSpan, ...]:
    ends = [*(change.time for change in changes[1:]), trace_end]
    return tuple(
        StateSpan(change.time, end, change.state, change.priority)
        for change, end in zip(changes, ends, strict=True)
    )


@dataclass(frozen=True)
class _Send:
    time: int
    server_pid: int
    rcvid: str


class _Reader:
    def __init__(self) -> None:
        self.states: dict[ThreadRef, list[_StateChange]] = {}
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

    def note(self, event: KernelEvent) -> None:
        match event:
            case ThreadState():
                self._note_thread(event)
            case MessageSent():
                self._note_send(event)
            case MessageReceived():
                self._note_receive(event)
            case MessageReplied():
                exchange = self._open.pop(event.client, None)
                if exchange is not None:
                    self._closed.append(dataclasses.replace(exchange, replied=event.time))
            case ProcessNamed():
                self._names[event.pid] = event.name
            case ProcessCreated():
                self._parents[event.pid] = event.parent_pid
            case ThreadNamed():
                self.thread_names[event.thread] = event.name
            case ChannelCreated():
                creator = self._running.get(event.cpu)
                if creator is not None and event.inheritance_off:
                    self.inheritance_off.add(creator.pid)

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

    def _note_thread(self, event: ThreadState) -> None:
        ref = event.thread
        self._record(ref, _StateChange(event.time, event.state, event.priority))
        if event.state == STATE_ENDED:
            self._end_client(ref, event.time)
        elif event.state == STATE_RUNNING:
            self._running[event.cpu] = ref
        elif event.state in _CLIENT_BLOCKED and event.cpu in self._unclaimed:
            # Early in a Trace, before this CPU's running thread is known,
            # a send is recognised by its Client blocking right after it.
            self._claim(event.cpu, ref, event.priority)

    def _record(self, ref: ThreadRef, change: _StateChange) -> None:
        history = self.states.setdefault(ref, [])
        if history and history[-1].state == STATE_ENDED and change.state == STATE_ENDED:
            return
        history.append(change)

    def _note_send(self, event: MessageSent) -> None:
        self._unclaimed[event.cpu] = _Send(event.time, event.server_pid, event.rcvid)
        # The Client is whichever thread is running on this CPU. If that
        # is not known yet, the send waits for a thread to block on it.
        if event.cpu in self._running:
            self._claim(event.cpu, self._running[event.cpu], None)

    def _note_receive(self, event: MessageReceived) -> None:
        server_pid = event.server_pid
        rcvid = event.rcvid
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
