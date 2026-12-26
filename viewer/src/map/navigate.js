/** Going from one picture to another, and the zooming that takes you there. */

import { reducedMotion } from '../core/dom.js';
import { announce } from '../core/messages.js';
import { S } from '../core/state.js';
import { F, G, TOP } from '../data/index.js';
import { centre } from '../layout/geometry.js';
import { BOX_H, BOX_W } from '../layout/sizes.js';
import { boxesIn, isOpen } from '../model/findings.js';
import { above, defaultTrail, graphOf, kids, layerName, parentBox } from '../model/graph.js';
import { refresh } from '../shell/header.js';
import { syncMode } from '../views/modes.js';
import { boxRadius } from './boxes.js';
import {
  applyView,
  busy,
  clampZoom,
  fit,
  fitView,
  focusOn,
  holdDetail,
  putFitView,
  putView,
  quietZoom,
  releaseDetail,
  scaledAbout,
  tween,
  view,
  zoomQuietUntil,
} from './camera.js';
import { drawEffects } from './effects.js';
import { render } from './render.js';
import { fx, svg, world } from './surface.js';

/**
 * Put the open picture in the page's address, and the commit when it isn't the newest: `#picture@commit`.
 *
 * Parameters
 * ----------
 * how : string
 *     `pushState` to be able to come back to the last address, or `replaceState`.
 */
export function writeAddress(how) {
  const address = S.cur + (S.past ? `@${S.past.id.slice(0, 7)}` : '');
  if (location.hash.slice(1) === address) return;
  try {
    history[how](null, '', `#${address}`);
  } catch (e) {}
}

/**
 * Show a picture.
 *
 * Parameters
 * ----------
 * id : string
 *     Its id.
 * o : Object, optional
 *     How it was reached. `how` is `in` or `out`, `trail` the pictures above it, `from` the box it was opened from,
 *     `via` the box to come out of, `node` a box to select, and `keepFrom` whether to keep the last `from`.
 */
export function setGraph(id, o = {}) {
  if (!G[id]) return;
  S.cur = id;
  syncMode();
  S.trail = o.trail || defaultTrail(id);
  if (o.from) S.from = o.from;
  else if (!o.keepFrom || !S.from || !kids(G[S.from.g]?.nodes.find(n => n.id === S.from.n) || {}).includes(id))
    S.from = parentBox(S.trail);
  S.selNode = o.node || null;
  S.charge = null;
  S.focus = o.node || null;
  writeAddress(o.how === 'in' ? 'pushState' : 'replaceState');
  render();
  refresh();
  putFitView(fit());
  quietZoom(600);
  if (o.how === 'in' && !reducedMotion) {
    holdDetail(fitView.k);
    putView({
      k: fitView.k * 0.35,
      x: (svg.clientWidth / 2) * (1 - 0.35) + fitView.x * 0.35,
      y: (svg.clientHeight / 2) * (1 - 0.35) + fitView.y * 0.35,
    });
    applyView();
    tween(fitView, 420, null, fitView.k);
  } else if (o.how === 'out' && o.via && !reducedMotion) {
    const n = graphOf(id).nodes.find(m => m.id === o.via);
    if (n) {
      holdDetail(fitView.k);
      putView(focusOn(n, fitView.k * 3.4));
      applyView();
      tween(fitView, 480, null, fitView.k);
    } else {
      putView({ ...fitView });
      applyView();
    }
  } else {
    putView({ ...fitView });
    applyView();
  }
  if (o.node) {
    const el = world.querySelector(`.n[data-id="${CSS.escape(o.node)}"]`);
    if (el) {
      el.classList.add('pulse');
      setTimeout(() => el.classList.remove('pulse'), 3200);
    }
  }
  const gr = graphOf(id),
    cnt = F.filter(f => isOpen(f) && boxesIn(f, id)).length;
  announce(
    `${layerName(gr)} layer: ${gr.title}. ${gr.nodes.length} boxes, ${cnt} finding${cnt === 1 ? '' : 's'} here.`,
  );
}

/**
 * Open a box and go down to the picture inside it.
 *
 * Parameters
 * ----------
 * nid : string
 *     Id of a box on the current picture. A box with nothing inside does nothing.
 * into : string, optional
 *     Id of the picture to go to, when the box opens more than one. By default the first.
 *
 * Notes
 * -----
 * The camera dives into the box while the rest fades, and a veil in the box's colour covers the change.
 */
export function enter(nid, into) {
  const n = graphOf(S.cur).nodes.find(m => m.id === nid);
  if (!n || !kids(n).length || busy) return;
  const target = into ?? kids(n)[0];
  const from = { g: S.cur, n: nid },
    go = () => setGraph(target, n.runs ? { how: 'in', node: n.runs, from } : { how: 'in', trail: [...S.trail, target], from });
  if (reducedMotion) {
    go();
    return;
  }
  const el = world.querySelector(`.n[data-id="${CSS.escape(nid)}"]`);
  if (el) el.classList.add('portal');
  svg.classList.add('leaving');
  const p = centre(n),
    col = el ? getComputedStyle(el.querySelector('.body') || el).fill : 'var(--surface-1)';
  fx.insertAdjacentHTML(
    'beforeend',
    `<rect class="veil" x="${p.x - BOX_W / 2}" y="${p.y - BOX_H / 2}" width="${BOX_W}" height="${BOX_H}" rx="${boxRadius(n)}" fill="${col}" opacity="0"><animate attributeName="opacity" from="0" to=".55" dur=".3s" fill="freeze"/></rect>`,
  );
  tween(
    focusOn(n, view.k * 3.4),
    320,
    () => {
      releaseDetail();
      svg.classList.remove('leaving');
      go();
      drawEffects();
      svg.classList.add('arriving');
      setTimeout(() => svg.classList.remove('arriving'), 600);
    },
    view.k,
    true,
  );
}

