"""Assembles the Report: one self-contained HTML document."""

from __future__ import annotations

from html import escape
from pathlib import Path

from ipcmap import __version__
from ipcmap.layout import layout_map
from ipcmap.model import Analysis, Finding
from ipcmap.report.assets import SCRIPT, STYLE
from ipcmap.report.describe import (
    KIND_LABELS,
    edge_kinds,
    kind_classes,
    kind_words,
    thread_label,
)
from ipcmap.report.svg import render_map_svg


def render_report(analysis: Analysis) -> str:
    title = escape(f"ipcmap report: {analysis.trace_name}")
    body = (
        _masthead(analysis)
        + _findings(analysis)
        + _map(analysis)
        + _edge_table(analysis)
        + _footer()
    )
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{title}</title><style>{STYLE}</style></head>"
        f'<body><div class="page">{body}</div><script>{SCRIPT}</script></body></html>\n'
    )


def write_report(analysis: Analysis, path: Path) -> None:
    path.write_text(render_report(analysis), encoding="utf-8")


def _masthead(analysis: Analysis) -> str:
    finding_count = len(analysis.findings)
    tally = [
        ("Processes", len(analysis.processes), ""),
        ("Edges", len(analysis.edges), ""),
        ("Messages", analysis.message_count, ""),
        ("Findings", finding_count, "has-findings" if finding_count else ""),
    ]
    cells = "".join(
        f'<div class="{css}"><dt>{name}</dt><dd>{value}</dd></div>'
        for name, value, css in tally
    )
    duration = ""
    if analysis.duration_seconds is not None:
        duration = f" · {analysis.duration_seconds:.1f} s recorded"
    notice = ""
    if not analysis.is_complete:
        notice = (
            '<p class="notice" role="status"><strong>This Trace is incomplete.</strong> '
            "It was cut short or events were dropped during Capture, so the Map and "
            "the Findings may be missing activity.</p>"
        )
    if analysis.only:
        notice += (
            '<p class="notice">This Map shows only the Edges between: '
            f"{escape(', '.join(analysis.only))}. Other processes in the Trace "
            "are left out.</p>"
        )
    return (
        '<header><div class="masthead"><div>'
        f"<h1>ipcmap <span>/ report{escape(duration)}</span></h1>"
        f'<p class="trace-name">{escape(analysis.trace_name)}</p></div>'
        f'<dl class="tally">{cells}</dl></div>{notice}</header><main>'
    )


def _findings(analysis: Analysis) -> str:
    if not analysis.findings:
        content = (
            '<p class="no-findings"><strong>No findings.</strong> '
            "No Inversion and no Blocked Cycle were detected in this Trace.</p>"
        )
    else:
        items = "".join(_finding(analysis, finding) for finding in analysis.findings)
        content = f'<ol class="findings">{items}</ol>'
    return f'<section aria-labelledby="findings-heading"><h2 id="findings-heading">Findings</h2>{content}</section>'


def _finding(analysis: Analysis, finding: Finding) -> str:
    threads = "".join(
        f"<li>{escape(thread_label(analysis, ref))}</li>" for ref in finding.threads
    )
    return (
        f'<li class="finding {finding.kind.value}">'
        f'<div class="finding-kind">{KIND_LABELS[finding.kind]}</div>'
        f"<div><p>{escape(finding.summary)}</p>"
        f'<ul class="finding-threads">{threads}</ul></div></li>'
    )


def _map(analysis: Analysis) -> str:
    svg = render_map_svg(analysis, layout_map(analysis))
    return (
        '<section aria-labelledby="map-heading"><h2 id="map-heading">Map</h2>'
        '<div class="map-toolbar">'
        '<button type="button" id="expand-all">Expand all</button>'
        '<button type="button" id="collapse-all">Collapse all</button></div>'
        '<div class="map-layout"><div>'
        f'<div class="map-frame" tabindex="0" role="region" aria-label="Map, scrollable">{svg}</div>'
        '<ul class="legend">'
        '<li><span class="swatch"></span>Edge, thicker with more messages</li>'
        '<li><span class="swatch inversion"></span>Inversion</li>'
        '<li><span class="swatch blocked-cycle"></span>Blocked Cycle</li></ul></div>'
        '<aside class="inspector" data-empty="true" aria-live="polite">'
        "<h3>Edge</h3>"
        '<p class="hint">Point at an Edge, or move to it with the Tab key, to see its details.</p>'
        '<dl><dt>Client</dt><dd id="inspect-client"></dd>'
        '<dt>Server</dt><dd id="inspect-server"></dd>'
        '<dt>Messages</dt><dd id="inspect-messages"></dd>'
        '<dt>Finding</dt><dd id="inspect-finding"></dd></dl>'
        "</aside></div></section>"
    )


def _edge_table(analysis: Analysis) -> str:
    rows = []
    for index, edge in enumerate(analysis.edges):
        kinds = edge_kinds(analysis, edge)
        server = analysis.process(edge.server_pid)
        rows.append(
            f'<tr data-edge="edge-{index}">'
            f"<td>{escape(thread_label(analysis, edge.client))}</td>"
            f"<td>{escape(server.name)} (pid {server.pid})</td>"
            f'<td class="number">{edge.message_count}</td>'
            f'<td class="row-kind {kind_classes(kinds)}">{escape(kind_words(kinds)) or "–"}</td>'
            "</tr>"
        )
    body = "".join(rows) or '<tr><td colspan="4">No messages were sent in this Trace.</td></tr>'
    return (
        '<section aria-labelledby="edges-heading"><h2 id="edges-heading">Edges</h2>'
        '<div class="table-frame"><table><thead><tr>'
        '<th scope="col">Client</th><th scope="col">Server</th>'
        '<th scope="col" class="number">Messages</th><th scope="col">Finding</th>'
        f"</tr></thead><tbody>{body}</tbody></table></div></section>"
    )


def _footer() -> str:
    return f"</main><footer>Generated by ipcmap {escape(__version__)}.</footer>"
