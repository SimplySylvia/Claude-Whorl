import { $, esc, IS_MAC, MODK } from './env.js';
import { S, SEVS, ST, defaultTrail, g, isOpen, kids, sevOf, status, visible, witness } from './state.js';
import {
  NH,
  NW,
  P,
  WG,
  announce,
  apply,
  busy,
  drawFx,
  enter,
  fit,
  fitV,
  putFitV,
  putView,
  reduce,
  render,
  setGraph,
  sevIcon,
  svg,
  tween,
  up,
  view,
  wireGroup,
  world,
  zoomAt,
} from './map.js';
import { EXP, OROWS, outline, putOSEL, setView, showItem, treeKey } from './outline.js';
import { F, G, FIRST_FLOW, START } from './data/index.js';
import { codePanel, miniArea, miniGo, ui } from './chrome.js';
import {
  CMDS,
  app,
  closeMenus,
  closePal,
  insets,
  itabs,
  layout,
  openCons,
  openCtx,
  openMenu,
  openPal,
  selectFinding,
  showTab,
  zoomSel,
  zoomTo,
} from './shell.js';
import { detail, panel, shown } from './findings.js';
import { MER, drawer, runScen } from './console.js';
import { DIFF } from './demo/sample.js';
import { LN, MODES, playClose, playGo, playOpen, playToggle, setMode } from './views.js';
import { ensureLayout, segHits } from './layout.js';

/* ================= ACTIONS ================= */
export function toast(t) {
  const e = $('toast');
  e.textContent = t;
  e.classList.add('on');
  clearTimeout(toast.t);
  toast.t = setTimeout(() => e.classList.remove('on'), 2600);
}
export function dialog(title, html) {
  $('dlgt').textContent = title;
  $('dlgb').innerHTML = html;
  $('dlg').classList.add('on');
  $('dlgx').focus();
}
export async function copy(text, what) {
  try {
    await navigator.clipboard.writeText(text);
    toast(`Copied ${what}.`);
  } catch (e) {
    dialog(
      `Copy ${what}`,
      `<p class="note">Your browser blocked the clipboard. Select all and copy:</p><textarea readonly>${esc(text)}</textarea>`,
    );
  }
}
function goNode(gid, nid) {
  if (S.view !== 'map') setView('map');
  setGraph(gid, { node: nid });
}
export function pickFinding(id) {
  const f = F.find(x => x.id === id);
  if (!f) return;
  S.drill = true;
  S.itab = 'find';
  if (S.mobile && S.snap === 'peek') S.snap = 'half';
  else if (!S.mobile) S.rp = true;
  layout();
  $('ibody').scrollTop = 0;
  if (S.sel === id) {
    render();
    ui();
    return;
  }
  S.sel = id;
  S.step = null;
  S.ask = null;
  S.askA = null;
  S.dis = null;
  S.fixOpen = false;
  S.rej = false;
  const inStack = f.stack.some(s => s[0] === S.cur);
  if (inStack) {
    render();
    ui();
  } else {
    const last = f.stack[f.stack.length - 1][0];
    setGraph(last);
  }
}
function act(a) {
  const f = F.find(x => x.id === S.sel);
  if (a === 'preview') {
    if (S.dtab === 'term' && !f) return;
    S.sel = 'wh-7f3a';
    S.fixOpen = !S.fixOpen || !!(a && !f);
    if (!S.fixOpen) S.preview = null;
    const last = 'lp-charge';
    S.drill = true;
    S.itab = 'find';
    if (S.mobile && S.snap !== 'full') S.snap = 'full';
    else S.rp = true;
    layout();
    if (S.cur !== last) setGraph(last);
    else {
      render();
      ui();
    }
    setTimeout(() => {
      const p = [...$('detail').querySelectorAll('.pop')].pop();
      $('ibody').scrollTop = S.fixOpen && p ? p.offsetTop - 12 : 0;
    }, 0);
  } else if (a === 'fixc') copy(`/whorl:fix ${f.id}`, 'the fix command');
  else if (a === 'ask') {
    S.ask = S.ask === f.id ? null : f.id;
    S.askA = null;
    detail();
  } else if (a === 'copyask')
    copy(
      `Using whorl, explain finding ${f.id} (${f.rule}, ${f.file}). Is it real, what calls it, and what would a safe fix change?`,
      'the prompt',
    );
  else if (a === 'dismiss') {
    S.dis = S.dis === f.id ? null : f.id;
    detail();
    setTimeout(() => $('disf')?.querySelector('input')?.focus(), 0);
  } else if (a === 'discancel') {
    S.dis = null;
    detail();
  } else if (a === 'restore') {
    ST[f.id] = 'open';
    delete f.dismiss;
    render();
    ui();
    toast('Restored. It will show on the next rebuild too.');
  } else if (a === 'mer') copy(MER(), 'Mermaid for this layer');
  else if (a === 'accept') {
    S.fixed = true;
    S.fixOpen = false;
    S.preview = null;
    render();
    ui();
    drawer();
    toast('Fix merged. WH012a, WH016 and WH020 are fixed; the map is redrawn from the new graph.');
  } else if (a === 'reject') {
    S.rej = true;
    detail();
  } else if (a === 'rejx') {
    S.rej = false;
    detail();
  } else if (a === 'copypatch') copy(DIFF.map(([k, t]) => k + t).join('\n'), 'the patch');
  else if (a === 'ctx') {
    openCons('ctx');
  } else if (a === 'back') {
    S.drill = false;
    S.step = null;
    panel();
    itabs();
    $('ibody').scrollTop = 0;
  }
}
export function keys() {
  const K = [
    ['Navigate', ''],
    ['Drag the canvas, Shift + scroll, or two-finger scroll', 'Pan'],
    ['Scroll wheel, or pinch', 'Zoom (keep zooming into a box to enter it)'],
    ['Space + drag, or H', 'Hand tool: pan without selecting'],
    ['V', 'Select tool'],
    ['Double-click a box, or Enter', 'Go down a layer'],
    ['Esc', 'Close, deselect, then go up a layer'],
    ['⇧1 / ⇧2 / ⇧0', 'Zoom to fit / to selection / to 100%'],
    [MODK + '+ / ' + MODK + '−', 'Zoom in, out'],
    ['← ↑ → ↓', 'Move between boxes'],
    ['Panels', ''],
    [MODK + 'K or /', 'Search and commands'],
    ['O', 'Layers panel'],
    ['I', 'Inspector'],
    ['`', 'Session console'],
    ['M', 'Minimap'],
    ['F', 'Findings only'],
    ['T', 'Health heat map'],
    ['1 2 3 4', 'Views: Logic, Runtime, Data, States'],
    ['P', 'Play through (Space pauses, ← → step)'],
    ['[ ]', 'Previous or next finding'],
    [MODK + '\\', 'Hide the interface'],
    ['Right-click a box', 'Its menu'],
    ['?', 'This list'],
  ];
  dialog(
    'Keyboard shortcuts',
    `<table><tbody>${K.map(r => (r[1] ? `<tr><td><span class="kbd">${r[0]}</span></td><td>${r[1]}</td></tr>` : `<tr><th colspan="2">${r[0]}</th></tr>`)).join('')}</tbody></table><p class="note">On a phone: drag to pan, pinch to zoom, double-tap to go down, long-press for a box's menu, back gesture to go up.</p>`,
  );
}

/* search and commands (palette) */
const IDX = [];
let RS = [],
  RI = 0;
