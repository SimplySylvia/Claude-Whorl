import { $, esc } from './env.js';
import { APP, BLAST, F, G, LAYERS, MARKS } from './data/index.js';
import { S, codeOf, direct, g, isOpen, kids, nodeRoll, parentsOf, sevOf, status, visible, witness } from './state.js';
import { KC, NH, NW, P, apply, putView, reduce, sevShape, svg, tween, view } from './map.js';
import { heatKey, modKey } from './heat.js';
import { DEMO_VER } from './layout.js';
import { outline } from './outline.js';
import { panel } from './findings.js';
import { insets, itabs, placeSel } from './shell.js';
import { LN, vseg } from './views.js';
import { FIXMARKS } from './demo/sample.js';
import { OVLEG, codeHTML } from './source.js';

/* ================= CHROME AROUND THE MAP ================= */
/** The boxes this branch touches, by name, the top layer's first. */
function blastRadius() {
  const all = Object.entries(BLAST).flatMap(([gid, ids]) => ids.map(id => G[gid].nodes.find(n => n.id === id).label)),
    names = [...new Set(all)],
    more = names.length - 4;
  return (names.slice(0, 4).join(', ') || 'none') + (more > 0 ? ` and ${more} more` : '');
}
export function ui() {
  const gr = g(S.cur);
  $('crumbs').innerHTML = S.trail
    .map(
      (id, i) =>
        (i === 0 && S.trail.length === 1
          ? `<button class="sysdd" data-sys aria-haspopup="menu" aria-label="${esc(G[id].title)}: go to a system or map" title="Go to a system or map"><b>${esc(G[id].title)}</b><span class="lyr">${LN(G[id])}</span><svg class=\"chev\" viewBox=\"0 0 12 12\" aria-hidden=\"true\"><path d=\"M3 4.5l3 3 3-3\"/></svg></button>`
          : (i === S.trail.length - 1
              ? `<b>${esc(G[id].title)}</b><span class="lyr">${LN(G[id])}</span>`
              : `<button data-trail="${i}">${esc(G[id].title)}</button>`) +
            (i === 0
              ? `<button class="sysb" data-sys aria-haspopup="menu" aria-label="Go to a system or map" title="Go to a system or map"><svg class=\"chev\" viewBox=\"0 0 12 12\" aria-hidden=\"true\"><path d=\"M3 4.5l3 3 3-3\"/></svg></button>`
              : '')) + (i < S.trail.length - 1 ? `<span aria-hidden="true">›</span>` : ''),
    )
    .join('');
  $('crumbs').scrollLeft = 1e5;
  $('bTitle').innerHTML =
    `<b>${esc(gr.title)}</b><small>${LN(gr)}${gr.lens ? '' : ` · layer ${gr.layer + 1} of 4`} · <span class="ver">${DEMO_VER}</span> ▾</small>`;
  $('bUp').disabled = S.trail.length < 2;
  $('levels').innerHTML = LAYERS.map((l, i) => {
    const ti = S.trail.findIndex(t => G[t].layer === i);
    return `<button data-trail="${ti}" aria-current="${gr.layer === i}" ${ti < 0 ? 'disabled title="Open a box to reach this layer"' : ''}>${l}</button>`;
  }).join('');
  let tag = `<span>${S.mobile ? '' : gr.lens ? LN(gr) : `Layer ${gr.layer + 1} of 4 · ${LAYERS[gr.layer]}`}</span>`;
  if (gr.seed) tag += `<span>seeded from ${esc(gr.seed)}</span>`;
  const ps = parentsOf[S.cur] || [];
  if (ps.length > 1)
    tag +=
      `<span>shared by ${ps.length}:</span>` +
      ps
        .map(
          p =>
            `<button data-from="${p.g}|${p.n}" aria-pressed="${S.from && S.from.n === p.n}">${esc(G[p.g].nodes.find(n => n.id === p.n).label)}</button>`,
        )
        .join('');
  const fromN = S.from && G[S.from.g] ? G[S.from.g].nodes.find(n => n.id === S.from.n) : null;
  if (fromN && fromN.flows && fromN.flows.length > 1 && gr.layer === 1)
    tag +=
      `<span>flows from ${esc(fromN.label)}:</span>` +
      fromN.flows
        .map(fl => `<button data-sib="${fl}" aria-pressed="${fl === S.cur}">${esc(G[fl].title)}</button>`)
        .join('');
  $('tag').innerHTML = tag;
  $('bMod').setAttribute('aria-pressed', S.mod);
  svg.classList.toggle('modon', !!S.mod);
  svg.classList.toggle('modf', !!(S.mod && S.modF));
  if (typeof modKey === 'function') modKey();
  $('bOnly').setAttribute('aria-pressed', S.only);
  $('bHeat').setAttribute('aria-pressed', !!S.heat);
  svg.classList.toggle('heaton', !!S.heat);
  heatKey();
  $('bDiff').setAttribute('aria-pressed', S.diff);
  $('banner').classList.toggle('on', S.diff);
  const open = F.filter(isOpen),
    fresh = open.filter(f => f.isNew).length;
  $('banner').innerHTML =
    `<span><span class="pill new">${fresh} new</span> <span class="pill fixed">${F.filter(f => f.branchFixed).length} fixed</span> ${open.length - fresh} unchanged</span><span>Blast radius: ${esc(blastRadius())}</span><span class="note">⑂ chip: touched by this branch. Green NEW chip: new finding.</span>`;
  $('bDiff').hidden = !APP.branch;
  $('bDiff').innerHTML = S.diff
    ? `<span aria-hidden="true">⑂</span>${esc(APP.base)}…${esc(APP.branch?.split('/').at(-1))}`
    : `<span aria-hidden="true">⑂</span>Compare with ${esc(APP.base)}`;
  $('repo').textContent =
    `${APP.name.toLowerCase()}${APP.commit ? ' @ ' + APP.commit : ''}` +
    (APP.branch ? ` · ${APP.branch}${S.diff ? ' vs ' + APP.base : ''}` : '');
  $('vsegc').innerHTML = vseg();
  mini();
  legend();
  codePanel();
  outline();
  panel();
  if (typeof itabs === 'function') {
    itabs();
    placeSel();
  }
}
/* v4.23 minimap: VS Code style. Shows the whole current layer, highlights the part on screen, click to jump, drag the window to pan. */
const MM = { W: 232, Hmax: 156, Hmin: 80 };
/* the part of the canvas not covered by floating panels, in screen px */
export function miniArea() {
  const W = svg.clientWidth || 600,
    H = svg.clientHeight || 400,
    i = typeof insets === 'function' ? insets() : { l: 0, r: 0, t: 0, b: 0 };
  const l = Math.min(i.l, W * 0.6),
    r = Math.min(i.r, W * 0.6 - l * 0),
    t = Math.min(i.t, H * 0.5),
    b = Math.min(i.b, H * 0.5);
  return { x: l, y: t, w: Math.max(80, W - l - r), h: Math.max(80, H - t - b) };
}
function miniBox(gr) {
  let l = 1e9,
    t = 1e9,
    r = -1e9,
    b = -1e9;
  for (const n of gr.nodes) {
    const p = P(n);
    l = Math.min(l, p.x - NW / 2);
    r = Math.max(r, p.x + NW / 2);
    t = Math.min(t, p.y - NH / 2);
    b = Math.max(b, p.y + NH / 2);
  }
  for (const f of (gr._lay && gr._lay.frames) || []) {
    l = Math.min(l, f.l);
    t = Math.min(t, f.t);
    r = Math.max(r, f.r);
    b = Math.max(b, f.b);
  }
  if (l > r) {
    l = 0;
    t = 0;
    r = NW;
    b = NH;
  }
  const pd = 30;
  return { l: l - pd, t: t - pd - 20, r: r + pd, b: b + pd };
}
export function mini() {
  const el = $('mini');
  if (!el) return;
  const gr = g(S.cur),
    bx = miniBox(gr),
    w = bx.r - bx.l,
    h = bx.b - bx.t;
  const H = Math.round(Math.max(MM.Hmin, Math.min(MM.Hmax, (h * MM.W) / w))),
    s = Math.min(MM.W / w, H / h),
    ox = (MM.W - w * s) / 2,
    oy = (H - h * s) / 2;
  S._mm = { l: bx.l, t: bx.t, s, ox, oy, W: MM.W, H };
  const X = x => (ox + (x - bx.l) * s).toFixed(1),
    Y = y => (oy + (y - bx.t) * s).toFixed(1);
  const hide = S._hide || new Set();
  let o = `<svg viewBox="0 0 ${MM.W} ${H}" width="${MM.W}" height="${H}" aria-hidden="true">`;
  o += ((gr._lay && gr._lay.frames) || [])
    .map(
      f =>
        `<rect class="mmf cmt cc-${f.c}" x="${X(f.l)}" y="${Y(f.t)}" width="${((f.r - f.l) * s).toFixed(1)}" height="${((f.b - f.t) * s).toFixed(1)}" rx="3"/>`,
    )
    .join('');
  o += gr.edges
    .filter(e => e._pts && e._pts.length > 1)
    .map(e => `<polyline class="mme" points="${e._pts.map(p => X(p.x) + ',' + Y(p.y)).join(' ')}"/>`)
    .join('');
  o += gr.nodes
    .map(n => {
      const p = P(n),
        d = direct(S.cur, n.id),
        r = kids(n).length ? nodeRoll(n) : { high: 0, med: 0 };
      const sv = r.high || d.some(f => sevOf(f).s === 'high') ? ' hi' : r.med || d.length ? ' md' : '';
      return `<rect class="mmn${sv}${n.id === S.selNode ? ' on' : ''}" style="fill:var(--kb-${KC(n)})" x="${X(p.x - NW / 2)}" y="${Y(p.y - NH / 2)}" width="${(NW * s).toFixed(1)}" height="${(NH * s).toFixed(1)}" rx="1.5"/>`;
    })
    .join('');
  o += `<rect class="mmv" id="mmv" x="0" y="0" width="0" height="0" rx="3"/></svg>`;
  el.innerHTML = o;
  el.style.height = H + 'px';
  el.setAttribute(
    'aria-label',
    `Minimap of the ${LAYERS[gr.layer]} layer. Click to jump, drag the bright window to move, arrow keys pan.`,
  );
  miniVP();
}
export function miniVP() {
  const r = $('mmv'),
    m = S._mm;
  if (!r || !m) return;
  const A = miniArea();
  let x = m.ox + ((A.x - view.x) / view.k - m.l) * m.s,
    y = m.oy + ((A.y - view.y) / view.k - m.t) * m.s,
    w = (A.w / view.k) * m.s,
    h = (A.h / view.k) * m.s;
  const all = x <= 6 && y <= 6 && x + w >= m.W - 6 && y + h >= m.H - 6;
  const x0 = Math.max(1, x),
    y0 = Math.max(1, y),
    x1 = Math.min(m.W - 1, x + w),
    y1 = Math.min(m.H - 1, y + h);
  r.setAttribute('x', x0.toFixed(1));
  r.setAttribute('y', y0.toFixed(1));
  r.setAttribute('width', Math.max(4, x1 - x0).toFixed(1));
  r.setAttribute('height', Math.max(4, y1 - y0).toFixed(1));
  $('mini').classList.toggle('mmall', all);
  S._mmv = { x, y, w, h };
}
/* centre the main view on a minimap point (minimap px) */
export function miniGo(mx, my, ms) {
  const m = S._mm;
  if (!m) return;
  const wx = m.l + (mx - m.ox) / m.s,
    wy = m.t + (my - m.oy) / m.s,
    A = miniArea();
  const to = { k: view.k, x: A.x + A.w / 2 - wx * view.k, y: A.y + A.h / 2 - wy * view.k };
  if (ms && typeof tween === 'function' && !reduce) tween(to, ms);
  else {
    putView(to);
    apply();
  }
}
function legend() {
  const ln = (st, mk) =>
    `<svg viewBox="0 0 34 12"><path d="M2 6H30" stroke="${st.c || 'var(--mute)'}" stroke-width="${st.w || 1.6}" fill="none" stroke-dasharray="${st.d || ''}" ${mk ? 'marker-end="url(#ar)"' : ''}/>${st.dbl ? '<path d="M2 6H30" stroke="var(--board)" stroke-width="1.4"/>' : ''}</svg>`;
  $('legend').innerHTML = `${[
    ['entry', 'entry point'],
    ['fn', 'step, function'],
    ['io', 'I/O call'],
    ['db', 'database, table'],
    ['async', 'queue, event'],
    ['state', 'state'],
    ['loop', 'loop'],
    ['timer', 'timer, wait'],
    ['ext', 'external'],
  ]
    .map(([k, t]) => `<span class="lg-sw" style="background:var(--kb-${k})"></span><span>${t}</span>`)
    .join(
      '',
    )}<svg viewBox="0 0 34 12"><path d="M2 6H22" stroke="var(--w-call)" stroke-width="2"/><path d="M22 1L31 6L22 11z" fill="var(--w-call)"/></svg><span>exec wire, ▶ pins</span><svg viewBox="0 0 34 12"><path d="M2 6H24" stroke="var(--w-http)" stroke-width="4"/><circle cx="28" cy="6" r="4" fill="var(--w-http)"/></svg><span>HTTP, ● data pins</span>${ln({ d: '2 4', w: 2, c: 'var(--w-async)' })}<span>event, async</span>${ln({ w: 1.8, c: 'var(--w-data)' })}<span>reads, writes</span>${ln({ d: '6 4', c: 'var(--w-state)' })}<span>effect → state</span><svg viewBox="0 0 34 12"><path d="M2 10H14V2H32" stroke="var(--w-call)" stroke-width="2" fill="none"/><circle cx="14" cy="10" r="3" fill="var(--w-call)"/><circle cx="14" cy="2" r="3" fill="var(--w-call)"/></svg><span>reroute knots</span>${ln({ d: '7 5' })}<span>back-edge ↺</span><svg viewBox="0 0 34 14">${sevShape('high', 8, 7, 6)}${sevShape('med', 24, 8, 6)}</svg><span>High, Medium</span><svg viewBox="0 0 34 14"><rect x="2" y="2" width="30" height="10" rx="3" fill="none" stroke="var(--red)" stroke-width="2"/><rect x="3.5" y="4" width="3" height="6" rx="1.5" fill="var(--red)"/></svg><span>solid outline + edge bar: finding in box</span><span class="smk" style="color:var(--ok)">⑂</span><span>touched by this branch</span>${ln({ d: '3 3', w: 2 })}<span>seen only in traces</span><span class="smk">◆</span><span>writes a state machine</span><span class="smk" style="color:var(--ok)">⛁</span><span>query (Runtime, Data views)</span>${g(S.cur).lens === 'state' ? `<svg viewBox="0 0 34 14"><circle cx="5" cy="7" r="4" fill="var(--ink)"/><path d="M11 7h18" stroke="var(--ink)" stroke-width="1.5"/></svg><span>initial state</span><svg viewBox="0 0 34 14"><rect x="2" y="1" width="30" height="12" rx="6" fill="none" stroke="var(--ink)"/><rect x="5" y="3.5" width="24" height="7" rx="3.5" fill="none" stroke="var(--ink)"/></svg><span>terminal</span><svg viewBox="0 0 34 14"><rect x="2" y="1" width="30" height="12" rx="6" fill="none" stroke="var(--mute)" stroke-dasharray="3 3"/></svg><span>dead (never written)</span><svg viewBox="0 0 34 14"><rect x="2" y="1" width="30" height="12" rx="6" fill="var(--hl)" stroke="var(--red)" stroke-dasharray="4 2"/></svg><span>unknown or impossible</span>${ln({ d: '6 4', c: 'var(--red)' })}<span>unguarded write (from any state)</span>` : ''}`;
}
export function codePanel() {
  const gr = g(S.cur),
    c = gr.layer >= 2 ? codeOf(S.cur) : null;
  if (!c) {
    $('codep').innerHTML =
      `<p class="empty">No code at the ${LAYERS[gr.layer]} layer. Open a Function or Loop box to see its source here, with the trouble overlays.</p>`;
    return;
  }
  const f = F.find(x => x.id === S.sel),
    after = (S.fixed || S.preview === 'after') && c.src === 'fn-chargeCard';
  const fw = f && visible(f) ? witness(f, S.cur) : null,
    wl = new Set(),
    hv = new Set();
  if (fw) gr.nodes.filter(n => fw.has(n.id)).forEach(n => (n.lines || []).forEach(l => wl.add(l)));
  const hn = gr.nodes.find(n => n.id === (S.hover || S.selNode));
  if (hn) (hn.lines || []).forEach(l => hv.add(l));
  let marks = [],
    sev = null;
  if (S.ov) {
    if (after) marks = FIXMARKS;
    else if (f && visible(f) && (MARKS[f.id] || []).some(m => m.f === c.file)) {
      marks = MARKS[f.id];
      sev = status(f) === 'open' ? sevOf(f).s : 'low';
    }
  }
  const other =
    S.ov && !after
      ? F.filter(x => isOpen(x) && x.id !== (f && f.id))
          .map(x => {
            const m = (MARKS[x.id] || []).find(m => m.f === c.file && m.k === 'cause');
            return m ? { line: m.l, f: x } : null;
          })
          .filter(Boolean)
      : [];
  $('codep').innerHTML =
    `<h3>${esc(c.file)}${after ? ' · after fix' : ''}</h3><div class="ovleg"><label><input type="checkbox" id="ovt" ${S.ov ? 'checked' : ''}> Trouble overlays</label>${S.ov ? OVLEG : ''}</div>${codeHTML({ start: c.start, lines: c.lines }, { file: c.file, marks, sev, cur: S.step, other, witness: wl, hover: hv })}${S.ov && other.length ? '<p class="note" style="padding:0 12px">Gutter shapes mark other findings in this file. Click one to open it.</p>' : ''}`;
}
