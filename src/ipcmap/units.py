"""How durations are written for people."""

from __future__ import annotations

_US_PER_MS = 1_000
_US_PER_S = 1_000_000


def format_duration(microseconds: int) -> str:
    """For example: 812 µs, 33.7 ms, 1.02 s."""
    if microseconds < _US_PER_MS:
        return f"{microseconds} µs"
    if microseconds < _US_PER_S:
        return f"{microseconds / _US_PER_MS:.1f} ms"
    return f"{microseconds / _US_PER_S:.2f} s"
