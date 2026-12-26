/** The health score behind the heat map. */

import { formatMs } from '../core/format.js';
import { S } from '../core/state.js';
import { G, RT } from '../data/index.js';
import { findingsAt, findingsBeneath, severityOf } from './findings.js';
import { graphOf, kids } from './graph.js';

/** How much of a flow's slowness counts for a box that leads to it. */
const BENEATH = 0.7;

/**
 * Score how well a box is doing.
 *
 * Parameters
 * ----------
 * gid : string
 *     Id of a picture.
 * n : Object
 *     A box on it.
 *
 * Returns
 * -------
 * Object
 *     `score` from 0 to 100, `bad` from 0 to 1, `b` the heat bucket from 0 to 4, `why` the reasons in words, `rt`, whether
 *     production data went into it, and `budget`, whether its p95 did.
 *
 * Notes
 * -----
 * Two halves make the score: production (p95 against its budget, error rate, queue lag) and open findings, in the box
 * or beneath it. `bad = 1 - (1 - production)(1 - 0.7 × findings)`, so either half alone can make a box hot.
 *
 * The buckets have a colour ramp of their own, green to hot, so red and amber on an outline still mean a finding.
 */
export function healthOf(gid, n) {
  const k = gid + '#' + n.id,
    r = RT[k],
    why = [];
  let rb = 0,
    fb = 0;
  if (r) {
    const late = r.over ?? r;
    if (late.budget && late.p95 > late.budget) {
      const x = late.p95 / late.budget;
      rb = Math.max(rb, Math.min(0.95, 0.25 + 0.18 * Math.log2(x)) * (r.over ? BENEATH : 1));
      why.push(
        `${r.over ? G[late.flow].title + ': ' : ''}p95 ${formatMs(late.p95)}, ${x >= 10 ? Math.round(x) : Math.round(x * 10) / 10}× its ${formatMs(late.budget)} budget`,
      );
    }
    if (r.err >= 0.5) {
      rb = Math.max(rb, Math.min(1, 0.08 + r.err / 7));
      why.push(r.err + '% errors');
    }
    if (r.note && /lag/.test(r.note)) {
      rb = Math.max(rb, 0.45);
      why.push(r.note);
    }
  }
  let hi = 0,
    md = 0;
  if (kids(n).length) {
    const o = findingsBeneath(n);
    hi = o.high || 0;
    md = o.med || 0;
  } else
    findingsAt(gid, n.id).forEach(f => {
      severityOf(f).s === 'high' ? hi++ : severityOf(f).s === 'med' ? md++ : 0;
    });
  fb = Math.min(1, hi * 0.2 + md * 0.08);
  if (hi || md)
    why.push(
      [hi ? hi + ' high' : '', md ? md + ' medium' : ''].filter(Boolean).join(', ') +
        ' finding' +
        (hi + md > 1 ? 's' : ''),
    );
  const bad = 1 - (1 - rb) * (1 - 0.7 * fb),
    b = bad < 0.15 ? 0 : bad < 0.35 ? 1 : bad < 0.55 ? 2 : bad < 0.75 ? 3 : 4;
  return { bad, b, score: Math.round(100 * (1 - bad)), why, rt: !!r, budget: !!r?.budget };
}

/**
 * Tell whether any box has a latency budget. Without one, no p95 is too slow.
 *
 * Returns
 * -------
 * boolean
 *     Whether one has.
 */
export const anyBudget = () => Object.values(RT).some(r => r.budget || r.over);

/**
 * Say what the scores are made of.
 *
 * Returns
 * -------
 * string
 *     Only what there is: without a budget, how long something takes doesn't count.
 */
export function scoredBy() {
  const measured = Object.values(RT),
    parts = ['open findings'];
  if (measured.some(r => /lag/.test(r.note))) parts.unshift('queue lag');
  if (measured.length) parts.unshift('error rate');
  if (anyBudget()) parts.unshift('p95 against budget');
  return parts.length > 1 ? `${parts.slice(0, -1).join(', ')} and ${parts.at(-1)}` : parts[0];
}

/** What each heat bucket is called. */
export const HEAT_WORDS = ['working well', 'minor issues', 'needs a look', 'struggling', 'failing'];

/**
 * Score every box on the current picture.
 *
 * Returns
 * -------
 * Array<Object>
 *     `n`, the box, and `h`, its health, worst first.
 */
export function heatRank() {
  const gr = graphOf(S.cur);
  return gr.nodes.map(n => ({ n, h: healthOf(S.cur, n) })).sort((a, b) => b.h.bad - a.h.bad);
}
