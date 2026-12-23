import { $, esc } from './env.js';
import { S, defaultTrail, g, isOpen, kids, nodeRoll, sevOf } from './state.js';
import {
  DBQ,
  F,
  G,
  INTEG,
  LAYERS,
  LOGS,
  PLAY,
  PLAYFOR,
  QCHIP,
  RT,
  RTE,
  RTEV,
  SAMPLE,
  SMFN,
  SMFNS,
  SMLOOP,
  SMSYS,
  SMW,
  TABLES,
  TRACE,
  APP,
  DATA_MAP,
  FIRST_FLOW,
  STATES_MAP,
} from './data/index.js';
import {
  NH,
  NW,
  P,
  announce,
  drawFx,
  edgeGeom,
  focusOn,
  hullRect,
  reduce,
  render,
  setGraph,
  sevIcon,
  svg,
  tween,
  view,
} from './map.js';
import { ui } from './chrome.js';
import { app, closeMenus, insets, layout, openCons, showTab } from './shell.js';
import { copy, dialog, moved, ptrs, putDrag, toast } from './actions.js';
import { along } from './layout.js';
import { runScen } from './console.js';

export const MODES = [
  ['logic', 'Logic', '1'],
  ['runtime', 'Runtime', '2'],
  ['data', 'Data', '3'],
  ['states', 'States', '4'],
];
export function LN(gr) {
  return gr.lens === 'state'
    ? 'State machine'
    : gr.lens === 'index'
      ? 'States'
      : gr.lens === 'data'
        ? 'Data'
        : LAYERS[gr.layer];
}
const isPlace = id => !G[id].lens;
export function syncMode() {
  const l = G[S.cur].lens;
  if (l === 'data') S.mode = 'data';
  else if (l === 'state' || l === 'index') S.mode = 'states';
  else {
    S._place = S.cur;
    if (S.mode === 'states') S.mode = 'logic';
  }
}
export function setMode(m) {
  closeMenus();
  const missing = {
    runtime: !Object.keys(RT).length && 'This map has no production data. Connect a source to see it here.',
    data: !DATA_MAP && 'This map has no database in it.',
    states: !STATES_MAP && 'No state machines were found in this app.',
  }[m];
  if (missing) return toast(missing);
  const was = S.mode;
  S.mode = m;
  if (m === 'data') {
    if (G[S.cur].lens !== 'data') setGraph(DATA_MAP, { trail: [DATA_MAP] });
  } else if (m === 'states') {
    const w = S.selNode && SMW[S.cur + '#' + S.selNode];
    if (w) openMachine(w[0], w[1]);
    else if (!['state', 'index'].includes(G[S.cur].lens)) setGraph(STATES_MAP, { trail: [STATES_MAP] });
  } else {
    if (!isPlace(S.cur)) setGraph(S._place || FIRST_FLOW, { trail: defaultTrail(S._place || FIRST_FLOW) });
    else {
      render();
      ui();
    }
    if (m === 'runtime' && was !== 'runtime')
      toast('Runtime from Datadog: env:prod, last 24 h. Boxes over their latency budget glow.');
  }
}
function openMachine(gid, state) {
  S.mode = 'states';
  setGraph(gid, { trail: [STATES_MAP, gid].filter(Boolean), node: state || null });
}
export function vseg() {
  return `<div class="vseg" role="tablist" aria-label="View">${MODES.map(([k, l, key]) => `<button role="tab" data-mode="${k}" aria-selected="${S.mode === k}" title="${l} (${key})">${l}</button>`).join('')}</div>`;
}

/* number formatting */
export const fms = ms =>
  ms == null
    ? '–'
    : ms < 1
      ? '<1 ms'
      : ms < 1000
        ? Math.round(ms) + ' ms'
        : ms < 60000
          ? (ms / 1000).toFixed(1) + ' s'
          : Math.round(ms / 60000) + ' min';
export const frps = r =>
  r >= 100
    ? Math.round(r) + '/s'
    : r >= 1
      ? r.toFixed(1).replace(/\.0$/, '') + '/s'
      : r > 0
        ? (r * 60).toFixed(0) + '/min'
        : '';

