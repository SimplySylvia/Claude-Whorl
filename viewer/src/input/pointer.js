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

/* map pointer + keyboard */
export const pointers = new Map();

let drag = null;

let pinch = null;

export let moved = 0;

let lastTap = null;

let longPressTimer = null;

let longPressed = false;

let longPressEnd = 0;

/* Touch model (researched against Figma, tldraw and Mapbox; see the spec's "Touch" section):
   one finger drags to pan with momentum · pinch zooms and pans together · tap selects (with a coarse hit margin) ·
   double-tap a box goes down a layer, double-tap empty space zooms in · double-tap-and-drag zooms one-handed ·
   two-finger tap zooms out · long-press opens the menu. A touch must move 8 px before it counts as a drag (mouse: 4 px). */
let glideFrame = 0;

let velocity = { x: 0, y: 0, t: 0 };

let quickZoom = null;

let twoFinger = null;

let lastUp = { t: 0 };

/** An imported name can't be assigned to, so other files set it here. */
export function putDrag(v) {
  return (drag = v);
}

const panOnly = () => S.tool === 'hand' || S.space;

export const stopInertia = () => {
  cancelAnimationFrame(glideFrame);
  glideFrame = 0;
};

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

/* nearest box within a coarse margin of a tap, so small boxes at low zoom are still easy to hit */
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

const dragSlop = e => (e.pointerType === 'touch' ? 8 : 4);

function finishPinch() {
  const { charge, upc } = S;
  S.charge = null;
  S.upc = 0;
  drawEffects();
  if (charge?.p >= 1) enter(charge.id);
  else if (upc >= 1) up();
}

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

const onMap = e => {
  const { left, top } = svg.getBoundingClientRect();
  return [e.clientX - left, e.clientY - top];
};

const nearLastTap = (e, ms) =>
  performance.now() - lastUp.t < ms && Math.hypot(e.clientX - lastUp.x, e.clientY - lastUp.y) < 30;

function fingers() {
  const [a, b] = [...pointers.values()];
  return { d: Math.hypot(a.x - b.x, a.y - b.y), mx: (a.x + b.x) / 2, my: (a.y + b.y) / 2 };
}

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

function onPointerMove(e) {
  if (!pointers.has(e.pointerId)) return onHover(e.target.closest?.('.n')?.dataset.id ?? null);
  const before = pointers.get(e.pointerId);
  pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
  if (pinch && pointers.size === 2) movePinch(e, before);
  else if (quickZoom) moveQuickZoom(e);
  else if (drag && !busy) moveDrag(e);
}

function onHover(id) {
  if (id === S.hover || graphOf(S.cur).layer < 2) return;
  S.hover = id;
  drawCode();
  world.querySelectorAll('.n').forEach(n => n.classList.toggle('kf', n.dataset.id === id));
}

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

function moveQuickZoom(e) {
  const dy = e.clientY - quickZoom.y;
  if (Math.abs(dy) > dragSlop(e)) quickZoom.on = true;
  if (!quickZoom.on) return;
  clearTimeout(longPressTimer);
  moved = 9;
  zoomAt(quickZoom.px, quickZoom.py, (quickZoom.k * Math.exp(dy * 0.005)) / view.k);
}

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

const flicked = e =>
  performance.now() - velocity.t < 60 &&
  Math.hypot(velocity.x, velocity.y) > 0.25 &&
  (e.pointerType === 'touch' || S.mobile);

function endTwoFinger(e, lifted) {
  const { t, m } = twoFinger;
  twoFinger = null;
  moved = 0;
  finishPinch();
  if (lifted && performance.now() - t < 300 && m < 14) tween(scaledAbout(view.k / 1.6, ...onMap(e)), 200);
}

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

function toggleGroup(id) {
  const group = graphOf(S.cur)._lay.frames.find(f => f.id === id);
  if (!group) return;
  const key = `${S.cur}#${id}`,
    collapsed = S.cmt?.[key] ?? !!S.vfar;
  S.cmt = { ...S.cmt, [key]: !collapsed };
  render();
  announce(`${group.title} ${collapsed ? 'opened' : 'collapsed'}`);
}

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
