/** Place each wire's label on the wire, clear of boxes, chips, outlines and other labels. */

import { backWires, cycles } from '../model/graph.js';
import { segHits } from './geometry.js';
import { loopHull } from './hulls.js';
import { wireText } from './reserve.js';
import { LABEL_H, SPACE, labelWidth } from './sizes.js';

/** How far along a line a label may sit, the middle first. */
const SPOTS = [0.5, 0.35, 0.65, 0.2, 0.8, 0.1, 0.9, 0.45, 0.55, 0.25, 0.75, 0.15, 0.85, 0.05, 0.95];
/** How far beside the line a label may sit, in steps. 0 is on it. */
const SIDES = [0, -1, 1, -2, 2];

/**
 * Make a rectangle bigger on every side.
 *
 * Parameters
 * ----------
 * r : Object
 *     A rectangle.
 * by : number
 *     By how much.
 *
 * Returns
 * -------
 * Object
 *     The bigger one.
 */
const grow = (r, by) => ({ l: r.l - by, r: r.r + by, t: r.t - by, b: r.b + by });

/**
 * Tell whether two rectangles overlap.
 *
 * Parameters
 * ----------
 * a : Object
 *     A rectangle.
 * b : Object
 *     A rectangle.
 *
 * Returns
 * -------
 * boolean
 *     Whether they do.
 */
const touches = (a, b) => a.l < b.r && a.r > b.l && a.t < b.b && a.b > b.t;

/**
 * Place the label of every wire on a picture.
 *
 * Parameters
 * ----------
 * gr : Object
 *     A picture whose wires are routed. Each wire gets its label's place in `_lab`.
 *
 * Notes
 * -----
 * A wire with no words still gets a small place, for the badge that production data or a finding may put there.
 */
export function placeLabels(gr) {
  const solid = obstacles(gr),
    edges = outlines(gr),
    back = backWires(gr),
    placed = [],
    text = e => wireText(e, gr._gid);
  // Wires with words go first, while there is most room.
  const wires = gr.edges.filter(e => e._pts).sort((a, b) => !!text(b) - !!text(a));
  for (const e of wires) {
    const words = text(e),
      size = words ? { w: labelWidth(words) + 15, h: LABEL_H } : { w: 22, h: 18 };
    size.drawn = words ? labelWidth((back.has(e) ? '↺ ' : '') + words) : size.w;
    const others = gr.edges.filter(o => o !== e && o._pts).map(o => o._pts);
    const best = bestSpot(e._pts, size, { solid, edges, placed, others });
    if (!best) continue;
    e._lab = best;
    placed.push(grow(best.r, 3));
  }
}

/**
 * List the straight parts of a path.
 *
 * Parameters
 * ----------
 * pts : Array<Object>
 *     The path.
 *
 * Returns
 * -------
 * Array<Object>
 *     Each part's `a`, `b` and `length`. Two lines that carry straight on count as one, so its middle can hold a label.
 */
function straightRuns(pts) {
  const corners = pts.filter((p, i) => {
    const [before, after] = [pts[i - 1], pts[i + 1]];
    return !before || !after || !((before.x === p.x && p.x === after.x) || (before.y === p.y && p.y === after.y));
  });
  return corners
    .slice(1)
    .map((b, i) => ({ a: corners[i], b, length: Math.abs(b.x - corners[i].x) + Math.abs(b.y - corners[i].y) }));
}

/**
 * Find the best place for one label.
 *
 * Parameters
 * ----------
 * pts : Array<Object>
 *     The wire's path.
 * size : Object
 *     `w` and `h`, the space it takes, and `drawn`, how wide its text really is.
 * taken : Object
 *     `solid`, `edges`, `placed` and `others`: everything it should stay clear of.
 *
 * Returns
 * -------
 * Object|null
 *     The place, from `labelAt`.
 */
function bestSpot(pts, size, taken) {
  const segments = straightRuns(pts).sort((x, y) => y.length - x.length);
  let best = null,
    least = Infinity;
  segments.forEach((segment, rank) => {
    for (const t of SPOTS)
      for (const side of SIDES) {
        const spot = labelAt(segment, t, side, size),
          cost = rank * 30 + Math.abs(t - 0.5) * 40 + Math.abs(side) * 45 + spotCost(spot, segment, size, taken);
        if (cost < least) {
          least = cost;
          best = spot;
        }
      }
  });
  return best;
}

/**
 * Put a label at one spot.
 *
 * Parameters
 * ----------
 * segment : Object
 *     One line of the path, from `a` to `b`.
 * t : number
 *     How far along it, from 0 to 1.
 * side : number
 *     How many steps beside it.
 * size : Object
 *     `w` and `h`.
 *
 * Returns
 * -------
 * Object
 *     `x` and `y`, the middle, `w`, `h`, and `r`, the rectangle.
 */
