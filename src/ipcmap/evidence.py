"""Builds the timeline shown as evidence for a Finding."""

from __future__ import annotations

from collections.abc import Sequence

from ipcmap.activity import Activity
from ipcmap.model import Segment, ThreadRef, Timeline, TimelineRow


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
    segments: list[Segment] = []
    for span in activity.spans(thread):
        if span.end <= start or span.start >= end:
            continue
        begin_us = activity.since_start(max(span.start, start))
        end_us = activity.since_start(min(span.end, end))
        if segments and segments[-1].state == span.state:
            segments[-1] = Segment(segments[-1].start_us, end_us, span.state)
        elif end_us > begin_us:
            segments.append(Segment(begin_us, end_us, span.state))
    return tuple(segments)