function palItems(q) {
  const fs = F.filter(f => visible(f)).map(f => ({
    k: 'Finding',
    f: f.id,
    t: f.title,
    s: `${f.rule} · ${f.file} · ${status(f)}`,
    sv: sevOf(f).s,
  }));
  const cs = CMDS.map(c => ({ k: 'Command', t: c[0], s: '', kb: c[1], run: c[2] }));
  if (!q)
    return [
      { h: 'Open findings' },
      ...fs
        .filter(x => status(F.find(f => f.id === x.f)) === 'open')
        .sort((a, b) => SEVS.indexOf(b.sv) - SEVS.indexOf(a.sv))
        .slice(0, 4),
      { h: 'Commands' },
      ...cs.slice(0, 6),
    ];
  const all = [...IDX, ...fs, ...cs].filter(x => (x.t + ' ' + x.s).toLowerCase().includes(q));
  return all
    .sort(
      (a, b) =>
        b.t.toLowerCase().startsWith(q) - a.t.toLowerCase().startsWith(q) ||
        (a.gid && b.gid ? G[a.gid].layer - G[b.gid].layer : 0),
    )
    .slice(0, 12);
}
export function search() {
  const q = $('q').value.trim().toLowerCase(),
    items = palItems(q);
  RS = items.filter(x => !x.h);
  RI = 0;
  let i = 0;
  $('results').innerHTML = RS.length
    ? items
        .map(x =>
          x.h
            ? `<li class="grp2" role="presentation">${x.h}</li>`
            : `<li role="option" id="r${i}" aria-selected="${i === RI}" data-ri="${i++}"><span class="k">${x.k}</span>${x.sv ? sevIcon(x.sv) : ''}<span class="tx">${esc(x.t)}${x.s ? `<small>${esc(x.s)}</small>` : ''}</span>${x.kb ? `<kbd>${esc(x.kb)}</kbd>` : ''}</li>`,
        )
        .join('')
    : '<li role="option" aria-disabled="true">No match. Try a function, file, rule (WH012) or command.</li>';
  $('sbox').setAttribute('aria-expanded', 'true');
  $('q').setAttribute('aria-activedescendant', 'r' + RI);
}
function pick(i) {
  const r = RS[i];
  if (!r) return;
  closePal();
  if (r.run) r.run();
  else if (r.f) selectFinding(r.f);
  else {
    goNode(r.gid, r.nid);
    svg.focus({ preventScroll: true });
  }
}
function search2() {
  $('results')
    .querySelectorAll('[data-ri]')
    .forEach((li, i) => li.setAttribute('aria-selected', i === RI));
  $('q').setAttribute('aria-activedescendant', 'r' + RI);
  $('r' + RI)?.scrollIntoView({ block: 'nearest' });
}
/* map pointer + keyboard */
export let ptrs = new Map(),
  drag = null,
  pinch = null,
  moved = 0,
  lastTap = {},
  lpT = null,
  lpFired = false,
  lpUp = 0;
const panOnly = () => S.tool === 'hand' || S.space;
/* Touch model (researched against Figma, tldraw and Mapbox; see the spec's "Touch" section):
   one finger drags to pan with momentum · pinch zooms and pans together · tap selects (with a coarse hit margin) ·
   double-tap a box goes down a layer, double-tap empty space zooms in · double-tap-and-drag zooms one-handed ·
   two-finger tap zooms out · long-press opens the menu. A touch must move 8 px before it counts as a drag (mouse: 4 px). */
let inert = 0,
  vel = { x: 0, y: 0, t: 0 },
  qz = null,
  two = null,
  lastUp = { t: 0, x: 0, y: 0, empty: false };
const stopInertia = () => {
  cancelAnimationFrame(inert);
  inert = 0;
};
function glide(vx, vy) {
  stopInertia();
  if (reduce) return;
  let last = performance.now();
  const step = t => {
    const dt = Math.min(40, t - last);
    last = t;
    const f = Math.pow(0.92, dt / 16);
    vx *= f;
    vy *= f;
    view.x += vx * dt;
    view.y += vy * dt;
    apply();
    if (Math.hypot(vx, vy) > 0.02) inert = requestAnimationFrame(step);
    else inert = 0;
  };
  inert = requestAnimationFrame(step);
}
/* nearest box within a coarse margin of a tap, so small boxes at low zoom are still easy to hit */
function nodeNear(cx, cy, margin) {
  const r = svg.getBoundingClientRect(),
    x = cx - r.left,
    y = cy - r.top;
  let best = null,
    bd = 1e9;
  for (const n of g(S.cur).nodes) {
    const p = P(n),
      sx = view.x + p.x * view.k,
      sy = view.y + p.y * view.k,
      hw = (NW / 2) * view.k + margin,
      hh = (NH / 2) * view.k + margin;
    if (Math.abs(x - sx) <= hw && Math.abs(y - sy) <= hh) {
      const d = Math.hypot(x - sx, y - sy);
      if (d < bd) {
        bd = d;
        best = n.id;
      }
    }
  }
  return best;
}
const DRAG = e => (e.pointerType === 'touch' ? 8 : 4);
/* end of a pinch: open the charged box or go up only now, and only if the ring is full */
function pinchEnd() {
  const c = S.charge,
    u = S.upc;
  S.charge = null;
  S.upc = 0;
  drawFx();
  if (c && c.p >= 1) enter(c.id);
  else if (u >= 1) up();
}
const endP = e => {
  clearTimeout(lpT);
  const wasTwo = ptrs.size === 2;
  ptrs.delete(e.pointerId);
  if (ptrs.size < 2) pinch = null;
  svg.classList.remove('drag');
  if (lpFired) {
    lpFired = false;
    lpUp = performance.now();
    drag = null;
    return;
  }
  /* two-finger tap: both fingers down and up quickly without moving → zoom out */
  if (two && !ptrs.size) {
    const t = two;
    two = null;
    pinchEnd();
    if (e.type === 'pointerup' && performance.now() - t.t < 300 && t.m < 14) {
      const r = svg.getBoundingClientRect();
      tween(
        {
          ...view,
          ...(() => {
            const f = 1 / 1.6,
              px = e.clientX - r.left,
              py = e.clientY - r.top;
            return { k: view.k * f, x: px - (px - view.x) * f, y: py - (py - view.y) * f };
          })(),
        },
        200,
      );
    }
    drag = null;
    moved = 0;
    return;
  }
  if (wasTwo) {
    drag = null;
    pinchEnd();
    return;
  }
  if (qz) {
    const q = qz;
    qz = null;
    if (q.on) {
      drag = null;
      lastUp = { t: 0 };
      return;
    }
  }
  const touch = e.pointerType === 'touch';
  if (
    e.type === 'pointerup' &&
    moved > DRAG(e) &&
    drag &&
    performance.now() - vel.t < 60 &&
    Math.hypot(vel.x, vel.y) > 0.25 &&
    (touch || S.mobile)
  )
    glide(vel.x, vel.y);
  if (e.type === 'pointerup' && moved <= DRAG(e) && !ptrs.size && !panOnly()) {
    let el = document.elementFromPoint(e.clientX, e.clientY)?.closest('.n');
    let id = el ? el.dataset.id : null;
    /* comment boxes: tap the header (or a collapsed block) to collapse or open it */
    const hit = document.elementFromPoint(e.clientX, e.clientY),
      cm = hit && hit.closest('[data-cmt]');
    if (cm && (cm.classList.contains('col') || hit.closest('.cmh,.cmt-t,.cmt-m'))) {
      const c = (g(S.cur)._lay.frames || []).find(f => f.id === cm.dataset.cmt);
      if (c) {
        S.cmt = S.cmt || {};
        const k = S.cur + '#' + c.id,
          cur = S.cmt[k] != null ? S.cmt[k] : !!S.vfar;
        S.cmt[k] = !cur;
        render();
        announce && announce(`${c.title} ${cur ? 'opened' : 'collapsed'}`);
      }
      drag = null;
      return;
    }
    {
      const dr = hit && hit.closest('.drill[data-enter]');
      if (dr && moved < 6) {
        enter(dr.dataset.enter);
        drag = null;
        return;
      }
    }
    if (!id && touch) id = nodeNear(e.clientX, e.clientY, 14);
    const now = performance.now(),
      dbl = now - lastUp.t < 320 && Math.hypot(e.clientX - lastUp.x, e.clientY - lastUp.y) < 30;
    if (id && dbl && lastTap.id === id) {
      lastTap = {};
      lastUp = { t: 0 };
      enter(id);
      drag = null;
      return;
    }
    if (!id && dbl && lastUp.empty) {
      lastUp = { t: 0 };
      const r = svg.getBoundingClientRect(),
        f = S.mobile ? 1.5 : 1.8,
        px = e.clientX - r.left,
        py = e.clientY - r.top;
      tween({ k: view.k * f, x: px - (px - view.x) * f, y: py - (py - view.y) * f }, 200);
      drag = null;
      return;
    }
    lastTap = { id, t: now };
    lastUp = { t: now, x: e.clientX, y: e.clientY, empty: !id };
    if (id) {
      S.selNode = id;
      S.focus = id;
      if (
        S.sel &&
        !witness(
          F.find(x => x.id === S.sel),
          S.cur,
        )?.has(id)
      ) {
        S.sel = null;
        S.drill = false;
      }
      render();
      ui();
    } else if (S.selNode) {
      S.selNode = null;
      render();
      ui();
    }
  }
  drag = null;
};
export const mid = () => {
  const i = insets();
  return [i.l + (svg.clientWidth - i.l - i.r) / 2, i.t + (svg.clientHeight - i.t - i.b) / 2];
};
/* v4.25: zoom buttons glide instead of jumping */
const zoomGlide = f => {
  if (busy) return;
  const [px, py] = mid(),
    k = Math.min(S.mobile ? 2.5 : 4, Math.max(0.12, view.k * f)),
    c = k / view.k;
  tween({ k, x: px - (px - view.x) * c, y: py - (py - view.y) * c }, 200);
};
const ro = new ResizeObserver(() => {
  layout();
  if (!busy) {
    putFitV(fit());
    putView({ ...fitV });
    apply();
  }
});

