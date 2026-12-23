import { $, esc } from '../core/dom.js';
import { S } from '../core/state.js';
import { F, G, QCHIP, RT, SMW } from '../data/index.js';
import { boxesIn, isOpen, severityOf } from '../model/findings.js';
import { codeOf, cycles, defaultTrail, graphOf, layerName, parentsOf } from '../model/graph.js';
import { icon24 } from '../shell/icons.js';

/* ================= WHAT CLAUDE SEES (drawer) ================= */
function contextCall() {
  let gid = S.cur,
    nid = S.selNode;
  const f = F.find(x => x.id === S.sel);
  if (!nid && f) {
    const w = boxesIn(f, S.cur);
    nid = w ? [...w][0] : null;
    if (!nid) {
      gid = f.stack[f.stack.length - 1][0];
      nid = f.stack[f.stack.length - 1][1][0];
    }
  }
  if (!nid) {
    nid = graphOf(gid).nodes[0].id;
  }
  const gr = graphOf(gid),
    n = gr.nodes.find(m => m.id === nid),
    c = codeOf(gid);
  const callers = gr.edges
    .filter(e => e.t === nid)
    .map(e => gr.nodes.find(m => m.id === e.f).label)
    .slice(0, 5);
  const callees = gr.edges
    .filter(e => e.f === nid)
    .map(e => gr.nodes.find(m => m.id === e.t).label)
    .slice(0, 5);
  const loops = cycles(gr)
    .filter(cy => cy.includes(nid))
    .map(cy => ({
      members: cy.length,
      exits: gr.edges.filter(e => cy.includes(e.f) && !cy.includes(e.t)).length,
      bounded: gr.edges.some(e => cy.includes(e.f) && cy.includes(e.t) && e.max),
    }));
  const fs = F.filter(x => isOpen(x) && boxesIn(x, gid)?.has(nid)).map(x => ({
    id: x.id,
    rule: x.rule,
    severity: severityOf(x).s,
    confidence: x.conf,
  }));
  const imp = defaultTrail(gid)
    .slice(0, -1)
    .map(t => G[t].title);
  const res = {
    node: `${gid}#${nid}`,
    label: n.label,
    layer: layerName(gr),
    file: c ? c.file : gr.seed || null,
    lines: n.lines || null,
    callers,
    callees,
    loops,
    open_findings: fs,
    impact: { inside: imp, shared_by: (parentsOf[gid] || []).length },
    state_writes: SMW[gid + '#' + nid]
      ? { machine: G[SMW[gid + '#' + nid][0]].title, to: SMW[gid + '#' + nid][1] }
      : undefined,
    runtime: RT[gid + '#' + nid] ? { source: 'datadog · env:prod · 24h', ...RT[gid + '#' + nid] } : undefined,
    queries: QCHIP[gid + '#' + nid] ? [QCHIP[gid + '#' + nid][0]] : undefined,
  };
  const call = {
    tool: 'mcp__plugin_mcp__whorl__context',
    args: { file: c ? c.file : gid, symbol: n.label },
    result: res,
  };
  const s = JSON.stringify(call, null, 2);
  return { s, tok: Math.round(s.length / 4), label: n.label };
}

export function drawConsole() {
  $('dtabs').innerHTML =
    `<button role="tab" aria-selected="true" data-dt="ctx">What Claude sees</button>` +
    `<button class="tog hb sm" data-dt="toggle" aria-label="Close" title="Close ( \` )">${icon24('x')}</button>`;
  const c = contextCall();
  const h = `<div class="two"><div class="box"><h3>whorl_context for “${esc(c.label)}”</h3><p class="note">The one MCP call Claude makes before editing this code. About ${c.tok} tokens. It follows your selection on the map.</p><pre>${esc(c.s)}</pre></div><div class="box"><h3>Other tools on whorl serve</h3><table><tbody><tr><td><code>query</code>, <code>path</code></td><td>slices of the graph, path from System to a line</td></tr><tr><td><code>callers</code>, <code>impact</code></td><td>who reaches this node; flows and systems above it</td></tr><tr><td><code>findings</code>, <code>excerpt</code></td><td>open hits; exact source lines for a node</td></tr><tr><td><code>post_label</code>, <code>post_triage</code>, <code>claim_task</code></td><td>agent writes, rejected unless schema-valid and every cited id exists</td></tr></tbody></table></div></div>`;
  $('dbody').innerHTML = h;
}
