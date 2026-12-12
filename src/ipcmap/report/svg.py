"""Draws the Map as SVG from an Analysis and its layout."""

from __future__ import annotations

import math
from html import escape

from ipcmap.layout import (
    HEADER_HEIGHT,
    THREAD_ROW_HEIGHT,
    EdgeRoute,
    MapLayout,
    NodeBox,
)
from ipcmap.model import Analysis, Edge, FindingKind, Process, ThreadRef
from ipcmap.report.describe import (
    edge_kinds,
    kind_classes,
    kind_words,
    priority_words,
    thread_kinds,
    thread_label,
    thread_title,
    wait_words,
)

MIN_EDGE_WIDTH = 1.5
EXTRA_EDGE_WIDTH = 2.5
MAX_PROCESS_NAME = 20
MAX_THREAD_NAME = 22
ARROW_LENGTH = 10
ARROW_HALF_HEIGHT = 4
TEXT_INSET = 12.0
MARK_WIDTH = 4.0
COUNT_LIFT = 6.0


def render_map_svg(analysis: Analysis, layout: MapLayout) -> str:
    busiest = max((_weight(e) for e in analysis.edges), default=1)
    edges = "".join(
        _edge(analysis, route, index, busiest) for index, route in enumerate(layout.routes)
    )
    nodes = "".join(_node(analysis, analysis.process(box.pid), box) for box in layout.nodes)
    return (
        f'<svg class="map-svg" width="{layout.width:.0f}" height="{layout.height:.0f}" '
        f'viewBox="0 0 {layout.width:.0f} {layout.height:.0f}" role="group" '
        f'aria-label="Map of message passing between processes">'
        f"<defs>{_arrows()}</defs>{nodes}{edges}</svg>"
    )


def _arrows() -> str:
    tip = f"M0,0 L{ARROW_LENGTH},{ARROW_HALF_HEIGHT} L0,{2 * ARROW_HALF_HEIGHT} Z"
    variants = ["", *(kind.value for kind in FindingKind)]
    return "".join(
        f'<marker id="{_arrow_id(variant)}" markerUnits="userSpaceOnUse" '
        f'markerWidth="{ARROW_LENGTH}" markerHeight="{2 * ARROW_HALF_HEIGHT}" '
        f'refX="{ARROW_LENGTH}" refY="{ARROW_HALF_HEIGHT}" orient="auto">'
        f'<path class="arrow {variant}" d="{tip}"/></marker>'
        for variant in variants
    )


def _arrow_id(variant: str) -> str:
    return f"arrow-{variant}" if variant else "arrow"


