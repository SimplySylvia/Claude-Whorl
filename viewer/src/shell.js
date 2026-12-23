import { $, esc, MODK } from './env.js';
import { S, SEVS, codeOf, direct, g, isOpen, kids, sevOf, visible, witness } from './state.js';
import {
  NH,
  NW,
  P,
  apply,
  busy,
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
  zoomAt,
} from './map.js';
import { F, G, APP, RT, SAMPLE } from './data/index.js';
import { ensureLayout, viewKey } from './layout.js';
import { rpWidth } from './inspector.js';
import { heatKey, heatRank } from './heat.js';
import { healthPanel } from './health.js';
import { stackPanel } from './stack.js';
import { ic } from './icons.js';
import { MER, drawer } from './console.js';
import { panel } from './findings.js';
import { mini, ui } from './chrome.js';
import { copy, dialog, keys, mid, pickFinding, search, toast, tour, wtoggle } from './actions.js';
import { setView } from './outline.js';
import { integ, openSys, playOpen, setMode } from './views.js';

export const app = $('app');
const probe = document.createElement('div');
const safe = () => ({ b: probe.offsetHeight || 0, t: probe.offsetWidth || 0 });
function sheetH(s) {
  const H = app.clientHeight,
    sa = safe();
  return s === 'full' ? H - sa.t - 66 : s === 'half' ? Math.round(H * 0.52) : 100 + sa.b;
}
export function insets() {
  const sa = safe(),
    cn = $('cnote'),
    top = cn.offsetTop + cn.offsetHeight + 12;
  if (S.mobile) {
    const sh = Math.min(S.snap === 'peek' ? sheetH('peek') : sheetH('half'), app.clientHeight * 0.55),
      o = { l: 8, r: 8, t: Math.max(sa.t + 70, top), b: sh + (S.snap === 'peek' ? 70 : 14) };
    /* on a phone the header, tabs and toolbar sit on solid bands, so the map never peeks around them */
    app.style.setProperty('--tb', o.t - 6 + 'px');
    app.style.setProperty('--bb', o.b - 4 + 'px');
    return o;
  }
  if (S.bare) return { l: 10, r: 10, t: 10, b: 10 };
  return {
    l: S.lp ? 292 : 12,
    r: S.rp ? S.rpw + 12 : 12,
    t: Math.max(70, top),
    b: S.cons
      ? Math.min(320, app.clientHeight * 0.4) + 80
      : Math.max(
          70,
          (() => {
            const m = $('mini');
            return m && !m.hidden && !S.bare ? m.offsetHeight + 84 : 0;
          })(),
        ),
  };
}
/* v4.26: side panels slide and fade in and out (Web Animations, so it works in every browser); the panel keeps its width while it leaves */
function panelVis(el, show, dir) {
  const was = !el.hidden && !el._closing;
  if (show === was) return;
  el.getAnimations().forEach(a => a.cancel());
  el._closing = false;
  if (reduce || S.mobile || S.bare) {
    el.hidden = !show;
    return;
  }
  const off = { opacity: 0, transform: `translateX(${dir * 22}px) scale(.985)` },
    on = { opacity: 1, transform: 'none' };
  if (show) {
    el.hidden = false;
    el.animate([off, on], { duration: 280, easing: 'cubic-bezier(.05,.7,.1,1)' });
  } else {
    el._closing = true;
    const a = el.animate([on, off], { duration: 200, easing: 'cubic-bezier(.3,0,.8,.15)', fill: 'forwards' });
    a.onfinish = () => {
      if (el._closing) {
        el.hidden = true;
        el._closing = false;
      }
      a.cancel();
    };
  }
}
export function layout(refit) {
  if (typeof viewKey === 'function' && layout.vk !== viewKey()) {
    const first = !layout.vk;
    layout.vk = viewKey();
    if (!first) {
      Object.keys(G).forEach(ensureLayout);
      if (typeof render === 'function') render();
    }
  }
  const was = S.mobile;
  S.mobile = app.clientWidth <= 760;
  app.classList.toggle('m', S.mobile);
  if (S.mobile !== was || !layout.done) {
    layout.done = true;
    if (S.mobile) {
      $('pLayers').appendChild($('layersBox'));
      $('pCons').appendChild($('drawer'));
    } else {
      $('lpanel').appendChild($('layersBox'));
      app.insertBefore($('drawer'), $('nav'));
      if (S.itab === 'layers' || S.itab === 'cons') S.itab = 'find';
    }
  }
  app.style.setProperty('--lw', !S.mobile && S.lp && !S.bare ? '280px' : '0px');
  S.rpw = rpWidth();
  $('rsz')?.setAttribute('aria-valuenow', S.rpw);
  app.classList.toggle('rpfull', !!(S.rpFull && S.rp && !S.mobile && !S.bare));
  app.style.setProperty('--rw', !S.mobile && S.rp && !S.bare ? S.rpw + 'px' : '0px');
  app.classList.toggle('bare', S.bare);
  app.style.setProperty('--rwo', S.rpw + 'px');
  panelVis($('lpanel'), !(S.mobile || !S.lp), -1);
  panelVis($('side'), !(!S.mobile && !S.rp), 1);
  $('drawer').classList.toggle('closed', !S.mobile && !S.cons);
  if (S.mobile) {
    const h = sheetH(S.snap);
    $('side').style.height = h + 'px';
    app.style.setProperty('--sh', h + 'px');
    app.style.setProperty('--cb', '0px');
  } else {
    $('side').style.height = '';
    app.style.setProperty('--cb', S.cons ? '330px' : '0px');
  }
  ['peek', 'half', 'full'].forEach(s => app.classList.toggle('snap-' + s, S.mobile && S.snap === s));
  $('bInsp').setAttribute('aria-pressed', S.rp);
  $('bLayers').setAttribute('aria-pressed', S.lp);
  $('bCons').setAttribute('aria-pressed', S.cons);
  $('tSel').setAttribute('aria-pressed', S.tool === 'select');
  $('tHand').setAttribute('aria-pressed', S.tool === 'hand');
  $('board').dataset.tool = S.tool;
  $('bWheel').setAttribute('aria-checked', S.wheelZoom);
  const ph = document.body.classList.contains('phone');
  $('bPhone').textContent = ph ? 'Exit phone preview' : 'Phone preview';
  $('bPhone').hidden = !ph && innerWidth <= 760;
  $('pcap').hidden = !ph;
  itabs();
  const tb = $('tbar');
  tb.style.left = '';
  tb.classList.remove('tight');
  if (!S.mobile && !S.bare) {
    const a = app.getBoundingClientRect(),
      t = tb.getBoundingClientRect(),
      nr = (parseFloat(app.style.getPropertyValue('--lw')) || 0) + 12 + $('nav').querySelector('.bar').offsetWidth,
      room = a.width - (parseFloat(app.style.getPropertyValue('--rw')) || 0) - nr - 20;
    // Beside a wide inspector the tools keep their icons and drop their words.
    tb.classList.toggle('tight', t.width > room);
    /* from layout values, not the rect: the HUD may still be gliding */ if (t.left - a.left < nr + 8)
      tb.style.left = nr + 8 + tb.offsetWidth / 2 + 'px';
  }
  if (refit && !busy) {
    putFitV(fit());
    tween(fitV, 220);
  }
  placeSel();
}
export function itabs() {
  const open = F.filter(isOpen),
    hi = open.filter(f => sevOf(f).s === 'high').length,
    md = open.filter(f => sevOf(f).s === 'med').length,
    nw = open.filter(f => f.isNew).length;
  const hasCode = g(S.cur).layer >= 2 && !!codeOf(S.cur);
  const T = [
    ['find', 'Findings', open.length ? `<span class="cnt">${open.length}</span>` : ''],
    ['code', 'Code', hasCode ? '<span class="dot" title="Code for this layer"></span>' : ''],
    [
      'health',
      'Health',
      (() => {
        const R = heatRank(),
          w = R.filter(x => x.h.b >= 3).length;
        return w ? `<span class="cnt hm">${w}</span>` : '';
      })(),
    ],
    ['stack', 'Stack', ''],
  ];
  if (S.mobile) T.push(['layers', 'Layers', ''], ['cons', 'Console', '']);
  // The full-screen button sits in the same row, and a tablist may hold nothing but tabs.
  $('itabs').innerHTML =
    '<div role="tablist" aria-label="Inspector" style="display:contents">' +
    T.map(
      ([k, l, x]) =>
        `<button role="tab" data-itab="${k}" aria-selected="${S.itab === k}" aria-controls="${{ find: 'pFind', code: 'pCode', health: 'pHealth', stack: 'pStack', layers: 'pLayers', cons: 'pCons' }[k]}">${l}${x}</button>`,
    ).join('') +
    '</div>' +
    (S.mobile
      ? ''
      : `<button class="rpx" id="bRpFull" aria-pressed="${!!S.rpFull}" title="${S.rpFull ? 'Exit full screen (Esc)' : 'Open the panel full screen'}" aria-label="${S.rpFull ? 'Exit full screen' : 'Full screen panel'}">${ic(S.rpFull ? 'shrink' : 'expand')}</button>`);
  $('pFind').hidden = S.itab !== 'find';
  $('pCode').hidden = S.itab !== 'code';
  $('pHealth').hidden = S.itab !== 'health';
  if (S.itab === 'health') healthPanel();
  $('pStack').hidden = S.itab !== 'stack';
  if (S.itab === 'stack') stackPanel();
  if (typeof heatKey === 'function') heatKey();
  $('pLayers').hidden = S.itab !== 'layers';
  $('pCons').hidden = S.itab !== 'cons';
  $('pFind').classList.toggle(
    'drill',
    !!(S.drill && S.sel && F.find(f => f.id === S.sel) && visible(F.find(f => f.id === S.sel))),
  );
  $('peek').innerHTML =
    `<span><b class="c">${hi}</b> high</span><span><b class="w">${md}</b> medium</span>${S.diff ? `<span><b class="n">${nw}</b> new</span>` : ''}<span style="margin-left:auto">${S.sel && S.drill ? esc((F.find(f => f.id === S.sel) || {}).rule || '') : '611 loops'}</span>`;
}
function setSnap(s, refit = true) {
  S.snap = s;
  layout(refit);
}
export function showTab(t, o = {}) {
  S.itab = t;
  if (S.mobile) {
    if (S.snap === 'peek' || o.snap) S.snap = o.snap || 'half';
  } else if (t === 'find' || t === 'code' || t === 'health' || t === 'stack') S.rp = true;
  layout(o.refit);
}
export function openCons(tab) {
  if (tab) S.dtab = tab;
  if (S.mobile) {
    S.itab = 'cons';
    if (S.snap === 'peek') S.snap = 'half';
  } else S.cons = true;
  layout(!S.mobile);
  drawer();
}

