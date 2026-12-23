import { formatMs } from '../core/format.js';
import { S } from '../core/state.js';
import { RT } from '../data/index.js';
import { findingsAt, findingsBeneath, severityOf } from './findings.js';
import { graphOf, kids } from './graph.js';

/* ---------- health heat map ----------
   one score per box, 0-100: runtime (p95 against budget, error rate, consumer lag) and open findings (rolled up from the layers beneath).
   bad = 1-(1-runtime)(1-0.8*findings). Buckets 0-4 drive the glow colour; the ramp is its own (green to hot), so red and amber on outlines still mean findings. */
export function healthOf(gid, n) {
  const k = gid + '#' + n.id,
    r = RT[k],
    why = [];
  let rb = 0,
    fb = 0;
  if (r) {
    if (r.budget && r.p95 > r.budget) {
      const x = r.p95 / r.budget;
      rb = Math.max(rb, Math.min(0.95, 0.25 + 0.18 * Math.log2(x)));
      why.push(
        `p95 ${formatMs(r.p95)}, ${x >= 10 ? Math.round(x) : Math.round(x * 10) / 10}× its ${formatMs(r.budget)} budget`,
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
  return { bad, b, score: Math.round(100 * (1 - bad)), why, rt: !!r };
}

export const HEAT_WORDS = ['working well', 'minor issues', 'needs a look', 'struggling', 'failing'];

export function heatRank() {
  const gr = graphOf(S.cur);
  return gr.nodes.map(n => ({ n, h: healthOf(S.cur, n) })).sort((a, b) => b.h.bad - a.h.bad);
}
