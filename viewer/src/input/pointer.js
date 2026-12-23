/**
 * The mouse, pen and fingers on the map.
 *
 * Notes
 * -----
 * One finger drags the map, and a flick keeps it going. Two fingers zoom and move it at once, and a tap with two zooms
 * out. A tap selects, with some room around small boxes. A double tap opens a box, or zooms in on empty ground, and a
 * drag after the second tap zooms with one finger. A long press opens the menu.
 */

import { reducedMotion } from '../core/dom.js';
import { announce } from '../core/messages.js';
import { S } from '../core/state.js';
import { F } from '../data/index.js';
import { centre } from '../layout/geometry.js';
import { BOX_H, BOX_W } from '../layout/sizes.js';
import { applyView, busy, scaledAbout, tween, view } from '../map/camera.js';
import { drawEffects } from '../map/effects.js';
import { enter, up, zoomAt } from '../map/navigate.js';
import { render } from '../map/render.js';
import { svg, world } from '../map/surface.js';
import { boxesIn } from '../model/findings.js';
import { graphOf } from '../model/graph.js';
import { drawCode } from '../panels/code.js';
import { app } from '../shell/frame.js';
import { refresh } from '../shell/header.js';
import { openBoxMenu } from '../shell/menus.js';

/** Where each finger or button that is down is, by its pointer's id. */
export const pointers = new Map();

/** Where a drag began, or null. */
let drag = null;

/** The two fingers as they last were, or null. */
let pinch = null;

/** How far the pointer has gone since it came down. */
export let moved = 0;

/** The box of the last tap. */
let lastTap = null;

/** Opens the menu when a finger stays down. */
let longPressTimer = null;

/** Whether it has, so that lifting the finger does nothing more. */
let longPressed = false;

/** When that finger was lifted. */
let longPressEnd = 0;

/** Moves the map after a flick. */
let glideFrame = 0;

/** How fast the drag is going, in pixels a millisecond, smoothed. */
let velocity = { x: 0, y: 0, t: 0 };

/** A second tap that is still down and may become a zoom with one finger, or null. */
let quickZoom = null;

/** When two fingers came down and how far they have gone, to tell a tap from a pinch. */
let twoFinger = null;

/** When and where the last tap ended. */
let lastUp = { t: 0 };

/**
 * Set the drag. An imported name can't be assigned to, so the other files set it here.
 *
 * Parameters
 * ----------
 * v : Object|null
 *     The drag.
 *
 * Returns
 * -------
 * Object|null
 *     The same.
 */
export function putDrag(v) {
  return (drag = v);
}

/**
 * Tell whether every drag moves the map and no click selects.
 *
 * Returns
 * -------
 * boolean
 *     Whether the hand is in use.
 */
const panOnly = () => S.tool === 'hand' || S.space;

/** Stop the map where it is. */
export const stopInertia = () => {
  cancelAnimationFrame(glideFrame);
  glideFrame = 0;
};

/**
 * Keep the map going after a flick, slower and slower.
 *
 * Parameters
 * ----------
 * vx : number
 *     Its speed to the right, in pixels a millisecond.
 * vy : number
 *     Its speed down.
 */
function glide(vx, vy) {
  stopInertia();
  if (reducedMotion) return;
  let last = performance.now();
  const step = t => {
    const dt = Math.min(40, t - last);
    last = t;
    const f = Math.pow(0.92, dt / 16);
    vx *= f;
    vy *= f;
    view.x += vx * dt;
    view.y += vy * dt;
    applyView();
    if (Math.hypot(vx, vy) > 0.02) glideFrame = requestAnimationFrame(step);
    else glideFrame = 0;
  };
  glideFrame = requestAnimationFrame(step);
}

/**
 * Find the box nearest to a tap, so that small boxes are easy to hit.
 *
 * Parameters
 * ----------
 * cx : number
 *     The tap's x in the window.
 * cy : number
 *     Its y.
 * margin : number
 *     How far outside a box still counts, in pixels.
 *
 * Returns
 * -------
 * string|null
 *     The box's id, or null when none is close.
 */
