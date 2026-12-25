/** The small map in the corner. */

import { $, reducedMotion } from '../core/dom.js';
import { S } from '../core/state.js';
import { LAYERS } from '../data/index.js';
import { stopInertia } from '../input/pointer.js';
import { centre } from '../layout/geometry.js';
import { BOX_H, BOX_W } from '../layout/sizes.js';
import { applyView, clampZoom, putView, tween, view } from '../map/camera.js';
import { svg } from '../map/surface.js';
import { findingsAt, findingsBeneath, severityOf } from '../model/findings.js';
import { graphOf, kids } from '../model/graph.js';
import { insets } from './frame.js';

/** Its width, and the most and least height, in pixels. */
const MINIMAP = { W: 232, Hmax: 156, Hmin: 80 };

/**
 * Measure the part of the map no panel covers.
 *
 * Returns
 * -------
 * Object
 *     `x`, `y`, `w` and `h`, in pixels.
 */
function openArea() {
  const W = svg.clientWidth || 600,
    H = svg.clientHeight || 400,
    i = insets();
  const l = Math.min(i.l, W * 0.6),
    r = Math.min(i.r, W * 0.6),
    t = Math.min(i.t, H * 0.5),
    b = Math.min(i.b, H * 0.5);
  return { x: l, y: t, w: Math.max(80, W - l - r), h: Math.max(80, H - t - b) };
}

/**
 * Find the rectangle around a picture.
 *
 * Parameters
 * ----------
 * gr : Object
 *     The picture.
 *
 * Returns
 * -------
 * Object
 *     `l`, `r`, `t` and `b`, in map units.
 */
function minimapBounds(gr) {
  let l = 1e9,
    t = 1e9,
    r = -1e9,
    b = -1e9;
  for (const n of gr.nodes) {
    const p = centre(n);
    l = Math.min(l, p.x - BOX_W / 2);
    r = Math.max(r, p.x + BOX_W / 2);
    t = Math.min(t, p.y - BOX_H / 2);
    b = Math.max(b, p.y + BOX_H / 2);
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
    r = BOX_W;
    b = BOX_H;
  }
  const pd = 30;
  return { l: l - pd, t: t - pd - 20, r: r + pd, b: b + pd };
}

/** Draw the current picture small, with the boxes that have findings in their colour. */
export function drawMinimap() {
  const el = $('mini');
  if (!el) return;
  const gr = graphOf(S.cur),
    bx = minimapBounds(gr),
    w = bx.r - bx.l,
    h = bx.b - bx.t;
  const H = Math.round(Math.max(MINIMAP.Hmin, Math.min(MINIMAP.Hmax, (h * MINIMAP.W) / w))),
    s = Math.min(MINIMAP.W / w, H / h),
    ox = (MINIMAP.W - w * s) / 2,
    oy = (H - h * s) / 2;
  S._mm = { l: bx.l, t: bx.t, s, ox, oy, W: MINIMAP.W, H };
  const X = x => (ox + (x - bx.l) * s).toFixed(1),
    Y = y => (oy + (y - bx.t) * s).toFixed(1);
  const hide = S._hide || new Set();
  let o = `<svg viewBox="0 0 ${MINIMAP.W} ${H}" width="${MINIMAP.W}" height="${H}" aria-hidden="true">`;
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
      const p = centre(n),
        d = findingsAt(S.cur, n.id),
        r = kids(n).length ? findingsBeneath(n) : { high: 0, med: 0 };
      const sv = r.high || d.some(f => severityOf(f).s === 'high') ? ' hi' : r.med || d.length ? ' md' : '';
      return `<rect class="mmn${sv}${n.id === S.selNode ? ' on' : ''}"  x="${X(p.x - BOX_W / 2)}" y="${Y(p.y - BOX_H / 2)}" width="${(BOX_W * s).toFixed(1)}" height="${(BOX_H * s).toFixed(1)}" rx="1.5"/>`;
    })
    .join('');
  o += `<rect class="mmv" id="mmv" x="0" y="0" width="0" height="0" rx="3"/></svg>`;
  el.innerHTML = o;
  el.style.height = H + 'px';
  el.setAttribute(
    'aria-label',
    `Minimap of the ${gr.name ?? LAYERS[gr.layer]} layer. Click to jump, drag the bright window to move, arrow keys pan.`,
  );
  moveMinimapWindow();
}

