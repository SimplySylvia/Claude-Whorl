/** What a path costs, for the wires of a picture. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { routeCost, surroundings } from '../../viewer/src/layout/cost.js';
import { BOX_H, BOX_W } from '../../viewer/src/layout/sizes.js';

/**
 * Place a box.
 *
 * Parameters
 * ----------
 * id : string
 *     Its id.
 * x : number
 *     The middle, from the left.
 * y : number
 *     The middle, from the top.
 *
 * Returns
 * -------
 * Object
 *     The box, without chips.
 */
const box = (id, x, y) => ({ id, _p: { x, y }, _res: { t: 0, b: 0 } });

/** Two boxes beside each other, and one between them but lower. */
const A = box('a', 0, 0), B = box('b', 800, 0), C = box('c', 400, 300);
/** Their picture, with nothing but the boxes. */
const PICTURE = {
  nodes: [A, B, C],
  _lay: {
    dir: 'LR', heads: [], frames: [],
    rects: n => [{ l: n._p.x - BOX_W / 2, r: n._p.x + BOX_W / 2, t: n._p.y - BOX_H / 2, b: n._p.y + BOX_H / 2 }],
  },
};
/** The straight way from A to B. */
const STRAIGHT = [{ x: 100, y: 0 }, { x: 700, y: 0 }];

/**
 * Score the straight way next to other wires.
 *
 * Parameters
 * ----------
 * ...others : Array<Array<Object>>
 *     Their paths.
 *
 * Returns
 * -------
 * number
 *     What the others add to it.
 */
const added = (...others) => {
  const alone = routeCost(STRAIGHT, surroundings(PICTURE, A, B, [], []), Infinity);
  return routeCost(STRAIGHT, surroundings(PICTURE, A, B, others, []), Infinity) - alone;
};

test('a wire that is far away costs nothing, and one that crosses or shares the way does', () => {
  assert.equal(added([{ x: 100, y: 40 }, { x: 700, y: 40 }]), 0);
  assert.equal(added([{ x: 400, y: -50 }, { x: 400, y: 50 }]), 90);
  assert.equal(added([{ x: 300, y: 0 }, { x: 400, y: 0 }]), 80 + 100 * 4);
  assert.equal(added([{ x: 705, y: 0 }, { x: 800, y: 0 }]), 60 + 5 * 1.5, 'just past its end');
});

test('each part of another wire counts', () => {
  assert.equal(added([{ x: 300, y: -50 }, { x: 300, y: 50 }, { x: 500, y: 50 }, { x: 500, y: -50 }]), 180);
});

test('a way through a box costs more than any other', () => {
  const through = [{ x: 100, y: 0 }, { x: 200, y: 0 }, { x: 200, y: 300 }, { x: 600, y: 300 }, { x: 600, y: 0 }, { x: 700, y: 0 }];
  assert.ok(routeCost(through, surroundings(PICTURE, A, B, [], []), Infinity) > 3000);
});

test('counting stops once a path is worse than the best', () => {
  const others = Array.from({ length: 9 }, (_, i) => [{ x: 200 + i * 40, y: -50 }, { x: 200 + i * 40, y: 50 }]);
  const cost = routeCost(STRAIGHT, surroundings(PICTURE, A, B, others, []), 700);
  assert.ok(cost >= 700 && cost < routeCost(STRAIGHT, surroundings(PICTURE, A, B, others, []), Infinity));
});
