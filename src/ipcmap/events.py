"""The kernel events ipcmap uses, decoded from traceprinter's spelling.

Every traceprinter class name, event name, field name and number format
ipcmap depends on is in this module. An event it uses but cannot decode is
an EventError. An event it does not use is not decoded at all.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from ipcmap.model import (
    STATE_ENDED,
    STATE_OTHER,
    STATE_READY,
    STATE_RECEIVE_BLOCKED,
    STATE_REPLY_BLOCKED,
    STATE_RUNNING,
    STATE_SEND_BLOCKED,
    ThreadRef,
)

_THREAD_STATES = {
    "THRUNNING": STATE_RUNNING,
    "THREADY": STATE_READY,
    "THSEND": STATE_SEND_BLOCKED,
    "THREPLY": STATE_REPLY_BLOCKED,
    "THRECEIVE": STATE_RECEIVE_BLOCKED,
    "THDEAD": STATE_ENDED,
    "THDESTROY": STATE_ENDED,
}
_REPLIES = frozenset({"REPLY_MESSAGE", "MSG_ERROR"})
_CHANNEL_CREATE = "CHANNEL_CREATE"
# _NTO_CHF_FIXED_PRIORITY: the channel flag that turns Inheritance off.
_FIXED_PRIORITY_FLAG = 0x0001
_HEX = 16


class EventError(Exception):
    """An event ipcmap uses is not written the way traceprinter writes it."""


@dataclass(frozen=True, slots=True)
class ThreadState:
    """A thread entered a state. `state` is one of the model's STATE_ names."""

    time: int
    cpu: int
    thread: ThreadRef
    state: str
    priority: int | None
    """None only for a thread that ended."""


@dataclass(frozen=True, slots=True)
class MessageSent:
    """The thread running on this CPU sent a message to a Server."""

    time: int
    cpu: int
    server_pid: int
    rcvid: str


@dataclass(frozen=True, slots=True)
class MessageReceived:
    """The thread running on this CPU received a message for its process."""

    time: int
    cpu: int
    server_pid: int
    rcvid: str


@dataclass(frozen=True, slots=True)
class MessageReplied:
    """A Client got its reply, or an error in place of one."""

    time: int
    cpu: int
    client: ThreadRef


@dataclass(frozen=True, slots=True)
class ProcessNamed:
    time: int
    cpu: int
    pid: int
    name: str
    """The program's file name, without its folder."""


@dataclass(frozen=True, slots=True)
class ProcessCreated:
    time: int
    cpu: int
    pid: int
    parent_pid: int


@dataclass(frozen=True, slots=True)
class ThreadNamed:
    time: int
    cpu: int
    thread: ThreadRef
    name: str


@dataclass(frozen=True, slots=True)
class ChannelCreated:
    """The thread running on this CPU created a channel."""

    time: int
    cpu: int
    inheritance_off: bool


KernelEvent = (
    ThreadState
    | MessageSent
    | MessageReceived
    | MessageReplied
    | ProcessNamed
    | ProcessCreated
    | ThreadNamed
    | ChannelCreated
)

Fields = Mapping[str, str]


def decode(time: int, cpu: int, cls: str, name: str, fields: Fields) -> KernelEvent | None:
    """One traceprinter event as a kernel event, or None if ipcmap does not use it."""
    if cls == "THREAD":
        return _thread(time, cpu, name, fields)
    if cls == "COMM":
        return _message(time, cpu, name, fields)
    if cls == "PROCESS":
        return _process(time, cpu, name, fields)
    if cls == "KER_CALL" and name.startswith(_CHANNEL_CREATE):
        flags = _number(fields, "flags", _HEX) if "flags" in fields else 0
        return ChannelCreated(time, cpu, bool(flags & _FIXED_PRIORITY_FLAG))
    return None


def _thread(time: int, cpu: int, name: str, fields: Fields) -> ThreadState | None:
    if "pid" not in fields or "tid" not in fields:
        return None
    thread = _thread_ref(fields)
    priority = _number(fields, "priority") if "priority" in fields else None
    state = _THREAD_STATES.get(name, STATE_OTHER)
    if priority is None and state != STATE_ENDED:
        return None  # THCREATE and the like: not a state the thread is in
    return ThreadState(time, cpu, thread, state, priority)


def _message(time: int, cpu: int, name: str, fields: Fields) -> KernelEvent | None:
    if name == "SND_MESSAGE":
        return MessageSent(time, cpu, _number(fields, "pid"), fields.get("rcvid", ""))
    if name == "REC_MESSAGE":
        return MessageReceived(time, cpu, _number(fields, "pid"), fields.get("rcvid", ""))
    if name in _REPLIES and "pid" in fields and "tid" in fields:
        return MessageReplied(time, cpu, _thread_ref(fields))
    return None


def _process(time: int, cpu: int, name: str, fields: Fields) -> KernelEvent | None:
    if name == "PROCCREATE_NAME":
        return ProcessNamed(
            time, cpu, _number(fields, "pid"), _text(fields, "name").rsplit("/", 1)[-1]
        )
    if name == "PROCCREATE":
        return ProcessCreated(time, cpu, _number(fields, "pid"), _number(fields, "ppid"))
    if name == "PROCTHREAD_NAME":
        return ThreadNamed(time, cpu, _thread_ref(fields), fields.get("name", ""))
    return None


def _thread_ref(fields: Fields) -> ThreadRef:
    return ThreadRef(_number(fields, "pid"), _number(fields, "tid"))


def _text(fields: Fields, key: str) -> str:
    if key not in fields:
        raise EventError(f"it has no {key}")
    return fields[key]


def _number(fields: Fields, key: str, base: int = 10) -> int:
    value = _text(fields, key)
    try:
        return int(value, base)
    except ValueError:
        raise EventError(f"its {key} is {value!r}, which is not a number") from None