/**
 * Go up to the picture this one was opened from.
 *
 * Notes
 * -----
 * This picture shrinks into the box it came from, and then the one above pulls back out around it.
 */
export function up() {
  const t = above();
  if (!t || busy) return;
  const p = t[t.length - 1],
    cur = S.cur;
  const { nodes } = graphOf(p),
    app = S.from?.g === p && S.from.n;
  const via = cur === TOP ? (nodes.find(n => n.runs && n.runs === S.selNode)?.id ?? app) : nodes.find(n => kids(n).includes(cur))?.id;
  const prevFrom =
    t.length > 1 ? { g: t[t.length - 2], n: graphOf(t[t.length - 2]).nodes.find(n => kids(n).includes(p))?.id } : null;
  const go = () => setGraph(p, { how: 'out', via, trail: t, from: prevFrom || undefined, keepFrom: !prevFrom });
  if (reducedMotion) {
    go();
    return;
  }
  svg.classList.add('leaving');
  tween(
    {
      k: view.k * 0.4,
      x: (svg.clientWidth / 2) * (1 - 0.4) + view.x * 0.4,
      y: (svg.clientHeight / 2) * (1 - 0.4) + view.y * 0.4,
    },
    260,
    () => {
      releaseDetail();
      svg.classList.remove('leaving');
      go();
      const el = via && world.querySelector(`.n[data-id="${CSS.escape(via)}"]`);
      if (el) el.classList.add('via');
      svg.classList.add('rising');
      setTimeout(() => {
        svg.classList.remove('rising');
        el && el.classList.remove('via');
      }, 1100);
    },
    view.k,
    true,
  );
}

/** Empties a box's ring when the wheel stops turning. */
let chargeTimer = null;

/**
 * Zoom around a point on screen. Far enough in it opens a box, and far enough out it goes up a layer.
 *
 * Parameters
 * ----------
 * px : number
 *     The point's x on screen.
 * py : number
 *     Its y.
 * f : number
 *     How much to multiply the zoom by.
 * src : string, optional
 *     `touch` for a pinch, which only changes layer when the fingers lift.
 */
export function zoomAt(px, py, f, src) {
  if (busy || performance.now() < zoomQuietUntil) return;
  const k = clampZoom(view.k * f),
    touch = src === 'touch',
    deepest = fitView.k * 2.3,
    widest = fitView.k * 0.65;
  if (Math.abs(k / view.k - 1) < 1e-4) return;
  putView(scaledAbout(k, px, py));
  if (k > deepest) {
    const target = nearestDoor((px - view.x) / k, (py - view.y) / k);
    putView(scaledAbout(deepest, px, py));
    if (target) {
      chargeDoor(target.id, f, touch);
      return;
    }
  }
  if (k < widest) {
    const canGoUp = !!above();
    if (canGoUp && !touch) {
      up();
      return;
    }
    putView(scaledAbout(widest, px, py));
    if (canGoUp) {
      S.upc = Math.min(1, (S.upc || 0) + Math.max(0, -Math.log(f)) / Math.log(1.6));
      applyView();
      drawEffects();
      return;
    }
  }
  applyView();
}

/**
 * Find the box to open when zooming in at a point.
 *
 * Parameters
 * ----------
 * x : number
 *     The point's x on the map.
 * y : number
 *     Its y.
 *
 * Returns
 * -------
 * Object|null
 *     The nearest box with something inside, or null when none is close.
 */
function nearestDoor(x, y) {
  const away = n => Math.hypot(centre(n).x - x, centre(n).y - y),
    [nearest] = graphOf(S.cur)
      .nodes.filter(n => kids(n).length)
      .sort((a, b) => away(a) - away(b));
  return nearest && away(nearest) < BOX_W * 0.9 ? nearest : null;
}

/**
 * Fill the ring on a box a little more, and open the box once it is full.
 *
 * Parameters
 * ----------
 * id : string
 *     The box's id.
 * f : number
 *     How much the zoom was multiplied by.
 * touch : boolean
 *     Whether it was a pinch.
 */
function chargeDoor(id, f, touch) {
  if (S.charge?.id !== id) S.charge = { id, p: 0 };
  const more = touch ? Math.max(0, Math.log(f)) / Math.log(1.8) : 0.2;
  S.charge.p = Math.min(1, S.charge.p + more);
  clearTimeout(chargeTimer);
  if (!touch)
    chargeTimer = setTimeout(() => {
      S.charge = null;
      drawEffects();
    }, 650);
  applyView();
  drawEffects();
  if (touch || S.charge.p < 1) return;
  S.charge = null;
  drawEffects();
  enter(id);
}

/**
 * Show a box on its own picture, from anywhere.
 *
 * Parameters
 * ----------
 * gid : string
 *     Id of the picture.
 * nid : string
 *     Id of the box.
 */
export function goToBox(gid, nid) {
  setGraph(gid, { node: nid });
}
