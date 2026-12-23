/** List the paths a wire could take. None of them is judged here; `cost.js` does that. */

import { BOX_H, BOX_W, SPACE } from './sizes.js';

/** How far from the middle of a side a wire may leave or arrive. */
const PINS = [0, -16, 16];
/** The left and right sides of a box. */
const ACROSS = ['L', 'R'];
/** The top and bottom sides of a box. */
const DOWN = ['T', 'B'];
/** How far from the middle of a gutter a wire may run, so that several fit in one. */
const LANES = [0, SPACE.lane, -SPACE.lane, 2 * SPACE.lane, -2 * SPACE.lane];

/**
 * Find where a wire touches a box.
 *
 * Parameters
 * ----------
 * n : Object
 *     A placed box.
 * side : string
 *     `L`, `R`, `T` or `B`.
 * offset : number
 *     How far from the middle of that side. It counts double on the top and bottom, which are longer.
 *
 * Returns
 * -------
 * Object
 *     The point. Above and below, it is past the box's chips.
 */
function port(n, side, offset) {
  const { x, y } = n._p;
  if (side === 'L') return { x: x - BOX_W / 2, y: y + offset };
  if (side === 'R') return { x: x + BOX_W / 2, y: y + offset };
  if (side === 'T') return { x: x + offset * 2, y: y - BOX_H / 2 - n._res.t };
  return { x: x + offset * 2, y: y + BOX_H / 2 + n._res.b };
}

/**
 * Tell whether a wire goes away from the side it is on.
 *
 * Parameters
 * ----------
 * n : Object
 *     A placed box.
 * side : string
 *     `L`, `R`, `T` or `B`.
 * point : Object
 *     The wire's next corner.
 *
 * Returns
 * -------
 * boolean
 *     False when it would cut back through the box.
 */
function leaves(n, side, point) {
  const edge = port(n, side, 0);
  if (side === 'L') return point.x < edge.x - 6;
  if (side === 'R') return point.x > edge.x + 6;
  if (side === 'T') return point.y < edge.y - 6;
  return point.y > edge.y + 6;
}

/**
 * Draw the wire of a box that calls itself.
 *
 * Parameters
 * ----------
 * n : Object
 *     A placed box.
 *
 * Returns
 * -------
 * Array<Object>
 *     A short path out of its right side and back.
 */
export function selfLoop(n) {
  const x = n._p.x + BOX_W / 2,
    { y } = n._p;
  return [
    { x, y: y - 10 },
    { x: x + 28, y: y - 10 },
    { x: x + 28, y: y + 12 },
    { x, y: y + 12 },
  ];
}

/**
 * List every path worth trying between two boxes, the plain ones first.
 *
 * Parameters
 * ----------
 * lay : Object
 *     The picture's layout.
 * A : Object
 *     The box the wire leaves.
 * B : Object
 *     The box it reaches.
 *
 * Yields
 * ------
 * Array<Object>
 *     A path.
 */
export function* candidates(lay, A, B) {
  yield* straight(A, B);
  yield* throughGutter(A, B, ACROSS, lay.vg, (x, a, b) => [
    { x, y: a.y },
    { x, y: b.y },
  ]);
  yield* throughGutter(A, B, DOWN, lay.hg, (y, a, b) => [
    { x: a.x, y },
    { x: b.x, y },
  ]);
  yield* oneCorner(A, B, ACROSS, DOWN, (a, b) => ({ x: b.x, y: a.y }));
  yield* oneCorner(A, B, DOWN, ACROSS, (a, b) => ({ x: a.x, y: b.y }));
  yield* aroundLeftToRight(lay, A, B);
  if (lay.dir === 'TB') yield* aroundTopToBottom(lay, A, B);
}

/**
 * List the straight lines between two boxes in one row or column.
 *
 * Parameters
 * ----------
 * A : Object
 *     The box the wire leaves.
 * B : Object
 *     The box it reaches.
 *
 * Yields
 * ------
 * Array<Object>
 *     A path.
 */
function* straight(A, B) {
  if (Math.abs(A._p.y - B._p.y) < 1) {
    const [from, to] = B._p.x > A._p.x ? ['R', 'L'] : ['L', 'R'];
    for (const o of PINS) yield [port(A, from, o), port(B, to, o)];
  }
  if (Math.abs(A._p.x - B._p.x) < 1) {
    const [from, to] = B._p.y > A._p.y ? ['B', 'T'] : ['T', 'B'];
    for (const o of PINS) yield [port(A, from, o), port(B, to, o)];
  }
}

