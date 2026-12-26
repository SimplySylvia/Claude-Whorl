/** The menus: the app's, the zoom's, the canvas's, a box's own, and the list of systems. */

import { $, MODK, app, esc } from '../core/dom.js';
import { copy } from '../core/messages.js';
import { S } from '../core/state.js';
import { APP, DATA_MAP, G, PLATFORM, STATES_MAP, TOP } from '../data/index.js';
import { fit, fitView, putFitView, tween } from '../map/camera.js';
import { enter, setGraph, up } from '../map/navigate.js';
import { render } from '../map/render.js';
import { severityIcon } from '../map/severity.js';
import { svg } from '../map/surface.js';
import { findingsAt, findingsBeneath, severityOf } from '../model/findings.js';
import { above, graphOf, kids, openings, layerName } from '../model/graph.js';
import { mermaid } from '../model/mermaid.js';
import { selectFinding } from '../panels/finding-actions.js';
import { showIntegrations } from '../views/integrations.js';
import { setMode } from '../views/modes.js';
import { refresh } from './header.js';
import { openPalette } from './palette.js';
import { placeSelectionBar } from './selection-bar.js';
import { openConsole, showTab } from './tabs.js';
import { zoomToSelection } from './zoom.js';

/**
 * Close every menu.
 *
 * Parameters
 * ----------
 * except : string, optional
 *     Id of one to leave as it is.
 */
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
  placeSelectionBar();
}

/**
 * Open a menu, or close it when it is open.
 *
 * Parameters
 * ----------
 * id : string
 *     The menu's id.
 * focus : boolean, optional
 *     Whether to put the focus on its first item. By default it does.
 */
export function openMenu(id, focus = true) {
  closeMenus(id);
  const m = $(id);
  m.hidden = !m.hidden;
  $('bMenu').setAttribute('aria-expanded', !$('appm').hidden);
  $('zpct').setAttribute('aria-expanded', !$('zmenu').hidden);
  if (!m.hidden && focus) setTimeout(() => m.querySelector('button:not(:disabled):not([hidden])')?.focus(), 0);
}

/**
 * Move through a menu with the arrow keys, and leave it with Escape.
 *
 * Parameters
 * ----------
 * e : KeyboardEvent
 *     The key.
 */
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

/**
 * Open the menu of a box, or of the map when it isn't on one.
 *
 * Parameters
 * ----------
 * x : number
 *     Where, from the left of the page.
 * y : number
 *     Where, from the top.
 * nid : string|null
 *     The box's id.
 */
