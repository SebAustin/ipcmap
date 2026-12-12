"""The Report's inline stylesheet and script.

Both are static text. Nothing from a Trace is ever placed in them, so they
cannot carry content from the Target into executable context.
"""

STYLE = """
:root {
  color-scheme: light;
  --paper: #f3f1ea;
  --panel: #fbfaf6;
  --ink: #15171c;
  --muted: #595f6b;
  --rule: #cdc8ba;
  --grid: #e4e0d4;
  --edge: #3b4252;
  --inversion: #b4380a;
  --inversion-wash: #fbe7dc;
  --cycle: #1b47c9;
  --cycle-wash: #e2eafd;
  --focus: #0b6b63;
  --font-mono: ui-monospace, "SF Mono", "Cascadia Mono", Menlo, Consolas, monospace;
  --font-sans: "Avenir Next", "Segoe UI", system-ui, sans-serif;
  --space-1: 4px;
  --space-2: 8px;
  --space-3: 16px;
  --space-4: 24px;
  --space-5: 40px;
  --space-6: 64px;
  --duration-fast: 120ms;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--paper);
  color: var(--ink);
  font: 15px/1.5 var(--font-sans);
}
.page {
  max-width: 1480px; margin: 0 auto;
  padding: 0 clamp(var(--space-3), 3vw, var(--space-4)) var(--space-6);
}
h1, h2, h3 { margin: 0; font-family: var(--font-mono); font-weight: 600; }
h2 {
  font-size: 12px;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  padding-bottom: var(--space-2);
  border-bottom: 2px solid var(--ink);
  margin-bottom: var(--space-3);
}
section { margin-top: var(--space-5); }
.mono { font-family: var(--font-mono); }

/* Masthead: the tool name is small, the numbers are large. */
.masthead {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: var(--space-4);
  align-items: end;
  padding: var(--space-5) 0 var(--space-3);
  border-bottom: 1px solid var(--rule);
}
.masthead h1 { font-size: 13px; letter-spacing: 0.14em; text-transform: uppercase; }
.masthead h1 span { color: var(--muted); font-weight: 400; }
.trace-name {
  font: 600 clamp(22px, 1rem + 1.6vw, 34px)/1.15 var(--font-mono);
  margin-top: var(--space-2);
  overflow-wrap: anywhere;
}
.tally { display: flex; gap: var(--space-4); margin: 0; }
.tally div { text-align: right; }
.tally dt {
  font: 11px var(--font-mono);
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--muted);
}
.tally dd { margin: 0; font: 600 28px/1.1 var(--font-mono); }
.tally .has-findings dd { color: var(--inversion); }

.notice {
  margin-top: var(--space-3);
  padding: var(--space-2) var(--space-3);
  border-left: 4px solid var(--ink);
  background: var(--panel);
}

/* Findings */
.findings { display: grid; gap: var(--space-3); padding: 0; margin: 0; list-style: none; }
.finding {
  display: grid;
  grid-template-columns: 148px minmax(0, 1fr);
  gap: var(--space-3);
  padding: var(--space-3);
  background: var(--panel);
  border: 1px solid var(--rule);
  border-left-width: 6px;
}
.finding.inversion { border-left-color: var(--inversion); }
.finding.blocked-cycle { border-left-color: var(--cycle); }
.finding-kind {
  font: 600 12px var(--font-mono);
  letter-spacing: 0.08em;
  text-transform: uppercase;
}
.finding.inversion .finding-kind { color: var(--inversion); }
.finding.blocked-cycle .finding-kind { color: var(--cycle); }
.finding-body { min-width: 0; }
.finding-summary { margin: 0 0 var(--space-3); font-size: 17px; line-height: 1.4; }
.finding-facts {
  display: grid; grid-template-columns: max-content minmax(0, 1fr);
  gap: var(--space-1) var(--space-3); margin: 0 0 var(--space-3);
}
.finding-facts dt {
  font: 11px var(--font-mono); letter-spacing: 0.08em; text-transform: uppercase;
  color: var(--muted); padding-top: 4px;
}
.finding-facts dd { margin: 0; }

/* Evidence timeline */
.evidence { margin: var(--space-3) 0 0; }
.evidence figcaption { font-size: 13px; color: var(--muted); margin-bottom: var(--space-2); }
.evidence-frame { overflow-x: auto; border: 1px solid var(--rule); background: var(--paper); padding: var(--space-2) var(--space-3); }
.timeline { display: block; font-family: var(--font-mono); width: 100%; height: auto; min-width: 640px; }
.row-label { font-size: 12px; fill: var(--ink); }
.row-priority { fill: var(--muted); }
.row-base { stroke: var(--rule); }
.tick { stroke: var(--grid); }
.tick-label { font-size: 10px; fill: var(--muted); text-anchor: middle; }
.seg.running { fill: var(--ink); }
.seg.ready { fill: #9aa0ad; }
.seg.reply { fill: var(--panel); stroke: var(--ink); stroke-width: 1; }
.seg.send { fill: var(--panel); stroke: var(--ink); stroke-width: 1; stroke-dasharray: 3 2; }
.seg.receive { fill: var(--rule); }
.seg.other { fill: #b9bcc4; }
.timeline.inversion .highlight { fill: var(--inversion-wash); stroke: var(--inversion); stroke-width: 0.5; }
.timeline.blocked-cycle .highlight { fill: var(--cycle-wash); stroke: var(--cycle); stroke-width: 0.5; }
.evidence-legend {
  display: flex; flex-wrap: wrap; gap: var(--space-1) var(--space-3);
  margin: var(--space-2) 0 0; padding: 0; list-style: none;
  font: 11px var(--font-mono); color: var(--muted);
}
.evidence-legend li { display: flex; align-items: center; gap: var(--space-2); }
.key { width: 18px; height: 10px; display: inline-block; }
.key.running { background: var(--ink); }
.key.ready { background: #9aa0ad; }
.key.reply { background: var(--panel); border: 1px solid var(--ink); }
.key.send { background: var(--panel); border: 1px dashed var(--ink); }
.key.receive { background: var(--rule); height: 3px; }
.key.other { background: #b9bcc4; height: 3px; }
.section-note { margin: 0 0 var(--space-3); color: var(--muted); max-width: 78ch; font-size: 14px; }
.finding-threads {
  display: flex; flex-wrap: wrap; gap: var(--space-2);
  margin: 0; padding: 0; list-style: none;
}
.finding-threads li {
  font: 12px var(--font-mono);
  padding: 2px var(--space-2);
  border: 1px solid var(--rule);
  background: var(--paper);
}
.no-findings { font-size: 17px; margin: 0; }
.no-findings strong { font-family: var(--font-mono); }

/* Map */
.map-layout { display: grid; gap: var(--space-3); grid-template-columns: minmax(0, 1fr); }
.map-toolbar { display: flex; gap: var(--space-2); margin-bottom: var(--space-2); }
button {
  font: 12px var(--font-mono);
  color: var(--ink);
  background: var(--panel);
  border: 1px solid var(--ink);
  padding: var(--space-1) var(--space-3);
  cursor: pointer;
  transition: background var(--duration-fast), color var(--duration-fast);
}
button:hover { background: var(--ink); color: var(--paper); }
button:active { transform: translateY(1px); }
button:focus-visible { outline: 3px solid var(--focus); outline-offset: 2px; }
.map-frame {
  overflow: auto;
  border: 1px solid var(--ink);
  background-color: var(--panel);
  background-image:
    linear-gradient(var(--grid) 1px, transparent 1px),
    linear-gradient(90deg, var(--grid) 1px, transparent 1px);
  background-size: 24px 24px;
  box-shadow: 6px 6px 0 var(--rule);
}
.map-svg { display: block; font-family: var(--font-mono); }
.node-box { fill: var(--panel); stroke: var(--ink); stroke-width: 1.5; }
.node-header-bg { fill: var(--ink); }
.node-header { cursor: pointer; outline: none; }
.node-header:hover .node-header-bg { fill: #2c303a; }
.node-header:focus-visible .node-header-bg { stroke: var(--focus); stroke-width: 4; }
.node-name { fill: var(--paper); font-size: 13px; font-weight: 600; }
.node-pid { fill: #b9bcc4; font-size: 11px; }
.chevron {
  fill: none; stroke: var(--paper); stroke-width: 1.8;
  transition: transform var(--duration-fast);
  transform-box: fill-box; transform-origin: center;
}
.node[data-open="false"] .chevron { transform: rotate(-90deg); }
.node[data-open="false"] .threads,
.node[data-open="false"] .box-expanded,
.node[data-open="true"] .box-collapsed { display: none; }
.thread-name { fill: var(--ink); font-size: 12px; }
.thread-priority { fill: var(--muted); font-size: 11px; }
.thread-rule { stroke: var(--grid); }
.thread-mark { fill: none; }
.thread.inversion .thread-mark { fill: var(--inversion); }
.thread.blocked-cycle .thread-mark { fill: var(--cycle); }
.thread.inversion.blocked-cycle .thread-mark { fill: var(--ink); }

.edge { outline: none; cursor: default; }
.edge-line { fill: none; stroke: var(--edge); transition: stroke-width var(--duration-fast); }
.edge-hit { fill: none; stroke: transparent; stroke-width: 16; }
.edge-count {
  font-size: 11px; fill: var(--ink); text-anchor: middle;
  paint-order: stroke; stroke: var(--panel); stroke-width: 5; stroke-linejoin: round;
}
.edge.inversion .edge-line { stroke: var(--inversion); }
.edge.blocked-cycle .edge-line { stroke: var(--cycle); stroke-dasharray: 7 4; }
.edge.inversion .edge-count { fill: var(--inversion); }
.edge.blocked-cycle .edge-count { fill: var(--cycle); }
.edge[data-client-open="true"] .when-collapsed,
.edge[data-client-open="false"] .when-expanded { display: none; }
.edge:hover .edge-line,
.edge:focus-visible .edge-line,
.edge.is-active .edge-line { stroke-width: 5; }
.edge:focus-visible .edge-count { stroke: var(--focus); }
.map-svg.has-active .edge:not(.is-active) { opacity: 0.25; }
.arrow { fill: var(--edge); }
.arrow.inversion { fill: var(--inversion); }
.arrow.blocked-cycle { fill: var(--cycle); }

.legend {
  display: flex; flex-wrap: wrap; gap: var(--space-3);
  margin: var(--space-2) 0 0; padding: 0; list-style: none;
  font: 12px var(--font-mono); color: var(--muted);
}
.legend li { display: flex; align-items: center; gap: var(--space-2); }
.swatch { width: 28px; height: 0; border-top: 3px solid var(--edge); }
.swatch.inversion { border-top-color: var(--inversion); }
.swatch.blocked-cycle { border-top: 3px dashed var(--cycle); }

.inspector {
  align-self: start;
  background: var(--ink);
  color: var(--paper);
  padding: var(--space-3);
  min-height: 168px;
}
.inspector h3 {
  font-size: 11px; letter-spacing: 0.14em; text-transform: uppercase;
  color: #b9bcc4; margin-bottom: var(--space-2);
}
.inspector dl {
  display: grid; grid-template-columns: 84px minmax(0, 1fr);
  gap: var(--space-1) var(--space-2); margin: 0;
}
.inspector dt { font: 11px var(--font-mono); color: #b9bcc4; padding-top: 3px; }
.inspector dd { margin: 0; font: 14px var(--font-mono); overflow-wrap: anywhere; }
.inspector .hint { margin: 0; color: #b9bcc4; }
.inspector[data-empty="true"] dl,
.inspector[data-empty="false"] .hint { display: none; }

/* Edge table */
.table-frame { overflow-x: auto; border: 1px solid var(--rule); background: var(--panel); }
table { width: 100%; border-collapse: collapse; font: 13px var(--font-mono); }
th, td { text-align: left; padding: var(--space-2) var(--space-3); white-space: nowrap; }
th {
  font-size: 11px; letter-spacing: 0.1em; text-transform: uppercase;
  color: var(--muted); border-bottom: 1px solid var(--ink);
}
td { border-bottom: 1px solid var(--grid); }
tbody tr:last-child td { border-bottom: 0; }
tbody tr:hover, tbody tr:focus-within { background: var(--paper); }
td.number, th.number { text-align: right; }
.row-kind { font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em; }
.row-kind.inversion { color: var(--inversion); }
.row-kind.blocked-cycle { color: var(--cycle); }

footer {
  margin-top: var(--space-6); padding-top: var(--space-3);
  border-top: 1px solid var(--rule);
  font: 12px var(--font-mono); color: var(--muted);
}

@media (min-width: 1100px) {
  .map-layout { grid-template-columns: minmax(0, 1fr) 280px; }
  .inspector { position: sticky; top: var(--space-3); }
}
@media (max-width: 720px) {
  .masthead { grid-template-columns: minmax(0, 1fr); }
  .tally { justify-content: space-between; flex-wrap: wrap; gap: var(--space-3); }
  .tally div { text-align: left; }
  .finding { grid-template-columns: minmax(0, 1fr); gap: var(--space-2); }
}
@media (prefers-reduced-motion: reduce) {
  * { transition: none !important; }
}
"""