/**
 * List the paths that run along one gutter.
 *
 * Parameters
 * ----------
 * A : Object
 *     The box the wire leaves.
 * B : Object
 *     The box it reaches.
 * sides : Array<string>
 *     The sides it may use.
 * gutters : Array<number>
 *     The middle of each gutter.
 * bends : Function
 *     Takes a place in the gutter and the wire's two ends, and gives its two corners.
 *
 * Yields
 * ------
 * Array<Object>
 *     A path.
 */
function* throughGutter(A, B, sides, gutters, bends) {
  for (const from of sides)
    for (const to of sides)
      for (const oa of PINS)
        for (const ob of PINS)
          for (const gutter of gutters)
            for (const lane of LANES) {
              const a = port(A, from, oa),
                b = port(B, to, ob),
                [first, second] = bends(gutter + lane, a, b);
              if (leaves(A, from, first) && leaves(B, to, second)) yield [a, first, second, b];
            }
}

/**
 * List the paths that turn once.
 *
 * Parameters
 * ----------
 * A : Object
 *     The box the wire leaves.
 * B : Object
 *     The box it reaches.
 * fromSides : Array<string>
 *     The sides it may leave by.
 * toSides : Array<string>
 *     The sides it may arrive by.
 * corner : Function
 *     Takes the wire's two ends and gives its corner.
 *
 * Yields
 * ------
 * Array<Object>
 *     A path.
 */
function* oneCorner(A, B, fromSides, toSides, corner) {
  for (const from of fromSides)
    for (const to of toSides)
      for (const oa of PINS)
        for (const ob of PINS) {
          const a = port(A, from, oa),
            b = port(B, to, ob),
            bend = corner(a, b);
          if (leaves(A, from, bend) && leaves(B, to, bend)) yield [a, bend, b];
        }
}

/**
 * List the paths that go around everything: out to the right, along a gutter, and in from the left.
 *
 * Parameters
 * ----------
 * lay : Object
 *     The picture's layout.
 * A : Object
 *     The box the wire leaves.
 * B : Object
 *     The box it reaches.
 *
 * Yields
 * ------
 * Array<Object>
 *     A path.
 */
function* aroundLeftToRight({ vg, hg }, A, B) {
  const x1 = vg.find(x => x > A._p.x + BOX_W / 2 + 6),
    x2 = vg.findLast(x => x < B._p.x - BOX_W / 2 - 6);
  if (x1 === undefined || x2 === undefined) return;
  const a = port(A, 'R', 0),
    b = port(B, 'L', 0);
  for (const gutter of hg)
    for (const l1 of LANES)
      for (const l2 of LANES)
        for (const l3 of LANES.slice(0, 3)) {
          const out = x1 + l1,
            back = x2 + l2,
            y = gutter + l3;
          yield [a, { x: out, y: a.y }, { x: out, y }, { x: back, y }, { x: back, y: b.y }, b];
        }
}

/**
 * List the same paths for a picture that runs from top to bottom: out of the bottom and in at the top.
 *
 * Parameters
 * ----------
 * lay : Object
 *     The picture's layout.
 * A : Object
 *     The box the wire leaves.
 * B : Object
 *     The box it reaches.
 *
 * Yields
 * ------
 * Array<Object>
 *     A path.
 */
function* aroundTopToBottom({ vg, hg }, A, B) {
  const y1 = hg.find(y => y > A._p.y + BOX_H / 2 + A._res.b + 6),
    y2 = hg.findLast(y => y < B._p.y - BOX_H / 2 - B._res.t - 6);
  if (y1 === undefined || y2 === undefined) return;
  const a = port(A, 'B', 0),
    b = port(B, 'T', 0);
  for (const gutter of vg)
    for (const l1 of LANES)
      for (const l2 of LANES)
        for (const l3 of LANES.slice(0, 3)) {
          const out = y1 + l1,
            back = y2 + l2,
            x = gutter + l3;
          yield [a, { x: a.x, y: out }, { x, y: out }, { x, y: back }, { x: b.x, y: back }, b];
        }
}