function boxNear(cx, cy, margin) {
  const r = svg.getBoundingClientRect(),
    x = cx - r.left,
    y = cy - r.top;
  let best = null,
    bd = 1e9;
  for (const n of graphOf(S.cur).nodes) {
    const p = centre(n),
      sx = view.x + p.x * view.k,
      sy = view.y + p.y * view.k,
      hw = (BOX_W / 2) * view.k + margin,
      hh = (BOX_H / 2) * view.k + margin;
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

/**
 * Tell how far a pointer may go and still be a click.
 *
 * Parameters
 * ----------
 * e : PointerEvent
 *     The event.
 *
 * Returns
 * -------
 * number
 *     8 pixels for a finger, 4 for anything else.
 */
const dragSlop = e => (e.pointerType === 'touch' ? 8 : 4);

/** Change layer when the fingers lift, if the pinch went far enough. */
function finishPinch() {
  const { charge, upc } = S;
  S.charge = null;
  S.upc = 0;
  drawEffects();
  if (charge?.p >= 1) enter(charge.id);
  else if (upc >= 1) up();
}

/**
 * Start whatever this may become: a drag, a long press, a zoom with one finger, or a pinch.
 *
 * Parameters
 * ----------
 * e : PointerEvent
 *     The event.
 */
function onPointerDown(e) {
  if (e.button === 2) return;
  stopInertia();
  svg.setPointerCapture(e.pointerId);
  pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
  moved = 0;
  longPressed = false;
  clearTimeout(longPressTimer);
  velocity = { x: 0, y: 0, t: performance.now() };
  if (pointers.size === 1) {
    if (e.pointerType === 'touch' && nearLastTap(e, 300)) {
      const [px, py] = onMap(e);
      quickZoom = { y: e.clientY, k: view.k, px, py, on: false };
    }
    if ((e.pointerType !== 'mouse' || S.mobile) && !panOnly() && !quickZoom)
      longPressTimer = setTimeout(() => onLongPress(e.clientX, e.clientY), 500);
    drag = { x: e.clientX, y: e.clientY, vx: view.x, vy: view.y, lx: e.clientX, ly: e.clientY };
  }
  if (pointers.size === 2) {
    clearTimeout(longPressTimer);
    quickZoom = null;
    pinch = fingers();
    twoFinger = { t: performance.now(), m: 0 };
    drag = null;
  }
}

/**
 * Find where on the map's area a pointer is.
 *
 * Parameters
 * ----------
 * e : PointerEvent
 *     The event.
 *
 * Returns
 * -------
 * Array<number>
 *     Its x and y.
 */
const onMap = e => {
  const { left, top } = svg.getBoundingClientRect();
  return [e.clientX - left, e.clientY - top];
};

/**
 * Tell whether this follows the last tap, in time and place.
 *
 * Parameters
 * ----------
 * e : PointerEvent
 *     The event.
 * ms : number
 *     How long ago that may be.
 *
 * Returns
 * -------
 * boolean
 *     Whether it does.
 */
const nearLastTap = (e, ms) =>
  performance.now() - lastUp.t < ms && Math.hypot(e.clientX - lastUp.x, e.clientY - lastUp.y) < 30;

/**
 * Describe the two fingers that are down.
 *
 * Returns
 * -------
 * Object
 *     `d`, how far apart they are, and `mx` and `my`, the middle.
 */
function fingers() {
  const [a, b] = [...pointers.values()];
  return { d: Math.hypot(a.x - b.x, a.y - b.y), mx: (a.x + b.x) / 2, my: (a.y + b.y) / 2 };
}

/**
 * Open the menu where a finger has stayed down.
 *
 * Parameters
 * ----------
 * x : number
 *     The finger's x in the window.
 * y : number
 *     Its y.
 */
function onLongPress(x, y) {
  if (moved > 6 || pointers.size !== 1) return;
  longPressed = true;
  const id = document.elementFromPoint(x, y)?.closest('.n')?.dataset.id ?? boxNear(x, y, 14),
    { left, top } = app.getBoundingClientRect();
  try {
    navigator.vibrate?.(12);
  } catch {}
  openBoxMenu(x - left, y - top, id);
}

/**
 * Follow a pointer: hover, pinch, zoom or drag.
 *
 * Parameters
 * ----------
 * e : PointerEvent
 *     The event.
 */
function onPointerMove(e) {
  if (!pointers.has(e.pointerId)) return onHover(e.target.closest?.('.n')?.dataset.id ?? null);
  const before = pointers.get(e.pointerId);
  pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
  if (pinch && pointers.size === 2) movePinch(e, before);
  else if (quickZoom) moveQuickZoom(e);
  else if (drag && !busy) moveDrag(e);
}

/**
 * Light the code of the box under the pointer, on a picture that has code.
 *
 * Parameters
 * ----------
 * id : string|null
 *     The box's id.
 */
function onHover(id) {
  if (id === S.hover || graphOf(S.cur).layer < 2) return;
  S.hover = id;
  drawCode();
  world.querySelectorAll('.n').forEach(n => n.classList.toggle('kf', n.dataset.id === id));
}

/**
 * Move and zoom the map with two fingers.
 *
 * Parameters
 * ----------
 * e : PointerEvent
 *     The event of the finger that moved.
 * before : Object
 *     Where that finger was.
 */
function movePinch(e, before) {
  const now = fingers(),
    { left, top } = svg.getBoundingClientRect();
  if (twoFinger) twoFinger.m += Math.hypot(e.clientX - before.x, e.clientY - before.y);
  if (!busy) {
    view.x += now.mx - pinch.mx;
    view.y += now.my - pinch.my;
    applyView();
  }
  zoomAt(now.mx - left, now.my - top, Math.pow(now.d / pinch.d, 0.6), 'touch');
  pinch = now;
  moved = 9;
}

/**
 * Zoom with one finger, down to go in and up to go out.
 *
 * Parameters
 * ----------
 * e : PointerEvent
 *     The event.
 */
function moveQuickZoom(e) {
  const dy = e.clientY - quickZoom.y;
  if (Math.abs(dy) > dragSlop(e)) quickZoom.on = true;
  if (!quickZoom.on) return;
  clearTimeout(longPressTimer);
  moved = 9;
  zoomAt(quickZoom.px, quickZoom.py, (quickZoom.k * Math.exp(dy * 0.005)) / view.k);
}

/**
 * Move the map with the pointer.
 *
 * Parameters
 * ----------
 * e : PointerEvent
 *     The event.
 */
function moveDrag(e) {
  const dx = e.clientX - drag.x,
    dy = e.clientY - drag.y;
  moved = Math.max(moved, Math.abs(dx) + Math.abs(dy));
  if (moved <= dragSlop(e)) return;
  clearTimeout(longPressTimer);
  svg.classList.add('drag');
  view.x = drag.vx + dx;
  view.y = drag.vy + dy;
  applyView();
  const now = performance.now(),
    dt = Math.max(1, now - velocity.t),
    ax = (e.clientX - drag.lx) / dt,
    ay = (e.clientY - drag.ly) / dt;
  velocity = { x: velocity.x * 0.6 + ax * 0.4, y: velocity.y * 0.6 + ay * 0.4, t: now };
  drag.lx = e.clientX;
  drag.ly = e.clientY;
}

/**
 * Finish what a pointer was doing.
 *
 * Parameters
 * ----------
 * e : PointerEvent
 *     The event, `pointerup` or `pointercancel`.
 */
function onPointerEnd(e) {
  const lifted = e.type === 'pointerup',
    wasTwo = pointers.size === 2,
    still = moved <= dragSlop(e);
  clearTimeout(longPressTimer);
  pointers.delete(e.pointerId);
  if (pointers.size < 2) pinch = null;
  svg.classList.remove('drag');
  if (longPressed) {
    longPressed = false;
    longPressEnd = performance.now();
  } else if (twoFinger && !pointers.size) {
    endTwoFinger(e, lifted);
  } else if (wasTwo) {
    finishPinch();
  } else if (quickZoom?.on) {
    quickZoom = null;
    lastUp = { t: 0 };
  } else {
    quickZoom = null;
    if (lifted && !still && drag && flicked(e)) glide(velocity.x, velocity.y);
    if (lifted && still && !pointers.size && !panOnly()) onTap(e);
  }
  drag = null;
}

/**
 * Tell whether a drag ended with a flick.
 *
 * Parameters
 * ----------
 * e : PointerEvent
 *     The event.
 *
 * Returns
 * -------
 * boolean
 *     Whether it did. A mouse on a wide screen never flicks.
 */
const flicked = e =>
  performance.now() - velocity.t < 60 &&
  Math.hypot(velocity.x, velocity.y) > 0.25 &&
  (e.pointerType === 'touch' || S.mobile);

/**
 * Finish a pinch, or zoom out when it was only a tap.
 *
 * Parameters
 * ----------
 * e : PointerEvent
 *     The event of the last finger.
 * lifted : boolean
 *     Whether it was lifted, and not taken away by the system.
 */
function endTwoFinger(e, lifted) {
  const { t, m } = twoFinger;
  twoFinger = null;
  moved = 0;
  finishPinch();
  if (lifted && performance.now() - t < 300 && m < 14) tween(scaledAbout(view.k / 1.6, ...onMap(e)), 200);
}

/**
 * Do what a click or tap asks for: fold a group, open a box, zoom in, or select.
 *
 * Parameters
 * ----------
 * e : PointerEvent
 *     The event.
 */
function onTap(e) {
  const hit = document.elementFromPoint(e.clientX, e.clientY),
    group = hit?.closest('[data-cmt]'),
    way = hit?.closest('.drill[data-enter]');
  if (group && (group.classList.contains('col') || hit.closest('.cmh,.cmt-t,.cmt-m')))
    return toggleGroup(group.dataset.cmt);
  if (way && moved < 6) return enter(way.dataset.enter);

  const id = hit?.closest('.n')?.dataset.id ?? (e.pointerType === 'touch' ? boxNear(e.clientX, e.clientY, 14) : null),
    double = nearLastTap(e, 320);
  if (id && double && lastTap === id) {
    lastTap = null;
    lastUp = { t: 0 };
    return enter(id);
  }
  if (!id && double && lastUp.empty) {
    lastUp = { t: 0 };
    return tween(scaledAbout(view.k * (S.mobile ? 1.5 : 1.8), ...onMap(e)), 200);
  }
  lastTap = id;
  lastUp = { t: performance.now(), x: e.clientX, y: e.clientY, empty: !id };
  selectBox(id);
}

/**
 * Open or close a group of boxes.
 *
 * Parameters
 * ----------
 * id : string
 *     The group's id.
 */
function toggleGroup(id) {
  const group = graphOf(S.cur)._lay.frames.find(f => f.id === id);
  if (!group) return;
  const key = `${S.cur}#${id}`,
    collapsed = S.cmt?.[key] ?? !!S.vfar;
  S.cmt = { ...S.cmt, [key]: !collapsed };
  render();
  announce(`${group.title} ${collapsed ? 'opened' : 'collapsed'}`);
}

/**
 * Select a box, or nothing.
 *
 * Parameters
 * ----------
 * id : string|null
 *     The box's id.
 *
 * Notes
 * -----
 * A finding that doesn't touch the box is let go, so that the panel shows the box.
 */
function selectBox(id) {
  if (!id && !S.selNode) return;
  S.selNode = id;
  if (id) {
    S.focus = id;
    const finding = F.find(f => f.id === S.sel);
    if (finding && !boxesIn(finding, S.cur)?.has(id)) {
      S.sel = null;
      S.drill = false;
    }
  }
  render();
  refresh();
}

/** Swallow the click that a browser sends after a long press. It would press the menu that just opened. */
export function initLongPressGuard() {
  document.addEventListener(
    'click',
    e => {
      if (!longPressEnd || performance.now() - longPressEnd >= 600) return;
      longPressEnd = 0;
      e.stopPropagation();
      e.preventDefault();
    },
    true,
  );
}

/** Listen to the pointer on the map. */
export function initPointer() {
  svg.addEventListener('pointerdown', onPointerDown);
  svg.addEventListener('pointermove', onPointerMove);
  svg.addEventListener('pointerup', onPointerEnd);
  svg.addEventListener('pointercancel', onPointerEnd);
  svg.addEventListener('pointerleave', () => {
    if (!S.hover) return;
    S.hover = null;
    drawCode();
    world.querySelectorAll('.n.kf').forEach(n => n.classList.remove('kf'));
  });
  svg.addEventListener('contextmenu', e => {
    e.preventDefault();
    const { left, top } = app.getBoundingClientRect();
    openBoxMenu(e.clientX - left, e.clientY - top, e.target.closest('.n')?.dataset.id ?? null);
  });
  svg.addEventListener('dblclick', e => e.preventDefault());
}
