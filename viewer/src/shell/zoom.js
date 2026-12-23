import { $ } from '../core/dom.js';
import { toast } from '../core/messages.js';
import { S } from '../core/state.js';
import { F } from '../data/index.js';
import { centre } from '../layout/geometry.js';
import { BOX_H, BOX_W } from '../layout/sizes.js';
import { busy, fitView, tween, view } from '../map/camera.js';
import { svg } from '../map/surface.js';
import { boxesIn } from '../model/findings.js';
import { graphOf } from '../model/graph.js';
import { app, insets } from './frame.js';
import { placeSelectionBar } from './selection-bar.js';

/* zoom helpers */
export function zoomToSelection() {
  const gr = graphOf(S.cur);
  let ns = [];
  if (S.selNode) ns = gr.nodes.filter(n => n.id === S.selNode);
  else if (S.sel) {
    const w = boxesIn(
      F.find(f => f.id === S.sel),
      S.cur,
    );
    if (w) ns = gr.nodes.filter(n => w.has(n.id));
  }
  if (!ns.length) {
    toast('Select a box first.');
    return;
  }
  const ins = insets(),
    W = app.clientWidth - ins.l - ins.r,
    H = app.clientHeight - ins.t - ins.b;
  const xs = ns.map(n => centre(n).x),
    ys = ns.map(n => centre(n).y),
    x0 = Math.min(...xs) - BOX_W / 2 - 40,
    x1 = Math.max(...xs) + BOX_W / 2 + 40,
    y0 = Math.min(...ys) - BOX_H / 2 - 50,
    y1 = Math.max(...ys) + BOX_H / 2 + 50;
  const k = Math.min(W / (x1 - x0), H / (y1 - y0), fitView.k * 2.2);
  tween({ k, x: ins.l + W / 2 - ((x0 + x1) / 2) * k, y: ins.t + H / 2 - ((y0 + y1) / 2) * k }, 240);
}

export function zoomTo(k) {
  const ins = insets(),
    cx = ins.l + (app.clientWidth - ins.l - ins.r) / 2,
    cy = ins.t + (app.clientHeight - ins.t - ins.b) / 2,
    f = k / view.k;
  tween({ k, x: cx - (cx - view.x) * f, y: cy - (cy - view.y) * f }, 200);
}

export function cameraMoved() {
  $('zpctv').textContent = Math.round(view.k * 100) + '%';
  placeSelectionBar();
}

export const viewCentre = () => {
  const i = insets();
  return [i.l + (svg.clientWidth - i.l - i.r) / 2, i.t + (svg.clientHeight - i.t - i.b) / 2];
};

/* v4.25: zoom buttons glide instead of jumping */
export const zoomGlide = f => {
  if (busy) return;
  const [px, py] = viewCentre(),
    k = Math.min(S.mobile ? 2.5 : 4, Math.max(0.12, view.k * f)),
    c = k / view.k;
  tween({ k, x: px - (px - view.x) * c, y: py - (py - view.y) * c }, 200);
};