/* ---------- drawing hooks used by render() ---------- */
export function nodeX(n) {
  const st = S.play && curStep();
  let c = '';
  if (st && st.g === S.cur && st.n === n.id) c += ' playing' + (st.err ? ' perr' : '');
  if (S.mode === 'runtime') {
    const r = RT[S.cur + '#' + n.id];
    if (r && r.budget && r.p95 > r.budget) c += ' slow';
  }
  if (n.terminal) c += ' term';
  if (n.dead) c += ' dead';
  if (n.unknown) c += ' unk';
  if (n.possible) c += ' poss';
  return c;
}
export function edgeX(e) {
  const st = S.play && curStep();
  return (st && st.g === S.cur && st.from === e.f && st.n === e.t ? 'step' : '') + (e.ung ? ' ung' : '');
}
/* state machine health: open findings whose stack reaches the machine */
export const SMN = { 'st-order': 'status', 'st-cart': 'cart view', 'st-session': 'session' };
function smIssues(m) {
  const fs = F.filter(f => isOpen(f) && f.stack.some(s => s[0] === m));
  return { n: fs.length, hi: fs.some(f => sevOf(f).s === 'high') };
}
function smHealth(ms) {
  let n = 0,
    hi = false;
  ms.forEach(m => {
    const r = smIssues(m);
    n += r.n;
    hi = hi || r.hi;
  });
  return { n, hi, t: n ? `${n} issue${n > 1 ? 's' : ''}` : 'healthy' };
}
/* one string for a box's runtime pill, used for drawing and for reserving its space in layout */
export function rtText(r) {
  const over = r.budget && r.p95 > r.budget;
  return r.note && !r.rps
    ? r.note
    : `p95 ${fms(r.p95)}${over ? ` (${Math.round(r.p95 / r.budget)}×)` : ''}${r.rps ? ' · ' + frps(r.rps) : ''}${r.err ? ' · ' + r.err + '% err' : ''}`;
}
function chip(x, y, txt, cls, attr) {
  if (S.far) {
    const t = /^[◆⛁]/.test(txt) ? txt[0] : txt.split(' · ')[0],
      w = t.length * 10 + 22;
    return `<g class="chipg farc ${cls}" ${attr}><rect x="${x}" y="${y}" width="${w}" height="20" rx="10"/><text x="${x + 11}" y="${y + 15}">${esc(t)}</text></g>`;
  }
  if (txt.length > 33) txt = txt.slice(0, 32) + '…';
  const w = Math.min(250, txt.length * 6.9 + 22);
  return `<g class="chipg ${cls}" ${attr}><rect x="${x}" y="${y}" width="${w}" height="18" rx="9"/><text x="${x + 10}" y="${y + 13}">${esc(txt)}</text></g>`;
}
export function overlay(gr) {
  let o = '';
  const gid = S.cur;
  if (gr.lens === 'state' || SMFN[gid]) {
    const r = hullRect(gr, new Set(gr.nodes.map(n => n.id)), 44);
    if (gr.lens === 'state') {
      const h = smHealth([gid]);
      o += `<text class="smhead${h.hi ? ' bad' : ''}" x="${r.x + 14}" y="${r.y + 20}">◆ score ${gr.score || '?'} · ${gr.flags ? 'flag cluster' : 'machine'} · ${h.t}</text>`;
      for (const n of gr.nodes) {
        const p = P(n),
          x0 = p.x - NW / 2,
          y0 = p.y - NH / 2;
        if (n.terminal)
          o += `<rect class="smterm" x="${x0 - 5}" y="${y0 - 5}" width="${NW + 10}" height="${NH + 10}" rx="22"/>`;
        if (gr.init === n.id)
          o += `<circle class="sminit" cx="${x0 - 34}" cy="${p.y}" r="6"/><path class="sminit" d="M${x0 - 27} ${p.y}h22" marker-end="url(#ar)"/>`;
      }
    }
  }
  if (S.mode === 'runtime') {
    for (const e of gr.edges) {
      const r = RTE[gid + '#' + e.f + '>' + e.t];
      if (!r) continue;
      const { d, m } = edgeGeom(gr, e, false);
      const w = Math.min(14, 2 + Math.log10(r + 1) * 4);
      o += `<path class="flow" d="${d}" stroke-width="${w.toFixed(1)}"/>`;
    }
  }
  for (const n of gr.nodes) {
    if (S._hide && S._hide.has(n.id)) continue;
    const p = P(n),
      k = gid + '#' + n.id,
      x0 = p.x - NW / 2;
    let below = p.y + NH / 2 + 10;
    /* state machine callouts: clear of the outline and selection ring; at far zoom the ◆ in the box strip stands in for them */
    const w = !S.far && SMW[k];
    if (w) {
      const ung = w[3] === '*';
      o += chip(
        x0,
        below,
        w[3]
          ? `◆ ${SMN[w[0]] || G[w[0]].title}: ${w[3] === '*' ? 'any' : w[3]} → ${w[1]}`
          : `◆ ${G[w[0]].title} → ${w[1]}`,
        'smc' + (ung ? ' ung' : ''),
        `data-csm="${w[0]}|${w[1]}" role="button" tabindex="-1" aria-label="Writes ${esc(G[w[0]].title)}: ${esc(w[3] || '')} to ${w[1]}${ung ? ', from any state' : ''}. Open the state machine."`,
      );
      below += 22;
    }
    if (!S.far && SMFNS[gid] && n === gr.nodes[0]) {
      const c = SMFN[gid][0];
      o += chip(
        x0,
        below,
        SMFNS[gid],
        'smc' + (c[2] ? ' ung' : ''),
        `data-csm="${c[0]}" role="button" tabindex="-1" aria-label="${esc(G[c[0]].title)}: ${esc(c[1])}"`,
      );
      below += 22;
    }
    if (!S.far && gid === 'system' && SMSYS[n.id]) {
      const ms = SMSYS[n.id],
        h = smHealth(ms);
      o += chip(
        x0,
        below,
        (ms.length > 1 ? `◆ ${ms.length} state machines` : `◆ ${G[ms[0]].title}`) + ' · ' + h.t,
        'smc' + (h.hi ? ' ung' : ''),
        `data-csm="${ms.length > 1 ? 'index' : ms[0]}" role="button" tabindex="-1"`,
      );
      below += 22;
    }
    if (gr.lens === 'index' && n.child && G[n.child]) {
      const h = smHealth([n.child]);
      o += chip(x0, below, h.t, 'smc' + (h.hi ? ' ung' : ''), `data-csm="${n.child}" role="button" tabindex="-1"`);
      below += 22;
    }
    if (SMLOOP[k]) {
      const [m, a, b] = SMLOOP[k],
        y = below + 2,
        bad = a === '*';
      o += `<g class="smmini${bad ? ' ung' : ''}" data-csm="${m}|${b}" role="button" tabindex="-1"><rect x="${x0}" y="${y}" width="64" height="20" rx="10"/><text x="${x0 + 32}" y="${y + 14}" text-anchor="middle">${esc(bad ? 'any' : a)}</text><path d="M${x0 + 66} ${y + 10}h22" marker-end="url(#ar)"/><rect x="${x0 + 92}" y="${y}" width="64" height="20" rx="10"/><text x="${x0 + 124}" y="${y + 14}" text-anchor="middle">${esc(b)}</text><text class="cap" x="${x0 + 162}" y="${y + 14}">◆ ${esc(SMN[m] || G[m].title)}</text></g>`;
      below += 26;
    }
    /* queries */
    if ((S.mode === 'data' || S.mode === 'runtime') && QCHIP[k] && DATA_MAP) {
      const q = QCHIP[k];
      o += chip(
        x0,
        below,
        '⛁ ' + q[0],
        'qc ' + q[1],
        `data-cgo="${DATA_MAP}:${(G[DATA_MAP].nodes.find(m => m.go === gid + ':' + n.id) || { id: k.includes('Receipt') || k.includes('receipt') ? 'c-receipt' : 't-orders' }).id}"`,
      );
      below += 22;
    }
    /* runtime metrics */
    if (S.mode === 'runtime') {
      const r = RT[k];
      if (r) {
        const over = r.budget && r.p95 > r.budget;
        if (over)
          o += `<rect class="heat" x="${x0 - 6}" y="${p.y - NH / 2 - 6}" width="${NW + 12}" height="${NH + 12}" rx="13"/>`;
        /* the metrics now live in the box's detail strip; far zoom keeps a compact pill */
        if (S.far) o += chip(x0, p.y - NH / 2 - 36, rtText(r), 'rtc' + (over ? ' over' : ''), '');
      }
    }
  }
  return o;
}
export function fxX() {
  if (!S.play || !S.tok) return '';
  return `<circle class="tok${S.tok.err ? ' err' : ''}" cx="${S.tok.x.toFixed(1)}" cy="${S.tok.y.toFixed(1)}" r="9"/><circle class="tokr" cx="${S.tok.x.toFixed(1)}" cy="${S.tok.y.toFixed(1)}" r="16"/>`;
}

