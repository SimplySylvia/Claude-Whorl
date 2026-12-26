/**
 * Route the wires: try every sensible path for each and keep the one that costs least.
 *
 * Notes
 * -----
 * The method follows ELK Layered and Graphviz dot, simplified for small pictures. Space is reserved before anything is
 * routed, wires run through the gutters between rows and columns, and labels sit on their wires. `candidates.js` lists
 * the paths, `cost.js` scores them, `labels.js` places the words.
 */

import { cycles } from '../model/graph.js';
import { candidates, selfLoop } from './candidates.js';
import { routeCost, surroundings } from './cost.js';
import { tidyPath } from './geometry.js';
import { loopHull } from './hulls.js';
import { placeLabels } from './labels.js';

/**
 * Route every wire of a picture, then place its labels.
 *
 * Parameters
 * ----------
 * gr : Object
 *     A picture whose boxes are placed. Each wire gets its corners in `_pts` and its label in `_lab`.
 *
 * Notes
 * -----
 * The shortest wires go first, and those that lead back go last. Each wire is then routed twice more, against where
 * the others ended up.
 */
export function route(gr) {
  const by = Object.fromEntries(gr.nodes.map(n => [n.id, n])),
    borders = gr._lay.frames.concat(loopBorders(gr));
  const span = e =>
    (['back', 'retry', 'continue'].includes(e.k) ? 1e4 : 0) +
    Math.abs(by[e.f]._p.x - by[e.t]._p.x) +
    Math.abs(by[e.f]._p.y - by[e.t]._p.y);
  const wires = [...gr.edges].sort((a, b) => span(a) - span(b)).filter(e => by[e.f] && by[e.t]);

  const placed = [];
  for (const e of wires) {
    e._pts = bestRoute(gr, by[e.f], by[e.t], placed, borders);
    placed.push(e._pts);
  }
  for (let pass = 0; pass < 2; pass++)
    for (const e of wires) {
      const others = wires.filter(o => o !== e).map(o => o._pts);
      e._pts = bestRoute(gr, by[e.f], by[e.t], others, borders);
    }
  placeLabels(gr);
}

/**
 * List the outlines a wire shouldn't run along.
 *
 * Parameters
 * ----------
 * gr : Object
 *     A picture.
 *
 * Returns
 * -------
 * Array<Object>
 *     A rectangle for each loop, with room for its caption below.
 */
function loopBorders(gr) {
  return cycles(gr)
    .map(c => loopHull(gr, new Set(c)))
    .filter(Boolean)
    .map(r => ({ l: r.x, r: r.x + r.w, t: r.y, b: r.y + r.h + 16 }));
}

/**
 * Find the path between two boxes that costs least.
 *
 * Parameters
 * ----------
 * gr : Object
 *     A picture.
 * A : Object
 *     The box the wire leaves.
 * B : Object
 *     The box it reaches.
 * others : Array<Array<Object>>
 *     The paths of the other wires.
 * borders : Array<Object>
 *     From `loopBorders`.
 *
 * Returns
 * -------
 * Array<Object>
 *     The path. With no candidate at all, a straight line between the two centres.
 */
function bestRoute(gr, A, B, others, borders) {
  if (A === B) return selfLoop(A);
  const around = surroundings(gr, A, B, others, borders);
  let best = null,
    least = Infinity;
  for (const candidate of candidates(gr._lay, A, B)) {
    const pts = tidyPath(candidate);
    if (pts.length < 2) continue;
    const cost = routeCost(pts, around, least);
    if (cost < least) {
      least = cost;
      best = pts;
    }
  }
  return best || tidyPath([A._p, B._p]);
}