/* sheet drag (phone) */
let sd = null;
const sdEnd = e => {
  if (!sd || e.pointerId !== sd.id) return;
  $('side').classList.remove('dragging');
  const d = sd;
  sd = null;
  if (!d.moved) {
    if (d.grab && e.type === 'pointerup') setSnap(S.snap === 'peek' ? 'half' : S.snap === 'half' ? 'full' : 'peek');
    return;
  }
  const h = $('side').offsetHeight,
    v = (d.y - e.clientY) / Math.max(1, performance.now() - d.t),
    order = ['peek', 'half', 'full'];
  let s = order.map(k => ({ k, d: Math.abs(sheetH(k) - h) })).sort((a, b) => a.d - b.d)[0].k;
  if (Math.abs(v) > 0.6) {
    const i = order.indexOf(S.snap) + (v > 0 ? 1 : -1);
    s = order[Math.max(0, Math.min(2, i))];
  }
  setSnap(s);
};
/* the sheet's own content scrolls; a pull down at the top of the content lowers the sheet */
let pull = null;

/* selection toolbar above the selected box */
export function placeSel() {
  const el = $('seltb');
  const gr = g(S.cur),
    n = S.selNode && gr.nodes.find(m => m.id === S.selNode);
  if (!n || S.bare || S.play || !$('ctx').hidden || (S.mobile && S.snap !== 'peek')) {
    el.hidden = true;
    return;
  }
  const d = direct(S.cur, n.id),
    hasCode = gr.layer >= 2 && !!codeOf(S.cur),
    worst = d.map(f => sevOf(f).s).sort((a, b) => SEVS.indexOf(b) - SEVS.indexOf(a))[0];
  const sig = [S.cur, n.id, d.length, hasCode, kids(n).length].join('|');
  if (el.dataset.sig !== sig) {
    el.dataset.sig = sig;
    el.innerHTML =
      (kids(n).length ? `<button data-sb="open">Open ›</button>` : '') +
      (d.length
        ? `<button data-sb="find">${sevIcon(worst)}${d.length} finding${d.length > 1 ? 's' : ''}</button>`
        : '') +
      (hasCode ? `<button data-sb="code">Code</button>` : '') +
      `<button data-sb="ctx">What Claude sees</button><button data-sb="more" aria-label="More actions">⋯</button>`;
  }
  el.hidden = false;
  const p = P(n),
    W = app.clientWidth,
    w = el.offsetWidth,
    sa = safe();
  let x = view.x + p.x * view.k,
    y = view.y + (p.y - NH / 2) * view.k - 10;
  el.style.transform = 'translate(-50%,-100%)';
  if (y - el.offsetHeight < sa.t + 60) {
    y = view.y + (p.y + NH / 2) * view.k + 10;
    el.style.transform = 'translate(-50%,0)';
  }
  x = Math.max(w / 2 + 8, Math.min(W - w / 2 - 8, x));
  el.style.left = x + 'px';
  el.style.top = y + 'px';
}

