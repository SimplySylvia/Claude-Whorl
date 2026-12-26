/** The frame of the page: which panels are open, how large, and what is left for the map. */

import { $, app, reducedMotion } from '../core/dom.js';
import { S } from '../core/state.js';
import { viewKey } from '../layout/index.js';
import { busy, fit, fitView, putFitView, tween } from '../map/camera.js';
import { render } from '../map/render.js';
import { inspectorWidth } from './inspector.js';
import { placeSelectionBar } from './selection-bar.js';
import { drawTabs } from './tabs.js';

/** An invisible element as large as the phone's notch and home bar, to measure them by. */
const probe = document.createElement('div');

/**
 * Measure what a phone's own parts cover.
 *
 * Returns
 * -------
 * Object
 *     `t` at the top and `b` at the bottom, in pixels.
 */
export const safeArea = () => ({ b: probe.offsetHeight || 0, t: probe.offsetWidth || 0 });

/**
 * Tell how high the sheet is.
 *
 * Parameters
 * ----------
 * s : string
 *     `peek`, `half` or `full`.
 *
 * Returns
 * -------
 * number
 *     The height in pixels.
 */
export function sheetHeight(s) {
  const H = app.clientHeight,
    sa = safeArea();
  return s === 'full' ? H - sa.t - 66 : s === 'half' ? Math.round(H * 0.52) : 100 + sa.b;
}

/**
 * Tell how much the timeline takes at the bottom.
 *
 * Returns
 * -------
 * number
 *     Its height and the gaps around it in pixels, 0 when it isn't there. The drawer and the player take its place.
 */
const timelineSpace = () => ($('tline').hidden ? 0 : $('tline').offsetHeight + 16);

/**
 * Measure what the panels cover on each side of the map.
 *
 * Returns
 * -------
 * Object
 *     `l`, `r`, `t` and `b`, in pixels.
 */
export function insets() {
  const sa = safeArea(),
    cn = $('cnote'),
    top = cn.offsetTop + cn.offsetHeight + 12;
  if (S.mobile) {
    const sh = Math.min(S.snap === 'peek' ? sheetHeight('peek') : sheetHeight('half'), app.clientHeight * 0.55),
      o = { l: 8, r: 8, t: Math.max(sa.t + 70, top), b: sh + (S.snap === 'peek' ? 70 : 14) };
    // On a phone the header, tabs and toolbar sit on solid bands, so the map never peeks around them.
    app.style.setProperty('--tb', o.t - 6 + 'px');
    app.style.setProperty('--bb', o.b - 4 + 'px');
    return o;
  }
  if (S.bare) return { l: 10, r: 10, t: 10, b: 10 };
  const minimap = $('mini');
  return {
    l: S.lp ? 292 : 12,
    r: S.rp ? S.rpw + 12 : 12,
    t: Math.max(70, top),
    b: S.cons
      ? Math.min(320, app.clientHeight * 0.4) + 80
      : timelineSpace() + Math.max(70, minimap.hidden ? 0 : minimap.offsetHeight + 84),
  };
}

/**
 * Slide a side panel in or out. It keeps its width while it leaves.
 *
 * Parameters
 * ----------
 * el : HTMLElement
 *     The panel.
 * show : boolean
 *     Whether it should be there.
 * dir : number
 *     The side it comes from: -1 for the left, 1 for the right.
 */
