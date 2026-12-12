"""Builds the timeline shown as evidence for a Finding."""

from __future__ import annotations

from collections.abc import Sequence

from ipcmap.activity import (
    DEAD,
    READY,
    REPLY_BLOCKED,
    RUNNING,
    SEND_BLOCKED,
    Activity,
)
from ipcmap.model import (
    STATE_ENDED,
    STATE_OTHER,
    STATE_READY,
    STATE_RECEIVE_BLOCKED,
    STATE_REPLY_BLOCKED,
    STATE_RUNNING,
    STATE_SEND_BLOCKED,
    Segment,
    ThreadRef,
    Timeline,
    TimelineRow,
)

_STATES = {
    RUNNING: STATE_RUNNING,
    READY: STATE_READY,
    SEND_BLOCKED: STATE_SEND_BLOCKED,
    REPLY_BLOCKED: STATE_REPLY_BLOCKED,
    "THRECEIVE": STATE_RECEIVE_BLOCKED,
    DEAD: STATE_ENDED,
}


def build_timeline(
    activity: Activity,
    threads: Sequence[ThreadRef],
    start: int,
    end: int,
    highlights: Sequence[tuple[int, int]],
) -> Timeline:
    """The states of `threads` between two timestamps, in clock cycles."""
    start = max(start, activity.start)
    end = min(end, activity.end)
    return Timeline(
        start_us=activity.since_start(start),
        end_us=activity.since_start(end),
        rows=tuple(TimelineRow(t, _segments(activity, t, start, end)) for t in threads),
        highlights=tuple(
            (activity.since_start(max(a, start)), activity.since_start(min(b, end)))
            for a, b in highlights
            if max(a, start) < min(b, end)
        ),
    )


def _segments(activity: Activity, thread: ThreadRef, start: int, end: int) -> tuple[Segment, ...]:
    history = activity.states.get(thread, ())
    segments: list[Segment] = []
    for change, following in zip(history, [*history[1:], None], strict=True):
        until = following.time if following is not None else activity.end
        if until <= start or change.time >= end:
            continue
        state = _STATES.get(change.state, STATE_OTHER)
        begin_us = activity.since_start(max(change.time, start))
        end_us = activity.since_start(min(until, end))
        if segments and segments[-1].state == state:
            segments[-1] = Segment(segments[-1].start_us, end_us, state)
        elif end_us > begin_us:
            segments.append(Segment(begin_us, end_us, state))
    return tuple(segments)
