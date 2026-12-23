/** The drawer that shows what Claude gets from Whorl. */

import { $, esc } from '../core/dom.js';
import { S } from '../core/state.js';
import { F, G, QCHIP, RT, SMW } from '../data/index.js';
import { boxesIn, isOpen, severityOf } from '../model/findings.js';
import { codeOf, cycles, defaultTrail, graphOf, layerName, parentsOf } from '../model/graph.js';
import { icon24 } from '../shell/icons.js';

/**
 * Write the call Claude makes about the chosen box, with its answer.
 *
 * Returns
 * -------
 * Object
 *     `s`, the call as JSON, `tok`, about how many tokens it takes, and `label`, the box's name.
 */
function contextCall() {
  const [gid, nid] = subject(),
    gr = graphOf(gid),
    key = `${gid}#${nid}`,
    n = gr.nodes.find(m => m.id === nid),
    file = codeOf(gid)?.file,
    write = SMW[key];
  const labels = (edges, end) => edges.map(e => gr.nodes.find(m => m.id === e[end]).label).slice(0, 5);
  const result = {
    node: key,
    label: n.label,
    layer: layerName(gr),
    file: file ?? (gr.seed || null),
    lines: n.lines || null,
    callers: labels(
      gr.edges.filter(e => e.t === nid),
      'f',
    ),
    callees: labels(
      gr.edges.filter(e => e.f === nid),
      't',
    ),
    loops: loopsThrough(gr, nid),
    open_findings: openFindings(gid, nid),
    impact: {
      inside: defaultTrail(gid)
        .slice(0, -1)
        .map(t => G[t].title),
      shared_by: (parentsOf[gid] || []).length,
    },
    state_writes: write ? { machine: G[write[0]].title, to: write[1] } : undefined,
    runtime: RT[key] ? { source: 'datadog · env:prod · 24h', ...RT[key] } : undefined,
    queries: QCHIP[key] ? [QCHIP[key][0]] : undefined,
  };
  const call = { tool: 'mcp__plugin_mcp__whorl__context', args: { file: file ?? gid, symbol: n.label }, result },
    s = JSON.stringify(call, null, 2);
  return { s, tok: Math.round(s.length / 4), label: n.label };
}

/**
 * Find the box the call is about: the selected one, else the chosen finding's, else the first on the picture.
 *
 * Returns
 * -------
 * Array<string>
 *     The picture's id and the box's.
 */
function subject() {
  if (S.selNode) return [S.cur, S.selNode];
  const f = F.find(x => x.id === S.sel);
  if (!f) return [S.cur, graphOf(S.cur).nodes[0].id];
  const [here] = boxesIn(f, S.cur) || [],
    [graph, boxes] = f.stack[f.stack.length - 1];
  return here ? [S.cur, here] : [graph, boxes[0] || graphOf(graph).nodes[0].id];
}

/**
 * Describe the loops a box is in.
 *
 * Parameters
 * ----------
 * gr : Object
 *     The picture.
 * nid : string
 *     The box's id.
 *
 * Returns
 * -------
 * Array<Object>
 *     How many boxes each has, how many ways out, and whether something limits it.
 */
function loopsThrough(gr, nid) {
  return cycles(gr)
    .filter(cycle => cycle.includes(nid))
    .map(cycle => ({
      members: cycle.length,
      exits: gr.edges.filter(e => cycle.includes(e.f) && !cycle.includes(e.t)).length,
      bounded: gr.edges.some(e => cycle.includes(e.f) && cycle.includes(e.t) && e.max),
    }));
}

/**
 * List the open findings on a box, short.
 *
 * Parameters
 * ----------
 * gid : string
 *     The picture's id.
 * nid : string
 *     The box's id.
 *
 * Returns
 * -------
 * Array<Object>
 *     Their id, rule, severity and confidence.
 */
function openFindings(gid, nid) {
  return F.filter(f => isOpen(f) && boxesIn(f, gid)?.has(nid)).map(f => ({
    id: f.id,
    rule: f.rule,
    severity: severityOf(f).s,
    confidence: f.conf,
  }));
}

/** Draw the drawer. */
export function drawConsole() {
  $('dtabs').innerHTML =
    `<button role="tab" aria-selected="true" data-dt="ctx">What Claude sees</button>` +
    `<button class="tog hb sm" data-dt="toggle" aria-label="Close" title="Close ( \` )">${icon24('x')}</button>`;
  const c = contextCall();
  const h = `<div class="two"><div class="box"><h3>whorl_context for “${esc(c.label)}”</h3><p class="note">The one MCP call Claude makes before editing this code. About ${c.tok} tokens. It follows your selection on the map.</p><pre>${esc(c.s)}</pre></div><div class="box"><h3>Other tools on whorl serve</h3><table><tbody><tr><td><code>query</code>, <code>path</code></td><td>slices of the graph, path from System to a line</td></tr><tr><td><code>callers</code>, <code>impact</code></td><td>who reaches this node; flows and systems above it</td></tr><tr><td><code>findings</code>, <code>excerpt</code></td><td>open hits; exact source lines for a node</td></tr><tr><td><code>post_label</code>, <code>post_triage</code>, <code>claim_task</code></td><td>agent writes, rejected unless schema-valid and every cited id exists</td></tr></tbody></table></div></div>`;
  $('dbody').innerHTML = h;
}