/* ---------- play-through ---------- */
const curStep = () => S.play && PLAY[S.play.k].steps[S.play.i];
let playT = null,
  tokRaf = null;
export function playOpen(k) {
  closeMenus();
  k = k || PLAYFOR(S.cur);
  if (!PLAY[k]) return toast('This map has nothing to play through yet.');
  S.play = { k, i: -1, on: false, speed: 1 };
  S.selNode = null;
  app.classList.add('playing');
  $('player').hidden = false;
  if (S.mobile && S.snap !== 'peek') S.snap = 'peek';
  layout();
  playUI();
  playGo(0);
  setTimeout(() => $('pPlay').focus({ preventScroll: true }), 0);
}
export function playClose() {
  clearTimeout(playT);
  cancelAnimationFrame(tokRaf);
  S.play = null;
  S.tok = null;
  app.classList.remove('playing');
  $('player').hidden = true;
  render();
  ui();
  layout();
}
export function playGo(i) {
  const sc = PLAY[S.play.k];
  i = Math.max(0, Math.min(sc.steps.length - 1, i));
  S.play.i = i;
  const st = sc.steps[i];
  const anim = () => {
    const gr = g(S.cur),
      to = gr.nodes.find(n => n.id === st.n),
      fr = st.from && gr.nodes.find(n => n.id === st.from);
    cancelAnimationFrame(tokRaf);
    if (!to) {
      S.tok = null;
      drawFx();
      return;
    }
    const b = P(to);
    if (!fr || reduce) {
      S.tok = { ...b, err: st.err };
      drawFx();
      return;
    }
    const a = P(fr),
      t0 = performance.now(),
      ms = 520 / S.play.speed;
    const ed = gr.edges.find(x => x.f === st.from && x.t === st.n),
      rp = ed && ed._pts ? ed._pts : [a, b];
    const f = t => {
      if (!S.play) return;
      const u = Math.min(1, (t - t0) / ms),
        e = u < 0.5 ? 2 * u * u : 1 - (-2 * u + 2) ** 2 / 2,
        q = along(rp, e);
      S.tok = { x: q.x, y: q.y, err: st.err && u >= 1 };
      drawFx();
      if (u < 1) tokRaf = requestAnimationFrame(f);
    };
    tokRaf = requestAnimationFrame(f);
  };
  if (S.cur !== st.g) {
    S.tok = null;
    setGraph(st.g, { trail: defaultTrail(st.g) });
    setTimeout(anim, reduce ? 0 : 380);
  } else {
    render();
    ui();
    anim();
  }
  /* keep the step in view */
  const n = g(st.g).nodes.find(m => m.id === st.n);
  if (n && S.cur === st.g) {
    const p = P(n),
      sx = view.x + p.x * view.k,
      sy = view.y + p.y * view.k,
      ins = insets();
    if (sx < ins.l || sx > app.clientWidth - ins.r || sy < ins.t || sy > app.clientHeight - ins.b)
      tween(focusOn(n, view.k), 260);
  }
  playUI();
  announce(`Step ${i + 1} of ${sc.steps.length}. ${st.txt}`);
  clearTimeout(playT);
  if (S.play.on) {
    if (i < sc.steps.length - 1) playT = setTimeout(() => playGo(S.play.i + 1), 1700 / S.play.speed);
    else {
      S.play.on = false;
      playUI();
    }
  }
}
export function playToggle() {
  if (!S.play) return;
  S.play.on = !S.play.on;
  const n = PLAY[S.play.k].steps.length;
  if (S.play.on && S.play.i >= n - 1) playGo(0);
  else if (S.play.on) playT = setTimeout(() => playGo(S.play.i + 1), 500 / S.play.speed);
  else clearTimeout(playT);
  playUI();
}
function smState() {
  const sc = PLAY[S.play.k];
  let s = null;
  for (let j = 0; j <= S.play.i; j++) if (sc.steps[j].st) s = sc.steps[j].st;
  return s;
}
function playUI() {
  if (!S.play) return;
  const sc = PLAY[S.play.k],
    st = sc.steps[S.play.i] || sc.steps[0],
    n = sc.steps.length,
    tot = sc.steps[n - 1].t || 1,
    ss = smState();
  $('pSel').value = S.play.k;
  $('pStep').textContent = `${S.play.i + 1} / ${n}`;
  $('pTime').textContent = `${fms(st.t)} / ${fms(tot)}`;
  $('pTxt').textContent = st.txt;
  $('pTxt').classList.toggle('err', !!st.err);
  $('pSm').innerHTML = ss
    ? `<button class="smb" data-sm="${sc.sm}|${ss}" title="Open the state machine">◆ ${esc(G[sc.sm].title)}: <b>${esc(ss)}</b></button>`
    : '';
  $('pSrc').textContent = sc.src;
  $('pPlay').innerHTML = S.play.on ? '❚❚' : '▶';
  $('pPlay').setAttribute('aria-label', S.play.on ? 'Pause' : 'Play');
  $('pRange').max = n - 1;
  $('pRange').value = S.play.i;
  $('pRange').setAttribute('aria-valuetext', `Step ${S.play.i + 1}: ${st.txt}`);
  $('pTicks').innerHTML = sc.steps
    .map(
      (s, j) =>
        `<span class="${s.err ? 'e' : s.slow ? 's' : ''}${j <= S.play.i ? ' done' : ''}" style="left:${(n > 1 ? j / (n - 1) : 0) * 100}%"></span>`,
    )
    .join('');
  $('pSpeed').textContent = S.play.speed + '×';
}

