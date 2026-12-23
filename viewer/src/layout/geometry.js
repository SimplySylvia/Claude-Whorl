/**
 * Arithmetic on boxes, lines and paths. A path is a list of corners, `{ x, y }`, joined by level and upright lines.
 */

import { BOX_H, BOX_W, GRID_H, GRID_W, SPACE } from './sizes.js';

/**
 * Get the middle of a box.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 *
 * Returns
 * -------
 * Object
 *     `x` and `y`. A box that isn't placed yet is read off the grid.
 */
export const centre = n => n._p || { x: n.x * GRID_W + BOX_W / 2, y: n.y * GRID_H + BOX_H / 2 };

/**
 * Tell whether a line goes through a rectangle.
 *
 * Parameters
 * ----------
 * p : Object
 *     One end of a level or upright line.
 * q : Object
 *     The other end.
 * b : Object
 *     A rectangle with `l`, `r`, `t` and `b`.
 * pad : number
 *     How far to grow the rectangle first. Below zero, it shrinks.
 *
 * Returns
 * -------
 * boolean
 *     Whether it does. Touching the edge doesn't count.
 */
export const segHits = (p, q, b, pad) => {
  const l = b.l - pad,
    r = b.r + pad,
    t = b.t - pad,
    bt = b.b + pad;
  if (p.y === q.y) {
    const y = p.y,
      x0 = Math.min(p.x, q.x),
      x1 = Math.max(p.x, q.x);
    return y > t && y < bt && x1 > l && x0 < r;
  }
  const x = p.x,
    y0 = Math.min(p.y, q.y),
    y1 = Math.max(p.y, q.y);
  return x > l && x < r && y1 > t && y0 < bt;
};

/**
 * Measure how far two lines run on top of each other.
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
 * slack : number, optional
 *     How much longer to take the first line at each end. By default 0.
 *
 * Returns
 * -------
 * number
 *     The length they share, or 0 when they are further apart than a lane.
 */
export function sharedRun(p, q, s, u, slack = 0) {
  const level = p.y === q.y && s.y === u.y,
    upright = p.x === q.x && s.x === u.x;
  if (!level && !upright) return 0;
  const [run, across] = level && Math.abs(p.y - s.y) < SPACE.lane - 1 ? ['x', 'y'] : ['y', 'x'];
  if (p[across] !== q[across] || s[across] !== u[across] || Math.abs(p[across] - s[across]) >= SPACE.lane - 1) return 0;
  const start = Math.max(Math.min(p[run], q[run]) - slack, Math.min(s[run], u[run])),
    end = Math.min(Math.max(p[run], q[run]) + slack, Math.max(s[run], u[run]));
  return Math.max(0, end - start);
}

/**
 * Tell whether a level line and an upright one cross.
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
 * boolean
 *     Whether they do. Lines that only touch at an end don't.
 */
export const segCross = (p, q, s, u) => {
  const h1 = p.y === q.y,
    h2 = s.y === u.y;
  if (h1 === h2) return false;
  const [H0, H1, V0, V1] = h1 ? [p, q, s, u] : [s, u, p, q];
  return (
    V0.x > Math.min(H0.x, H1.x) &&
    V0.x < Math.max(H0.x, H1.x) &&
    H0.y > Math.min(V0.y, V1.y) &&
    H0.y < Math.max(V0.y, V1.y)
  );
};

/**
 * Round a path to a tenth of a unit, and drop the corners where it doesn't turn.
 *
 * Parameters
 * ----------
 * pts : Array<Object>
 *     A path.
 *
 * Returns
 * -------
 * Array<Object>
 *     The same path, with as few corners as it needs.
 */
export function tidyPath(pts) {
  const o = [];
  for (const p of pts) {
    const r = { x: Math.round(p.x * 10) / 10, y: Math.round(p.y * 10) / 10 };
    const l = o[o.length - 1];
    if (l && l.x === r.x && l.y === r.y) continue;
    o.push(r);
  }
  for (let i = 1; i < o.length - 1; i++) {
    const a = o[i - 1],
      b = o[i],
      c = o[i + 1];
    if ((a.x === b.x && b.x === c.x) || (a.y === b.y && b.y === c.y)) {
      o.splice(i, 1);
      i--;
    }
  }
  return o;
}

/**
 * Write a path for SVG, with rounded corners.
 *
 * Parameters
 * ----------
 * pts : Array<Object>
 *     A path.
 * r : number, optional
 *     The radius of a corner. By default `SPACE.r`.
 *
 * Returns
 * -------
 * string
 *     The `d` of a `<path>`. A corner between two short lines is rounded less.
 */
export function pathD(pts, r = SPACE.r) {
  let d = `M${pts[0].x} ${pts[0].y}`;
  for (let i = 1; i < pts.length; i++) {
    const p = pts[i];
    if (i === pts.length - 1) {
      d += `L${p.x} ${p.y}`;
      break;
    }
    const a = pts[i - 1],
      c = pts[i + 1],
      l1 = Math.hypot(p.x - a.x, p.y - a.y),
      l2 = Math.hypot(c.x - p.x, c.y - p.y),
      rr = Math.min(r, l1 / 2, l2 / 2);
    const s = { x: p.x - ((p.x - a.x) / l1) * rr, y: p.y - ((p.y - a.y) / l1) * rr },
      t = { x: p.x + ((c.x - p.x) / l2) * rr, y: p.y + ((c.y - p.y) / l2) * rr };
    d += `L${s.x.toFixed(1)} ${s.y.toFixed(1)}Q${p.x} ${p.y} ${t.x.toFixed(1)} ${t.y.toFixed(1)}`;
  }
  return d;
}

/**
 * Measure a path.
 *
 * Parameters
 * ----------
 * pts : Array<Object>
 *     A path.
 *
 * Returns
 * -------
 * number
 *     Its length.
 */
export const pathLength = pts => {
  let s = 0;
  for (let i = 1; i < pts.length; i++) s += Math.abs(pts[i].x - pts[i - 1].x) + Math.abs(pts[i].y - pts[i - 1].y);
  return s;
};

/**
 * Find a point part of the way along a path.
 *
 * Parameters
 * ----------
 * pts : Array<Object>
 *     A path.
 * u : number
 *     How far along, from 0 to 1.
 *
 * Returns
 * -------
 * Object
 *     The point.
 */
export function along(pts, u) {
  const L = pathLength(pts);
  let d = u * L;
  for (let i = 1; i < pts.length; i++) {
    const a = pts[i - 1],
      b = pts[i],
      l = Math.abs(b.x - a.x) + Math.abs(b.y - a.y);
    if (d <= l || i === pts.length - 1) {
      const t = l ? Math.min(1, d / l) : 0;
      return { x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t };
    }
    d -= l;
  }
  return pts[0];
}
