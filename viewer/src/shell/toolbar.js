/** The buttons of the toolbar, the header and the menus. */

import { $, MODK, app, esc } from '../core/dom.js';
import { announce, copy, dialog, toast } from '../core/messages.js';
import { S } from '../core/state.js';
import { APP, MEASURED, SAMPLE } from '../data/index.js';
import { applyView, busy, fit, fitView, putFitView, putView, tween } from '../map/camera.js';
import { up, zoomAt } from '../map/navigate.js';
import { render } from '../map/render.js';
import { graphOf } from '../model/graph.js';
import { mermaid } from '../model/mermaid.js';
import { drawConsole } from '../panels/console.js';
import { showIntegrations } from '../views/integrations.js';
import { playOpen } from '../views/play.js';
import { layout } from './frame.js';
import { fitCrumbs, refresh } from './header.js';
import { closeMenus, openSystemMenu } from './menus.js';
import { drawMinimap } from './minimap.js';
import { openPalette } from './palette.js';
import { showShortcuts } from './shortcuts.js';
import { showTab } from './tabs.js';
import { tour } from './tour.js';
import { viewCentre, zoomGlide, zoomTo, zoomToSelection } from './zoom.js';

/** Show the page as a phone would, or stop. */
export function togglePhonePreview() {
  document.body.classList.toggle('phone');
  closeMenus();
  setTimeout(() => {
    layout();
    putFitView(fit());
    putView({ ...fitView });
    applyView();
  }, 30);
}

/**
 * Choose what a mouse wheel does, and remember it in this browser.
 *
 * Parameters
 * ----------
 * v : boolean
 *     True to zoom, false to move the map.
 */
export function setWheelZoom(v) {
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

/**
 * Show or hide the minimap, and remember it in this browser.
 *
 * Parameters
 * ----------
 * on : boolean
 *     Whether to show it.
 */
function showMinimap(on) {
  const m = $('mini');
  m.hidden = !on;
  $('bMiniT').setAttribute('aria-checked', on);
  try {
    localStorage.setItem('whorl-mini', on ? '1' : '0');
  } catch (_) {}
  if (on) {
    drawMinimap();
  }
  if (!busy) {
    putFitView(fit());
    putView({ ...fitView });
    applyView();
  }
}

/** What an element with `data-cmd` does. */
const PAGE_COMMANDS = {
  palette: openPalette,
  phone: togglePhonePreview,
  integ: showIntegrations,
  bare: hideInterface,
  mer: () => copy(mermaid(), 'Mermaid for this layer'),
  about: showAbout,
};

/** Hide everything but the map. */
function hideInterface() {
  S.bare = true;
  layout(true);
  toast(`Interface hidden. Press ${MODK.trim()} + \\ to show it.`);
}

/** Say what this page is. */
function showAbout() {
  if (SAMPLE) dialog('About this demo', ABOUT_DEMO);
  else
    dialog(
      'About this map',
      `<p>${esc(APP.name)}${APP.commit ? ', at commit ' + esc(APP.commit) : ''}. Whorl shows how the code works and where it looks wrong. It never changes it.</p>`,
    );
}

/** The text for the sample app. */
const ABOUT_DEMO = `<p>An interactive mockup of the whorl viewer, the page that <span class="kbd">/whorl:open</span> serves. It runs on invented sample data.</p><ul class="note"><li>Shopfront, its code and every finding are invented, written by hand to look like what the scripts would extract.</li><li>Claude text, agent activity, token counts and timings are illustrative.</li><li>Severity weights, the 40-node cap and "keep zooming to enter" are first guesses to tune.</li></ul>`;

/** Listen for clicks on tabs, close buttons and page commands. */
export function initShellClicks() {
  document.addEventListener('click', e => {
    const t = e.target.closest('[data-itab],[data-close],[data-cmd]');
    if (!t) return;
    const { itab, close, cmd } = t.dataset;
    if (itab) {
      const alreadyUp = itab === S.itab && S.mobile && S.snap !== 'peek';
      if (!alreadyUp) showTab(itab);
    } else if (close === 'lp') {
      S.lp = false;
      layout(true);
    } else if (cmd) {
      closeMenus();
      PAGE_COMMANDS[cmd]?.();
    }
  });
}

/** Wire up the toolbar, the header and the zoom menu. */
export function initToolbar() {
  initPanelButtons();
  initMapButtons();
  initViewMenu();
}

/** Wire up the buttons that open a panel. */
function initPanelButtons() {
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
    drawConsole();
  };
}