/* ---------- inspector additions ---------- */
function spark(seed, hot) {
  let v = [],
    x = (seed % 7) + 3;
  for (let i = 0; i < 24; i++) {
    x = Math.max(1, x + ((seed * (i + 3)) % 5) - 2 + (hot && i > 16 ? 3 : 0));
    v.push(x);
  }
  const mx = Math.max(...v);
  return `<svg class="spark" viewBox="0 0 120 28" aria-hidden="true"><polyline points="${v.map((y, i) => `${(i * 5).toFixed(0)},${(26 - (y / mx) * 22).toFixed(1)}`).join(' ')}" fill="none" stroke="${hot ? 'var(--red)' : 'var(--ok)'}" stroke-width="1.6"/></svg>`;
}
function waterfall() {
  const T = TRACE;
  return `<div class="wf"><div class="wfh"><b>${esc(T.title)}</b><span class="meta">trace ${T.id} · ${fms(T.total)} · ${esc(T.when)}</span></div>
 ${T.spans
   .map(([svc, name, st, dur, node, err, depth]) => {
     const [gid, nid] = node.split('#');
     return `<button class="wfr" data-go="${gid}:${nid}" title="Show ${esc(name)} on the map"><span class="wfl" style="padding-left:${depth * 10}px"><small>${esc(svc)}</small> ${esc(name)}</span><span class="wft"><span class="wfb${err ? ' e' : ''}" style="left:${((st / T.total) * 100).toFixed(2)}%;width:${Math.max(0.8, (dur / T.total) * 100).toFixed(2)}%"></span></span><span class="wfd">${fms(dur)}</span></button>`;
   })
   .join('')}
 <div class="acts"><button class="go2" data-play="declined">▶ Play this trace on the map</button><button class="go2" data-copy="ddq">Copy Datadog query</button></div></div>`;
}
export function rtEv(f) {
  const ev = RTEV[f.id];
  if (!ev) return '';
  return `<div class="fact rtev"><div class="lab"><b>Runtime</b><span class="pill base">datadog · env:prod · 24 h</span><span class="pill" style="color:var(--new)">seen in production</span></div><ul class="why">${ev.map(x => `<li>${esc(x)}</li>`).join('')}</ul>${f.id === 'wh-7f3a' ? waterfall() : ''}${PLAYFOR(f.stack[f.stack.length - 1][0]) && f.id !== 'wh-7f3a' ? `<div class="acts"><button class="go2" data-play="${f.id === 'wh-2b77' ? 'replay' : f.id === 'wh-e612' ? 'cart' : f.id === 'wh-c3e8' || f.id === 'wh-d202' ? 'approved' : 'declined'}">▶ Play it through</button></div>` : ''}</div>`;
}
export function nodeExtra(gid, n) {
  const k = gid + '#' + n.id,
    gr = G[gid];
  let h = '';
  const NOTE = {
    terminal: 'Terminal state (double border): nothing should move an order out of it.',
    dead: 'Dead state (dashed grey): declared but never written (WH035).',
    unknown:
      'Unknown state (red dashed): written by code but not in the declared set (WH034), or an impossible flag combination (WH031).',
    possible: 'Possible machine (score 3 to 4): drawn faint, never reported as a finding on its own.',
  };
  Object.keys(NOTE).forEach(x => {
    if (n[x]) h += `<p class="note">${NOTE[x]}</p>`;
  });
  const sg = gr.lens === 'state' ? gr : gr.lens === 'index' && n.child ? G[n.child] : null;
  if (sg && sg.score)
    h += `<div class="smbox"><b>◆ Candidate score ${sg.score} · ${sg.score >= 5 ? 'machine' : 'possible'}</b><span class="meta">${esc(sg.scoreWhy || '')}</span><span class="meta">5 or more is a machine; 3 to 4 is drawn faint as possible.</span></div>`;
  if (gr.flags && gr.lens === 'state')
    h += `<p style="margin:10px 0 4px;font-weight:600">Flag combinations (${gr.flags.rows.length})</p><table class="fgrid"><tr>${gr.flags.names.map(x => `<th>${esc(x)}</th>`).join('')}<th>state</th></tr>${gr.flags.rows.map(r => `<tr class="${/impossible/.test(r[3]) ? (/WH031/.test(r[3]) ? 'bad' : 'imp') : /unnamed/.test(r[3]) ? 'unn' : ''}">${r.map(c => `<td>${esc(c)}</td>`).join('')}</tr>`).join('')}</table>`;
  if (SMFN[gid])
    h += SMFN[gid]
      .map(
        c =>
          `<div class="smbox"><b>◆ ${esc(G[c[0]].title)}</b><span class="meta">${esc(c[1])}</span><button class="go2" data-sm="${c[0]}">Open the state machine</button></div>`,
      )
      .join('');
  const w = SMW[k];
  if (w)
    h += `<div class="smbox"><b>◆ Writes ${esc(G[w[0]].title)} → ${esc(w[1])}</b><span class="meta">${esc(w[2])}</span><button class="go2" data-sm="${w[0]}|${w[1]}">Open the state machine</button></div>`;
  if (gid === 'system' && SMSYS[n.id])
    h += `<div class="smbox"><b>◆ Owns ${SMSYS[n.id].map(m => esc(G[m].title)).join(', ')}</b>${SMSYS[n.id].map(m => `<button class="go2" data-sm="${m}">${esc(G[m].title)}</button>`).join('')}</div>`;
  if (gr.lens === 'state') {
    const by = Object.entries(SMW).filter(([, v]) => v[0] === gid && v[1] === n.id);
    h += `<p style="margin:10px 0 4px;font-weight:600">Written by</p>${n.writer ? `<ul class="why"><li><code>${esc(n.writer)}</code></li></ul>` : by.length ? `<ul class="why">${by.map(([kk, v]) => `<li><button class="cite" data-go="${kk.replace('#', ':')}">${esc(G[kk.split('#')[0]].nodes.find(m => m.id === kk.split('#')[1]).label)}</button> <span class="meta">${esc(v[2])}</span></li>`).join('')}</ul>` : '<p class="note">No code writes this state directly. It may be set by SQL or another service.</p>'}`;
  }
  if (gr.lens === 'data') {
    const qs = Object.entries(DBQ).filter(([kk]) => kk.endsWith('>' + n.id) || kk.startsWith(n.id + '>'));
    if (n.go) h += `<div class="acts"><button class="go" data-go="${n.go}">Show in the flow</button></div>`;
    const T = TABLES[n.id];
    if (T)
      h += `<p style="margin:10px 0 2px;font-weight:600">Columns</p><p class="meta">${T.cols.map(esc).join(' · ')}</p><p style="margin:8px 0 2px;font-weight:600">Indexes</p><p class="meta">${T.idx.map(esc).join(' · ')}</p>${T.note ? `<p class="note">${esc(T.note)}</p>` : ''}${T.sm ? `<button class="go2" data-sm="${T.sm}">◆ Open ${esc(G[T.sm].title)}</button>` : ''}`;
    h +=
      `<p style="margin:12px 0 4px;font-weight:600">Queries (${qs.length})</p>` +
      qs
        .map(([kk, q]) => {
          const f = q.issue && F.find(x => x.id === q.issue);
          return `<div class="qbox${f && isOpen(f) ? ' bad' : ''}"><pre class="sql">${esc(q.sql)}</pre><p class="meta">${esc(q.calls)} · p95 ${fms(q.p95)} · ${esc(q.plan)}</p><p class="note" style="margin:4px 0">${esc(q.logic)}</p>${f ? `<button class="cite" data-f="${f.id}">${esc(f.rule)} ${esc(f.title)}</button> ` : ''}${q.sm ? `<button class="cite" data-sm="${q.sm[0]}|${q.sm[1]}">◆ ${esc(G[q.sm[0]].title)} → ${esc(q.sm[1])}</button>` : ''}</div>`;
        })
        .join('');
  }
  const q = QCHIP[k];
  if (q && gr.lens !== 'data')
    h += `<div class="qbox${q[1] === 'crit' ? ' bad' : ''}"><b>⛁ ${esc(q[0])}</b> <button class="cite" data-mode="data">open the data map</button></div>`;
  const r = RT[k];
  if (r) {
    const over = r.budget && r.p95 > r.budget;
    h += `<div class="rtcard"><div class="lab"><b>Runtime</b><span class="pill base">datadog · env:prod · 24 h</span></div>
  <div class="stats"><div class="${over ? 'bad' : ''}"><b>${fms(r.p95)}</b>p95${r.budget ? ` · budget ${fms(r.budget)}` : ''}</div><div><b>${frps(r.rps) || '–'}</b>calls</div><div class="${r.err > 2 ? 'bad' : ''}"><b>${r.err}%</b>errors</div></div>${spark(n.id.length * 7 + ((r.p95 | 0) % 13), over)}
  ${r.note ? `<p class="note" style="margin:4px 0">${esc(r.note)}</p>` : ''}${(LOGS[k] || []).length ? `<p style="margin:8px 0 2px;font-weight:600;font-size:13.5px">Top log patterns</p><ul class="logs">${LOGS[k].map(l => `<li><span class="lv ${l[0]}">${l[0]}</span> <code>${esc(l[2])}</code> <span class="meta">×${l[1].toLocaleString('en-US')}</span></li>`).join('')}</ul>` : ''}
  ${TRACE?.spans.some(s => s[4] === k) ? `<details ${S.wf ? 'open' : ''} class="wfd2"><summary>Slowest trace through this box</summary>${waterfall()}</details>` : ''}
  <div class="acts"><button class="go2" data-play="${PLAYFOR(gid)}">▶ Play through</button><button class="go2" data-copy="ddq">Copy Datadog query</button></div></div>`;
  }
  return h;
}

