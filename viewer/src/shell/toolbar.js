import { $, MODK, esc } from '../core/dom.js';
import { announce, copy, dialog, toast } from '../core/messages.js';
import { S } from '../core/state.js';
import { APP, RT, SAMPLE } from '../data/index.js';
import { applyView, busy, fit, fitView, putFitView, putView, tween } from '../map/camera.js';
import { up, zoomAt } from '../map/navigate.js';
import { render } from '../map/render.js';
import { graphOf } from '../model/graph.js';
import { mermaid } from '../model/mermaid.js';
import { drawConsole } from '../panels/console.js';
import { showIntegrations } from '../views/integrations.js';
import { playOpen } from '../views/play.js';
import { app, layout } from './frame.js';
import { refresh } from './header.js';
import { closeMenus, openSystemMenu } from './menus.js';
import { drawMinimap } from './minimap.js';
import { openPalette } from './palette.js';
import { showShortcuts } from './shortcuts.js';
import { showTab } from './tabs.js';
import { tour } from './tour.js';
import { viewCentre, zoomGlide, zoomTo, zoomToSelection } from './zoom.js';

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

export function initShellClicks() {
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
          palette: openPalette,
          phone: togglePhonePreview,
          integ: showIntegrations,
          bare: () => {
            S.bare = true;
            layout(true);
            toast('Interface hidden. Press ' + MODK.trim() + ' + \\ to show it.');
          },
          mer: () => copy(mermaid(), 'Mermaid for this layer'),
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
}

export function initToolbar() {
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
  $('tSel').onclick = () => {
    S.tool = 'select';
    layout();
  };
  $('tHand').onclick = () => {
    S.tool = 'hand';
    layout();
  };
  $('bFit').onclick = () => {
    putFitView(fit());
    tween(fitView, 220);
  };
  $('bUp').onclick = () => up();
  $('bTitle').onclick = () => {
    const r = $('bTitle').getBoundingClientRect(),
      a = app.getBoundingClientRect();
    openSystemMenu(r.left - a.left, r.bottom - a.top + 8);
  };
  if (!Object.keys(RT).length) $('bDD').textContent = 'No production data';
  $('bDD').onclick = () => showIntegrations();
  $('bPlay').onclick = () => playOpen();
  $('zin2').onclick = () => {
    closeMenus();
    zoomAt(...viewCentre(), 1.3);
  };
  $('zout2').onclick = () => {
    closeMenus();
    zoomAt(...viewCentre(), 1 / 1.3);
  };
  $('zsel').onclick = () => {
    closeMenus();
    zoomToSelection();
  };
  $('z100').onclick = () => {
    closeMenus();
    zoomTo(1);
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
    if (S.mod && graphOf(S.cur).layer === 0) toast('On the System layer, modules are the repos each service lives in.');
    render();
    refresh();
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

export function initZoomButtons() {
  $('zin').onclick = () => zoomGlide(1.3);
  $('zout').onclick = () => zoomGlide(1 / 1.3);
  $('zfit').onclick = () => {
    putFitView(fit());
    tween(fitView, 200);
  };
}

export function initLegendToggle() {
  $('bKey').onclick = () => {
    const l = $('legend');
    l.hidden = !l.hidden;
    $('bKey').setAttribute('aria-checked', !l.hidden);
  };
}
