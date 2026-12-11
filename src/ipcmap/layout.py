"""Where everything on the Map is drawn.

Processes are placed in columns: a Client sits left of the Servers it sends
to. Space for a process's threads is always reserved, so collapsing a process
moves nothing else. Each Edge gets two routes, one for each state of its
Client process.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from ipcmap.model import Analysis, Edge, Process

NODE_WIDTH = 240.0
HEADER_HEIGHT = 36.0
THREAD_ROW_HEIGHT = 24.0
NODE_BOTTOM_PADDING = 8.0
COLUMN_GAP = 176.0
ROW_GAP = 32.0
MARGIN = 32.0
SELF_LOOP_REACH = 56.0
MIN_CURVE_REACH = 48.0
BACK_LINK_BOW = 36.0
COLLAPSED_SELF_LOOP_OFFSET = 9.0

Point = tuple[float, float]
Link = tuple[int, int]


@dataclass(frozen=True)
class NodeBox:
    pid: int
    x: float
    y: float
    width: float
    height: float
    collapsed_height: float
    thread_centers: tuple[tuple[int, float], ...]

    @property
    def header_center_y(self) -> float:
        return self.y + HEADER_HEIGHT / 2

    def thread_center_y(self, tid: int) -> float:
        for candidate, center in self.thread_centers:
            if candidate == tid:
                return center
        raise KeyError(tid)


@dataclass(frozen=True)
class EdgeRoute:
    edge: Edge
    expanded_path: str
    collapsed_path: str
    expanded_label: Point
    collapsed_label: Point


@dataclass(frozen=True)
class MapLayout:
    width: float
    height: float
    nodes: tuple[NodeBox, ...]
    routes: tuple[EdgeRoute, ...]

    def node(self, pid: int) -> NodeBox:
        for node in self.nodes:
            if node.pid == pid:
                return node
        raise KeyError(pid)


def layout_map(analysis: Analysis) -> MapLayout:
    if not analysis.processes:
        return MapLayout(2 * MARGIN, 2 * MARGIN, (), ())

    pids = sorted(process.pid for process in analysis.processes)
    links = {
        (edge.client.pid, edge.server_pid)
        for edge in analysis.edges
        if edge.client.pid != edge.server_pid
    }
    ranks = _assign_ranks(pids, links)
    columns = _order_columns(pids, links, ranks)
    nodes = _place_nodes(analysis, columns)
    boxes = {node.pid: node for node in nodes}
    routes = tuple(_route(edge, boxes) for edge in analysis.edges)

    has_self_loop = any(e.client.pid == e.server_pid for e in analysis.edges)
    right_edge = max(node.x + node.width for node in nodes)
    width = right_edge + MARGIN + (SELF_LOOP_REACH if has_self_loop else 0.0)
    height = max(node.y + node.height for node in nodes) + MARGIN
    return MapLayout(width, height, nodes, routes)


def _node_height(process: Process) -> float:
    if not process.threads:
        return HEADER_HEIGHT
    rows = len(process.threads) * THREAD_ROW_HEIGHT
    return HEADER_HEIGHT + rows + NODE_BOTTOM_PADDING


def _assign_ranks(pids: list[int], links: set[Link]) -> dict[int, int]:
    """Column number per process: a Server is right of every Client it serves."""
    forward = links - _back_links(pids, links)
    successors: dict[int, list[int]] = defaultdict(list)
    waiting = {pid: 0 for pid in pids}
    for client, server in sorted(forward):
        successors[client].append(server)
        waiting[server] += 1

    ranks = {pid: 0 for pid in pids}
    ready = [pid for pid in pids if waiting[pid] == 0]
    while ready:
        pid = ready.pop(0)
        for server in successors[pid]:
            ranks[server] = max(ranks[server], ranks[pid] + 1)
            waiting[server] -= 1
            if waiting[server] == 0:
                ready.append(server)
    return ranks


def _back_links(pids: list[int], links: set[Link]) -> set[Link]:
    """Links that close a ring. Setting them aside leaves no rings."""
    successors: dict[int, list[int]] = defaultdict(list)
    for client, server in sorted(links):
        successors[client].append(server)

    back: set[Link] = set()
    finished: set[int] = set()
    on_path: set[int] = set()

    for root in pids:
        if root in finished:
            continue
        on_path.add(root)
        stack = [(root, iter(successors[root]))]
        while stack:
            pid, remaining = stack[-1]
            server = next(remaining, None)
            if server is None:
                stack.pop()
                on_path.discard(pid)
                finished.add(pid)
            elif server in on_path:
                back.add((pid, server))
            elif server not in finished:
                on_path.add(server)
                stack.append((server, iter(successors[server])))
    return back


def _order_columns(
    pids: list[int], links: set[Link], ranks: dict[int, int]
) -> list[list[int]]:
    """Processes per column, each ordered to sit near what it talks to."""
    columns: list[list[int]] = [[] for _ in range(max(ranks.values()) + 1)]
    for pid in pids:
        columns[ranks[pid]].append(pid)

    neighbours: dict[int, list[int]] = defaultdict(list)
    for client, server in links:
        neighbours[server].append(client)
        neighbours[client].append(server)

    row: dict[int, int] = {pid: i for i, pid in enumerate(columns[0])}
    ordered = [columns[0]]
    for column in columns[1:]:

        def weight(pid: int) -> tuple[float, int]:
            placed = [row[n] for n in neighbours[pid] if n in row]
            return (sum(placed) / len(placed) if placed else 0.0, pid)

        column = sorted(column, key=weight)
        row.update({pid: i for i, pid in enumerate(column)})
        ordered.append(column)
    return ordered


def _place_nodes(analysis: Analysis, columns: list[list[int]]) -> tuple[NodeBox, ...]:
    heights = {p.pid: _node_height(p) for p in analysis.processes}

    def column_height(column: list[int]) -> float:
        return sum(heights[pid] for pid in column) + ROW_GAP * (len(column) - 1)

    tallest = max(column_height(column) for column in columns)
    nodes: list[NodeBox] = []
    for rank, column in enumerate(columns):
        x = MARGIN + rank * (NODE_WIDTH + COLUMN_GAP)
        y = MARGIN + (tallest - column_height(column)) / 2
        for pid in column:
            process = analysis.process(pid)
            centers = tuple(
                (thread.tid, y + HEADER_HEIGHT + (i + 0.5) * THREAD_ROW_HEIGHT)
                for i, thread in enumerate(process.threads)
            )
            nodes.append(
                NodeBox(pid, x, y, NODE_WIDTH, heights[pid], HEADER_HEIGHT, centers)
            )
            y += heights[pid] + ROW_GAP
    return tuple(nodes)


def _route(edge: Edge, boxes: dict[int, NodeBox]) -> EdgeRoute:
    client = boxes[edge.client.pid]
    server = boxes[edge.server_pid]
    thread_y = client.thread_center_y(edge.client.tid)

    if client.pid == server.pid:
        offset = COLLAPSED_SELF_LOOP_OFFSET
        expanded = _self_loop(client, thread_y, client.header_center_y)
        collapsed = _self_loop(
            client, client.header_center_y + offset, client.header_center_y - offset
        )
    else:
        expanded = _curve(client, thread_y, server)
        collapsed = _curve(client, client.header_center_y, server)

    return EdgeRoute(
        edge=edge,
        expanded_path=_path(expanded),
        collapsed_path=_path(collapsed),
        expanded_label=_midpoint(expanded),
        collapsed_label=_midpoint(collapsed),
    )


Bezier = tuple[Point, Point, Point, Point]


def _curve(client: NodeBox, client_y: float, server: NodeBox) -> Bezier:
    server_y = server.header_center_y
    if server.x > client.x:
        start_x, end_x = client.x + client.width, server.x
        reach = max(MIN_CURVE_REACH, (end_x - start_x) / 2)
        return (
            (start_x, client_y),
            (start_x + reach, client_y),
            (end_x - reach, server_y),
            (end_x, server_y),
        )
    # The Server is in an earlier column: run back, bowed so the curve does
    # not lie on top of a forward Edge between the same two processes.
    start_x, end_x = client.x, server.x + server.width
    reach = max(MIN_CURVE_REACH, (start_x - end_x) / 2)
    return (
        (start_x, client_y),
        (start_x - reach, client_y + BACK_LINK_BOW),
        (end_x + reach, server_y + BACK_LINK_BOW),
        (end_x, server_y),
    )


def _self_loop(node: NodeBox, start_y: float, end_y: float) -> Bezier:
    x = node.x + node.width
    return (
        (x, start_y),
        (x + SELF_LOOP_REACH, start_y),
        (x + SELF_LOOP_REACH, end_y),
        (x, end_y),
    )


def _path(curve: Bezier) -> str:
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = curve
    return (
        f"M{x0:.1f},{y0:.1f} "
        f"C{x1:.1f},{y1:.1f} {x2:.1f},{y2:.1f} {x3:.1f},{y3:.1f}"
    )


def _midpoint(curve: Bezier) -> Point:
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = curve
    return (
        (x0 + 3 * x1 + 3 * x2 + x3) / 8,
        (y0 + 3 * y1 + 3 * y2 + y3) / 8,
    )
