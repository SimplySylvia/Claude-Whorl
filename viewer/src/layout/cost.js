/** Score a path. Lower is better, and a path through a box costs so much that it only wins when there is no other. */

import { pathLength, segCross, segHits, sharedRun } from './geometry.js';
import { BOX_H, BOX_W, SPACE } from './sizes.js';

/** How far apart two level or upright lines may be and still matter to each other. */
const REACH = 16;

/**
 * Gather what the paths of one wire are scored against, once for all of them.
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
 *     The outlines of the loops.
 *
 * Returns
 * -------
 * Object
 *     `A`, `B`, `dir` and `borders`. `outlines` and `boxes`, each rectangle with its `pad` and what going through it costs. And
 *     `lines`, each part of another wire with its two ends and the area it covers.
 */
export function surroundings(gr, A, B, others, borders) {
  const { heads, frames, rects, dir } = gr._lay,
    crossed = frames.filter(f => !f.ids.includes(A.id) && !f.ids.includes(B.id));
  const outlines = [...heads.map(rect => ({ rect, pad: 3, cost: 2500 })), ...crossed.map(rect => ({ rect, pad: 2, cost: 450 }))];
  const boxes = gr.nodes.flatMap(n => {
    const own = n === A || n === B;
    return rects(n).map((rect, part) => ({ rect, pad: own ? (part ? 4 : -2) : SPACE.pad, cost: own ? 900 : 3000 }));
  });
  const lines = others.flatMap(path =>
    path.slice(1).map((u, i) => {
      const s = path[i];
      return { s, u, l: Math.min(s.x, u.x), r: Math.max(s.x, u.x), t: Math.min(s.y, u.y), b: Math.max(s.y, u.y) };
    }),
  );
  return { A, B, dir, borders, outlines, boxes, lines };
}

/**
 * Score one path for a wire.
 *
 * Parameters
 * ----------
 * pts : Array<Object>
 *     The path.
 * around : Object
 *     From `surroundings`.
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
 * It adds up the length, the corners, the sides used, and everything the path crosses, runs along or shares. A picture has
 * thousands of paths to score, so nothing is made anew in here, and lines that are too far away are passed over first.
 */
export function routeCost(pts, { A, B, dir, borders, outlines, boxes, lines }, limit) {
  let cost = pathLength(pts) + 26 * (pts.length - 2) + pinCost(A, B, pts, dir);
  for (let i = 1; i < pts.length && cost < limit; i++) {
    const p = pts[i - 1],
      q = pts[i];
    for (const one of outlines) if (segHits(p, q, one.rect, one.pad)) cost += one.cost;
    for (const border of borders) cost += alongBorder(p, q, border);
    for (const one of boxes) if (segHits(p, q, one.rect, one.pad)) cost += one.cost;
    if (cost >= limit) break;
    const l = Math.min(p.x, q.x) - REACH,
      r = Math.max(p.x, q.x) + REACH,
      t = Math.min(p.y, q.y) - REACH,
      b = Math.max(p.y, q.y) + REACH;
    for (const line of lines) {
      if (line.r < l || line.l > r || line.b < t || line.t > b) continue;
      cost += betweenWires(p, q, line.s, line.u);
      if (cost >= limit) return cost;
    }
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
