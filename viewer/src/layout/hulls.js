/** The outlines drawn around the boxes of a loop. */

import { centre } from './geometry.js';
import { BOX_H, BOX_W } from './sizes.js';

/**
 * Find the outline of a loop, so that it never crosses a group's frame.
 *
 * Parameters
 * ----------
 * gr : Object
 *     A picture.
 * ids : Set<string>
 *     The loop's boxes.
 *
 * Returns
 * -------
 * Object|null
 *     `x`, `y`, `w` and `h`, or null when none of the boxes are here.
 *
 * Notes
 * -----
 * The outline grows around a group made only of its own boxes, or one that it shares boxes with and would cut through.
 * Two dashed edges that cross are hard to read.
 */
export function loopHull(gr, ids) {
  const r = hullRect(gr, ids);
  if (!r) return r;
  const hit = f => f.l < r.x + r.w && f.r > r.x && f.t < r.y + r.h && f.b > r.y;
  for (const f of (gr._lay && gr._lay.frames) || [])
    if (
      (f.ids.every(i => ids.has(i)) || (hit(f) && f.ids.some(i => ids.has(i)))) &&
      !(f.l <= r.x && f.r >= r.x + r.w && f.t <= r.y && f.b >= r.y + r.h)
    ) {
      const l = Math.min(r.x, f.l - 10),
        t = Math.min(r.y, f.t - 10),
        rr = Math.max(r.x + r.w, f.r + 10),
        b = Math.max(r.y + r.h, f.b + 10);
      r.x = l;
      r.y = t;
      r.w = rr - l;
      r.h = b - t;
    }
  return r;
}

/**
 * Find the rectangle around some boxes and their chips.
 *
 * Parameters
 * ----------
 * gr : Object
 *     A picture.
 * ids : Set<string>
 *     The boxes.
 * pad : number, optional
 *     The space to leave around them. By default 16.
 *
 * Returns
 * -------
 * Object|null
 *     `x`, `y`, `w` and `h`, or null when none of the boxes are here.
 */
export function hullRect(gr, ids, pad = 16) {
  const ns = gr.nodes.filter(n => ids.has(n.id));
  if (!ns.length) return null;
  const xs = ns.map(n => centre(n).x - BOX_W / 2),
    ys = ns.map(n => centre(n).y - BOX_H / 2 - ((n._res && n._res.t) || 0)),
    ye = ns.map(n => centre(n).y + BOX_H / 2 + ((n._res && n._res.b) || 0));
  return {
    x: Math.min(...xs) - pad,
    y: Math.min(...ys) - pad,
    w: Math.max(...xs) - Math.min(...xs) + BOX_W + pad * 2,
    h: Math.max(...ye) - Math.min(...ys) + pad * 2,
  };
}
