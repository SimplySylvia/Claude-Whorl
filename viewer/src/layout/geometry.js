import { BOX_H, BOX_W, GRID_H, GRID_W, SPACE } from './sizes.js';

export const centre = n => n._p || { x: n.x * GRID_W + BOX_W / 2, y: n.y * GRID_H + BOX_H / 2 };

/* ---------- geometry helpers ---------- */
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

/* parallel runs closer than a lane, or end to end on the same line (with 10 px slack), read as one wire: penalise them */
export const segNear = (p, q, s, u) => {
  const sl = 10;
  if (p.y === q.y && s.y === u.y) {
    const d = Math.abs(p.y - s.y);
    if (d >= SPACE.lane - 1) return 0;
    const a0 = Math.min(p.x, q.x) - sl,
      a1 = Math.max(p.x, q.x) + sl,
      b0 = Math.min(s.x, u.x),
      b1 = Math.max(s.x, u.x);
    return Math.max(0, Math.min(a1, b1) - Math.max(a0, b0));
  }
  if (p.x === q.x && s.x === u.x) {
    const d = Math.abs(p.x - s.x);
    if (d >= SPACE.lane - 1) return 0;
    const a0 = Math.min(p.y, q.y) - sl,
      a1 = Math.max(p.y, q.y) + sl,
      b0 = Math.min(s.y, u.y),
      b1 = Math.max(s.y, u.y);
    return Math.max(0, Math.min(a1, b1) - Math.max(a0, b0));
  }
  return 0;
};

export const segOverlap = (p, q, s, u) => {
  /* collinear and within a lane of each other */
  if (p.y === q.y && s.y === u.y && Math.abs(p.y - s.y) < SPACE.lane - 1) {
    const a0 = Math.min(p.x, q.x),
      a1 = Math.max(p.x, q.x),
      b0 = Math.min(s.x, u.x),
      b1 = Math.max(s.x, u.x);
    return Math.max(0, Math.min(a1, b1) - Math.max(a0, b0));
  }
  if (p.x === q.x && s.x === u.x && Math.abs(p.x - s.x) < SPACE.lane - 1) {
    const a0 = Math.min(p.y, q.y),
      a1 = Math.max(p.y, q.y),
      b0 = Math.min(s.y, u.y),
      b1 = Math.max(s.y, u.y);
    return Math.max(0, Math.min(a1, b1) - Math.max(a0, b0));
  }
  return 0;
};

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

export const pathLength = pts => {
  let s = 0;
  for (let i = 1; i < pts.length; i++) s += Math.abs(pts[i].x - pts[i - 1].x) + Math.abs(pts[i].y - pts[i - 1].y);
  return s;
};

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
