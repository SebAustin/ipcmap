"""The plain-text summary of an Analysis, printed in the terminal."""

from __future__ import annotations

from ipcmap.model import Analysis
from ipcmap.report.describe import KIND_LABELS, thread_title
from ipcmap.units import format_duration

BUSIEST_EDGES_SHOWN = 10


def render_summary(analysis: Analysis) -> str:
    lines = [_headline(analysis), _tally(analysis)]
    if not analysis.is_complete:
        lines.append(
            "  Warning: this Trace is incomplete. It was cut short or events were "
            "dropped during Capture, so activity may be missing."
        )
    if analysis.only:
        lines.append(f"  Showing only edges between: {', '.join(analysis.only)}")
    lines.append(_findings(analysis))
    lines.extend(_busiest_edges(analysis))
    return "\n".join(lines) + "\n"


def _headline(analysis: Analysis) -> str:
    if analysis.duration_seconds is None:
        return f"ipcmap: {analysis.trace_name}"
    return f"ipcmap: {analysis.trace_name} ({analysis.duration_seconds:.1f} s recorded)"


def _plural(count: int, noun: str) -> str:
    suffix = "" if count == 1 else ("es" if noun.endswith("s") else "s")
    return f"{count} {noun}{suffix}"


def _tally(analysis: Analysis) -> str:
    return "  " + ", ".join(
        (
            _plural(len(analysis.processes), "process"),
            _plural(len(analysis.edges), "edge"),
            _plural(analysis.message_count, "message"),
        )
    )


def _findings(analysis: Analysis) -> str:
    if not analysis.findings:
        return "  Findings: none"
    lines = [f"  Findings: {len(analysis.findings)}"]
    for finding in analysis.findings:
        lines.append(f"    [{KIND_LABELS[finding.kind]}] {finding.summary}")
        lines.extend(f"        {name}: {value}" for name, value in finding.facts)
    return "\n".join(lines)


def _busiest_edges(analysis: Analysis) -> list[str]:
    if not analysis.edges:
        return ["", "  No messages were sent in this Trace."]
    busiest = sorted(analysis.edges, key=lambda edge: -edge.message_count)
    rows = [
        (
            f"{analysis.process(edge.client.pid).name} / "
            f"{thread_title(analysis.thread(edge.client))} -> "
            f"{analysis.process(edge.server_pid).name}",
            edge.message_count,
            format_duration(edge.blocked.worst_us) if edge.blocked.count else "-",
        )
        for edge in busiest[:BUSIEST_EDGES_SHOWN]
    ]
    width = max(len(label) for label, _, _ in rows)
    lines = [
        "",
        f"  Busiest edges (of {len(analysis.edges)})",
        f"    {'':<{width}}  {'msgs':>7}  {'worst wait':>10}",
    ]
    lines.extend(
        f"    {label:<{width}}  {count:>7}  {worst:>10}" for label, count, worst in rows
    )
    return lines