/* tour */
const TOUR = () =>
  S.mobile
    ? [
        [
          '#board',
          'The map is the app',
          'Drag to pan, pinch to zoom. A red octagon or amber triangle counts the findings beneath a box. Double-tap a box to go down a layer; the back gesture or ‹ goes up.',
        ],
        [
          '#vsegc',
          'Four views',
          'Logic, Runtime (Datadog), Data (Postgres) and States. Tap the title to jump to another system. Long-press a box for its menu.',
        ],
        [
          '#side',
          'Everything else is in the sheet',
          'Drag the handle up for findings, code with trouble overlays, the layer tree and the console. Drag it down to get the map back.',
        ],
        ['#bSearch', 'Find anything', 'Search boxes, findings, files and commands from one place.'],
      ]
    : [
        [
          '#board',
          'The map is the app',
          'Scroll wheel or pinch to zoom, drag to pan. Badges count the findings beneath a box. Double-click a box (or keep zooming into it) to go down a layer; Esc goes up.',
        ],
        [
          '#tbar',
          'Views and play-through',
          '▶ Play walks a real trace through the map, step by step. The Logic, Runtime, Data and States tabs at the top switch views (keys 1 to 4). Right-click any box for its menu.',
        ],
        [
          '#side',
          'Inspector: facts and Claude, kept apart',
          'The solid box is what the scripts proved; the dashed box is Claude’s explanation with citations. The Code tab shows the source with trouble overlays.',
        ],
        ['#bSearch', MODK + 'K finds anything', 'Boxes, findings, files and every command, from the keyboard.'],
      ];
export function tour(i) {
  const tb = $('tour'),
    TS = TOUR();
  if (i >= TS.length) {
    tb.hidden = true;
    try {
      localStorage.setItem('whorl-tour', '1');
    } catch (e) {}
    return;
  }
  const [sel, t, p] = TS[i],
    r = document.querySelector(sel).getBoundingClientRect();
  tb.innerHTML = `<h3>${i + 1} of ${TS.length} · ${t}</h3><p>${p}</p><button class="pri" id="tn">${i === TS.length - 1 ? 'Done' : 'Next'}</button><button id="tx">Skip</button>`;
  tb.hidden = false;
  const W = innerWidth,
    H = innerHeight,
    w = Math.min(330, W - 32);
  let x = Math.min(Math.max(16, r.left + 20), W - w - 16),
    y = r.top + 20;
  if (y + 200 > H) y = Math.max(16, r.top - 210);
  if (y < 16) y = 16;
  tb.style.left = x + 'px';
  tb.style.top = Math.min(y, H - 220) + 'px';
  $('tn').onclick = () => tour(i + 1);
  $('tx').onclick = () => tour(99);
  $('tn').focus();
}

