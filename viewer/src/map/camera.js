import { $, reducedMotion } from '../core/dom.js';
import { S } from '../core/state.js';
import { F } from '../data/index.js';
import { centre } from '../layout/geometry.js';
import { BOX_H, BOX_W } from '../layout/sizes.js';
import { boxesIn, findingsAt, findingsBeneath, isOpen } from '../model/findings.js';
import { graphOf, kids } from '../model/graph.js';
import { insets } from '../shell/frame.js';
import { moveMinimapWindow } from '../shell/minimap.js';
import { cameraMoved } from '../shell/zoom.js';
import { render } from './render.js';
import { fx, svg, world } from './surface.js';

export let view = { k: 1, x: 0, y: 0 };

export let fitView = { k: 1, x: 0, y: 0 };

export let busy = false;

export let zoomQuietUntil = 0;

/* v4.25: the detail level (far at 72%, very far at 25%) only changes with hysteresis, and is frozen at the target level while a camera tween runs,
   so a zoom or layer change re-renders at most once instead of popping in, out and in again */
export let detailLock = null;

/** An imported name can't be assigned to, so other files set it here. */
export function putView(v) {
  return (view = v);
}

/** An imported name can't be assigned to, so other files set it here. */
export function putFitView(v) {
  return (fitView = v);
}

export function holdDetail(k) {
  detailLock = k;
}

export function releaseDetail() {
  detailLock = null;
}

export function quietZoom(ms) {
  zoomQuietUntil = performance.now() + ms;
}

export function applyView() {
  const kk = detailLock != null ? detailLock : view.k,
    far = S.far ? kk < 0.75 : kk < 0.7;
  {
    const bd = $('board');
    if (bd) {
      let st = 24 * view.k;
      while (st < 14) st *= 2;
      while (st > 56) st /= 2;
      const M = st * 4,
        md = (v, m) => ((v % m) + m) % m;
      bd.style.setProperty('--gs', st.toFixed(2) + 'px');
      bd.style.setProperty('--gm', M.toFixed(2) + 'px');
      bd.style.setProperty('--gx', md(view.x, M).toFixed(1) + 'px');
      bd.style.setProperty('--gy', md(view.y, M).toFixed(1) + 'px');
    }
  }
  svg.classList.toggle('vvfar', view.k < 0.16);
  svg.style.setProperty('--fz', Math.min(26, 13 / view.k).toFixed(1) + 'px');
  svg.style.setProperty('--fzc', (15 / view.k).toFixed(1) + 'px');
  svg.style.setProperty('--fzm', (12 / view.k).toFixed(1) + 'px');
  const vfar = S.vfar ? kk < 0.27 : kk < 0.23;
  if (far !== !!S.far || vfar !== !!S.vfar) {
    S.far = far;
    S.vfar = vfar;
    svg.classList.toggle('far', far);
    if (world.innerHTML) render();
  }
  const T = `translate(${view.x} ${view.y}) scale(${view.k})`;
  world.setAttribute('transform', T);
  fx.setAttribute('transform', T);
  {
    const xo = svg.querySelector('g.xold');
    if (xo) xo.setAttribute('transform', T);
  }
  cameraMoved();
  moveMinimapWindow();
}

export function fit() {
  const gr = graphOf(S.cur),
    ins = insets(),
    W = Math.max(120, (svg.clientWidth || 600) - ins.l - ins.r),
    H = Math.max(120, (svg.clientHeight || 400) - ins.t - ins.b),
    xs = gr.nodes.map(n => centre(n).x - BOX_W / 2),
    ys = gr.nodes.map(n => centre(n).y - BOX_H / 2);
  const FRs = (gr._lay && gr._lay.frames) || [];
  const E = gr._lay && gr._lay.ext;
  const x0 = Math.min(...xs, ...FRs.map(f => f.l), E ? E.l : Infinity) - 30,
    x1 = Math.max(...xs.map(x => x + BOX_W), ...FRs.map(f => f.r), E ? E.r : -Infinity) + 30,
    y0 = Math.min(...ys, ...FRs.map(f => f.t), E ? E.t : Infinity) - 50,
    y1 = Math.max(...ys.map(y => y + BOX_H), ...FRs.map(f => f.b), E ? E.b : -Infinity) + 30;
  let k = Math.min(W / (x1 - x0), H / (y1 - y0), 1.25),
    cx = (x0 + x1) / 2,
    cy = (y0 + y1) / 2;
  /* phone: never fit below a readable size; centre on what matters instead (selection, then the worst finding here) */
  /* desktop never fits below .33, where far-zoom titles (26 px) would drop under 8.5 px on screen */
  if (S.mobile) {
    k = Math.max(0.28, Math.min(1, W / (x1 - x0)));
  } else k = Math.max(0.33, k);
  if ((x1 - x0) * k > W + 1 || (y1 - y0) * k > H + 1) {
    const sel = gr.nodes.find(n => n.id === S.selNode);
    let ns = sel ? [sel] : [];
    if (!ns.length && S.sel) {
      const w = boxesIn(
        F.find(f => f.id === S.sel),
        S.cur,
      );
      if (w) ns = gr.nodes.filter(n => w.has(n.id));
    }
    if (!ns.length) {
      const hot = gr.nodes.filter(
        n =>
          findingsAt(S.cur, n.id).some(isOpen) ||
          (kids(n).length && (findingsBeneath(n).high || findingsBeneath(n).med)),
      );
      ns = hot.length ? hot : gr.nodes;
    }
    const nx = ns.map(n => centre(n).x),
      ny = ns.map(n => centre(n).y);
    cx = Math.max(x0 + W / k / 2, Math.min(x1 - W / k / 2, (Math.min(...nx) + Math.max(...nx)) / 2));
    cy = Math.max(y0 + H / k / 2, Math.min(y1 - H / k / 2, (Math.min(...ny) + Math.max(...ny)) / 2));
    if ((y1 - y0) * k < H) cy = (y0 + y1) / 2;
    if ((x1 - x0) * k < W) cx = (x0 + x1) / 2;
  }
  return { k, x: ins.l + W / 2 - cx * k, y: ins.t + H / 2 - cy * k };
}

export function tween(to, ms, done, lock, hold) {
  if (reducedMotion) {
    view = { ...to };
    applyView();
    done && done();
    return;
  }
  const from = { ...view },
    t0 = performance.now();
  busy = true;
  if (lock != null) detailLock = lock;
  const step = t => {
    const u = Math.min(1, (t - t0) / ms),
      e = easeInOut(u);
    view = { k: from.k + (to.k - from.k) * e, x: from.x + (to.x - from.x) * e, y: from.y + (to.y - from.y) * e };
    applyView();
    if (u < 1) requestAnimationFrame(step);
    else {
      busy = false;
      if (lock != null && !hold) {
        detailLock = null;
        applyView();
      }
      done && done();
    }
  };
  requestAnimationFrame(step);
}

export function focusOn(n, k) {
  const ins = insets(),
    W = svg.clientWidth - ins.l - ins.r,
    H = svg.clientHeight - ins.t - ins.b,
    p = centre(n);
  return { k, x: ins.l + W / 2 - p.x * k, y: ins.t + H / 2 - p.y * k };
}

export function scaledAbout(k, px, py) {
  const f = k / view.k;
  return { k, x: px - (px - view.x) * f, y: py - (py - view.y) * f };
}

export const clampZoom = k => Math.min(S.mobile ? 2.5 : 4, Math.max(0.12, k));

export const easeInOut = t => (t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2);
