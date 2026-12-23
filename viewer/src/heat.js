import { $, esc } from './env.js';
import { RT } from './data/index.js';
import { S, direct, g, isOpen, kids, nodeRoll, sevOf } from './state.js';
import { fms } from './views.js';
import { NW, P, focusOn, render, tween, view } from './map.js';
import { ui } from './chrome.js';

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
      why.push(`p95 ${fms(r.p95)}, ${x >= 10 ? Math.round(x) : Math.round(x * 10) / 10}× its ${fms(r.budget)} budget`);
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
    const o = nodeRoll(n);
    hi = o.high || 0;
    md = o.med || 0;
  } else
    direct(gid, n.id).forEach(f => {
      sevOf(f).s === 'high' ? hi++ : sevOf(f).s === 'med' ? md++ : 0;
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
export const HM_T = ['working well', 'minor issues', 'needs a look', 'struggling', 'failing'];
/* v4.14 heat field, built the way map heatmaps are: every box adds a soft kernel whose weight is how badly it is doing and whose radius grows with its traffic; the kernels blend into one field, and a filter maps the blended density onto one colour ramp (dark, magenta, red, orange, pale yellow: lightness rises with heat, so it reads in grey and for red-green colour blindness). Healthy boxes add nothing; they get a calm ring instead. */
function heatW(gid, n) {
  const h = healthOf(gid, n);
  if (h.bad < 0.12) return null;
  const r = RT[gid + '#' + n.id],
    t = r && r.rps ? Math.min(1, Math.log10(r.rps + 1) / 3) : 0.35;
  return { w: Math.min(1, Math.pow(h.bad, 1.15)), rad: NW * 0.48 + t * NW * 0.42 + h.bad * 30, h };
}
export function heatLayer(gr, hide, cols) {
  let o = '<g class="hmapf" filter="url(#hmf)" aria-hidden="true">';
  const k = (x, y, v, sx = 1, sy = 1) => {
    o += `<ellipse cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" rx="${(v.rad * sx).toFixed(1)}" ry="${(v.rad * 0.72 * sy).toFixed(1)}" fill="#fff" fill-opacity="${v.w.toFixed(3)}"/>`;
  };
  for (const n of gr.nodes) {
    if (hide.has(n.id)) continue;
    const v = heatW(S.cur, n);
    if (v) {
      const p = P(n);
      k(p.x, p.y, v);
    }
  }
  for (const c of cols) {
    let w = null;
    for (const id of c.ids) {
      const n = gr.nodes.find(m => m.id === id);
      if (!n) continue;
      const v = heatW(S.cur, n);
      if (v && (!w || v.w > w.w)) w = v;
    }
    if (w)
      k(
        (c.l + c.r) / 2,
        (c.t + c.b) / 2,
        w,
        Math.max(1, (c.r - c.l) / (w.rad * 2)),
        Math.max(1, (c.b - c.t) / (w.rad * 1.44)),
      );
  }
  return o + '</g>';
}
/* a wire carries the heat of the box it calls into (Kiali / service-map style): calls into a failing box glow hot */
export function heatEdge(e) {
  const gr = g(S.cur),
    n = gr.nodes.find(m => m.id === e.t);
  return n ? healthOf(S.cur, n).b : 0;
}
/* score ring: a small gauge, the arc is the score out of 100 (X-Ray / Grafana node-graph style ring) */
export function hring(cx, cy, r, h) {
  const a = Math.max(0.02, h.score / 100),
    C = 2 * Math.PI * r;
  return `<circle class="hrg-t" cx="${cx}" cy="${cy}" r="${r}"/><circle class="hrg hm${h.b}" cx="${cx}" cy="${cy}" r="${r}" stroke-dasharray="${(C * a).toFixed(2)} ${C.toFixed(2)}" transform="rotate(-90 ${cx} ${cy})"/>`;
}
export function heatRank() {
  const gr = g(S.cur);
  return gr.nodes.map(n => ({ n, h: healthOf(S.cur, n) })).sort((a, b) => b.h.bad - a.h.bad);
}
/* module key: one row per module, tap to isolate it (the others fade) */
export function modKey() {
  const el = $('modkey');
  if (!el) return;
  const M = S.mod && S._mods;
  el.classList.toggle('on', !!(M && M.list.length));
  if (!M || !M.list.length) {
    el.innerHTML = '';
    return;
  }
  const gr = g(S.cur),
    fc = id =>
      direct(S.cur, id).filter(isOpen).length +
      (() => {
        const nd = gr.nodes.find(q => q.id === id);
        if (!nd || !kids(nd).length) return 0;
        const r = nodeRoll(nd);
        return (r.high || 0) + (r.med || 0);
      })();
  el.innerHTML = `<b class="mkh">${S.cur === 'system' ? 'Repos' : 'Modules'}</b>${M.list
    .map(m => {
      const f = m.ids.reduce((a, id) => a + fc(id), 0);
      return `<button class="mkb" style="--mc:var(--m${m.c})" data-mk="${esc(m.name)}" aria-pressed="${S.modF === m.name}"><i></i>${esc(m.name)}<span>${m.ids.length}${f ? ` · <em>${f} ⚑</em>` : ''}</span></button>`;
    })
    .join('')}${S.modF ? '<button class="mkb clr" data-mk="">Show all</button>' : ''}`;
  el.querySelectorAll('[data-mk]').forEach(
    b =>
      (b.onclick = () => {
        const v = b.dataset.mk;
        S.modF = v && S.modF !== v ? v : null;
        render();
        ui();
      }),
  );
}
export function heatKey() {
  const el = $('heatkey');
  if (!el) return;
  const inPanel = !S.mobile && S.rp && S.itab === 'health' && !S.bare;
  el.classList.toggle('on', !!S.heat && !inPanel);
  if (!S.heat) {
    el.innerHTML = '';
    return;
  }
  const R = heatRank(),
    bad = R.filter(x => x.h.b >= 2).slice(0, 3),
    good = R.filter(x => x.h.b === 0).length;
  el.innerHTML = `<span class="hmfield" aria-hidden="true"></span><span class="hmends"><span>cool: nothing wrong</span><span>hot: slow, failing or full of findings, weighted by traffic</span></span><span class="hmw">${bad.length ? 'Hottest: ' + bad.map(x => `<button class="hmgo" data-hm="${esc(x.n.id)}" title="${esc(x.h.why.join(' · '))}">${esc(x.n.label)} <b>${x.h.score}</b></button>`).join('') : 'Nothing hot at this layer.'}</span><span class="note">${good} of ${R.length} boxes working well. Score 0-100 from p95 vs budget, errors and open findings.</span>`;
  el.querySelectorAll('.hmgo').forEach(
    b =>
      (b.onclick = () => {
        S.selNode = b.dataset.hm;
        S.focus = b.dataset.hm;
        render();
        ui();
        const n = g(S.cur).nodes.find(m => m.id === b.dataset.hm);
        if (n) tween(focusOn(n, Math.max(view.k, 0.8)), 320);
      }),
  );
}