def _shorten(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _node(analysis: Analysis, process: Process, box: NodeBox) -> str:
    count = len(process.threads)
    label = f"{process.name}, process {process.pid}, {count} thread{'s' * (count != 1)}"
    name = escape(_shorten(process.name, MAX_PROCESS_NAME))
    text_y = box.header_center_y + 4.5
    chevron_x = box.x + TEXT_INSET
    chevron_y = box.header_center_y
    chevron = f"M{chevron_x:.1f},{chevron_y - 3:.1f} l4,5 l4,-5"
    rect = f'x="{box.x:.1f}" y="{box.y:.1f}" width="{box.width:.1f}"'
    threads = "".join(_thread(analysis, process, box, index) for index in range(count))
    return (
        f'<g class="node" data-pid="{process.pid}" data-open="true">'
        f'<rect class="node-box box-expanded" {rect} height="{box.height:.1f}"/>'
        f'<rect class="node-box box-collapsed" {rect} height="{box.collapsed_height:.1f}"/>'
        f'<g class="node-header" role="button" tabindex="0" aria-expanded="true" '
        f'aria-label="{escape(label)}">'
        f"<title>{escape(process.name)}</title>"
        f'<rect class="node-header-bg" {rect} height="{HEADER_HEIGHT:.1f}"/>'
        f'<path class="chevron" d="{chevron}"/>'
        f'<text class="node-name" x="{box.x + TEXT_INSET + 16:.1f}" y="{text_y:.1f}">{name}</text>'
        f'<text class="node-pid" x="{box.x + box.width - TEXT_INSET:.1f}" y="{text_y:.1f}" '
        f'text-anchor="end">pid {process.pid}</text>'
        f"</g>"
        f'<g class="threads">{threads}</g>'
        f"</g>"
    )


def _thread(analysis: Analysis, process: Process, box: NodeBox, index: int) -> str:
    thread = process.threads[index]
    center = box.thread_center_y(thread.tid)
    kinds = thread_kinds(analysis, ThreadRef(process.pid, thread.tid))
    name = escape(_shorten(thread_title(thread), MAX_THREAD_NAME))
    priority = f"prio {priority_words(thread)}" if priority_words(thread) else ""
    rule = ""
    if index > 0:
        top = center - THREAD_ROW_HEIGHT / 2
        rule = (
            f'<line class="thread-rule" x1="{box.x + 1:.1f}" x2="{box.x + box.width - 1:.1f}" '
            f'y1="{top:.1f}" y2="{top:.1f}"/>'
        )
    return (
        f'<g class="thread {kind_classes(kinds)}">{rule}'
        f'<rect class="thread-mark" x="{box.x + 1:.1f}" y="{center - 9:.1f}" '
        f'width="{MARK_WIDTH}" height="18"/>'
        f'<text class="thread-name" x="{box.x + TEXT_INSET:.1f}" y="{center + 4:.1f}">{name}</text>'
        f'<text class="thread-priority" x="{box.x + box.width - TEXT_INSET:.1f}" '
        f'y="{center + 4:.1f}" text-anchor="end">{priority}</text>'
        f"</g>"
    )


def _weight(edge: Edge) -> int:
    """What an Edge's thickness shows: its Blocked Time, in microseconds."""
    return edge.blocked.total_us


def _edge_width(weight: int, busiest: int) -> float:
    if busiest <= 1 or weight <= 1:
        return MIN_EDGE_WIDTH
    return MIN_EDGE_WIDTH + EXTRA_EDGE_WIDTH * math.log(weight) / math.log(busiest)


def _edge(analysis: Analysis, route: EdgeRoute, index: int, busiest: int) -> str:
    edge = route.edge
    kinds = edge_kinds(analysis, edge)
    server = analysis.process(edge.server_pid)
    client = thread_label(analysis, edge.client)
    plural = "s" * (edge.message_count != 1)
    label = f"{client} sends to {server.name}: {edge.message_count} message{plural}"
    if edge.blocked.count:
        label += f", blocked {wait_words(edge.blocked)}"
    if edge.unanswered:
        label += f", {edge.unanswered} never answered"
    if kinds:
        label += f". Part of a finding: {kind_words(kinds)}"
    arrow = _arrow_id(kinds[0].value if kinds else "")
    width = _edge_width(_weight(edge), busiest)

    def variant(css: str, path: str, at: tuple[float, float]) -> str:
        return (
            f'<g class="{css}">'
            f'<path class="edge-hit" d="{path}"/>'
            f'<path class="edge-line" d="{path}" stroke-width="{width:.2f}" '
            f'marker-end="url(#{arrow})"/>'
            f'<text class="edge-count" x="{at[0]:.1f}" y="{at[1] - COUNT_LIFT:.1f}">'
            f"{edge.message_count}</text></g>"
        )

    return (
        f'<g class="edge {kind_classes(kinds)}" id="edge-{index}" tabindex="0" role="img" '
        f'aria-label="{escape(label)}" data-client-open="true" '
        f'data-client-pid="{edge.client.pid}" data-client="{escape(client)}" '
        f'data-server="{escape(server.name)}" data-server-pid="{server.pid}" '
        f'data-messages="{edge.message_count}" data-finding="{escape(kind_words(kinds))}" '
        f'data-blocked="{escape(wait_words(edge.blocked))}" '
        f'data-send-wait="{escape(wait_words(edge.send_wait))}" '
        f'data-reply-wait="{escape(wait_words(edge.reply_wait))}" '
        f'data-unanswered="{edge.unanswered}">'
        f"{variant('when-expanded', route.expanded_path, route.expanded_label)}"
        f"{variant('when-collapsed', route.collapsed_path, route.collapsed_label)}"
        f"</g>"
    )
