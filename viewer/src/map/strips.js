import { esc } from '../core/dom.js';
import { formatMs, formatRate } from '../core/format.js';
import { S } from '../core/state.js';
import { G, RT, SMSYS, SMW } from '../data/index.js';
import { SEVERITIES, findingsAt, findingsBeneath, severityOf } from '../model/findings.js';
import { kids } from '../model/graph.js';
import { healthOf } from '../model/health.js';
import { moduleOf } from '../model/modules.js';
import { logoFor, techOf } from '../model/tech.js';
import { kindBadge } from './boxes.js';
import { scoreRing } from './heat.js';
import { logoTile } from './icons.js';
import { LOGO } from './logos.js';
import { severityShape } from './severity.js';
import { MONO, textWidth } from './text.js';

/* hover text for each chip on a box: title|detail */
function chipTip(t, cl, n, gr) {
  t = String(t).trim();
  if (/^hm/.test(cl))
    return `Health ${t} of 100|From p95 against budget, error rate, queue lag and open findings in and beneath this box.`;
  if (cl === 'kind') return `${t[0] + t.slice(1).toLowerCase()} box|What kind of code this box stands for.`;
  if (/^mchip/.test(cl))
    return `Module ${t}|${S.cur === 'system' ? 'The repo this service lives in.' : 'The folder this code lives in.'}`;
  if (cl === 'nw') return 'New on this branch|This box has a finding that is not on main.';
  if (cl === 'br') return 'Touched by this branch|The branch changes code in or beneath this box.';
  if (/^⚑/.test(t)) return `Finding ${t.slice(2)}|Open the box's findings in the panel to read it.`;
  if (t === '↻ loop') return 'Part of a loop|A wire from this box leads back into the same loop.';
  if (/inside$/.test(t)) return `${t.replace('▸ ', '')}|Open the box to go one layer down.`;
  if (cl === 'io') return `Wires: ${t}|Calls into and out of this box on this layer.`;
  if (cl === 'bad' || cl === 'warn' || /p95|rps|err/.test(t))
    return `Runtime: ${t}|From Datadog, production, last 24 hours.`;
  return t;
}

export function detailStrip(n, gr, x, y, wmax, isNew) {
  const gid = S.cur,
    k = gid + '#' + n.id,
    c = [[kindBadge(n, gr), 'kind']];
  if (S.mod) {
    const m = moduleOf(gid, n);
    if (m) c[0] = [m, 'mchip m' + ((S._mods && S._mods.of[n.id]) ?? 0)];
  }
  if (isNew) c.push(['new', 'nw']);
  if (S._bl && S._bl.has(n.id)) c.push(['⑂', 'br']);
  if (S.heat) {
    const h = healthOf(gid, n);
    c.splice(1, 0, ['  ' + h.score, 'hm hm' + h.b, h]);
  }
  if (S.mode === 'runtime' && RT[k]) {
    const r = RT[k],
      over = r.budget && r.p95 > r.budget;
    c.push([
      r.note && !r.rps ? r.note : 'p95 ' + formatMs(r.p95) + (over ? ' · ' + Math.round(r.p95 / r.budget) + '×' : ''),
      over ? 'bad' : '',
    ]);
    if (r.rps) c.push([formatRate(r.rps), '']);
    if (r.err >= 0.5) c.push([r.err + '% err', r.err >= 2 ? 'bad' : 'warn']);
  } else {
    const fs = findingsAt(gid, n.id);
    if (fs.length && !kids(n).length) {
      const f = fs.slice().sort((a, b) => SEVERITIES.indexOf(severityOf(b).s) - SEVERITIES.indexOf(severityOf(a).s))[0];
      c.push([
        '⚑ ' + f.rule + (fs.length > 1 ? ' +' + (fs.length - 1) : ''),
        severityOf(f).s === 'high' ? 'bad' : 'warn',
      ]);
    }
    if (gr.edges.some(e => (e.f === n.id || e.t === n.id) && ['back', 'retry', 'continue'].includes(e.k)))
      c.push(['↻ loop', '']);
    if (kids(n).length) {
      const kg = G[kids(n)[0]];
      if (kg && kg.nodes) c.push(['▸ ' + kg.nodes.length + ' inside', '']);
    }
    const ni = gr.edges.filter(e => e.t === n.id && e.f !== n.id).length,
      no = gr.edges.filter(e => e.f === n.id && e.t !== n.id).length;
    if (ni || no) c.push([`${ni} in · ${no} out`, 'io']);
  }
  let o = '',
    cx = x;
  for (const [t, cl, hh] of c) {
    const w = Math.round(textWidth(t, `500 12px ${MONO}`) + 18);
    if (cx + w > x + wmax) break;
    const tip = chipTip(t, cl, n, gr);
    if (/^mchip/.test(cl)) {
      const w2 = Math.round(textWidth(t, `500 12px ${MONO}`) + 30);
      if (cx + w2 > x + wmax) break;
      o += `<g class="dc ${cl}" data-tip="${esc(tip)}"><rect x="${cx}" y="${y - 14}" width="${w2}" height="20" rx="10"/><circle class="mdot" cx="${cx + 11}" cy="${y - 4}" r="4"/><text x="${cx + 19}" y="${y}">${esc(t)}</text></g>`;
      cx += w2 + 7;
      continue;
    }
    o += hh
      ? `<g class="dc ${cl} hrc" data-tip="${esc(tip)}"><rect x="${cx}" y="${y - 14}" width="${w}" height="20" rx="10"/>${scoreRing(cx + 10, y - 4, 5, hh)}<text x="${cx + w / 2 + 6}" y="${y}" text-anchor="middle">${esc(t.trim())}</text></g>`
      : `<g class="dc${cl ? ' ' + cl : ''}" data-tip="${esc(tip)}"><rect x="${cx}" y="${y - 14}" width="${w}" height="20" rx="10"/><text x="${cx + w / 2}" y="${y}" text-anchor="middle">${esc(t)}</text></g>`;
    cx += w + 7;
  }
  return `<g class="kb">${o}</g>`;
}

