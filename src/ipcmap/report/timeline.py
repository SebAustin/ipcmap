"""Draws the evidence timeline of a Finding as SVG."""

from __future__ import annotations

from html import escape

from ipcmap.model import (
    STATE_ENDED,
    STATE_OTHER,
    STATE_READY,
    STATE_RECEIVE_BLOCKED,
    STATE_REPLY_BLOCKED,
    STATE_RUNNING,
    STATE_SEND_BLOCKED,
    Analysis,
    Finding,
    Timeline,
)
from ipcmap.report.describe import priority_words, thread_title
from ipcmap.units import format_duration

WIDTH = 920.0
LABEL_WIDTH = 292.0
MAX_LABEL = 30
RIGHT_MARGIN = 16.0
TOP = 10.0
ROW_HEIGHT = 22.0
ROW_GAP = 10.0
AXIS_HEIGHT = 30.0
MIN_SEGMENT_WIDTH = 0.8
TARGET_TICKS = 6
NICE_STEPS = (1, 2, 5)

STATE_WORDS = (
    (STATE_RUNNING, "Running"),
    (STATE_READY, "Ready, waiting for a CPU"),
    (STATE_SEND_BLOCKED, "Blocked: message not received yet"),
    (STATE_REPLY_BLOCKED, "Blocked: waiting for the reply"),
    (STATE_RECEIVE_BLOCKED, "Idle, waiting for a message"),
    (STATE_OTHER, "Waiting on something else"),
)
# Thin states sit on the row's baseline instead of filling it.
_THIN = frozenset({STATE_RECEIVE_BLOCKED, STATE_OTHER})


def render_timeline(analysis: Analysis, finding: Finding) -> str:
    timeline = finding.evidence
    if timeline is None or timeline.end_us <= timeline.start_us:
        return ""
    rows = len(timeline.rows)
    track_bottom = TOP + rows * ROW_HEIGHT + (rows - 1) * ROW_GAP
    height = track_bottom + AXIS_HEIGHT
    span = format_duration(timeline.end_us - timeline.start_us)
    label = (
        f"Timeline of {rows} thread{'s' * (rows != 1)} over {span}, starting "
        f"{format_duration(timeline.start_us)} into the Trace"
    )
    parts = [
        _highlights(timeline, finding, track_bottom),
        "".join(_row(analysis, timeline, index) for index in range(rows)),
        _axis(timeline, track_bottom),
    ]
    return (
        f'<figure class="evidence"><figcaption>{escape(label)}. '
        f"The shaded stretch is the {_shaded_word(finding)}.</figcaption>"
        f'<div class="evidence-frame"><svg class="timeline {finding.kind.value}" '
        f'viewBox="0 0 {WIDTH:.0f} {height:.0f}" width="{WIDTH:.0f}" height="{height:.0f}" '
        f'role="img" aria-label="{escape(label)}">{"".join(parts)}</svg></div>'
        f"{_legend()}</figure>"
    )


def _shaded_word(finding: Finding) -> str:
    return "Inversion" if finding.kind.value == "inversion" else "Blocked Cycle"


def _x(timeline: Timeline, time_us: float) -> float:
    track = WIDTH - LABEL_WIDTH - RIGHT_MARGIN
    share = (time_us - timeline.start_us) / (timeline.end_us - timeline.start_us)
    return LABEL_WIDTH + track * share


def _highlights(timeline: Timeline, finding: Finding, bottom: float) -> str:
    return "".join(
        f'<rect class="highlight" x="{_x(timeline, start):.2f}" y="{TOP - 6:.1f}" '
        f'width="{max(_x(timeline, end) - _x(timeline, start), MIN_SEGMENT_WIDTH):.2f}" '
        f'height="{bottom - TOP + 12:.1f}"/>'
        for start, end in timeline.highlights
    )


def _row(analysis: Analysis, timeline: Timeline, index: int) -> str:
    row = timeline.rows[index]
    top = TOP + index * (ROW_HEIGHT + ROW_GAP)
    process = analysis.process(row.thread.pid)
    thread = analysis.thread(row.thread)
    priority = f" · prio {priority_words(thread)}" if priority_words(thread) else ""
    title = f"{process.name} / {thread_title(thread)}"
    if len(title) > MAX_LABEL:
        title = title[: MAX_LABEL - 1] + "…"
    segments = "".join(
        _segment(timeline, segment.start_us, segment.end_us, segment.state, top)
        for segment in row.segments
        if segment.state != STATE_ENDED
    )
    return (
        f'<text class="row-label" x="0" y="{top + ROW_HEIGHT / 2 + 4:.1f}">'
        f'{escape(title)}<tspan class="row-priority">{escape(priority)}</tspan></text>'
        f'<line class="row-base" x1="{LABEL_WIDTH:.1f}" x2="{WIDTH - RIGHT_MARGIN:.1f}" '
        f'y1="{top + ROW_HEIGHT:.1f}" y2="{top + ROW_HEIGHT:.1f}"/>{segments}'
    )


def _segment(timeline: Timeline, start: int, end: int, state: str, top: float) -> str:
    x = _x(timeline, start)
    width = max(_x(timeline, end) - x, MIN_SEGMENT_WIDTH)
    height = 4.0 if state in _THIN else ROW_HEIGHT
    y = top + ROW_HEIGHT - height
    return (
        f'<rect class="seg {state}" x="{x:.2f}" y="{y:.1f}" '
        f'width="{width:.2f}" height="{height:.1f}"/>'
    )


def _tick_step(span_us: int) -> int:
    """A round step that puts about TARGET_TICKS ticks across the span."""
    rough = span_us / TARGET_TICKS
    magnitude = 1
    while magnitude * 10 <= rough:
        magnitude *= 10
    for nice in NICE_STEPS:
        if nice * magnitude >= rough:
            return nice * magnitude
    return 10 * magnitude


def _axis(timeline: Timeline, bottom: float) -> str:
    span = timeline.end_us - timeline.start_us
    step = _tick_step(span)
    ticks = []
    for offset in range(0, span + 1, step):
        x = _x(timeline, timeline.start_us + offset)
        ticks.append(
            f'<line class="tick" x1="{x:.2f}" x2="{x:.2f}" y1="{TOP - 6:.1f}" '
            f'y2="{bottom + 6:.1f}"/>'
            f'<text class="tick-label" x="{x:.2f}" y="{bottom + 22:.1f}">'
            f"+{escape(format_duration(offset))}</text>"
        )
    return "".join(ticks)


def _legend() -> str:
    items = "".join(
        f'<li><span class="key {state}"></span>{escape(words)}</li>' for state, words in STATE_WORDS
    )
    return f'<ul class="evidence-legend">{items}</ul>'
