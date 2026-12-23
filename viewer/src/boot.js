/** What happens once the page is wired up: open the first picture, offer the tour, and let the tests in. */

import { app } from './core/dom.js';
import { S } from './core/state.js';
import { FIRST_FLOW, G, START } from './data/index.js';
import { place } from './input/history.js';
import { segHits } from './layout/geometry.js';
import { ensureLayout } from './layout/index.js';
import { BOX_H, BOX_W } from './layout/sizes.js';
import { applyView, busy, fit, fitView, putFitView, putView, view } from './map/camera.js';
import { setGraph } from './map/navigate.js';
import { svg } from './map/surface.js';
import { defaultTrail, graphOf } from './model/graph.js';
import { drawConsole } from './panels/console.js';
import { pickFinding } from './panels/finding-actions.js';
import { layout } from './shell/frame.js';
import { tour } from './shell/tour.js';
import { setMode } from './views/modes.js';

/** Fits the picture again whenever the page changes size. */
const resizing = new ResizeObserver(() => {
  layout();
  if (!busy) {
    putFitView(fit());
    putView({ ...fitView });
    applyView();
  }
});

/** Whether this browser has been through the tour. */
let seen = false;

/**
 * Lay out every picture and show the one the page should start at.
 *
 * Notes
 * -----
 * The first of these that names something on this map wins: the page's address (`#picture:box`), the place
 * `/whorl:open` was asked for, the System picture, the first flow.
 */
export function openFirstPicture() {
  resizing.observe(app);
  const start = place(location.hash.slice(1)) ?? place(START) ?? (G.system ? null : { g: FIRST_FLOW });
  if (start) {
    S.cur = start.g;
    S.trail = defaultTrail(start.g);
    S.sel = null;
  }
  Object.keys(G).forEach(ensureLayout);
  layout();
  setGraph(S.cur, { trail: S.trail, from: S.from, node: start?.n });
  if (start?.f) pickFinding(start.f);
  drawConsole();
}

/** Start the tour, half a second in, for someone who hasn't seen it in this browser. */
export function offerTour() {
  try {
    seen = localStorage.getItem('whorl-tour') === '1';
  } catch (e) {}
  if (!seen) setTimeout(() => tour(0), 500);
}

/** Put a few functions on `window.__whorl`, for the browser tests to measure and move the map with. */
export function exposeForTests() {
  window.__whorl = {
    G,
    g: graphOf,
    S,
    setMode,
    segHits,
    NW: BOX_W,
    NH: BOX_H,
    zoomTo: k => {
      const f = k / view.k,
        cx = svg.clientWidth / 2,
        cy = svg.clientHeight / 2;
      putView({ k, x: cx - (cx - view.x) * f, y: cy - (cy - view.y) * f });
      applyView();
    },
    panBy: (dx, dy) => {
      putView({ ...view, x: view.x + dx, y: view.y + dy });
      applyView();
    },
  };
}