/* menus */
export function closeMenus(except) {
  if (except !== 'ctx') $('ctx').dataset.sys = '';
  ['appm', 'zmenu', 'ctx', 'cvmenu'].forEach(id => {
    if (id !== except && !$(id).hidden) {
      $(id).hidden = true;
    }
  });
  $('bMenu').setAttribute('aria-expanded', !$('appm').hidden);
  $('zpct').setAttribute('aria-expanded', !$('zmenu').hidden);
  $('bCanvas').setAttribute('aria-expanded', !$('cvmenu').hidden);
  placeSel();
}
export function openMenu(id, focus = true) {
  closeMenus(id);
  const m = $(id);
  m.hidden = !m.hidden;
  $('bMenu').setAttribute('aria-expanded', !$('appm').hidden);
  $('zpct').setAttribute('aria-expanded', !$('zmenu').hidden);
  if (!m.hidden && focus) setTimeout(() => m.querySelector('button:not(:disabled):not([hidden])')?.focus(), 0);
}
function menuKeys(e) {
  const m = e.target.closest('.menu');
  if (!m) return;
  const items = [...m.querySelectorAll('button:not(:disabled)')].filter(b => b.offsetParent);
  const i = items.indexOf(document.activeElement);
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
    e.preventDefault();
    items[(i + (e.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length]?.focus();
  } else if (e.key === 'Escape') {
    e.preventDefault();
    e.stopPropagation();
    closeMenus();
    (m.id === 'appm' ? $('bMenu') : m.id === 'zmenu' ? $('zpct') : svg).focus();
  }
}

/* context menu (right-click, long-press, or the ⋯ on the selection bar) */
export function openCtx(x, y, nid) {
  const gr = g(S.cur),
    n = nid && gr.nodes.find(m => m.id === nid);
  let h = '';
  if (n) {
    S.selNode = n.id;
    const d = direct(S.cur, n.id);
    h += `<div class="mh"><b>${esc(n.label)}</b><small>${esc(S.cur)}#${esc(n.id)}${n.sub ? ' · ' + esc(n.sub) : ''}</small></div>`;
    if (kids(n).length)
      h += `<button role="menuitem" data-cx="open">Open ${esc(G[kids(n)[0]].title)}<kbd>Enter</kbd></button>`;
    d.slice(0, 3).forEach(
      f =>
        (h += `<button role="menuitem" data-cx="f:${f.id}"><span>${sevIcon(sevOf(f).s)} ${esc(f.title.length > 34 ? f.title.slice(0, 33) + '…' : f.title)}</span></button>`),
    );
    h += `<button role="menuitem" data-cx="zoomsel">Zoom to box<kbd>⇧2</kbd></button><button role="menuitem" data-cx="ctxjson">What Claude sees</button><button role="menuitem" data-cx="copyref">Copy reference</button><hr>`;
  }
  h += `<button role="menuitem" data-cx="fit">Zoom to fit<kbd>⇧1</kbd></button><button role="menuitem" data-cx="up" ${S.trail.length < 2 ? 'disabled' : ''}>Up one layer<kbd>Esc</kbd></button><button role="menuitemcheckbox" aria-checked="${S.only}" data-cx="only">Findings only</button><button role="menuitemcheckbox" aria-checked="${!!S.mod}" data-cx="mod">Modules</button><button role="menuitem" data-cx="mer">Copy Mermaid for this layer</button>`;
  if (!n) h += `<button role="menuitem" data-cx="pal">Search and commands<kbd>${MODK}K</kbd></button>`;
  const m = $('ctx');
  m.innerHTML = h;
  closeMenus('ctx');
  m.hidden = false;
  $('seltb').hidden = true;
  if (n) {
    render();
    ui();
  }
  if (!S.mobile) {
    const W = app.clientWidth,
      H = app.clientHeight;
    m.style.left = Math.max(8, Math.min(W - m.offsetWidth - 8, x)) + 'px';
    m.style.top = Math.max(8, Math.min(H - m.offsetHeight - 8, y)) + 'px';
  } else {
    m.style.left = '';
    m.style.top = '';
  }
  setTimeout(() => m.querySelector('button:not(:disabled)')?.focus({ preventScroll: true }), 0);
}

/* zoom helpers */
export function zoomSel() {
  const gr = g(S.cur);
  let ns = [];
  if (S.selNode) ns = gr.nodes.filter(n => n.id === S.selNode);
  else if (S.sel) {
    const w = witness(
      F.find(f => f.id === S.sel),
      S.cur,
    );
    if (w) ns = gr.nodes.filter(n => w.has(n.id));
  }
  if (!ns.length) {
    toast('Select a box first.');
    return;
  }
  const ins = insets(),
    W = app.clientWidth - ins.l - ins.r,
    H = app.clientHeight - ins.t - ins.b;
  const xs = ns.map(n => P(n).x),
    ys = ns.map(n => P(n).y),
    x0 = Math.min(...xs) - NW / 2 - 40,
    x1 = Math.max(...xs) + NW / 2 + 40,
    y0 = Math.min(...ys) - NH / 2 - 50,
    y1 = Math.max(...ys) + NH / 2 + 50;
  const k = Math.min(W / (x1 - x0), H / (y1 - y0), fitV.k * 2.2);
  tween({ k, x: ins.l + W / 2 - ((x0 + x1) / 2) * k, y: ins.t + H / 2 - ((y0 + y1) / 2) * k }, 240);
}
export function zoomTo(k) {
  const ins = insets(),
    cx = ins.l + (app.clientWidth - ins.l - ins.r) / 2,
    cy = ins.t + (app.clientHeight - ins.t - ins.b) / 2,
    f = k / view.k;
  tween({ k, x: cx - (cx - view.x) * f, y: cy - (cy - view.y) * f }, 200);
}
export function navUpdate() {
  $('zpctv').textContent = Math.round(view.k * 100) + '%';
  placeSel();
}

/* command palette */
export const CMDS = [
  [
    'Zoom to fit',
    '⇧1',
    () => {
      putFitV(fit());
      tween(fitV, 200);
    },
  ],
  ['Zoom to selection', '⇧2', zoomSel],
  ['Zoom to 100%', '⇧0', () => zoomTo(1)],
  ['Up one layer', 'Esc', () => up()],
  ['Branch diff: compare with main', '', () => $('bDiff').click()],
  ['Findings only', 'F', () => $('bOnly').click()],
  ['Health heat map', 'T', () => $('bHeat').click()],
  ['Module lens', '', () => $('bMod').click()],
  ['Wires: show or hide kinds', 'W', () => wtoggle(true)],
  ...['dots', 'grid', 'plain'].map(v => [
    'Canvas pattern: ' + v,
    '',
    () => document.querySelector(`[data-bg=${v}]`).click(),
  ]),
  ...['neutral', 'paper', 'slate', 'blueprint'].map(v => [
    'Canvas colour: ' + v,
    '',
    () => document.querySelector(`[data-bgc=${v}]`).click(),
  ]),
  ['View: Logic', '1', () => setMode('logic')],
  ['View: Runtime (Datadog)', '2', () => setMode('runtime')],
  ['View: Data (Postgres map)', '3', () => setMode('data')],
  ['View: State machines', '4', () => setMode('states')],
  ['Play through: card declined', '', () => playOpen('declined')],
  ['Play through: card approved', '', () => playOpen('approved')],
  ['Play through: order.created replay', '', () => playOpen('replay')],
  ['Play through: CartPage render loop', '', () => playOpen('cart')],
  ['Integrations', '', () => integ()],
  ...['dark', 'light', 'system'].map(v => [
    'Theme: ' + v,
    '',
    () => document.querySelector(`[data-theme-set=${v}]`).click(),
  ]),
  ['Show layers panel', 'O', () => setView('out')],
  ['What Claude sees', '`', () => openCons()],
  ['Show code', '', () => showTab('code')],
  [
    'Toggle inspector',
    'I',
    () => {
      S.rp = !S.rp;
      layout(true);
    },
  ],
  ['Copy Mermaid for this layer', '', () => copy(MER(), 'Mermaid for this layer')],
  ['Phone preview', '', () => phone()],
  [
    'Hide interface',
    MODK + '\\',
    () => {
      S.bare = !S.bare;
      layout(true);
    },
  ],
  ['Keyboard shortcuts', '?', () => keys()],
  ['Start the tour', '', () => tour(0)],
  ['Scroll wheel zooms (instead of pans)', '', () => wheelPref(!S.wheelZoom)],
];
let lastFocus = null;
export function openPal() {
  closeMenus();
  lastFocus = document.activeElement;
  $('pal').hidden = false;
  $('q').value = '';
  search();
  $('q').focus();
}
export function closePal() {
  $('pal').hidden = true;
  $('sbox').setAttribute('aria-expanded', 'false');
  (lastFocus && lastFocus.isConnected ? lastFocus : svg).focus?.({ preventScroll: true });
}
function phone() {
  document.body.classList.toggle('phone');
  closeMenus();
  setTimeout(() => {
    layout();
    putFitV(fit());
    putView({ ...fitV });
    apply();
  }, 30);
}
function wheelPref(v) {
  S.wheelZoom = v;
  try {
    localStorage.setItem('whorl-wheel', v ? '1' : '0');
  } catch (e) {}
  layout();
  toast(
    v
      ? 'Scroll wheel zooms. Drag, or hold Shift and scroll, to pan.'
      : 'Scroll wheel pans. Hold Ctrl or pinch to zoom.',
  );
}
export function selectFinding(id) {
  if (S.sel === id) {
    S.drill = true;
    showTab('find');
    panel();
    $('ibody').scrollTop = 0;
    return;
  }
  pickFinding(id);
}
function miniShow(on) {
  const m = $('mini');
  m.hidden = !on;
  $('bMiniT').setAttribute('aria-checked', on);
  try {
    localStorage.setItem('whorl-mini', on ? '1' : '0');
  } catch (_) {}
  if (on) {
    mini();
  }
  if (typeof fit === 'function' && !busy) {
    putFitV(fit());
    putView({ ...fitV });
    apply();
  }
}
const onNav = () => {
  const id = location.hash.slice(1);
  if (!G[id] || id === S.cur) return;
  const i = S.trail.indexOf(id);
  if (i >= 0 && i === S.trail.length - 2) up();
  else if (i >= 0) setGraph(id, { trail: S.trail.slice(0, i + 1), keepFrom: true });
  else setGraph(id);
};

export function init() {
  /* ================= APP SHELL: panels, sheet, menus, palette ================= */
  Object.assign(S, {
    lp: innerWidth >= 1280,
    rp: true,
    cons: false,
    itab: 'find',
    snap: 'peek',
    drill: true,
    tool: 'select',
    wheelZoom: false,
    mobile: false,
    bare: false,
    space: false,
  });
  S.wheelZoom = true;
  try {
    S.wheelZoom = localStorage.getItem('whorl-wheel') !== '0';
  } catch (e) {}
  probe.style.cssText = 'position:absolute;visibility:hidden;height:var(--sab);width:var(--sat)';
  app.appendChild(probe);
  $('side').addEventListener('pointerdown', e => {
    if (!S.mobile || !e.target.closest('.grab,.peekline,.itabs')) return;
    sd = {
      y: e.clientY,
      h: $('side').offsetHeight,
      t: performance.now(),
      moved: false,
      id: e.pointerId,
      grab: !!e.target.closest('.grab,.peekline'),
    };
  });
  addEventListener('pointermove', e => {
    if (!sd || e.pointerId !== sd.id) return;
    const dy = e.clientY - sd.y;
    if (!sd.moved && Math.abs(dy) > 6) {
      sd.moved = true;
      $('side').classList.add('dragging');
    }
    if (sd.moved) {
      const h = Math.max(sheetH('peek') - 20, Math.min(sheetH('full'), sd.h - dy));
      $('side').style.height = h + 'px';
      app.style.setProperty('--sh', h + 'px');
    }
  });
  addEventListener('pointerup', sdEnd);
  addEventListener('pointercancel', sdEnd);
  $('ibody').addEventListener(
    'touchstart',
    e => {
      pull = S.mobile && $('ibody').scrollTop <= 0 ? { y: e.touches[0].clientY } : null;
    },
    { passive: true },
  );
  $('ibody').addEventListener(
    'touchmove',
    e => {
      if (pull && e.touches[0].clientY - pull.y > 70 && $('ibody').scrollTop <= 0) {
        pull = null;
        setSnap(S.snap === 'full' ? 'half' : 'peek');
      }
    },
    { passive: true },
  );
  $('seltb').addEventListener('click', e => {
    const b = e.target.closest('[data-sb]');
    if (!b) return;
    const k = b.dataset.sb,
      id = S.selNode;
    if (k === 'open') enter(id);
    else if (k === 'find') {
      S.drill = false;
      showTab('find');
      panel();
      $('ibody').scrollTop = 0;
    } else if (k === 'code') showTab('code');
    else if (k === 'ctx') openCons('ctx');
    else if (k === 'more') {
      const r = b.getBoundingClientRect(),
        a = app.getBoundingClientRect();
      openCtx(r.left - a.left, r.bottom - a.top + 6, id);
    }
  });
  ['appm', 'zmenu', 'ctx', 'cvmenu'].forEach(id => $(id).addEventListener('keydown', menuKeys));
  $('bCanvas').onclick = () => openMenu('cvmenu', false);
  document.addEventListener(
    'pointerdown',
    e => {
      if (!e.target.closest('.menu,[aria-haspopup=menu]')) closeMenus();
    },
    true,
  );
  $('bMenu').onclick = () => openMenu('appm', false);
  $('bMore').onclick = () => openMenu('appm', false);
  $('zpct').onclick = () => openMenu('zmenu', false);
  $('ctx').addEventListener('click', e => {
    const b = e.target.closest('[data-cx]');
    if (!b) return;
    const k = b.dataset.cx,
      id = S.selNode;
    closeMenus();
    if (k === 'open') enter(id);
    else if (k.startsWith('f:')) selectFinding(k.slice(2));
    else if (k === 'zoomsel') zoomSel();
    else if (k === 'ctxjson') openCons('ctx');
    else if (k === 'copyref') copy(`${S.cur}#${id}`, 'the reference');
    else if (k === 'fit') {
      putFitV(fit());
      tween(fitV, 200);
    } else if (k === 'up') up();
    else if (k === 'mod') $('bMod').click();
    else if (k === 'only') $('bOnly').click();
    else if (k === 'mer') copy(MER(), 'Mermaid for this layer');
    else if (k === 'pal') openPal();
  });
  $('pal').addEventListener('pointerdown', e => {
    if (e.target.id === 'pal') closePal();
  });
  $('bSearch').onclick = openPal;

  /* shell clicks */
  document.addEventListener('click', e => {
    const t = e.target.closest('[data-itab],[data-close],[data-cmd]');
    if (!t) return;
    const d = t.dataset;
    if (d.itab) {
      if (d.itab === S.itab && S.mobile && S.snap !== 'peek') {
        return;
      }
      showTab(d.itab);
    } else if (d.close === 'lp') {
      S.lp = false;
      layout(true);
    } else if (d.cmd) {
      closeMenus();
      (
        ({
          palette: openPal,
          phone,
          integ,
          bare: () => {
            S.bare = true;
            layout(true);
            toast('Interface hidden. Press ' + MODK.trim() + ' + \\ to show it.');
          },
          mer: () => copy(MER(), 'Mermaid for this layer'),
          about: () =>
            dialog(
              SAMPLE ? 'About this demo' : 'About this map',
              !SAMPLE
                ? `<p>${esc(APP.name)}${APP.commit ? ', at commit ' + esc(APP.commit) : ''}. Whorl shows how the code works and where it looks wrong. It never changes it.</p>`
                : `<p>An interactive mockup of the whorl viewer, the page that <span class="kbd">/whorl:open</span> serves. It runs on invented sample data.</p><ul class="note"><li>Shopfront, its code and every finding are invented, written by hand to look like what the scripts would extract.</li><li>Claude text, agent activity, token counts and timings are illustrative.</li><li>Severity weights, the 40-node cap and "keep zooming to enter" are first guesses to tune.</li></ul>`,
            ),
        })[d.cmd] || (() => 0)
      )();
    }
  });
  $('bInsp').onclick = () => {
    S.rp = !S.rp;
    layout(true);
  };
  $('bLayers').onclick = () => {
    S.lp = !S.lp;
    layout(true);
    if (S.lp) setTimeout(() => $('outline').querySelector('[tabindex="0"]')?.focus(), 0);
  };
  $('bCons').onclick = () => {
    S.cons = !S.cons;
    layout(true);
    drawer();
  };
  $('tSel').onclick = () => {
    S.tool = 'select';
    layout();
  };
  $('tHand').onclick = () => {
    S.tool = 'hand';
    layout();
  };
  $('bFit').onclick = () => {
    putFitV(fit());
    tween(fitV, 220);
  };
  $('bUp').onclick = () => up();
  $('bTitle').onclick = () => {
    const r = $('bTitle').getBoundingClientRect(),
      a = app.getBoundingClientRect();
    openSys(r.left - a.left, r.bottom - a.top + 8);
  };
  if (!Object.keys(RT).length) $('bDD').textContent = 'No production data';
  $('bDD').onclick = () => integ();
  $('bPlay').onclick = () => playOpen();
  $('zin2').onclick = () => {
    closeMenus();
    zoomAt(...mid(), 1.3);
  };
  $('zout2').onclick = () => {
    closeMenus();
    zoomAt(...mid(), 1 / 1.3);
  };
  $('zsel').onclick = () => {
    closeMenus();
    zoomSel();
  };
  $('z100').onclick = () => {
    closeMenus();
    zoomTo(1);
  };
  $('bWheel').onclick = () => wheelPref(!S.wheelZoom);
  $('bMiniT').onclick = () => miniShow($('mini').hidden);
  try {
    if (localStorage.getItem('whorl-mini') === '0') {
      $('mini').hidden = true;
      $('bMiniT').setAttribute('aria-checked', 'false');
    }
  } catch (_) {}
  $('bPhoneX').onclick = phone;
  addEventListener('popstate', onNav);
  addEventListener('hashchange', onNav);
}