/* zoomed out, the box keeps its key facts as large icon chips: findings by severity, runtime, loop, state, depth */
export function farStrip(n, gr, x, y, wmax, isNew) {
  const gid = S.cur,
    k = gid + '#' + n.id,
    c = [];
  let hi = 0,
    md = 0;
  if (kids(n).length) {
    const r = findingsBeneath(n);
    hi = r.high || 0;
    md = r.med || 0;
  } else
    findingsAt(gid, n.id).forEach(f => {
      severityOf(f).s === 'high' ? hi++ : md++;
    });
  if (hi) c.push(['high', String(hi)]);
  if (md) c.push(['med', String(md)]);
  if (isNew) c.push(['nw', 'new']);
  if (S._bl && S._bl.has(n.id)) c.push(['br', '⑂']);
  if (S.heat) {
    const h = healthOf(gid, n);
    c.unshift(['hm hm' + h.b, '  ' + h.score, h]);
  }
  if (S.mode === 'runtime' && RT[k]) {
    const r = RT[k],
      over = r.budget && r.p95 > r.budget;
    if (r.p95 != null && !(r.note && !r.rps)) c.push([over ? 'bad' : '', formatMs(r.p95)]);
  }
  if (gr.edges.some(e => (e.f === n.id || e.t === n.id) && ['back', 'retry', 'continue'].includes(e.k)))
    c.push(['', '↻']);
  if (SMW[k] || (gid === 'system' && typeof SMSYS !== 'undefined' && SMSYS[n.id])) c.push(['sm', '◆']);
  if (kids(n).length) {
    const kg = G[kids(n)[0]];
    if (kg && kg.nodes) c.push(['', '▸' + kg.nodes.length]);
  }
  {
    const tc = techOf(gid, n);
    if (tc) c.push(['tech', tc.s[0].split(' · ')[0].replace(/ \d.*$/, '')]);
    else if (!c.length) c.push(['kind', kindBadge(n, gr)]);
  }
  let o = '',
    cx = x;
  for (const [cl, t, hh] of c) {
    const sev = cl === 'high' || cl === 'med',
      tl = cl === 'tech' && logoFor(t),
      w = Math.round(textWidth(t, `600 ${cl === 'kind' ? 15 : 17}px ${MONO}`) + (sev ? 34 : tl ? 38 : 20));
    if (cx + w > x + wmax) break;
    if (tl && LOGO[tl]) {
      o += `<g class="fc tech tlg"><rect x="${cx}" y="${y - 19}" width="${w}" height="24" rx="12"/>${logoTile(tl, cx + 14, y - 7, 11, true)}<text x="${cx + 28}" y="${y - 1}">${esc(t)}</text></g>`;
      cx += w + 8;
      continue;
    }
    if (hh) {
      o += `<g class="fc ${cl} hrc"><rect x="${cx}" y="${y - 19}" width="${w}" height="24" rx="12"/>${scoreRing(cx + 13, y - 7, 7, hh)}<text x="${cx + w / 2 + 8}" y="${y - 1}" text-anchor="middle">${esc(t.trim())}</text></g>`;
      cx += w + 8;
      continue;
    }
    o += `<g class="fc${cl ? ' ' + cl : ''}"><rect x="${cx}" y="${y - 19}" width="${w}" height="24" rx="12"/>${sev ? severityShape(cl, cx + 14, y - 7, 8) : ''}<text x="${sev ? cx + 26 : cx + w / 2}" y="${y - 1}"${sev ? '' : ' text-anchor="middle"'}>${esc(t)}</text></g>`;
    cx += w + 8;
  }
  return `<g class="fstrip">${o}</g>`;
}
