/** Production data in the panels. */

import { esc } from '../core/dom.js';
import { formatMs } from '../core/format.js';
import { MEASURED, PLAYFOR, RTEV, SAMPLE, TRACE } from '../data/index.js';

/**
 * Draw a small line for the last 24 hours.
 *
 * Parameters
 * ----------
 * seed : number
 *     Picks the line. The shape is made up from it, for the sample.
 * hot : boolean
 *     Whether it climbs at the end.
 *
 * Returns
 * -------
 * string
 *     An `<svg>`.
 */
export function spark(seed, hot) {
  let v = [],
    x = (seed % 7) + 3;
  for (let i = 0; i < 24; i++) {
    x = Math.max(1, x + ((seed * (i + 3)) % 5) - 2 + (hot && i > 16 ? 3 : 0));
    v.push(x);
  }
  const mx = Math.max(...v);
  return `<svg class="spark" viewBox="0 0 120 28" aria-hidden="true"><polyline points="${v.map((y, i) => `${(i * 5).toFixed(0)},${(26 - (y / mx) * 22).toFixed(1)}`).join(' ')}" fill="none" stroke="${hot ? 'var(--fill-warning)' : 'var(--fill-accent)'}" stroke-width="1.6"/></svg>`;
}

/**
 * Draw the slowest trace, a bar for each span.
 *
 * Returns
 * -------
 * string
 *     HTML. A click on a span shows its box.
 */
export function waterfall() {
  const T = TRACE;
  return `<div class="wf"><div class="wfh"><b>${esc(T.title)}</b><span class="meta">trace ${T.id} · ${formatMs(T.total)} · ${esc(T.when)}</span></div>
 ${T.spans
   .map(([svc, name, st, dur, node, err, depth]) => {
     const [gid, nid] = node.split('#');
     return `<button class="wfr" data-go="${gid}:${nid}" title="Show ${esc(name)} on the map"><span class="wfl" style="padding-left:${depth * 10}px"><small>${esc(svc)}</small> ${esc(name)}</span><span class="wft"><span class="wfb${err ? ' e' : ''}" style="left:${((st / T.total) * 100).toFixed(2)}%;width:${Math.max(0.8, (dur / T.total) * 100).toFixed(2)}%"></span></span><span class="wfd">${formatMs(dur)}</span></button>`;
   })
   .join('')}
 ${SAMPLE ? '<div class="acts"><button class="go2" data-play="declined">▶ Play this trace on the map</button><button class="go2" data-copy="ddq">Copy Datadog query</button></div>' : ''}</div>`;
}

/**
 * Say what production shows about a finding.
 *
 * Parameters
 * ----------
 * f : Object
 *     A finding.
 *
 * Returns
 * -------
 * string
 *     HTML. Nothing when there is no data on it.
 */
export function runtimeEvidence(f) {
  const ev = RTEV[f.id];
  if (!ev) return '';
  return `<div class="fact rtev"><div class="lab"><b>Runtime</b><span class="pill base">${esc(MEASURED)}</span><span class="pill ver-ok">seen in production</span></div><ul class="why">${ev.map(x => `<li>${esc(x)}</li>`).join('')}</ul>${f.id === 'wh-7f3a' ? waterfall() : ''}${PLAYFOR(f.stack[f.stack.length - 1][0]) && f.id !== 'wh-7f3a' ? `<div class="acts"><button class="go2" data-play="${f.id === 'wh-2b77' ? 'replay' : f.id === 'wh-e612' ? 'cart' : f.id === 'wh-c3e8' || f.id === 'wh-d202' ? 'approved' : 'declined'}">▶ Play it through</button></div>` : ''}</div>`;
}
