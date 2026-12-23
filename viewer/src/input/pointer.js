import { reducedMotion } from '../core/dom.js';
import { announce } from '../core/messages.js';
import { S } from '../core/state.js';
import { F } from '../data/index.js';
import { centre } from '../layout/geometry.js';
import { BOX_H, BOX_W } from '../layout/sizes.js';
import { applyView, busy, tween, view } from '../map/camera.js';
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
export let pointers = new Map();

let drag = null;

let pinch = null;

export let moved = 0;

let lastTap = {};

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

let lastUp = { t: 0, x: 0, y: 0, empty: false };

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

/* end of a pinch: open the charged box or go up only now, and only if the ring is full */
function pinchEnd() {
  const c = S.charge,
    u = S.upc;
  S.charge = null;
  S.upc = 0;
  drawEffects();
  if (c && c.p >= 1) enter(c.id);
  else if (u >= 1) up();
}

const onPointerEnd = e => {
  clearTimeout(longPressTimer);
  const wasTwo = pointers.size === 2;
  pointers.delete(e.pointerId);
  if (pointers.size < 2) pinch = null;
  svg.classList.remove('drag');
  if (longPressed) {
    longPressed = false;
    longPressEnd = performance.now();
    drag = null;
    return;
  }
  /* two-finger tap: both fingers down and up quickly without moving → zoom out */
  if (twoFinger && !pointers.size) {
    const t = twoFinger;
    twoFinger = null;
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
  if (quickZoom) {
    const q = quickZoom;
    quickZoom = null;
    if (q.on) {
      drag = null;
      lastUp = { t: 0 };
      return;
    }
  }
  const touch = e.pointerType === 'touch';
  if (
    e.type === 'pointerup' &&
    moved > dragSlop(e) &&
    drag &&
    performance.now() - velocity.t < 60 &&
    Math.hypot(velocity.x, velocity.y) > 0.25 &&
    (touch || S.mobile)
  )
    glide(velocity.x, velocity.y);
  if (e.type === 'pointerup' && moved <= dragSlop(e) && !pointers.size && !panOnly()) {
    let el = document.elementFromPoint(e.clientX, e.clientY)?.closest('.n');
    let id = el ? el.dataset.id : null;
    /* comment boxes: tap the header (or a collapsed block) to collapse or open it */
    const hit = document.elementFromPoint(e.clientX, e.clientY),
      cm = hit && hit.closest('[data-cmt]');
    if (cm && (cm.classList.contains('col') || hit.closest('.cmh,.cmt-t,.cmt-m'))) {
      const c = (graphOf(S.cur)._lay.frames || []).find(f => f.id === cm.dataset.cmt);
      if (c) {
        S.cmt = S.cmt || {};
        const k = S.cur + '#' + c.id,
          cur = S.cmt[k] != null ? S.cmt[k] : !!S.vfar;
        S.cmt[k] = !cur;
        render();
        announce(`${c.title} ${cur ? 'opened' : 'collapsed'}`);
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
    if (!id && touch) id = boxNear(e.clientX, e.clientY, 14);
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
        !boxesIn(
          F.find(x => x.id === S.sel),
          S.cur,
        )?.has(id)
      ) {
        S.sel = null;
        S.drill = false;
      }
      render();
      refresh();
    } else if (S.selNode) {
      S.selNode = null;
      render();
      refresh();
    }
  }
  drag = null;
};

export function initLongPressGuard() {
  /* the click a browser sends after a long-press must not land on the menu it opened */
  document.addEventListener(
    'click',
    e => {
      if (longPressEnd && performance.now() - longPressEnd < 600) {
        longPressEnd = 0;
        e.stopPropagation();
        e.preventDefault();
      }
    },
    true,
  );
}

export function initPointer() {
  svg.addEventListener('pointerdown', e => {
    if (e.button === 2) return;
    stopInertia();
    svg.setPointerCapture(e.pointerId);
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    moved = 0;
    longPressed = false;
    clearTimeout(longPressTimer);
    const touch = e.pointerType === 'touch';
    velocity = { x: 0, y: 0, t: performance.now() };
    /* second tap of a double-tap that then drags = quick zoom */
    if (
      pointers.size === 1 &&
      touch &&
      performance.now() - lastUp.t < 300 &&
      Math.hypot(e.clientX - lastUp.x, e.clientY - lastUp.y) < 30
    ) {
      const r = svg.getBoundingClientRect();
      quickZoom = { y: e.clientY, k: view.k, px: e.clientX - r.left, py: e.clientY - r.top, on: false };
    }
    if (pointers.size === 1 && (e.pointerType !== 'mouse' || S.mobile) && !panOnly() && !quickZoom) {
      const x = e.clientX,
        y = e.clientY;
      longPressTimer = setTimeout(() => {
        if (moved > 6 || pointers.size !== 1) return;
        longPressed = true;
        const el = document.elementFromPoint(x, y)?.closest('.n'),
          a = app.getBoundingClientRect();
        const id = el ? el.dataset.id : boxNear(x, y, 14);
        try {
          navigator.vibrate && navigator.vibrate(12);
        } catch (_) {}
        openBoxMenu(x - a.left, y - a.top, id);
      }, 500);
    }
    if (pointers.size === 1)
      drag = { x: e.clientX, y: e.clientY, vx: view.x, vy: view.y, lx: e.clientX, ly: e.clientY };
    if (pointers.size === 2) {
      clearTimeout(longPressTimer);
      quickZoom = null;
      const [a, b] = [...pointers.values()];
      pinch = { d: Math.hypot(a.x - b.x, a.y - b.y), mx: (a.x + b.x) / 2, my: (a.y + b.y) / 2 };
      twoFinger = { t: performance.now(), m: 0 };
      drag = null;
    }
  });
  svg.addEventListener('pointermove', e => {
    if (!pointers.has(e.pointerId)) {
      const el = e.target.closest && e.target.closest('.n');
      const id = el ? el.dataset.id : null;
      if (id !== S.hover && graphOf(S.cur).layer >= 2) {
        S.hover = id;
        drawCode();
        world.querySelectorAll('.n').forEach(n => n.classList.toggle('kf', n.dataset.id === id));
      }
      return;
    }
    const pv = pointers.get(e.pointerId);
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    const r = svg.getBoundingClientRect();
    if (pinch && pointers.size === 2) {
      const [a, b] = [...pointers.values()],
        dd = Math.hypot(a.x - b.x, a.y - b.y),
        mx = (a.x + b.x) / 2,
        my = (a.y + b.y) / 2;
      if (twoFinger) twoFinger.m += Math.hypot(e.clientX - pv.x, e.clientY - pv.y);
      if (!busy) {
        view.x += mx - pinch.mx;
        view.y += my - pinch.my;
        applyView();
      }
      zoomAt(mx - r.left, my - r.top, Math.pow(dd / pinch.d, 0.6), 'touch');
      pinch = { d: dd, mx, my };
      moved = 9;
      return;
    }
    if (quickZoom) {
      const dy = e.clientY - quickZoom.y;
      if (Math.abs(dy) > dragSlop(e)) quickZoom.on = true;
      if (quickZoom.on) {
        clearTimeout(longPressTimer);
        moved = 9;
        const k = quickZoom.k * Math.exp(dy * 0.005);
        zoomAt(quickZoom.px, quickZoom.py, k / view.k);
      }
      return;
    }
    if (drag && !busy) {
      const dx = e.clientX - drag.x,
        dy = e.clientY - drag.y;
      moved = Math.max(moved, Math.abs(dx) + Math.abs(dy));
      if (moved > dragSlop(e)) {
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
    }
  });
  svg.addEventListener('pointerup', onPointerEnd);
  svg.addEventListener('pointercancel', onPointerEnd);
  svg.addEventListener('pointerleave', () => {
    if (S.hover) {
      S.hover = null;
      drawCode();
      world.querySelectorAll('.n.kf').forEach(n => n.classList.remove('kf'));
    }
  });
  svg.addEventListener('contextmenu', e => {
    e.preventDefault();
    const el = e.target.closest('.n'),
      a = app.getBoundingClientRect();
    openBoxMenu(e.clientX - a.left, e.clientY - a.top, el ? el.dataset.id : null);
  });
  svg.addEventListener('dblclick', e => e.preventDefault());
}
