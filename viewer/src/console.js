import { $, esc } from './env.js';
import { ic } from './icons.js';
import { backSet, reduce, setGraph } from './map.js';
import { S, codeOf, cycles, defaultTrail, g, isOpen, parentsOf, sevOf, witness } from './state.js';
import { F, G, QCHIP, RT, SMW } from './data/index.js';
import { LN } from './views.js';

/* ================= WHAT CLAUDE SEES (drawer) ================= */
function ctxJSON() {
  let gid = S.cur,
    nid = S.selNode;
  const f = F.find(x => x.id === S.sel);
  if (!nid && f) {
    const w = witness(f, S.cur);
    nid = w ? [...w][0] : null;
    if (!nid) {
      gid = f.stack[f.stack.length - 1][0];
      nid = f.stack[f.stack.length - 1][1][0];
    }
  }
  if (!nid) {
    nid = g(gid).nodes[0].id;
  }
  const gr = g(gid),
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
  const fs = F.filter(x => isOpen(x) && witness(x, gid)?.has(nid)).map(x => ({
    id: x.id,
    rule: x.rule,
    severity: sevOf(x).s,
    confidence: x.conf,
  }));
  const imp = defaultTrail(gid)
    .slice(0, -1)
    .map(t => G[t].title);
  const res = {
    node: `${gid}#${nid}`,
    label: n.label,
    layer: LN(gr),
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
export const MER = () => {
  const gr = g(S.cur),
    id = s => s.replace(/[^A-Za-z0-9_]/g, '_');
  let m = `flowchart LR\n`;
  gr.nodes.forEach(n => (m += `  ${id(n.id)}["${n.label.replace(/"/g, "'")}"]\n`));
  const back = backSet(gr);
  gr.edges.forEach(e => {
    const a = back.has(e) || ['async', 'emits', 'subscribes', 'effect'].includes(e.k) ? '-.->' : '-->';
    m += `  ${id(e.f)} ${a}${e.l ? `|${e.l.replace(/[|"]/g, ' ')}|` : ''} ${id(e.t)}\n`;
  });
  const bad = new Set();
  F.filter(isOpen).forEach(f => witness(f, S.cur)?.forEach(n => bad.add(n)));
  if (bad.size) m += `  classDef bad stroke:#d81f14,stroke-width:3px\n  class ${[...bad].map(id).join(',')} bad\n`;
  return m;
};
export function drawer() {
  $('dtabs').innerHTML =
    `<button role="tab" aria-selected="true" data-dt="ctx">What Claude sees</button>` +
    `<button class="tog hb sm" data-dt="toggle" aria-label="Close" title="Close ( \` )">${ic('x')}</button>`;
  const c = ctxJSON();
  const h = `<div class="two"><div class="box"><h3>whorl_context for “${esc(c.label)}”</h3><p class="note">The one MCP call Claude makes before editing this code. About ${c.tok} tokens. It follows your selection on the map.</p><pre>${esc(c.s)}</pre></div><div class="box"><h3>Other tools on whorl serve</h3><table><tbody><tr><td><code>query</code>, <code>path</code></td><td>slices of the graph, path from System to a line</td></tr><tr><td><code>callers</code>, <code>impact</code></td><td>who reaches this node; flows and systems above it</td></tr><tr><td><code>findings</code>, <code>excerpt</code></td><td>open hits; exact source lines for a node</td></tr><tr><td><code>post_label</code>, <code>post_triage</code>, <code>claim_task</code></td><td>agent writes, rejected unless schema-valid and every cited id exists</td></tr></tbody></table></div></div>`;
  $('dbody').innerHTML = h;
}
