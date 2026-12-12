"""Turns what the detectors found into the Findings shown in the Report."""

from __future__ import annotations

from collections.abc import Collection, Sequence

from ipcmap.activity import Activity, Exchange
from ipcmap.cycle import Ring, find_rings
from ipcmap.evidence import build_timeline
from ipcmap.inversion import Inversion, find_inversions
from ipcmap.model import Finding, FindingKind, ThreadRef
from ipcmap.units import format_duration

UNKNOWN_PROCESS = "unknown"

# How much of the Trace to show around a Finding, as a share of its length.
_INVERSION_MARGIN = 0.15
_MIN_MARGIN_US = 200
# A ring's evidence shows this many times its forming time after it forms.
_RING_AFTERMATH = 3
_MIN_RING_SPAN_US = 2_000


def build_findings(
    activity: Activity, exchanges: Sequence[Exchange], only: Collection[str]
) -> tuple[Finding, ...]:
    allowed = None
    if only:
        allowed = {pid for pid, name in activity.process_names.items() if name in only}
    inversions = find_inversions(activity, exchanges, culprit_pids=allowed)
    rings = find_rings(activity, exchanges)
    per_edge = _messages_per_edge(exchanges)
    return tuple(
        [_inversion_finding(activity, inversion, per_edge) for inversion in inversions]
        + [_ring_finding(activity, ring) for ring in rings]
    )


def _messages_per_edge(exchanges: Sequence[Exchange]) -> dict[tuple[ThreadRef, int], int]:
    counts: dict[tuple[ThreadRef, int], int] = {}
    for exchange in exchanges:
        key = (exchange.client, exchange.server_pid)
        counts[key] = counts.get(key, 0) + 1
    return counts


def _process(activity: Activity, pid: int) -> str:
    return activity.process_names.get(pid, UNKNOWN_PROCESS)


def _label(activity: Activity, thread: ThreadRef) -> str:
    """For example: control_loop / T2 sampler."""
    name = activity.thread_names.get(thread, "")
    return f"{_process(activity, thread.pid)} / T{thread.tid} {name}".rstrip()


def _cycles(activity: Activity, microseconds: int) -> int:
    return microseconds * activity.cycles_per_second // 1_000_000


def _inversion_finding(
    activity: Activity,
    inversion: Inversion,
    per_edge: dict[tuple[ThreadRef, int], int],
) -> Finding:
    client = _label(activity, inversion.client)
    server = _label(activity, inversion.server_thread)
    culprit = _label(activity, inversion.culprit)
    edge = (inversion.client, inversion.server_thread.pid)
    worst = inversion.worst
    closed = worst.closed_at(activity.end)
    margin = max(
        int((closed - worst.sent) * _INVERSION_MARGIN),
        _cycles(activity, _MIN_MARGIN_US),
    )
    return Finding(
        kind=FindingKind.INVERSION,
        summary=(
            f"{client} (priority {inversion.client_priority}) waited on {server} "
            f"(priority {inversion.server_priority}) while {culprit} "
            f"(priority {inversion.culprit_priority}) ran."
        ),
        threads=(inversion.client, inversion.server_thread, inversion.culprit),
        edges=(edge,),
        facts=(
            ("Happened", f"{inversion.occurrences} of {per_edge[edge]} messages"),
            (
                "Time inverted",
                f"{format_duration(activity.microseconds(inversion.total))} in total",
            ),
            ("Worst case", format_duration(activity.microseconds(inversion.worst_duration))),
            ("Cause", _inversion_cause(activity, inversion)),
        ),
        evidence=build_timeline(
            activity,
            (inversion.client, inversion.server_thread, inversion.culprit),
            worst.sent - margin,
            closed + margin,
            inversion.worst_spans,
        ),
    )


def _inversion_cause(activity: Activity, inversion: Inversion) -> str:
    server = _process(activity, inversion.server_thread.pid)
    stayed = (
        f"its thread stayed at priority {inversion.server_priority} while serving a "
        f"priority {inversion.client_priority} Client"
    )
    if inversion.server_thread.pid in activity.inheritance_off:
        return (
            f"Inheritance is off. This Trace shows {server} creating its channel "
            f"with _NTO_CHF_FIXED_PRIORITY, so {stayed}."
        )
    return (
        f"Inheritance did not take effect: {server} was started before this Trace "
        f"began, so its channel's creation is not in it, but {stayed}."
    )


def _ring_finding(activity: Activity, ring: Ring) -> Finding:
    clients = [member.client for member in ring.members]
    labels = [_label(activity, client) for client in clients]
    if len(labels) == 1:
        summary = f"{labels[0]} is waiting on its own process, which only it can serve."
    elif len(labels) == 2:
        summary = f"{labels[0]} and {labels[1]} are each waiting on the other."
    else:
        summary = " is waiting on ".join([*labels, labels[0]]) + "."

    formed_us = activity.since_start(ring.formed)
    first_sent = min(member.sent for member in ring.members)
    span = max(ring.formed - first_sent, _cycles(activity, _MIN_RING_SPAN_US))
    facts = [
        ("Formed", f"{format_duration(formed_us)} into the Trace"),
        ("Lasted", _ring_lasted(activity, ring)),
        *((f"Wait {i + 1}", _wait(activity, m)) for i, m in enumerate(ring.members)),
    ]
    if ring.followers:
        facts.append(("Stuck behind it", ", ".join(_label(activity, f) for f in ring.followers)))
    shown = (*clients, *ring.followers)
    return Finding(
        kind=FindingKind.BLOCKED_CYCLE,
        summary=summary,
        threads=shown,
        edges=tuple((member.client, member.server_pid) for member in ring.members),
        facts=tuple(facts),
        evidence=build_timeline(
            activity,
            shown,
            first_sent - span,
            ring.formed + _RING_AFTERMATH * span,
            ((ring.formed, ring.broken or activity.end),),
        ),
    )


def _ring_lasted(activity: Activity, ring: Ring) -> str:
    if ring.broken is None:
        lasted = activity.microseconds(activity.end - ring.formed)
        return f"{format_duration(lasted)}, to the end of the Trace"
    lasted = activity.microseconds(ring.broken - ring.formed)
    return f"{format_duration(lasted)}, until one of its threads ended"


def _wait(activity: Activity, exchange: Exchange) -> str:
    client = _label(activity, exchange.client)
    server = _process(activity, exchange.server_pid)
    if exchange.received is None:
        return f"{client} sent to {server}, which never received the message"
    return f"{client} sent to {server}, which received the message and never replied"
