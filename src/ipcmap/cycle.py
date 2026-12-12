"""Finds Blocked Cycles: rings of threads each waiting on the next."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from ipcmap.activity import Activity, Exchange
from ipcmap.model import ThreadRef


@dataclass(frozen=True)
class Ring:
    members: tuple[Exchange, ...]
    """Each member's Client is waiting on the Client of the next, and the
    last on the first."""
    formed: int
    broken: int | None
    """When a member stopped waiting, or None if the ring outlived the Trace."""
    followers: tuple[ThreadRef, ...]
    """Threads outside the ring that are stuck waiting on it."""


def find_rings(activity: Activity, exchanges: Iterable[Exchange]) -> list[Ring]:
    ordered = sorted(exchanges, key=lambda x: x.sent)
    receivers = _receivers_by_process(activity)
    waiting: dict[ThreadRef, Exchange] = {}
    rings: list[Ring] = []
    seen: set[frozenset[ThreadRef]] = set()

    for exchange in ordered:
        now = exchange.sent
        for client in [c for c, x in waiting.items() if _is_over(x, now, activity.end)]:
            del waiting[client]
        waiting[exchange.client] = exchange

        path = _path_back_to(exchange.client, waiting, receivers, now)
        if path is None or frozenset(path) in seen:
            continue
        seen.add(frozenset(path))
        members = tuple(waiting[client] for client in path)
        ends = [x.closed_at(activity.end) for x in members]
        broken = min(ends) if min(ends) < activity.end else None
        rings.append(
            Ring(
                members=members,
                formed=now,
                broken=broken,
                followers=_followers(activity, ordered, set(path), receivers, now),
            )
        )
    return rings


def _is_over(exchange: Exchange, now: int, trace_end: int) -> bool:
    closed = exchange.closed_at(trace_end)
    return closed <= now and closed != trace_end


def _receivers_by_process(activity: Activity) -> dict[int, list[ThreadRef]]:
    by_process: dict[int, list[ThreadRef]] = defaultdict(list)
    for thread in sorted(activity.receivers, key=lambda r: (r.pid, r.tid)):
        by_process[thread.pid].append(thread)
    return by_process


def _waits_on(
    exchange: Exchange,
    waiting: dict[ThreadRef, Exchange],
    receivers: dict[int, list[ThreadRef]],
    now: int,
) -> list[ThreadRef]:
    """The threads this Client cannot proceed without, as things stand now."""
    was_received = exchange.received is not None and exchange.received <= now
    if was_received and exchange.receiver is not None:
        return [exchange.receiver]
    # Not received yet. That only lasts while every thread that could
    # receive it is itself stuck in an Exchange of its own.
    return [thread for thread in receivers[exchange.server_pid] if thread in waiting]


def _path_back_to(
    start: ThreadRef,
    waiting: dict[ThreadRef, Exchange],
    receivers: dict[int, list[ThreadRef]],
    now: int,
) -> list[ThreadRef] | None:
    """A chain of waiting threads leading from `start` back to itself."""
    stack: list[list[ThreadRef]] = [[start]]
    visited: set[ThreadRef] = set()
    while stack:
        path = stack.pop()
        for thread in _waits_on(waiting[path[-1]], waiting, receivers, now):
            if thread == start:
                return path
            if thread in waiting and thread not in visited:
                visited.add(thread)
                stack.append([*path, thread])
    return None


def _followers(
    activity: Activity,
    exchanges: list[Exchange],
    ring: set[ThreadRef],
    receivers: dict[int, list[ThreadRef]],
    at: int,
) -> tuple[ThreadRef, ...]:
    """Threads outside the ring whose wait led into it when it formed."""
    waiting = {
        x.client: x
        for x in exchanges
        if x.sent <= at and x.closed_at(activity.end) > at
    }
    stuck: list[ThreadRef] = []
    for client in waiting:
        if client in ring:
            continue
        frontier, visited = [client], {client}
        while frontier:
            thread = frontier.pop()
            if thread in ring:
                stuck.append(client)
                break
            if thread in waiting:
                for nxt in _waits_on(waiting[thread], waiting, receivers, at):
                    if nxt not in visited:
                        visited.add(nxt)
                        frontier.append(nxt)
    return tuple(sorted(stuck, key=lambda r: (r.pid, r.tid)))