/**
 * Pick the pointer's tool.
 *
 * Parameters
 * ----------
 * tool : string
 *     `select` or `hand`.
 */
function pickTool(tool) {
  S.tool = tool;
  layout();
}

/** Wire up the buttons for the map itself. */
function initMapButtons() {
  $('tSel').onclick = () => pickTool('select');
  $('tHand').onclick = () => pickTool('hand');
  $('bFit').onclick = () => fitAll(220);
  $('bUp').onclick = () => up();
  $('bTitle').onclick = () => {
    const r = $('bTitle').getBoundingClientRect(),
      a = app.getBoundingClientRect();
    openSystemMenu(r.left - a.left, r.bottom - a.top + 8);
  };
  $('bDD').textContent = MEASURED ? MEASURED.split(' · ')[0] : 'No production data';
  if (MEASURED)
    $('bDD').prepend(Object.assign(document.createElement('span'), { className: 'dot', ariaHidden: 'true' }));
  $('bDD').onclick = () => showIntegrations();
  new ResizeObserver(fitCrumbs).observe($('tr')); // its words get their own font a moment after the first drawing
  $('bPlay').onclick = () => playOpen();
}

/**
 * Fit the whole picture on screen.
 *
 * Parameters
 * ----------
 * ms : number
 *     How long to take.
 */
function fitAll(ms) {
  putFitView(fit());
  tween(fitView, ms);
}

/** Wire up the zoom menu and its switches. */
function initViewMenu() {
  const items = {
    zin2: () => zoomAt(...viewCentre(), 1.3),
    zout2: () => zoomAt(...viewCentre(), 1 / 1.3),
    zsel: zoomToSelection,
    z100: () => zoomTo(1),
  };
  for (const [id, run] of Object.entries(items))
    $(id).onclick = () => {
      closeMenus();
      run();
    };
  $('bWheel').onclick = () => setWheelZoom(!S.wheelZoom);
  $('bMiniT').onclick = () => showMinimap($('mini').hidden);
  try {
    if (localStorage.getItem('whorl-mini') === '0') {
      $('mini').hidden = true;
      $('bMiniT').setAttribute('aria-checked', 'false');
    }
  } catch (_) {}
  $('bPhoneX').onclick = togglePhonePreview;
}

/** Wire up the lenses, and the last items of the app menu. */
export function initLenses() {
  $('bDiff').onclick = () => {
    S.diff = !S.diff;
    render();
    refresh();
  };
  $('bOnly').onclick = () => {
    S.only = !S.only;
    render();
    refresh();
  };
  $('bHeat').onclick = () => {
    S.heat = !S.heat;
    if (S.heat && !S.mobile && S.rp && S.itab === 'find' && !(S.drill && S.sel)) S.itab = 'health';
    announce(S.heat ? 'Health heat map on' : 'Health heat map off');
    render();
    refresh();
  };
  $('bMod').onclick = () => {
    S.mod = !S.mod;
    S.modF = null;
    render();
    refresh();
    if (!S.mod) return;
    if (S.cur === 'system') toast('On the System layer, modules are the repos each service lives in.');
    else if (!S._mods.list.length) toast('Modules are the folders. They show on flows, functions and loops.');
    else if (graphOf(S.cur).layer === 0) toast('On a folder, this shows what imports each other in a circle, and files in the middle of many others.');
  };
  $('bMer').onclick = () => copy(mermaid(), 'Mermaid for this layer');
  $('bDiff').title = 'Compare this branch with main';
  $('bKeys').onclick = () => {
    closeMenus();
    showShortcuts();
  };
  $('bTour').onclick = () => {
    closeMenus();
    tour(0);
  };
}

/** Wire up the zoom buttons. */
export function initZoomButtons() {
  $('zin').onclick = () => zoomGlide(1.3);
  $('zout').onclick = () => zoomGlide(1 / 1.3);
  $('zfit').onclick = () => fitAll(200);
}

/** Let a button show and hide the key. */
export function initLegendToggle() {
  $('bKey').onclick = () => {
    const l = $('legend');
    l.hidden = !l.hidden;
    $('bKey').setAttribute('aria-checked', !l.hidden);
  };
}