/* ---------- integrations and the system switcher ---------- */
export function integ() {
  closeMenus();
  dialog(
    'Integrations',
    `<p class="note">Runtime data turns guesses into measurements: real call rates on every arrow, latency on every box, and findings marked "seen in production". whorl stores aggregates and parameterized query text only, never raw log lines or request data.</p>
 <table class="integ"><tbody>${INTEG.map(i => `<tr><td><b>${esc(i.name)}</b><br><span class="note">${esc(i.what)}</span></td><td><span class="pill ${i.state === 'connected' ? 'new' : 'base'}">${i.state}</span>${i.last ? `<br><span class="note">${esc(i.last)}</span>` : ''}</td><td class="note">${esc(i.via)}${i.scope ? `<br>${esc(i.scope)}` : ''}${i.counts ? `<br>${esc(i.counts)}` : ''}</td></tr>`).join('')}</tbody></table>
 <h3 style="margin:14px 0 6px">What /whorl:ingest reads from Datadog</h3><table><tbody>
 <tr><td><code>search_datadog_spans</code>, <code>aggregate_spans</code></td><td>Call rates, p95 and errors per box and arrow; arrows seen only in traces${SAMPLE ? ' (risk-svc)' : ''}</td></tr>
 <tr><td><code>get_datadog_trace</code></td><td>Slow traces for the waterfall and play-through</td></tr>
 <tr><td><code>analyze_datadog_logs</code></td><td>Log patterns per box, and state changes seen in logs${SAMPLE ? ' (FULFILLED → PAID)' : ''}</td></tr>
 <tr><td><code>get_datadog_database_query_performance</code>, <code>…_explain_plans</code>, <code>…_schemas</code></td><td>The data map: query signatures, plans, indexes</td></tr>
 <tr><td><code>search_datadog_entities</code></td><td>Services and owners, to name boxes and spot services with no code here</td></tr></tbody></table>
 ${SAMPLE ? '<div class="acts"><button class="go2" data-scen-open="ingest">Play the ingest in the console</button></div>' : ''}`,
  );
}
export function openSys(x, y) {
  const m = $('ctx');
  const sys = G.system.nodes.filter(n => kids(n).length);
  let h = `<div class="mh"><b>Go to a system</b><small>${esc(APP.name)} · ${sys.length} services, ${G.system.nodes.filter(n => n.kind === 'ext').length} external</small></div><button role="menuitem" data-cx="g:system">Overview: ${esc(APP.name)}<kbd>System</kbd></button>`;
  h += sys
    .map(n => {
      const r = nodeRoll(n);
      return `<button role="menuitem" data-cx="${kids(n).length === 1 ? 'g:' + kids(n)[0] : 'n:system:' + n.id}"><span>${r.high ? sevIcon('high') : r.med ? sevIcon('med') : '<span style="display:inline-block;width:14px"></span>'} ${esc(n.label)}</span><kbd>${kids(n).length} flow${kids(n).length > 1 ? 's' : ''}</kbd></button>`;
    })
    .join('');
  if (S.mobile) h += `<button role="menuitem" data-cx="tree">Layer tree</button>`;
  h += `<hr><div class="mlab">Other maps</div>`;
  if (STATES_MAP) h += `<button role="menuitem" data-cx="mode:states">◆ State machines<kbd>4</kbd></button>`;
  if (DATA_MAP)
    h += `<button role="menuitem" data-cx="mode:data">⛁ ${esc(G[DATA_MAP].title.split(' · ')[0])} data map<kbd>3</kbd></button>`;
  h += `<button role="menuitem" data-cx="integ">Integrations…</button>`;
  const traced = G.system.nodes.filter(n => n.traceOnly);
  if (traced.length)
    h +=
      `<hr><div class="mlab">Seen in traces, no code here</div>` +
      traced
        .map(n => `<button role="menuitem" data-cx="rt:${n.id}">${esc(n.label)}<kbd>Runtime</kbd></button>`)
        .join('');
  m.innerHTML = h;
  closeMenus('ctx');
  m.hidden = false;
  $('seltb').hidden = true;
  if (!S.mobile) {
    m.style.left = x + 'px';
    m.style.top = y + 'px';
  } else {
    m.style.left = '';
    m.style.top = '';
  }
  setTimeout(() => m.querySelector('button')?.focus({ preventScroll: true }), 0);
}