function slidePanel(el, show, dir) {
  const was = !el.hidden && !el._closing;
  if (show === was) return;
  el.getAnimations().forEach(a => a.cancel());
  el._closing = false;
  if (reducedMotion || S.mobile || S.bare) {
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

/** The direction pictures were laid out in for the last frame. */
let drawnKey = null,
  placed = false;

/**
 * Arrange the page to fit its size and what is open.
 *
 * Parameters
 * ----------
 * refit : boolean, optional
 *     Whether to fit the map into what is left.
 */
export function layout(refit) {
  remeasureBoxes();
  movePanels();
  sizePanels();
  showPressed();
  drawTabs();
  fitToolbar();
  if (refit && !busy) {
    putFitView(fit());
    tween(fitView, 220);
  }
  placeSelectionBar();
}

/** Draw the picture again when the page turns from wide to upright or back. Each picture runs the way that suits the page. */
function remeasureBoxes() {
  const key = viewKey();
  if (key === drawnKey) return;
  const first = drawnKey === null;
  drawnKey = key;
  if (first) return;
  render();
}

/** Move the tree and the drawer into the sheet on a phone, and back out on a wider page. */
function movePanels() {
  const was = S.mobile;
  S.mobile = app.clientWidth <= 760;
  app.classList.toggle('m', S.mobile);
  if (S.mobile === was && placed) return;
  placed = true;
  if (S.mobile) {
    $('pLayers').appendChild($('layersBox'));
    $('pCons').appendChild($('drawer'));
  } else {
    $('lpanel').appendChild($('layersBox'));
    app.insertBefore($('drawer'), $('nav'));
    if (S.itab === 'layers' || S.itab === 'cons') S.itab = 'find';
  }
}

/**
 * Tell how wide the tree on the left is.
 *
 * Returns
 * -------
 * number
 *     The width in pixels, 0 when it is closed.
 */
const outlineWidth = () => (!S.mobile && S.lp && !S.bare ? 280 : 0);

/**
 * Tell how much the panel on the right takes.
 *
 * Returns
 * -------
 * number
 *     The width in pixels, 0 when it is closed.
 */
const inspectorSpace = () => (!S.mobile && S.rp && !S.bare ? S.rpw : 0);

/** Give every panel its size, and show or hide it. */
function sizePanels() {
  const css = app.style,
    sheet = S.mobile ? sheetHeight(S.snap) : null;
  S.rpw = inspectorWidth();
  $('rsz')?.setAttribute('aria-valuenow', S.rpw);
  css.setProperty('--lw', `${outlineWidth()}px`);
  css.setProperty('--rw', `${inspectorSpace()}px`);
  css.setProperty('--rwo', `${S.rpw}px`);
  if (S.mobile) css.setProperty('--sh', `${sheet}px`);
  css.setProperty('--cb', `${S.cons && !S.mobile ? 330 : 0}px`);
  $('side').style.height = S.mobile ? `${sheet}px` : '';
  app.classList.toggle('rpfull', !!(S.rpFull && inspectorSpace()));
  app.classList.toggle('bare', S.bare);
  ['peek', 'half', 'full'].forEach(s => app.classList.toggle(`snap-${s}`, S.mobile && S.snap === s));
  slidePanel($('lpanel'), !S.mobile && S.lp, -1);
  slidePanel($('side'), S.mobile || S.rp, 1);
  $('drawer').classList.toggle('closed', !S.mobile && !S.cons);
  $('tline').hidden = !S.tl || S.mobile || S.bare || S.cons || !!S.play;
  css.setProperty('--tl', `${timelineSpace()}px`);
}

/** Show on the buttons what is open and which tool is in use. */
function showPressed() {
  const pressed = { bInsp: S.rp, bLayers: S.lp, bCons: S.cons, bTime: !!S.tl, tSel: S.tool === 'select', tHand: S.tool === 'hand' };
  Object.entries(pressed).forEach(([id, on]) => $(id).setAttribute('aria-pressed', on));
  $('board').dataset.tool = S.tool;
  $('bWheel').setAttribute('aria-checked', S.wheelZoom);
  const phone = document.body.classList.contains('phone');
  $('bPhone').textContent = phone ? 'Exit phone preview' : 'Phone preview';
  $('bPhone').hidden = !phone && innerWidth <= 760;
  $('pcap').hidden = !phone;
}

/** What the toolbar gives up when there is too little room, one after the other: words, width, and tools that have a key as well. */
const LESS = ['tight', 'snug', 'few', 'fewer'];

/** Keep the toolbar clear of the header and the inspector. */
function fitToolbar() {
  const bar = $('tbar');
  bar.style.left = '';
  bar.classList.remove(...LESS);
  if (S.mobile || S.bare) return;
  const page = app.getBoundingClientRect(),
    // From layout values, not from a rect: the header may still be gliding.
    headerEnd = outlineWidth() + 12 + $('nav').querySelector('.bar').offsetWidth,
    room = page.width - inspectorSpace() - headerEnd - 20;
  for (const less of LESS) if (bar.offsetWidth > room) bar.classList.add(less);
  if (bar.getBoundingClientRect().left - page.left < headerEnd + 8) bar.style.left = `${headerEnd + 8 + bar.offsetWidth / 2}px`;
}

/** Set the state this folder keeps in `S`, and measure the phone's own parts. */
export function initFrame() {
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
}