/** Move the window that shows what is on screen. */
export function moveMinimapWindow() {
  const r = $('mmv'),
    m = S._mm;
  if (!r || !m) return;
  const A = openArea();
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

/**
 * Move the map to a point of the minimap.
 *
 * Parameters
 * ----------
 * mx : number
 *     The point's x on the minimap.
 * my : number
 *     Its y.
 * ms : number, optional
 *     How long to take. By default, no time.
 */
function centreOnMinimap(mx, my, ms) {
  if (!S._mm) return;
  const to = viewCentredOn(mx, my, view.k);
  if (ms && !reducedMotion) tween(to, ms);
  else {
    putView(to);
    applyView();
  }
}

/** Listen to the pointer, the wheel and the keyboard on the minimap. */
export function initMinimap() {
  const mini = $('mini');
  dragMinimap(mini);
  mini.addEventListener('wheel', zoomFromMinimap, { passive: false });
  mini.addEventListener('keydown', panFromMinimap);
}

/**
 * Find where on the minimap a pointer is.
 *
 * Parameters
 * ----------
 * ev : PointerEvent
 *     The event.
 *
 * Returns
 * -------
 * Object
 *     `x` and `y`.
 */
function pointOnMinimap(ev) {
  const r = $('mini').getBoundingClientRect();
  return { x: ev.clientX - r.left, y: ev.clientY - r.top };
}

/**
 * Move the map by dragging the window, or jump to where the minimap is clicked.
 *
 * Parameters
 * ----------
 * mini : HTMLElement
 *     The minimap.
 */
function dragMinimap(mini) {
  let drag = null;
  mini.addEventListener('pointerdown', ev => {
    if (ev.button !== 0 || !S._mm) return;
    ev.preventDefault();
    stopInertia();
    const p = pointOnMinimap(ev),
      w = S._mmv || { x: 0, y: 0, w: 0, h: 0 },
      within = p.x >= w.x && p.x <= w.x + w.w && p.y >= w.y && p.y <= w.y + w.h,
      onWindow = within && !mini.classList.contains('mmall');
    drag = {
      id: ev.pointerId,
      moved: false,
      startX: p.x,
      startY: p.y,
      // Dragging the window keeps the spot that was grabbed under the pointer.
      dx: onWindow ? p.x - (w.x + w.w / 2) : 0,
      dy: onWindow ? p.y - (w.y + w.h / 2) : 0,
    };
    mini.setPointerCapture(ev.pointerId);
    mini.classList.add('mmdrag');
    if (!onWindow) centreOnMinimap(p.x, p.y, 180);
  });
  mini.addEventListener('pointermove', ev => {
    if (!drag || ev.pointerId !== drag.id) return;
    const p = pointOnMinimap(ev);
    if (!drag.moved && Math.hypot(p.x - drag.startX, p.y - drag.startY) < 2) return;
    drag.moved = true;
    centreOnMinimap(p.x - drag.dx, p.y - drag.dy);
  });
  const end = () => {
    if (!drag) return;
    drag = null;
    mini.classList.remove('mmdrag');
  };
  mini.addEventListener('pointerup', end);
  mini.addEventListener('pointercancel', end);
}

/**
 * Work out the view with a point of the minimap in the middle.
 *
 * Parameters
 * ----------
 * mx : number
 *     The point's x on the minimap.
 * my : number
 *     Its y.
 * k : number
 *     The zoom.
 *
 * Returns
 * -------
 * Object
 *     The view.
 */
function viewCentredOn(mx, my, k) {
  const m = S._mm,
    area = openArea(),
    x = m.l + (mx - m.ox) / m.s,
    y = m.t + (my - m.oy) / m.s;
  return { k, x: area.x + area.w / 2 - x * k, y: area.y + area.h / 2 - y * k };
}

/**
 * Zoom around the point under the pointer.
 *
 * Parameters
 * ----------
 * ev : WheelEvent
 *     The event.
 */
function zoomFromMinimap(ev) {
  if (!S._mm) return;
  ev.preventDefault();
  const p = pointOnMinimap(ev),
    k = clampZoom(view.k * Math.exp(-ev.deltaY * 0.0022));
  putView(viewCentredOn(p.x, p.y, k));
  applyView();
}

/** How far each arrow key moves the map. */
const PAN_KEYS = { ArrowLeft: [40, 0], ArrowRight: [-40, 0], ArrowUp: [0, 40], ArrowDown: [0, -40] };

/**
 * Move the map with the arrow keys, four times as far with Shift.
 *
 * Parameters
 * ----------
 * ev : KeyboardEvent
 *     The key.
 */
function panFromMinimap(ev) {
  const step = PAN_KEYS[ev.key];
  if (!step) return;
  ev.preventDefault();
  ev.stopPropagation();
  const times = ev.shiftKey ? 4 : 1;
  putView({ ...view, x: view.x + step[0] * times, y: view.y + step[1] * times });
  applyView();
}