SCRIPT = """
(function () {
  'use strict';
  var svg = document.querySelector('.map-svg');
  if (!svg) { return; }
  var inspector = document.querySelector('.inspector');
  var fields = {
    client: document.getElementById('inspect-client'),
    server: document.getElementById('inspect-server'),
    messages: document.getElementById('inspect-messages'),
    blocked: document.getElementById('inspect-blocked'),
    sendWait: document.getElementById('inspect-send-wait'),
    replyWait: document.getElementById('inspect-reply-wait'),
    unanswered: document.getElementById('inspect-unanswered'),
    finding: document.getElementById('inspect-finding')
  };
  var edges = Array.prototype.slice.call(svg.querySelectorAll('.edge'));
  var nodes = Array.prototype.slice.call(svg.querySelectorAll('.node'));

  function setOpen(node, open) {
    var value = open ? 'true' : 'false';
    node.dataset.open = value;
    node.querySelector('.node-header').setAttribute('aria-expanded', value);
    edges.forEach(function (edge) {
      if (edge.dataset.clientPid === node.dataset.pid) {
        edge.dataset.clientOpen = value;
      }
    });
  }

  function toggle(node) { setOpen(node, node.dataset.open !== 'true'); }

  nodes.forEach(function (node) {
    var header = node.querySelector('.node-header');
    header.addEventListener('click', function () { toggle(node); });
    header.addEventListener('keydown', function (event) {
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        toggle(node);
      }
    });
  });

  function setAll(open) { nodes.forEach(function (node) { setOpen(node, open); }); }
  document.getElementById('expand-all').addEventListener('click', function () { setAll(true); });
  document.getElementById('collapse-all').addEventListener('click', function () { setAll(false); });

  function show(edge) {
    edges.forEach(function (other) { other.classList.toggle('is-active', other === edge); });
    svg.classList.toggle('has-active', Boolean(edge));
    inspector.dataset.empty = edge ? 'false' : 'true';
    if (!edge) { return; }
    fields.client.textContent = edge.dataset.client;
    fields.server.textContent = edge.dataset.server + ' (pid ' + edge.dataset.serverPid + ')';
    fields.messages.textContent = edge.dataset.messages;
    fields.blocked.textContent = edge.dataset.blocked;
    fields.sendWait.textContent = edge.dataset.sendWait;
    fields.replyWait.textContent = edge.dataset.replyWait;
    fields.unanswered.textContent = edge.dataset.unanswered === '0' ? 'none' : edge.dataset.unanswered;
    fields.finding.textContent = edge.dataset.finding || 'none';
  }

  edges.forEach(function (edge) {
    edge.addEventListener('mouseenter', function () { show(edge); });
    edge.addEventListener('focus', function () { show(edge); });
    edge.addEventListener('mouseleave', function () { show(null); });
    edge.addEventListener('blur', function () { show(null); });
  });

  Array.prototype.forEach.call(document.querySelectorAll('tr[data-edge]'), function (row) {
    var edge = document.getElementById(row.dataset.edge);
    row.addEventListener('mouseenter', function () { show(edge); });
    row.addEventListener('mouseleave', function () { show(null); });
  });
})();
"""
