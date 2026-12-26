/** Production data in the panels. */

import { esc } from '../core/dom.js';
import { formatMs } from '../core/format.js';
import { MEASURED, PLAY, PLAYFOR, RTEV, SAMPLE, SEEN, TRACES } from '../data/index.js';

/** What the sample plays for each of its findings. The others play the declined payment. */
const SAMPLE_PLAYS = { 'wh-2b77': 'replay', 'wh-e612': 'cart', 'wh-c3e8': 'approved', 'wh-d202': 'approved' };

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
 * Draw a trace, a bar for each span.
 *
 * Parameters
 * ----------
 * trace : Object
 *     One of `TRACES`.
 * here : string, optional
 *     The box it is shown with, whose own rows stand out.
 *
 * Returns
 * -------
 * string
 *     HTML. A click on a span shows its box, when it has one.
 */
export function waterfall(trace, here) {
  const { id, title, total, when, spans } = trace,
    play = SAMPLE ? 'declined' : PLAY[trace.flow] && trace.flow,
    row = ([svc, name, st, dur, node, err, depth, times]) => {
      const text = `<span class="wfl" style="padding-left:${depth * 10}px"><small>${esc(svc)}</small> ${times ? `<b>${times}×</b> ` : ''}${esc(name)}</span>`,
        bar = `<span class="wft"><span class="wfb${err ? ' e' : ''}" style="left:${Math.min(99, (st / total) * 100).toFixed(2)}%;width:${Math.min(100, Math.max(0.8, (dur / total) * 100)).toFixed(2)}%"></span></span>`,
        inside = `${text}${bar}<span class="wfd">${formatMs(dur)}</span>`;
      if (!node) return `<div class="wfr">${inside}</div>`;
      return `<button class="wfr${node === here ? ' here' : ''}" data-go="${esc(node.replace('#', ':'))}" title="Show ${esc(name)} on the map">${inside}</button>`;
    };
  return `<div class="wf"><div class="wfh"><b>${esc(title)}</b><span class="meta">${id ? `trace ${esc(id)} · ` : ''}${formatMs(total)} · ${esc(when)}</span></div>
 ${spans.map(row).join('')}
 ${play ? `<div class="acts"><button class="go2" data-play="${esc(play)}">▶ Play this trace on the map</button>${SAMPLE ? '<button class="go2" data-copy="ddq">Copy Datadog query</button>' : ''}</div>` : ''}</div>`;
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
  const ev = SEEN[f.id] ?? (RTEV[f.id] && { says: RTEV[f.id], seen: true });
  if (!ev) return '';
  const trace = f.id === 'wh-7f3a' ? TRACES[0] : ev.flow && TRACES.find(t => t.flow === ev.flow),
    play = SAMPLE && !trace && PLAYFOR(f.stack[f.stack.length - 1][0]) && (SAMPLE_PLAYS[f.id] ?? 'declined');
  return `<div class="fact${ev.seen ? ' rtev' : ''}"><div class="lab"><b>Runtime</b><span class="pill base">${esc(MEASURED)}</span>${ev.seen ? '<span class="pill ver-ok">seen in production</span>' : ''}</div><ul class="why">${ev.says.map(x => `<li>${esc(x)}</li>`).join('')}</ul>${trace ? waterfall(trace, ev.step) : ''}${play ? `<div class="acts"><button class="go2" data-play="${play}">▶ Play it through</button></div>` : ''}</div>`;
}
