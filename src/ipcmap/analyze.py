"""Turns a Trace into the model the Report is drawn from."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Collection, Iterable

from ipcmap.activity import Activity, Exchange, read_activity
from ipcmap.findings import build_findings
from ipcmap.model import (
    Analysis,
    Edge,
    EdgeKey,
    Process,
    Thread,
    ThreadRef,
    WaitStats,
)
from ipcmap.trace import Trace

UNKNOWN_PROCESS = "unknown"


def analyze(trace: Trace, only: Collection[str] = ()) -> Analysis:
    """Build the Map from a Trace.

    With `only`, the Map keeps just the Edges whose Client and Server are
    both programs named in it.
    """
    activity = read_activity(trace)
    names = activity.process_names
    wanted = [x for x in activity.exchanges if _is_wanted(x, names, only)]
    by_edge: dict[EdgeKey, list[Exchange]] = defaultdict(list)
    for exchange in wanted:
        by_edge[(exchange.client, exchange.server_pid)].append(exchange)

    edges = tuple(
        _edge(activity, key, by_edge[key])
        for key in sorted(by_edge, key=lambda k: (k[0].pid, k[0].tid, k[1]))
    )
    findings = build_findings(activity, wanted, only)
    in_findings = {thread for finding in findings for thread in finding.threads}
    pids = (
        {e.client.pid for e in edges}
        | {e.server_pid for e in edges}
        | {thread.pid for thread in in_findings}
    )
    shown = (
        {e.client for e in edges}
        | {r for r in activity.receivers if r.pid in pids}
        | in_findings
    )

    return Analysis(
        trace_name=activity.trace_name,
        processes=_processes(activity, pids, shown),
        edges=edges,
        findings=findings,
        duration_seconds=(activity.end - activity.start) / activity.cycles_per_second,
        is_complete=activity.is_complete,
        only=tuple(only),
    )


def _is_wanted(exchange: Exchange, names: dict[int, str], only: Collection[str]) -> bool:
    if not only:
        return True
    return names.get(exchange.client.pid) in only and names.get(exchange.server_pid) in only


def _edge(activity: Activity, key: EdgeKey, exchanges: list[Exchange]) -> Edge:
    client, server_pid = key
    return Edge(
        client=client,
        server_pid=server_pid,
        message_count=len(exchanges),
        send_wait=_stats(
            activity, (x.received - x.sent for x in exchanges if x.received is not None)
        ),
        reply_wait=_stats(
            activity,
            (
                x.replied - x.received
                for x in exchanges
                if x.replied is not None and x.received is not None
            ),
        ),
        blocked=_stats(
            activity, (x.replied - x.sent for x in exchanges if x.replied is not None)
        ),
        unanswered=sum(not x.is_answered for x in exchanges),
    )


def _stats(activity: Activity, waits: Iterable[int]) -> WaitStats:
    microseconds = [activity.microseconds(wait) for wait in waits]
    if not microseconds:
        return WaitStats()
    return WaitStats(len(microseconds), sum(microseconds), max(microseconds))


def _processes(
    activity: Activity, pids: set[int], shown: set[ThreadRef]
) -> tuple[Process, ...]:
    return tuple(
        Process(
            pid,
            activity.process_names.get(pid, UNKNOWN_PROCESS),
            tuple(
                Thread(ref.tid, activity.thread_names.get(ref, ""), _priority(activity, ref))
                for ref in sorted(shown, key=lambda r: r.tid)
                if ref.pid == pid
            ),
        )
        for pid in sorted(pids)
    )


def _priority(activity: Activity, ref: ThreadRef) -> int | None:
    """The priority the thread held for most of the Trace."""
    history = activity.states.get(ref, ())
    spent: Counter[int] = Counter()
    for change, following in zip(history, [*history[1:], None]):
        if change.priority is None:
            continue
        until = following.time if following is not None else activity.end
        spent[change.priority] += until - change.time
    if not spent:
        return None
    return max(spent, key=lambda priority: (spent[priority], priority))
