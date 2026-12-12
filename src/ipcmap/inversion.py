"""Finds Inversions: a Client kept waiting by a thread of middle priority.

An Inversion here is read straight off the Trace. While a Client is in an
Exchange, the Server thread handling it is ready to run but at a priority
below the Client's, and some other thread whose priority lies between the
two is running instead.
"""

from __future__ import annotations

import bisect
from collections import Counter, defaultdict
from collections.abc import Collection, Iterable
from dataclasses import dataclass

from ipcmap.activity import READY, RUNNING, Activity, Exchange
from ipcmap.model import ThreadRef

# An Exchange counts only if it was inverted for at least this long, so that
# a middle-priority thread finishing a few instructions is not reported.
MIN_INVERTED_US = 500

Span = tuple[int, int]


@dataclass(frozen=True)
class _Run:
    start: int
    end: int
    thread: ThreadRef
    priority: int


@dataclass(frozen=True)
class Inversion:
    """Every inverted Exchange between one Client and one Server thread."""

    client: ThreadRef
    client_priority: int
    server_thread: ThreadRef
    server_priority: int
    culprit: ThreadRef
    """The middle-priority thread that ran for longest."""
    culprit_priority: int
    occurrences: int
    total: int
    """Clock cycles spent inverted, over all occurrences."""
    worst: Exchange
    worst_spans: tuple[Span, ...]

    @property
    def worst_duration(self) -> int:
        return sum(end - start for start, end in self.worst_spans)


def find_inversions(
    activity: Activity,
    exchanges: Iterable[Exchange],
    culprit_pids: Collection[int] | None = None,
) -> list[Inversion]:
    """Find Inversions among `exchanges`.

    With `culprit_pids`, only threads of those processes are considered as
    the middle-priority thread.
    """
    runs = _all_runs(activity)
    if culprit_pids is not None:
        runs = [run for run in runs if run.thread.pid in culprit_pids]
    starts = [run.start for run in runs]
    longest_run = max((run.end - run.start for run in runs), default=0)
    minimum = MIN_INVERTED_US * activity.cycles_per_second // 1_000_000

    found: dict[tuple[ThreadRef, ThreadRef], list[_Occurrence]] = defaultdict(list)
    for exchange in exchanges:
        occurrence = _inverted(activity, exchange, runs, starts, longest_run)
        if occurrence is not None and occurrence.duration >= minimum:
            found[(exchange.client, occurrence.server_thread)].append(occurrence)

    return [
        _summarise(client, server_thread, occurrences)
        for (client, server_thread), occurrences in sorted(
            found.items(), key=lambda item: -sum(o.duration for o in item[1])
        )
    ]


@dataclass(frozen=True)
class _Occurrence:
    exchange: Exchange
    server_thread: ThreadRef
    server_priority: int
    spans: tuple[Span, ...]
    time_by_culprit: tuple[tuple[tuple[ThreadRef, int], int], ...]

    @property
    def duration(self) -> int:
        return sum(end - start for start, end in self.spans)


def _all_runs(activity: Activity) -> list[_Run]:
    """Every stretch of every thread running, in order of start."""
    runs = []
    for thread, history in activity.states.items():
        for change, following in zip(history, [*history[1:], None], strict=True):
            if change.state == RUNNING and change.priority is not None:
                end = following.time if following is not None else activity.end
                runs.append(_Run(change.time, end, thread, change.priority))
    runs.sort(key=lambda run: run.start)
    return runs


def _inverted(
    activity: Activity,
    exchange: Exchange,
    runs: list[_Run],
    starts: list[int],
    longest_run: int,
) -> _Occurrence | None:
    server_thread = exchange.receiver
    high = exchange.client_priority
    if server_thread is None or high is None:
        return None
    closed = exchange.closed_at(activity.end)

    spans: list[Span] = []
    by_culprit: Counter[tuple[ThreadRef, int]] = Counter()
    low = high
    history = activity.states.get(server_thread, ())
    for change, following in zip(history, [*history[1:], None], strict=True):
        until = following.time if following is not None else activity.end
        if change.state != READY or change.priority is None or change.priority >= high:
            continue
        ready = (max(change.time, exchange.sent), min(until, closed))
        if ready[0] >= ready[1]:
            continue
        first = bisect.bisect_left(starts, ready[0] - longest_run)
        for run in runs[first:]:
            if run.start >= ready[1]:
                break
            if run.thread in (exchange.client, server_thread):
                continue
            if not change.priority < run.priority < high:
                continue
            overlap = (max(run.start, ready[0]), min(run.end, ready[1]))
            if overlap[0] < overlap[1]:
                spans.append(overlap)
                by_culprit[(run.thread, run.priority)] += overlap[1] - overlap[0]
                low = min(low, change.priority)

    if not spans:
        return None
    return _Occurrence(exchange, server_thread, low, _merged(spans), tuple(by_culprit.items()))


def _merged(spans: list[Span]) -> tuple[Span, ...]:
    """Join overlapping spans, so time on two CPUs at once counts once."""
    merged: list[Span] = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return tuple(merged)


def _summarise(
    client: ThreadRef, server_thread: ThreadRef, occurrences: list[_Occurrence]
) -> Inversion:
    worst = max(occurrences, key=lambda o: o.duration)
    by_culprit: Counter[tuple[ThreadRef, int]] = Counter()
    for occurrence in occurrences:
        for key, time in occurrence.time_by_culprit:
            by_culprit[key] += time
    (culprit, culprit_priority), _ = by_culprit.most_common(1)[0]
    return Inversion(
        client=client,
        client_priority=worst.exchange.client_priority or 0,
        server_thread=server_thread,
        server_priority=worst.server_priority,
        culprit=culprit,
        culprit_priority=culprit_priority,
        occurrences=len(occurrences),
        total=sum(o.duration for o in occurrences),
        worst=worst.exchange,
        worst_spans=worst.spans,
    )
