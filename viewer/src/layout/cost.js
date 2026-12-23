/** Score a path. Lower is better, and a path through a box costs so much that it only wins when there is no other. */

import { pathLength, segCross, segHits, sharedRun } from './geometry.js';
import { BOX_H, BOX_W, SPACE } from './sizes.js';

/**
 * Score one path for a wire.
 *
 * Parameters
 * ----------
 * gr : Object
 *     A picture.
 * A : Object
 *     The box the wire leaves.
 * B : Object
 *     The box it reaches.
 * pts : Array<Object>
 *     The path.
 * others : Array<Array<Object>>
 *     The paths of the other wires.
 * borders : Array<Object>
 *     The outlines of the loops.
 * limit : number
 *     The best score so far. Counting stops once the path is worse.
 *
 * Returns
 * -------
 * number
 *     The score.
 *
 * Notes
 * -----
 * It adds up the length, the corners, the sides used, and everything the path crosses, runs along or shares.
 */
export function routeCost(gr, A, B, pts, others, borders, limit) {
  const { heads, frames, rects, dir } = gr._lay;
  let cost = pathLength(pts) + 26 * (pts.length - 2) + pinCost(A, B, pts, dir);
  for (let i = 1; i < pts.length && cost < limit; i++) {
    const p = pts[i - 1],
      q = pts[i];
    for (const head of heads) if (segHits(p, q, head, 3)) cost += 2500;
    for (const f of frames) if (!f.ids.includes(A.id) && !f.ids.includes(B.id) && segHits(p, q, f, 2)) cost += 450;
    for (const border of borders) cost += alongBorder(p, q, border);
    for (const n of gr.nodes) {
      const own = n === A || n === B;
      rects(n).forEach((rect, part) => {
        if (segHits(p, q, rect, own ? (part ? 4 : -2) : SPACE.pad)) cost += own ? 900 : 3000;
      });
    }
    for (const other of others)
      for (let j = 1; j < other.length; j++) cost += betweenWires(p, q, other[j - 1], other[j]);
  }
  return cost;
}

/**
 * Score the sides a wire leaves and arrives by.
 *
 * Parameters
 * ----------
 * A : Object
 *     The box the wire leaves.
 * B : Object
 *     The box it reaches.
 * pts : Array<Object>
 *     The path.
 * dir : string
 *     `LR` or `TB`, the way the picture runs.
 *
 * Returns
 * -------
 * number
 *     0 for a wire that goes with the picture: out of the right and in at the left, or out of the bottom and in at the
 *     top.
 */
function pinCost(A, B, pts, dir) {
  const from = sideOf(A, pts[0]),
    to = sideOf(B, pts.at(-1));
  let cost = 0;
  if (from.y === 'B' && A._res.b) cost += 60;
  if (from.y === 'T' && A._res.t) cost += 40;
  if (to.y === 'B' && B._res.b) cost += 60;
  if (to.y === 'T' && B._res.t) cost += 40;
  if (dir === 'TB') {
    if (from.y !== 'B') cost += from.y === 'T' ? 700 : 170;
    if (to.y !== 'T') cost += to.y === 'B' ? 260 : 170;
    return cost;
  }
  if (from.x !== 'R') cost += from.x === 'L' ? 260 : 170;
  if (to.x !== 'L') cost += to.x === 'R' ? 260 : 170;
  if (from.y === 'T') cost += 700;
  if (to.y === 'T') cost += 700;
  return cost;
}

/**
 * Tell which side of a box a point is on.
 *
 * Parameters
 * ----------
 * n : Object
 *     A placed box.
 * p : Object
 *     A point.
 *
 * Returns
 * -------
 * Object
 *     `x`, L, R or null, and `y`, T, B or null.
 */
function sideOf(n, p) {
  const on = (a, b) => Math.abs(a - b) < 0.5,
    { x, y } = n._p;
  return {
    x: on(p.x, x + BOX_W / 2) ? 'R' : on(p.x, x - BOX_W / 2) ? 'L' : null,
    y: on(p.y, y - BOX_H / 2 - n._res.t) ? 'T' : on(p.y, y + BOX_H / 2 + n._res.b) ? 'B' : null,
  };
}

/**
 * Score a line that runs close beside an outline, where the two look like one.
 *
 * Parameters
 * ----------
 * p : Object
 *     One end of the line.
 * q : Object
 *     The other end.
 * border : Object
 *     The outline.
 *
 * Returns
 * -------
 * number
 *     The score.
 */
function alongBorder(p, q, border) {
  const upright = p.x === q.x;
  if (!upright && p.y !== q.y) return 0;
  const [run, across] = upright ? ['y', 'x'] : ['x', 'y'],
    [start, end, near, far] = upright
      ? [border.t, border.b, border.l, border.r]
      : [border.l, border.r, border.t, border.b];
  const shared = Math.min(Math.max(p[run], q[run]), end) - Math.max(Math.min(p[run], q[run]), start);
  if (shared <= 12) return 0;
  let cost = 0;
  for (const edge of [near, far]) {
    const gap = Math.abs(p[across] - edge);
    if (gap > 0.5 && gap < 24) cost += 120 + shared * 0.8;
  }
  return cost;
}

/**
 * Score what one line does to another: sharing its way, following it closely, or crossing it.
 *
 * Parameters
 * ----------
 * p : Object
 *     One end of the first line.
 * q : Object
 *     Its other end.
 * s : Object
 *     One end of the second line.
 * u : Object
 *     Its other end.
 *
 * Returns
 * -------
 * number
 *     The score.
 */
function betweenWires(p, q, s, u) {
  const overlap = sharedRun(p, q, s, u),
    near = overlap ? 0 : sharedRun(p, q, s, u, 10);
  return (overlap ? 80 + overlap * 4 : near ? 60 + near * 1.5 : 0) + (segCross(p, q, s, u) ? 90 : 0);
}