/* boot */
let seen = false;
function canvasPref() {
  const bd = $('board');
  bd.dataset.bg = S.bg;
  bd.dataset.bgc = S.bgc;
  document.querySelectorAll('button[data-bg]').forEach(b => b.setAttribute('aria-checked', b.dataset.bg === S.bg));
  document.querySelectorAll('button[data-bgc]').forEach(b => b.setAttribute('aria-checked', b.dataset.bgc === S.bgc));
}
function wpop() {
  const el = $('wpop'),
    gr = g(S.cur),
    cnt = {};
  gr.edges.forEach(e => {
    const w = wireGroup(e);
    cnt[w] = (cnt[w] || 0) + 1;
  });
  el.innerHTML = `<div class="wph"><b>Wires on this layer</b><button class="hb sm" id="wpx" aria-label="Close">×</button></div>${WG.map(([id, l, d]) => `<label class="wrow${cnt[id] ? '' : ' none'}"><input type="checkbox" data-wg="${id}" ${S.wHide.has(id) ? '' : 'checked'}><span class="wsw w-${id}"></span><span class="wl"><b>${l}</b><small>${d}</small></span><span class="wc">${cnt[id] || 0}</span></label>`).join('')}<details class="wkey" open><summary>How to read the wires</summary><ul><li><svg viewBox="0 0 44 12"><path d="M2 6H34" class="k-c"/><path d="M33 1l9 5-9 5z" class="k-cf"/></svg><span><b>Solid, filled arrow</b> a call that waits for the answer</span></li><li><svg viewBox="0 0 44 12"><path d="M2 4H36M2 8H36" class="k-h"/><path d="M33 1l9 5-9 5z" class="k-cf"/></svg><span><b>Double line</b> a call over the network (HTTP)</span></li><li><svg viewBox="0 0 44 12"><path d="M2 6H36" class="k-a"/><path d="M33 1l9 5-9 5" class="k-ao"/></svg><span><b>Dotted, open arrow</b> an event or queue hand-off; nobody waits</span></li><li><svg viewBox="0 0 44 12"><path d="M2 6H34" class="k-b"/><path d="M33 1l9 5-9 5z" class="k-bf"/></svg><span><b>Dashed, marked ↺</b> goes back to an earlier step: a loop or retry</span></li><li><svg viewBox="0 0 44 12"><path d="M4 1l8 5-8 5z" class="k-cf"/><circle cx="30" cy="6" r="4" class="k-cf"/></svg><span><b>Triangle vs dot</b> at the ends: control flow vs data passed along</span></li><li><svg viewBox="0 0 44 12"><path d="M2 6H42" class="k-r"/></svg><span><b>Red or amber</b> the wire is part of a finding</span></li><li><svg viewBox="0 0 44 12"><path d="M2 6H42" class="k-c"/><path d="M10 6h4M26 6h4" class="k-dot"/></svg><span><b>Moving dots</b> the direction things flow</span></li></ul><p>Point at any wire to see what it is.</p></details><div class="wact"><button class="hb" id="wAll">Show all</button><button class="hb" id="wOnlyF">Only wires with findings</button></div>`;
  el.querySelectorAll('[data-wg]').forEach(
    c =>
      (c.onchange = () => {
        c.checked ? S.wHide.delete(c.dataset.wg) : S.wHide.add(c.dataset.wg);
        wsave();
      }),
  );
  $('wAll').onclick = () => {
    S.wHide.clear();
    S.wOnlyF = false;
    wsave();
    wpop();
  };
  $('wOnlyF').onclick = () => {
    S.wOnlyF = !S.wOnlyF;
    svg.classList.toggle('wonlyf', S.wOnlyF);
    $('wOnlyF').setAttribute('aria-pressed', S.wOnlyF);
  };
  $('wOnlyF').setAttribute('aria-pressed', !!S.wOnlyF);
  $('wpx').onclick = () => wtoggle(false);
}
function wsave() {
  localStorage.setItem('whorl-whide', JSON.stringify([...S.wHide]));
  $('bWires').classList.toggle('dot', S.wHide.size > 0);
  render();
  ui();
}
export function wtoggle(on) {
  const el = $('wpop');
  on = on ?? el.hidden;
  el.hidden = !on;
  $('bWires').setAttribute('aria-expanded', on);
  if (on) {
    wpop();
    const b = $('bWires').getBoundingClientRect();
    el.style.left =
      Math.max(8, Math.min(innerWidth - el.offsetWidth - 8, b.left + b.width / 2 - el.offsetWidth / 2)) + 'px';
    el.style.bottom = innerHeight - b.top + 10 + 'px';
  }
}

/* v4.25 tab indicators: one pill (view switch) or underline (inspector, findings, console tabs) that glides to the chosen tab */
const TIND = new Map();
function slideTabs() {
  document.querySelectorAll('.vseg,.itabs,.tabs,.dtabs').forEach(tl => {
    if (!tl.offsetParent) return;
    const sel = tl.querySelector('[role=tab][aria-selected=true]');
    let ind = tl.querySelector(':scope>i.tind');
    if (!sel) {
      if (ind) ind.style.opacity = 0;
      return;
    }
    const key = tl.id || tl.className.split(' ')[0];
    const pos = { x: sel.offsetLeft, w: sel.offsetWidth, y: sel.offsetTop, h: sel.offsetHeight };
    const set = p => {
      ind.style.transform = `translateX(${p.x}px)`;
      ind.style.width = p.w + 'px';
      if (tl.classList.contains('vseg')) {
        ind.style.top = p.y + 'px';
        ind.style.height = p.h + 'px';
      } else ind.style.top = p.y + p.h - 2 + 'px';
    };
    if (!ind) {
      ind = document.createElement('i');
      ind.className = 'tind';
      ind.setAttribute('aria-hidden', 'true');
      tl.prepend(ind);
      tl.classList.add('hasind');
      const prev = TIND.get(key);
      if (prev && !reduce) {
        ind.style.transition = 'none';
        set(prev);
        void ind.offsetWidth;
        ind.style.transition = '';
      }
    }
    ind.style.opacity = 1;
    set(pos);
    TIND.set(key, pos);
  });
}
/** An imported name can't be assigned to, so other files set it here. */
export function putDrag(v) {
  return (drag = v);
}

/** What an id names: a picture, a box on one (picture#box), or a finding, which opens where its loop is. */
function place(id) {
  if (!id) return null;
  if (G[id]) return { g: id };
  const f = F.find(x => x.id === id);
  if (f) return { g: f.stack.at(-1)[0], f: id };
  const [g, n] = id.split('#');
  return G[g]?.nodes.some(m => m.id === n) ? { g, n } : null;
}