export function init() {
  /* ================= VIEWS, STATE CALLOUTS, RUNTIME OVERLAY, PLAY-THROUGH ================= */
  Object.assign(S, { mode: 'logic', play: null, tok: null, wf: false, _place: null });
  (function () {
    const d = document.createElement('div');
    d.className = 'player hud';
    d.id = 'player';
    d.hidden = true;
    d.setAttribute('role', 'region');
    d.setAttribute('aria-label', 'Play through');
    d.innerHTML = `<div class="pcap"><span class="pstep" id="pStep"></span><span class="ptxt" id="pTxt" aria-live="off"></span><span id="pSm"></span></div>
 <div class="prow"><select id="pSel" aria-label="Scenario">${Object.entries(PLAY)
   .map(([k, v]) => `<option value="${k}">${esc(v.title)}</option>`)
   .join('')}</select>
 <button class="hb sm" id="pFirst" aria-label="First step" title="First step (Home)">⏮</button><button class="hb sm" id="pPrev" aria-label="Previous step" title="Previous step (←)">‹</button><button class="hb pp" id="pPlay" aria-label="Play" title="Play or pause (Space)">▶</button><button class="hb sm" id="pNext" aria-label="Next step" title="Next step (→)">›</button><button class="hb sm" id="pLast" aria-label="Last step" title="Last step (End)">⏭</button>
 <div class="ptrack"><div class="pticks" id="pTicks" aria-hidden="true"></div><input type="range" id="pRange" min="0" max="1" step="1" value="0" aria-label="Step"></div>
 <span class="ptime" id="pTime"></span><button class="hb sm spd" id="pSpeed" aria-label="Speed" title="Speed">1×</button><button class="hb sm" id="pX" aria-label="Close player" title="Close (Esc)">×</button></div>
 <div class="psrc note" id="pSrc"></div>`;
    app.insertBefore(d, $('seltb'));
  })();
  $('pSel').onchange = e => {
    S.play.k = e.target.value;
    S.play.on = false;
    playGo(0);
  };
  $('pFirst').onclick = () => playGo(0);
  $('pPrev').onclick = () => playGo(S.play.i - 1);
  $('pNext').onclick = () => playGo(S.play.i + 1);
  $('pLast').onclick = () => playGo(1e9);
  $('pPlay').onclick = playToggle;
  $('pX').onclick = playClose;
  $('pRange').oninput = e => playGo(+e.target.value);
  $('pSpeed').onclick = () => {
    const v = [0.5, 1, 2, 4];
    S.play.speed = v[(v.indexOf(S.play.speed) + 1) % v.length];
    playUI();
  };
  $('ctx').addEventListener('click', e => {
    const b = e.target.closest('[data-cx]');
    if (!b) return;
    const k = b.dataset.cx;
    if (k.startsWith('g:')) {
      S.mode = S.mode === 'states' || S.mode === 'data' ? 'logic' : S.mode;
      setGraph(k.slice(2));
    } else if (k.startsWith('n:')) {
      const [, gg, nn] = k.split(':');
      setGraph(gg, { node: nn });
    } else if (k === 'tree') showTab('layers', { snap: 'half' });
    else if (k.startsWith('mode:')) setMode(k.slice(5));
    else if (k === 'integ') integ();
    else if (k === 'rt:risk') {
      S.mode = 'runtime';
      setGraph('system', { node: 'risk' });
    }
  });

  /* ---------- events ---------- */
  document.addEventListener('click', e => {
    const t = e.target.closest('[data-mode],[data-sm],[data-play],[data-sys],[data-scen-open],[data-copy="ddq"]');
    if (!t) return;
    const d = t.dataset;
    if (d.mode) setMode(d.mode);
    else if (d.sm) {
      if (d.sm === 'index') {
        setMode('states');
      } else {
        const [m, st] = d.sm.split('|');
        openMachine(m, st);
      }
    } else if (d.play) playOpen(d.play);
    else if (d.sys !== undefined) {
      if (!$('ctx').hidden && $('ctx').dataset.sys) {
        closeMenus();
        $('ctx').dataset.sys = '';
        return;
      }
      const cr = $('crumbs').getBoundingClientRect(),
        a = app.getBoundingClientRect();
      openSys(Math.max(12, cr.left - a.left - 8), cr.bottom - a.top + 14);
      $('ctx').dataset.sys = '1';
    } else if (d.scenOpen) {
      $('dlg').classList.remove('on');
      openCons('term');
      runScen(d.scenOpen);
    } else if (d.copy === 'ddq')
      copy('service:shopfront-payments resource_name:"POST /checkout" @duration:>3s env:prod', 'the Datadog query');
  });
  /* clicks on SVG chips: the map's own pointer handler selects boxes, so catch chips first */
  svg.addEventListener(
    'pointerup',
    e => {
      const c = document
        .elementFromPoint(e.clientX, e.clientY)
        ?.closest('.chipg[data-csm],.chipg[data-cgo],.smmini[data-csm]');
      if (!c || moved > 4) return;
      e.stopImmediatePropagation();
      ptrs.delete(e.pointerId);
      putDrag(null);
      if (c.dataset.csm) {
        if (c.dataset.csm === 'index') setMode('states');
        else {
          const [m, st] = c.dataset.csm.split('|');
          openMachine(m, st);
        }
      } else {
        const [gg, nn] = c.dataset.cgo.split(':');
        setGraph(gg, { node: nn });
      }
    },
    true,
  );
}