export function openBoxMenu(x, y, nid) {
  const gr = graphOf(S.cur),
    n = nid && gr.nodes.find(m => m.id === nid);
  let h = '';
  if (n) {
    S.selNode = n.id;
    const d = findingsAt(S.cur, n.id);
    h += `<div class="mh"><b>${esc(n.label)}</b><small>${esc(S.cur)}#${esc(n.id)}${n.sub ? ' · ' + esc(n.sub) : ''}</small></div>`;
    openings(n).forEach(
      (id, i) =>
        (h += `<button role="menuitem" data-cx="open${i ? `:${esc(id)}` : ''}">Open ${esc(G[id].title)}${i ? '' : '<kbd>Enter</kbd>'}</button>`),
    );
    d.slice(0, 3).forEach(
      f =>
        (h += `<button role="menuitem" data-cx="f:${f.id}"><span>${severityIcon(severityOf(f).s)} ${esc(f.title.length > 34 ? f.title.slice(0, 33) + '…' : f.title)}</span></button>`),
    );
    h += `<button role="menuitem" data-cx="zoomsel">Zoom to box<kbd>⇧2</kbd></button><button role="menuitem" data-cx="ctxjson">What Claude sees</button><button role="menuitem" data-cx="copyref">Copy reference</button><hr>`;
  }
  h += `<button role="menuitem" data-cx="fit">Zoom to fit<kbd>⇧1</kbd></button><button role="menuitem" data-cx="up" ${above() ? '' : 'disabled'}>Up one layer<kbd>Esc</kbd></button><button role="menuitemcheckbox" aria-checked="${S.only}" data-cx="only">Findings only</button><button role="menuitemcheckbox" aria-checked="${!!S.mod}" data-cx="mod">Modules</button><button role="menuitem" data-cx="mer">Copy Mermaid for this layer</button>`;
  if (!n) h += `<button role="menuitem" data-cx="pal">Search and commands<kbd>${MODK}K</kbd></button>`;
  const m = $('ctx');
  m.innerHTML = h;
  closeMenus('ctx');
  m.hidden = false;
  $('seltb').hidden = true;
  if (n) {
    render();
    refresh();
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

/**
 * Open the list of systems and other maps.
 *
 * Parameters
 * ----------
 * x : number
 *     Where, from the left of the page.
 * y : number
 *     Where, from the top.
 */
export function openSystemMenu(x, y) {
  const m = $('ctx');
  const sys = G[TOP].nodes.filter(n => kids(n).length),
    title = G.system
      ? `<b>Go to a system</b><small>${esc(APP.name)} · ${sys.length} services, ${G.system.nodes.filter(n => n.kind === 'ext').length} external</small>`
      : `<b>Go to a folder</b><small>${esc(APP.name)}</small>`;
  let h = `<div class="mh">${title}</div><button role="menuitem" data-cx="g:${TOP}">Overview: ${esc(APP.name)}<kbd>${layerName(G[TOP])}</kbd></button>`;
  h += sys
    .map(n => {
      const r = findingsBeneath(n);
      return `<button role="menuitem" data-cx="${kids(n).length === 1 ? 'g:' + kids(n)[0] : `n:${TOP}:${n.id}`}"><span>${r.high ? severityIcon('high') : r.med ? severityIcon('med') : '<span style="display:inline-block;width:14px"></span>'} ${esc(n.label)}</span><kbd>${G.system ? `${kids(n).length} flow${kids(n).length > 1 ? 's' : ''}` : layerName(G[kids(n)[0]])}</kbd></button>`;
    })
    .join('');
  if (S.mobile) h += `<button role="menuitem" data-cx="tree">Layer tree</button>`;
  h += `<hr><div class="mlab">Other maps</div>`;
  if (PLATFORM) h += `<button role="menuitem" data-cx="g:${PLATFORM}">Where it runs<kbd>Platform</kbd></button>`;
  if (STATES_MAP) h += `<button role="menuitem" data-cx="mode:states">◆ State machines<kbd>4</kbd></button>`;
  if (DATA_MAP)
    h += `<button role="menuitem" data-cx="mode:data">⛁ ${esc(G[DATA_MAP].title.split(' · ')[0])} data map<kbd>3</kbd></button>`;
  h += `<button role="menuitem" data-cx="integ">Integrations…</button>`;
  const traced = G[TOP].nodes.filter(n => n.traceOnly);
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

/** Listen to the buttons that open menus, to a box's menu, and to clicks outside. */
export function initMenus() {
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
    else if (k.startsWith('open:')) enter(id, k.slice(5));
    else if (k.startsWith('f:')) selectFinding(k.slice(2));
    else if (k === 'zoomsel') zoomToSelection();
    else if (k === 'ctxjson') openConsole();
    else if (k === 'copyref') copy(`${S.cur}#${id}`, 'the reference');
    else if (k === 'fit') {
      putFitView(fit());
      tween(fitView, 200);
    } else if (k === 'up') up();
    else if (k === 'mod') $('bMod').click();
    else if (k === 'only') $('bOnly').click();
    else if (k === 'mer') copy(mermaid(), 'Mermaid for this layer');
    else if (k === 'pal') openPalette();
  });
}

/** Listen to the list of systems. */
export function initSystemMenu() {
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
    else if (k === 'integ') showIntegrations();
    else if (k.startsWith('rt:')) {
      S.mode = 'runtime';
      setGraph('system', { node: k.slice(3) });
    }
  });
}
