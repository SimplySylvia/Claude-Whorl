import { reducedMotion } from '../core/dom.js';
import { announce } from '../core/messages.js';
import { S } from '../core/state.js';
import { F, G, LAYERS } from '../data/index.js';
import { centre } from '../layout/geometry.js';
import { BOX_H, BOX_W } from '../layout/sizes.js';
import { boxesIn, isOpen } from '../model/findings.js';
import { defaultTrail, graphOf, kids, parentBox } from '../model/graph.js';
import { setView } from '../panels/outline.js';
import { refresh } from '../shell/header.js';
import { syncMode } from '../views/modes.js';
import { boxRadius } from './boxes.js';
import {
  applyView,
  busy,
  fit,
  fitView,
  focusOn,
  holdDetail,
  putFitView,
  putView,
  quietZoom,
  releaseDetail,
  tween,
  view,
  zoomQuietUntil,
} from './camera.js';
import { drawEffects } from './effects.js';
import { render } from './render.js';
import { fx, svg, world } from './surface.js';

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
  if (location.hash.slice(1) !== id)
    try {
      history[o.how === 'in' ? 'pushState' : 'replaceState'](null, '', '#' + id);
    } catch (e) {}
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
    `${LAYERS[gr.layer]} layer: ${gr.title}. ${gr.nodes.length} boxes, ${cnt} finding${cnt === 1 ? '' : 's'} here.`,
  );
}

export function enter(nid) {
  const n = graphOf(S.cur).nodes.find(m => m.id === nid);
  if (!n || !kids(n).length || busy) return;
  const target = kids(n)[0];
  const go = () => setGraph(target, { how: 'in', trail: [...S.trail, target], from: { g: S.cur, n: nid } });
  if (reducedMotion) {
    go();
    return;
  }
  /* going down: everything but the box fades, the camera dives into it, and a veil in the box's colour covers the swap */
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

export function up() {
  if (S.trail.length < 2 || busy) return;
  const t = S.trail.slice(0, -1),
    p = t[t.length - 1],
    cur = S.cur;
  const via = graphOf(p).nodes.find(n => kids(n).includes(cur))?.id;
  const prevFrom =
    t.length > 1 ? { g: t[t.length - 2], n: graphOf(t[t.length - 2]).nodes.find(n => kids(n).includes(p))?.id } : null;
  const go = () => setGraph(p, { how: 'out', via, trail: t, from: prevFrom || undefined, keepFrom: !prevFrom });
  if (reducedMotion) {
    go();
    return;
  }
  /* going up: this layer shrinks and fades into its parent box, then the parent layer pulls back out around it */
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

let chargeTimer = null;

export function zoomAt(px, py, f, src) {
  if (busy || performance.now() < zoomQuietUntil) return;
  const touch = src === 'touch',
    f0 = f;
  f = Math.min(S.mobile ? 2.5 : 4, Math.max(0.12, view.k * f)) / view.k;
  if (Math.abs(f - 1) < 1e-4) return;
  const k = view.k * f;
  putView({ k, x: px - (px - view.x) * f, y: py - (py - view.y) * f });
  const lim = fitView.k * 2.3;
  if (k > lim) {
    const w = (px - view.x) / k,
      h = (py - view.y) / k;
    const n = graphOf(S.cur)
      .nodes.filter(n => kids(n).length)
      .map(n => ({ n, d: Math.hypot(centre(n).x - w, centre(n).y - h) }))
      .sort((a, b) => a.d - b.d)[0];
    const c = lim / k;
    putView({ k: lim, x: px - (px - view.x) * c, y: py - (py - view.y) * c });
    /* touch: the ring fills with the extra pinch (about 1.8× past the limit) and the layer opens only when the fingers lift */
    if (touch && n && n.d < BOX_W * 0.9) {
      if (!S.charge || S.charge.id !== n.n.id) S.charge = { id: n.n.id, p: 0 };
      S.charge.p = Math.min(1, S.charge.p + Math.max(0, Math.log(f0)) / Math.log(1.8));
      clearTimeout(chargeTimer);
      applyView();
      drawEffects();
      return;
    }
    if (n && n.d < BOX_W * 0.9) {
      if (!S.charge || S.charge.id !== n.n.id) S.charge = { id: n.n.id, p: 0 };
      S.charge.p = Math.min(1, S.charge.p + 0.2);
      clearTimeout(chargeTimer);
      chargeTimer = setTimeout(() => {
        S.charge = null;
        drawEffects();
      }, 650);
      applyView();
      drawEffects();
      if (S.charge.p >= 1) {
        S.charge = null;
        drawEffects();
        enter(n.n.id);
      }
      return;
    }
  }
  if (k < fitView.k * 0.65) {
    if (touch && S.trail.length > 1) {
      S.upc = Math.min(1, (S.upc || 0) + Math.max(0, -Math.log(f0)) / Math.log(1.6));
      const c = (fitView.k * 0.65) / k;
      putView({ k: fitView.k * 0.65, x: px - (px - view.x) * c, y: py - (py - view.y) * c });
      applyView();
      drawEffects();
      return;
    }
    if (S.trail.length > 1) {
      up();
      return;
    }
    const c = (fitView.k * 0.65) / k;
    putView({ k: fitView.k * 0.65, x: px - (px - view.x) * c, y: py - (py - view.y) * c });
  }
  applyView();
}

export function goToBox(gid, nid) {
  if (S.view !== 'map') setView('map');
  setGraph(gid, { node: nid });
}