export function init() {
  document.addEventListener('click', e => {
    const t = e.target.closest(
      '[data-trail],[data-f],[data-go],[data-enter],[data-stack],[data-step],[data-act],[data-tab],[data-fk],[data-inview],[data-group],[data-q],[data-pv],[data-dt],[data-scen],[data-mini],[data-sib],[data-from],[data-copy],[data-key]',
    );
    if (!t) return;
    const d = t.dataset;
    if (d.trail !== undefined) {
      const i = +d.trail;
      if (i >= 0 && i < S.trail.length - 1) {
        const tr = S.trail.slice(0, i + 1),
          id = tr[i];
        setGraph(id, { trail: tr, keepFrom: true });
      }
    } else if (d.f) pickFinding(d.f);
    else if (d.go) {
      const [gid, nid] = d.go.split(':');
      goNode(gid, nid);
    } else if (d.enter) enter(d.enter);
    else if (d.stack) {
      const f = F.find(x => x.id === S.sel),
        w = witness(f, d.stack);
      setGraph(d.stack, { node: w ? [...w][0] : null });
    } else if (d.step !== undefined) {
      const f = F.find(x => x.id === S.sel),
        p = f.path[+d.step];
      S.step = +d.step;
      if (S.cur !== p[0]) setGraph(p[0]);
      else {
        render();
        ui();
      }
      const el = world.querySelector(`.n[data-id="${CSS.escape(p[1])}"]`);
      if (el) {
        el.classList.add('pulse');
        setTimeout(() => el.classList.remove('pulse'), 3200);
      }
    } else if (d.tab) {
      S.tab = d.tab;
      panel();
    } else if (d.fk) {
      S.fs[d.fk] = S.fs[d.fk] === d.fv ? null : d.fv;
      panel();
    } else if (d.inview !== undefined) {
      S.fs.inview = !S.fs.inview;
      panel();
    } else if (d.group !== undefined) {
      S.group = S.group === 'rule' ? 'place' : 'rule';
      panel();
    } else if (d.q !== undefined) {
      S.askA = +d.q;
      detail();
    } else if (d.pv) {
      S.preview = d.pv === 'after' ? 'after' : null;
      render();
      ui();
    } else if (d.dt) {
      if (d.dt === 'toggle') {
        S.cons = false;
        layout(true);
      } else {
        S.dtab = d.dt;
        drawer();
      }
    } else if (d.scen) {
      runScen(d.scen);
    } else if (d.mini) {
      if (S.cur !== 'system') setGraph('system', { node: d.mini });
      else {
        S.selNode = d.mini;
        render();
        ui();
      }
    } else if (d.sib) {
      setGraph(d.sib, { trail: [...S.trail.slice(0, -1), d.sib], keepFrom: true });
    } else if (d.from) {
      const [gg, nn] = d.from.split('|');
      S.from = { g: gg, n: nn };
      S.trail = [...defaultTrail(gg), S.cur];
      render();
      ui();
    } else if (d.copy === 'pr') copy(S._pr, 'Mermaid');
    else if (d.key && t.getAttribute('role') === 'treeitem') {
      putOSEL(d.key);
      const r = OROWS.find(r => r.it.key === d.key);
      if (r && r.has && e.target.closest('.tw')) {
        r.exp ? EXP.delete(d.key) : EXP.add(d.key);
        outline();
      } else if (r) {
        outline();
        if (e.detail >= 2) showItem(r.it);
      }
    } else if (d.act) act(d.act);
  });
  document.addEventListener('submit', e => {
    e.preventDefault();
    const f = F.find(x => x.id === S.sel);
    if (!f) return;
    if (e.target.id === 'disf') {
      const r = e.target.querySelector('input[name=dr]:checked').value,
        n = $('dn').value.trim();
      ST[f.id] = 'dismissed';
      f.dismiss = { reason: r, note: n || 'no note', by: 'you · just now' };
      S.dis = null;
      render();
      ui();
      toast(`Dismissed as “${r}”. It stays dismissed after rebuilds.`);
    }
    if (e.target.id === 'rejf') {
      const n = $('rr').value.trim();
      ST[f.id] = 'dismissed';
      f.dismiss = { reason: "Won't fix", note: n || 'fix rejected', by: 'you · just now' };
      S.rej = false;
      S.fixOpen = false;
      S.preview = null;
      render();
      ui();
      toast('Fix rejected. The finding is marked won’t fix.');
    }
  });
  document.addEventListener('change', e => {
    if (e.target.id === 'ovt') {
      S.ov = e.target.checked;
      codePanel();
      detail();
    }
  });
  $('noai').addEventListener('change', e => {
    $('side').classList.toggle('noai', e.target.checked);
  });
  $('outline').addEventListener('keydown', treeKey);
  $('bDiff').onclick = () => {
    S.diff = !S.diff;
    render();
    ui();
  };
  $('bOnly').onclick = () => {
    S.only = !S.only;
    render();
    ui();
  };
  $('bHeat').onclick = () => {
    S.heat = !S.heat;
    if (S.heat && !S.mobile && S.rp && S.itab === 'find' && !(S.drill && S.sel)) S.itab = 'health';
    announce && announce(S.heat ? 'Health heat map on' : 'Health heat map off');
    render();
    ui();
  };
  $('bMod').onclick = () => {
    S.mod = !S.mod;
    S.modF = null;
    if (S.mod && g(S.cur).layer === 0) toast('On the System layer, modules are the repos each service lives in.');
    render();
    ui();
  };
  $('bMer').onclick = () => copy(MER(), 'Mermaid for this layer');
  $('bDiff').title = 'Compare this branch with main';
  $('bKeys').onclick = () => {
    closeMenus();
    keys();
  };
  $('bTour').onclick = () => {
    closeMenus();
    tour(0);
  };
  $('dlgx').onclick = () => $('dlg').classList.remove('on');
  $('dlg').addEventListener('click', e => {
    if (e.target.id === 'dlg') $('dlg').classList.remove('on');
  });
  for (const [gid, gr] of Object.entries(G))
    for (const n of gr.nodes)
      IDX.push({
        k: 'Box',
        gid,
        nid: n.id,
        t: n.label,
        s: `${LN(gr)} · ${gr.title}${gr.file ? ' · ' + gr.file : ''}${n.sub ? ' · ' + n.sub : ''}`,
      });
  $('q').addEventListener('input', search);
  $('q').addEventListener('keydown', e => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      RI = (RI + (e.key === 'ArrowDown' ? 1 : -1) + RS.length) % Math.max(1, RS.length);
      search2();
    } else if (e.key === 'Enter') {
      e.preventDefault();
      pick(RI);
    } else if (e.key === 'Escape') {
      e.preventDefault();
      closePal();
    }
  });
  $('results').addEventListener('click', e => {
    const li = e.target.closest('[data-ri]');
    if (li) pick(+li.dataset.ri);
  });

  /* global keys */
  document.addEventListener('keydown', e => {
    const tag = (e.target.tagName || '').toLowerCase();
    if (tag === 'input' || tag === 'textarea') return;
    if (e.key === 'Escape') {
      if ($('dlg').classList.contains('on')) {
        $('dlg').classList.remove('on');
        return;
      }
      if (!$('pal').hidden) {
        closePal();
        return;
      }
      if (S.rpFull) {
        S.rpFull = false;
        layout(false);
        itabs();
        return;
      }
      if (!$('ctx').hidden || !$('appm').hidden || !$('zmenu').hidden || !$('cvmenu').hidden) {
        closeMenus();
        return;
      }
      if (!$('tour').hidden) {
        tour(99);
        return;
      }
      if (S.play) {
        playClose();
        return;
      }
      if (S.bare) {
        S.bare = false;
        layout(true);
        return;
      }
      if (e.target.closest && e.target.closest('.panel') && !e.target.closest('#board')) return;
      e.preventDefault();
      if (S.selNode) {
        S.selNode = null;
        render();
        ui();
        return;
      }
      up();
      setTimeout(() => world.querySelector('.n[tabindex="0"]')?.focus(), reduce ? 0 : 600);
      return;
    }
    if (e.target.closest && e.target.closest('.menu')) return;
    const mod = e.ctrlKey || e.metaKey;
    if (e.key === '/' || (e.key === 'k' && mod)) {
      e.preventDefault();
      $('pal').hidden ? openPal() : closePal();
      return;
    }
    if (mod && e.key === '\\') {
      e.preventDefault();
      S.bare = !S.bare;
      layout(true);
      return;
    }
    if (mod && (e.key === '=' || e.key === '+' || e.key === '-')) {
      e.preventDefault();
      zoomAt(...mid(), e.key === '-' ? 1 / 1.3 : 1.3);
      return;
    }
    if (e.shiftKey && !mod && (e.code === 'Digit1' || e.code === 'Digit2' || e.code === 'Digit0')) {
      e.preventDefault();
      e.code === 'Digit1' ? (putFitV(fit()), tween(fitV, 200)) : e.code === 'Digit2' ? zoomSel() : zoomTo(1);
      return;
    }
    if (mod || e.altKey) return;
    if (S.play && !(e.target.closest && e.target.closest('button,select,a,summary,input'))) {
      if (e.key === ' ') {
        e.preventDefault();
        playToggle();
        return;
      }
      if (e.key === 'ArrowRight' && !e.target.closest('.n')) {
        playGo(S.play.i + 1);
        return;
      }
      if (e.key === 'ArrowLeft' && !e.target.closest('.n')) {
        playGo(S.play.i - 1);
        return;
      }
      if (e.key === 'Home') {
        playGo(0);
        return;
      }
      if (e.key === 'End') {
        playGo(1e9);
        return;
      }
    }
    if (e.key === ' ' && !(e.target.closest && e.target.closest('.n,button,a,summary,[role=treeitem]'))) {
      e.preventDefault();
      if (!S.space) {
        S.space = true;
        $('board').classList.add('space');
      }
      return;
    }
    const k = e.key.toLowerCase();
    if (e.key === '?') {
      keys();
      return;
    }
    if (k === 'o') {
      if (S.mobile) setView('out');
      else {
        S.lp = !S.lp;
        layout(true);
      }
      return;
    }
    if (k === 'i') {
      S.rp = !S.rp;
      layout(true);
      return;
    }
    if (e.key === '`') {
      if (S.mobile) openCons();
      else {
        S.cons = !S.cons;
        layout(true);
        drawer();
      }
      return;
    }
    if (k === 'm') {
      $('bMiniT').click();
      return;
    }
    if (['1', '2', '3', '4'].includes(e.key)) {
      setMode(MODES[+e.key - 1][0]);
      return;
    }
    if (k === 'p') {
      S.play ? playToggle() : playOpen();
      return;
    }
    if (k === 'f') {
      $('bOnly').click();
      return;
    }
    if (k === 't') {
      $('bHeat').click();
      return;
    }
    if (k === 'v') {
      S.tool = 'select';
      layout();
      return;
    }
    if (k === 'h') {
      S.tool = 'hand';
      layout();
      return;
    }
    if (
      e.key === 'Enter' &&
      S.selNode &&
      !(e.target.closest && e.target.closest('button,.n,[role=treeitem],summary'))
    ) {
      enter(S.selNode);
      return;
    }
    if (e.key === ']' || e.key === '[') {
      const L = shown();
      if (!L.length) return;
      let i = L.findIndex(f => f.id === S.sel);
      i = e.key === ']' ? (i + 1) % L.length : (i - 1 + L.length) % L.length;
      pickFinding(L[i].id);
      return;
    }
  });
  document.addEventListener('keyup', e => {
    if (e.key === ' ' && S.space) {
      S.space = false;
      $('board').classList.remove('space');
    }
  });
  /* the click a browser sends after a long-press must not land on the menu it opened */
  document.addEventListener(
    'click',
    e => {
      if (lpUp && performance.now() - lpUp < 600) {
        lpUp = 0;
        e.stopPropagation();
        e.preventDefault();
      }
    },
    true,
  );
  svg.addEventListener('pointerdown', e => {
    if (e.button === 2) return;
    stopInertia();
    svg.setPointerCapture(e.pointerId);
    ptrs.set(e.pointerId, { x: e.clientX, y: e.clientY });
    moved = 0;
    lpFired = false;
    clearTimeout(lpT);
    const touch = e.pointerType === 'touch';
    vel = { x: 0, y: 0, t: performance.now() };
    /* second tap of a double-tap that then drags = quick zoom */
    if (
      ptrs.size === 1 &&
      touch &&
      performance.now() - lastUp.t < 300 &&
      Math.hypot(e.clientX - lastUp.x, e.clientY - lastUp.y) < 30
    ) {
      const r = svg.getBoundingClientRect();
      qz = { y: e.clientY, k: view.k, px: e.clientX - r.left, py: e.clientY - r.top, on: false };
    }
    if (ptrs.size === 1 && (e.pointerType !== 'mouse' || S.mobile) && !panOnly() && !qz) {
      const x = e.clientX,
        y = e.clientY;
      lpT = setTimeout(() => {
        if (moved > 6 || ptrs.size !== 1) return;
        lpFired = true;
        const el = document.elementFromPoint(x, y)?.closest('.n'),
          a = app.getBoundingClientRect();
        const id = el ? el.dataset.id : nodeNear(x, y, 14);
        try {
          navigator.vibrate && navigator.vibrate(12);
        } catch (_) {}
        openCtx(x - a.left, y - a.top, id);
      }, 500);
    }
    if (ptrs.size === 1) drag = { x: e.clientX, y: e.clientY, vx: view.x, vy: view.y, lx: e.clientX, ly: e.clientY };
    if (ptrs.size === 2) {
      clearTimeout(lpT);
      qz = null;
      const [a, b] = [...ptrs.values()];
      pinch = { d: Math.hypot(a.x - b.x, a.y - b.y), mx: (a.x + b.x) / 2, my: (a.y + b.y) / 2 };
      two = { t: performance.now(), m: 0 };
      drag = null;
    }
  });
  svg.addEventListener('pointermove', e => {
    if (!ptrs.has(e.pointerId)) {
      const el = e.target.closest && e.target.closest('.n');
      const id = el ? el.dataset.id : null;
      if (id !== S.hover && g(S.cur).layer >= 2) {
        S.hover = id;
        codePanel();
        world.querySelectorAll('.n').forEach(n => n.classList.toggle('kf', n.dataset.id === id));
      }
      return;
    }
    const pv = ptrs.get(e.pointerId);
    ptrs.set(e.pointerId, { x: e.clientX, y: e.clientY });
    const r = svg.getBoundingClientRect();
    if (pinch && ptrs.size === 2) {
      const [a, b] = [...ptrs.values()],
        dd = Math.hypot(a.x - b.x, a.y - b.y),
        mx = (a.x + b.x) / 2,
        my = (a.y + b.y) / 2;
      if (two) two.m += Math.hypot(e.clientX - pv.x, e.clientY - pv.y);
      if (!busy) {
        view.x += mx - pinch.mx;
        view.y += my - pinch.my;
        apply();
      }
      zoomAt(mx - r.left, my - r.top, Math.pow(dd / pinch.d, 0.6), 'touch');
      pinch = { d: dd, mx, my };
      moved = 9;
      return;
    }
    if (qz) {
      const dy = e.clientY - qz.y;
      if (Math.abs(dy) > DRAG(e)) qz.on = true;
      if (qz.on) {
        clearTimeout(lpT);
        moved = 9;
        const k = qz.k * Math.exp(dy * 0.005);
        zoomAt(qz.px, qz.py, k / view.k);
      }
      return;
    }
    if (drag && !busy) {
      const dx = e.clientX - drag.x,
        dy = e.clientY - drag.y;
      moved = Math.max(moved, Math.abs(dx) + Math.abs(dy));
      if (moved > DRAG(e)) {
        clearTimeout(lpT);
        svg.classList.add('drag');
        view.x = drag.vx + dx;
        view.y = drag.vy + dy;
        apply();
        const now = performance.now(),
          dt = Math.max(1, now - vel.t),
          ax = (e.clientX - drag.lx) / dt,
          ay = (e.clientY - drag.ly) / dt;
        vel = { x: vel.x * 0.6 + ax * 0.4, y: vel.y * 0.6 + ay * 0.4, t: now };
        drag.lx = e.clientX;
        drag.ly = e.clientY;
      }
    }
  });
  /* layer stepper: an explicit way to change layer that never overshoots */
  $('bLUp').addEventListener('click', () => {
    if (S.trail.length > 1) up();
    else toast('Already at the top layer.');
  });
  $('bLDn').addEventListener('click', () => {
    const gr = g(S.cur);
    let n = gr.nodes.find(m => m.id === S.selNode && kids(m).length);
    if (!n) {
      const r = svg.getBoundingClientRect(),
        cx = (r.width / 2 - view.x) / view.k,
        cy = (r.height / 2 - view.y) / view.k;
      n = gr.nodes
        .filter(m => kids(m).length)
        .sort((a, b) => Math.hypot(P(a).x - cx, P(a).y - cy) - Math.hypot(P(b).x - cx, P(b).y - cy))[0];
    }
    if (n) enter(n.id);
    else toast('Nothing opens from this layer.');
  });
  svg.addEventListener('pointerup', endP);
  svg.addEventListener('pointercancel', endP);
  /* swipe sideways on the bottom sheet: change tab, or step through findings when one is open */
  (() => {
    const body = $('ibody');
    let st = null;
    body.addEventListener('pointerdown', e => {
      if (!S.mobile || e.pointerType !== 'touch') return;
      st = { x: e.clientX, y: e.clientY, t: performance.now() };
    });
    body.addEventListener('pointerup', e => {
      if (!st) return;
      const dx = e.clientX - st.x,
        dy = e.clientY - st.y,
        dt = performance.now() - st.t;
      st = null;
      if (Math.abs(dx) < 60 || Math.abs(dx) < Math.abs(dy) * 1.8 || dt > 600) return;
      if (e.target.closest('pre,.code,.wf,table,.sql')) return;
      const dir = dx < 0 ? 1 : -1;
      if (S.itab === 'find' && S.drill && S.sel) {
        const L = F.filter(isOpen),
          i = L.findIndex(f => f.id === S.sel),
          nx = L[(i + dir + L.length) % L.length];
        if (nx) {
          pickFinding(nx.id);
          toast && toast(`${L.indexOf(nx) + 1} of ${L.length}: ${nx.title}`);
        }
        return;
      }
      const tabs = [...$('itabs').querySelectorAll('[data-itab]')].map(b => b.dataset.itab),
        i = tabs.indexOf(S.itab),
        t = tabs[i + dir];
      if (t) {
        showTab(t);
        itabs();
      }
    });
    body.addEventListener('pointercancel', () => {
      st = null;
    });
  })();
  svg.addEventListener('pointerleave', () => {
    if (S.hover) {
      S.hover = null;
      codePanel();
      world.querySelectorAll('.n.kf').forEach(n => n.classList.remove('kf'));
    }
  });
  $('bKey').onclick = () => {
    const l = $('legend');
    l.hidden = !l.hidden;
    $('bKey').setAttribute('aria-checked', !l.hidden);
  };
  svg.addEventListener(
    'wheel',
    e => {
      e.preventDefault();
      const r = svg.getBoundingClientRect(),
        dy = e.deltaMode === 1 ? e.deltaY * 16 : e.deltaY,
        dx = e.deltaMode === 1 ? e.deltaX * 16 : e.deltaX;
      /* a mouse wheel zooms by default; a trackpad's two-finger scroll (small pixel steps, or any sideways motion) still pans, and its pinch arrives as ctrl+wheel */
      const pad = e.deltaMode === 0 && (Math.abs(dx) > 0 || (Math.abs(dy) < 16 && dy !== 0));
      if (e.ctrlKey || e.metaKey || (S.wheelZoom && !e.shiftKey && !pad)) {
        zoomAt(e.clientX - r.left, e.clientY - r.top, Math.exp(-dy * (e.ctrlKey ? 0.01 : 0.0015)));
        return;
      }
      if (busy) return;
      if (e.shiftKey && !dx) {
        view.x -= dy;
      } else {
        view.x -= dx;
        view.y -= dy;
      }
      apply();
    },
    { passive: false },
  );
  svg.addEventListener('contextmenu', e => {
    e.preventDefault();
    const el = e.target.closest('.n'),
      a = app.getBoundingClientRect();
    openCtx(e.clientX - a.left, e.clientY - a.top, el ? el.dataset.id : null);
  });
  svg.addEventListener('dblclick', e => e.preventDefault());
  svg.addEventListener('keydown', e => {
    const el = e.target.closest('.n');
    const gr = g(S.cur);
    if (e.key === 'Backspace') {
      e.preventDefault();
      up();
      setTimeout(() => world.querySelector('.n[tabindex="0"]')?.focus(), reduce ? 0 : 600);
      return;
    }
    if (e.key === '+' || e.key === '=') {
      zoomAt(svg.clientWidth / 2, svg.clientHeight / 2, 1.3);
      return;
    }
    if (e.key === '-') {
      zoomAt(svg.clientWidth / 2, svg.clientHeight / 2, 1 / 1.3);
      return;
    }
    if (!el) return;
    const n = gr.nodes.find(m => m.id === el.dataset.id);
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      if (kids(n).length) {
        enter(n.id);
        setTimeout(() => world.querySelector('.n[tabindex="0"]')?.focus(), reduce ? 0 : 700);
      } else {
        S.selNode = n.id;
        render();
        ui();
        world.querySelector(`.n[data-id="${CSS.escape(n.id)}"]`)?.focus();
      }
      return;
    }
    const dir = { ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowDown: [0, 1], ArrowUp: [0, -1] }[e.key];
    if (!dir) return;
    e.preventDefault();
    const c = n,
      best = gr.nodes
        .filter(m => m !== c)
        .map(m => {
          const dx = m.x - c.x,
            dy = m.y - c.y,
            along = dx * dir[0] + dy * dir[1],
            off = Math.abs(dx * dir[1]) + Math.abs(dy * dir[0]);
          return { m, along, score: along + off * 2 };
        })
        .filter(o => o.along > 0)
        .sort((a, b) => a.score - b.score)[0];
    if (best) {
      S.focus = best.m.id;
      world.querySelectorAll('.n').forEach(x => x.setAttribute('tabindex', x.dataset.id === S.focus ? 0 : -1));
      const ne = world.querySelector(`.n[data-id="${CSS.escape(S.focus)}"]`);
      ne.focus();
      announce(ne.getAttribute('aria-label'));
    }
  });
  $('zin').onclick = () => zoomGlide(1.3);
  $('zout').onclick = () => zoomGlide(1 / 1.3);
  $('zfit').onclick = () => {
    putFitV(fit());
    tween(fitV, 200);
  };
  ro.observe(app);
  const start = place(location.hash.slice(1)) ?? place(START) ?? (G.system ? null : { g: FIRST_FLOW });
  if (start) {
    S.cur = start.g;
    S.trail = defaultTrail(start.g);
    S.sel = null;
  }
  Object.keys(G).forEach(ensureLayout);
  layout();
  setGraph(S.cur, { trail: S.trail, from: S.from, node: start?.n });
  if (start?.f) pickFinding(start.f);
  drawer();
  try {
    seen = localStorage.getItem('whorl-tour') === '1';
  } catch (e) {}
  /* test hook: lets the demo's automated checks measure overlaps */
  window.__whorl = {
    G,
    g,
    S,
    setMode,
    segHits,
    NW,
    NH,
    zoomTo: k => {
      const f = k / view.k,
        cx = svg.clientWidth / 2,
        cy = svg.clientHeight / 2;
      putView({ k, x: cx - (cx - view.x) * f, y: cy - (cy - view.y) * f });
      apply();
    },
    panBy: (dx, dy) => {
      putView({ ...view, x: view.x + dx, y: view.y + dy });
      apply();
    },
  };
  if (!seen) setTimeout(() => tour(0), 500);
  /* canvas pattern and colour (v4.16), remembered on this device */
  S.bg = localStorage.getItem('whorl-bg') || 'dots';
  S.bgc = localStorage.getItem('whorl-bgc') || 'neutral';
  document.querySelectorAll('[data-bg]').forEach(
    b =>
      (b.onclick = () => {
        S.bg = b.dataset.bg;
        localStorage.setItem('whorl-bg', S.bg);
        canvasPref();
      }),
  );
  document.querySelectorAll('[data-bgc]').forEach(
    b =>
      (b.onclick = () => {
        S.bgc = b.dataset.bgc;
        localStorage.setItem('whorl-bgc', S.bgc);
        canvasPref();
      }),
  );
  canvasPref();

  /* hover details (v4.17): any map element with data-tip="title|detail" shows a small card after a short pause; mouse and pen only */
  {
    const tip = document.createElement('div');
    tip.id = 'tip';
    tip.setAttribute('role', 'tooltip');
    tip.setAttribute('aria-hidden', 'true');
    document.body.appendChild(tip);
    let tT = 0,
      cur = null;
    const hide = () => {
      clearTimeout(tT);
      tip.classList.remove('on');
      tip.setAttribute('aria-hidden', 'true');
      cur = null;
    };
    svg.addEventListener('pointerover', e => {
      if (e.pointerType === 'touch') return;
      const el = e.target.closest && e.target.closest('[data-tip]');
      if (el === cur) return;
      hide();
      if (!el) return;
      cur = el;
      tT = setTimeout(() => {
        const [h, d] = el.dataset.tip.split('|');
        tip.innerHTML = `<b>${esc(h)}</b>${d ? `<span>${esc(d)}</span>` : ''}`;
        const r = el.getBoundingClientRect();
        tip.classList.add('on');
        tip.removeAttribute('aria-hidden');
        const w = tip.offsetWidth,
          hh = tip.offsetHeight;
        let x = r.left + r.width / 2 - w / 2,
          y = r.top - hh - 10;
        if (y < 8) y = r.bottom + 10;
        x = Math.max(8, Math.min(innerWidth - w - 8, x));
        tip.style.left = x + 'px';
        tip.style.top = y + 'px';
      }, 280);
    });
    svg.addEventListener('pointerleave', hide);
    svg.addEventListener('pointerdown', hide);
    svg.addEventListener('wheel', hide, { passive: true });
  }

  /* wire visibility (v4.20): toggle groups of wires; remembered on this device */
  S.wHide = new Set(JSON.parse(localStorage.getItem('whorl-whide') || '[]'));
  $('bWires').onclick = () => wtoggle();
  $('bCanvasM').onclick = () => {
    closeMenus();
    openMenu('cvmenu', false);
    setTimeout(() => {
      const c = document.querySelector('#cvmenu .cvs');
      c && c.scrollIntoView({ block: 'nearest' });
      c && c.classList.add('flash');
      setTimeout(() => c && c.classList.remove('flash'), 1200);
    }, 50);
  };
  $('bWiresM').onclick = () => {
    closeMenus();
    const el = $('wpop');
    el.hidden = false;
    wpop();
    el.style.left = '8px';
    el.style.right = '8px';
    el.style.width = 'auto';
    el.style.bottom = 'calc(var(--sh,0px) + 80px)';
    $('bWires').setAttribute('aria-expanded', true);
  };
  $('bWires').classList.toggle('dot', S.wHide.size > 0);
  document.addEventListener('keydown', e => {
    if (
      (e.key === 'w' || e.key === 'W') &&
      !e.metaKey &&
      !e.ctrlKey &&
      !/INPUT|TEXTAREA/.test(document.activeElement.tagName)
    )
      wtoggle();
  });
  document.addEventListener('pointerdown', e => {
    const el = $('wpop');
    if (!el.hidden && !e.target.closest('#wpop,#bWires')) wtoggle(false);
  });

  /* v4.23 minimap: click jumps (animated), drag the window or the map to pan, wheel zooms around that spot, arrow keys pan */
  {
    const mm = $('mini');
    let drag = null;
    const loc = ev => {
      const r = mm.getBoundingClientRect();
      return { x: ev.clientX - r.left, y: ev.clientY - r.top };
    };
    mm.addEventListener('pointerdown', ev => {
      if (ev.button !== 0 || !S._mm) return;
      ev.preventDefault();
      stopInertia && stopInertia();
      const p = loc(ev),
        v = S._mmv || { x: 0, y: 0, w: 0, h: 0 };
      const inside =
        p.x >= v.x && p.x <= v.x + v.w && p.y >= v.y && p.y <= v.y + v.h && !mm.classList.contains('mmall');
      drag = {
        dx: inside ? p.x - (v.x + v.w / 2) : 0,
        dy: inside ? p.y - (v.y + v.h / 2) : 0,
        id: ev.pointerId,
        moved: false,
        sx: p.x,
        sy: p.y,
      };
      mm.setPointerCapture(ev.pointerId);
      mm.classList.add('mmdrag');
      if (!inside) miniGo(p.x, p.y, 180);
    });
    mm.addEventListener('pointermove', ev => {
      if (!drag || ev.pointerId !== drag.id) return;
      const p = loc(ev);
      if (!drag.moved && Math.hypot(p.x - drag.sx, p.y - drag.sy) < 2) return;
      drag.moved = true;
      miniGo(p.x - drag.dx, p.y - drag.dy);
    });
    const end = ev => {
      if (!drag) return;
      drag = null;
      mm.classList.remove('mmdrag');
    };
    mm.addEventListener('pointerup', end);
    mm.addEventListener('pointercancel', end);
    mm.addEventListener(
      'wheel',
      ev => {
        if (!S._mm) return;
        ev.preventDefault();
        const p = loc(ev),
          m = S._mm,
          wx = m.l + (p.x - m.ox) / m.s,
          wy = m.t + (p.y - m.oy) / m.s,
          A = miniArea();
        const k = Math.min(4, Math.max(0.12, view.k * Math.exp(-ev.deltaY * 0.0022)));
        putView({ k, x: A.x + A.w / 2 - wx * k, y: A.y + A.h / 2 - wy * k });
        apply();
      },
      { passive: false },
    );
    mm.addEventListener('keydown', ev => {
      const st = 40;
      const d = { ArrowLeft: [st, 0], ArrowRight: [-st, 0], ArrowUp: [0, st], ArrowDown: [0, -st] }[ev.key];
      if (!d) return;
      ev.preventDefault();
      ev.stopPropagation();
      putView({ ...view, x: view.x + d[0] * (ev.shiftKey ? 4 : 1), y: view.y + d[1] * (ev.shiftKey ? 4 : 1) });
      apply();
    });
  }

  document.querySelectorAll('kbd[data-mod]').forEach(k => {
    k.textContent = MODK + k.dataset.mod;
  });
  document.documentElement.classList.toggle('mac', IS_MAC);
  {
    const mo = new MutationObserver(() => {
      cancelAnimationFrame(slideTabs.r);
      slideTabs.r = requestAnimationFrame(slideTabs);
    });
    document
      .querySelectorAll('.vseg,.itabs,.tabs,.dtabs,#vsegc')
      .forEach(el =>
        mo.observe(el, { childList: true, subtree: true, attributes: true, attributeFilter: ['aria-selected'] }),
      );
    const ro2 = new ResizeObserver(() => requestAnimationFrame(slideTabs));
    ro2.observe(app);
    requestAnimationFrame(slideTabs);
  }
  /* v4.25 inspector body: a short fade-up when its content changes to another item */
  {
    const ib = $('ibody');
    if (ib && !reduce) {
      let last = '';
      new MutationObserver(() => {
        const h = (S.sel || '') + '|' + (S.selNode || '') + '|' + S.itab;
        if (h === last) return;
        last = h;
        ib.classList.remove('swapin');
        void ib.offsetWidth;
        ib.classList.add('swapin');
      }).observe(ib, { childList: true });
    }
  }
}