function labelAt({ a, b }, t, side, { w, h }) {
  let x = a.x + (b.x - a.x) * t,
    y = a.y + (b.y - a.y) * t;
  if (a.y === b.y) y += side * (h / 2 + 3);
  else x += side * (w / 2 + 4);
  return { x, y, w, h, r: { l: x - w / 2, r: x + w / 2, t: y - h / 2, b: y + h / 2 } };
}

/**
 * Score one spot for a label.
 *
 * Parameters
 * ----------
 * spot : Object
 *     From `labelAt`.
 * segment : Object
 *     The line it is on.
 * size : Object
 *     `w`, `h` and `drawn`.
 * taken : Object
 *     `solid`, `edges`, `placed` and `others`.
 *
 * Returns
 * -------
 * number
 *     The score. Lower is better.
 */
function spotCost({ x, y, r }, { a, b, length }, { w, h, drawn }, { solid, edges, placed, others }) {
  // The rest of the space beside the words is for a badge, which an arrow or a wire may pass under.
  const words = { ...r, l: x - drawn / 2, r: x + drawn / 2 };
  let cost = 0;
  if (a.x === b.x && w > length) cost += 40;
  if (a.y === b.y && w > length - 16) cost += 220;
  for (const s of solid) if (touches(s.tip ? words : r, s)) cost += 2000;
  for (const p of placed) if (touches(r, p)) cost += 1500;
  for (const line of edges) {
    const gap = Math.abs(line.upright ? line.at - x : line.at - y),
      near = line.upright
        ? gap < drawn / 2 + 6 && r.b > line.from && r.t < line.to
        : gap < h / 2 + 6 && r.r > line.from && r.l < line.to;
    if (near) cost += gap <= (line.upright ? w : h) / 6 ? 25 : 1200;
  }
  // From the words to their own wire. Another wire in between would seem to be the one they name.
  const reach =
    a.y === b.y
      ? { ...words, t: Math.min(words.t, a.y), b: Math.max(words.b, a.y) }
      : { ...words, l: Math.min(words.l, a.x), r: Math.max(words.r, a.x) };
  for (const other of others)
    for (let i = 1; i < other.length; i++) {
      if (segHits(other[i - 1], other[i], words, 0)) cost += 1300;
      else if (segHits(other[i - 1], other[i], reach, -1)) cost += 100;
    }
  return cost;
}

/**
 * List what a label must not cover.
 *
 * Parameters
 * ----------
 * gr : Object
 *     A picture.
 *
 * Returns
 * -------
 * Array<Object>
 *     Rectangles: captions, group titles, boxes with their chips, and the ends of wires, which have `tip`.
 */
function obstacles(gr) {
  const captions = cycles(gr)
    .map(c => loopHull(gr, new Set(c)))
    .filter(Boolean)
    .map(r => ({ l: r.x + 4, r: r.x + 300, t: r.y + r.h - 8, b: r.y + r.h + 16 }));
  const boxes = gr.nodes.flatMap(n => gr._lay.rects(n));
  const ends = gr.edges
    .filter(e => e._pts?.length > 1)
    .flatMap(({ _pts: pts }) => {
      const end = pts.at(-1),
        before = pts.at(-2),
        length = Math.hypot(end.x - before.x, end.y - before.y) || 1;
      return [pts[0], { x: end.x - ((end.x - before.x) / length) * 8, y: end.y - ((end.y - before.y) / length) * 8 }];
    });
  return [
    ...captions.concat(gr._lay.heads).map(r => grow(r, 4)),
    ...boxes.map(r => grow(r, SPACE.label)),
    ...ends.map(({ x, y }) => ({ ...grow({ l: x, r: x, t: y, b: y }, 6), tip: true })),
  ];
}

/**
 * List the dashed lines a label shouldn't sit across.
 *
 * Parameters
 * ----------
 * gr : Object
 *     A picture.
 *
 * Returns
 * -------
 * Array<Object>
 *     Lines, each `upright` or not, `at` its place, `from` one end `to` the other.
 */
function outlines(gr) {
  const sides = ({ l, t, r, b }) => [
    { upright: false, at: t, from: l, to: r },
    { upright: false, at: b, from: l, to: r },
    { upright: true, at: l, from: t, to: b },
    { upright: true, at: r, from: t, to: b },
  ];
  const loops = cycles(gr)
    .map(c => loopHull(gr, new Set(c)))
    .filter(Boolean)
    .flatMap(({ x, y, w, h }) => [0, 16].map(extra => ({ l: x, t: y, r: x + w, b: y + h + extra })));
  return [...loops, ...gr._lay.frames].flatMap(sides);
}
