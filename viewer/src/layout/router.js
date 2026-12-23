import { cycles } from '../model/graph.js';
import { pathLength, segCross, segHits, segNear, segOverlap, tidyPath } from './geometry.js';
import { loopHull } from './hulls.js';
import { placeLabels } from './labels.js';
import { BOX_H, BOX_W, SPACE } from './sizes.js';

/* ---------- router ---------- */
export function route(gr) {
  const TB = gr._lay.dir === 'TB';
  const { vg, hg, box, rects } = gr._lay,
    by = Object.fromEntries(gr.nodes.map(n => [n.id, n])),
    done = [];
  /* v4.20: loop outlines count as borders too, so a wire never runs right alongside one */
  const BRD = gr._lay.frames.concat(
    cycles(gr)
      .map(c => loopHull(gr, new Set(c)))
      .filter(Boolean)
      .map(r => ({ l: r.x, r: r.x + r.w, t: r.y, b: r.y + r.h + 16 })),
  );
  const offs = [0, SPACE.lane, -SPACE.lane, 2 * SPACE.lane, -2 * SPACE.lane];
  /* side pins stay below the title bar so they never touch the title */
  const port = (n, side, o) => {
    const p = n._p;
    return side === 'L'
      ? { x: p.x - BOX_W / 2, y: p.y + o }
      : side === 'R'
        ? { x: p.x + BOX_W / 2, y: p.y + o }
        : side === 'T'
          ? { x: p.x + o * 2, y: p.y - BOX_H / 2 - n._res.t }
          : { x: p.x + o * 2, y: p.y + BOX_H / 2 + n._res.b };
  };
  const out = (n, side, pt) => {
    const b = {
      l: n._p.x - BOX_W / 2,
      r: n._p.x + BOX_W / 2,
      t: n._p.y - BOX_H / 2 - n._res.t,
      b: n._p.y + BOX_H / 2 + n._res.b,
    };
    return side === 'L'
      ? pt.x < b.l - 6
      : side === 'R'
        ? pt.x > b.r + 6
        : side === 'T'
          ? pt.y < b.t - 6
          : pt.y > b.b + 6;
  };
  const order = [...gr.edges].sort((a, b) => {
    const k = e =>
      (['back', 'retry', 'continue'].includes(e.k) ? 1e4 : 0) +
      Math.abs(by[e.f]._p.x - by[e.t]._p.x) +
      Math.abs(by[e.f]._p.y - by[e.t]._p.y);
    return k(a) - k(b);
  });
  const one = (e, done) => {
    const A = by[e.f],
      B = by[e.t];
    if (A === B) {
      const p = A._p,
        x = p.x + BOX_W / 2,
        y = p.y;
      return [
        { x, y: y - 10 },
        { x: x + 28, y: y - 10 },
        { x: x + 28, y: y + 12 },
        { x, y: y + 12 },
      ];
    }
    const cands = [];
    const ps = [0, -16, 16];
    const H = ['L', 'R'],
      V = ['T', 'B'];
    if (Math.abs(A._p.y - B._p.y) < 1) {
      const sa = B._p.x > A._p.x ? 'R' : 'L',
        sb = sa === 'R' ? 'L' : 'R';
      for (const o of ps) cands.push([port(A, sa, o), port(B, sb, o)]);
    }
    if (Math.abs(A._p.x - B._p.x) < 1) {
      const sa = B._p.y > A._p.y ? 'B' : 'T',
        sb = sa === 'B' ? 'T' : 'B';
      for (const o of ps) cands.push([port(A, sa, o), port(B, sb, o)]);
    }
    for (const sa of H)
      for (const sb of H)
        for (const oa of ps)
          for (const ob of ps)
            for (const gx of vg)
              for (const lo of offs) {
                const pa = port(A, sa, oa),
                  pb = port(B, sb, ob),
                  x = gx + lo,
                  m1 = { x, y: pa.y },
                  m2 = { x, y: pb.y };
                if (out(A, sa, m1) && out(B, sb, m2)) cands.push([pa, m1, m2, pb]);
              }
    for (const sa of V)
      for (const sb of V)
        for (const oa of ps)
          for (const ob of ps)
            for (const gy of hg)
              for (const lo of offs) {
                const pa = port(A, sa, oa),
                  pb = port(B, sb, ob),
                  y = gy + lo,
                  m1 = { x: pa.x, y },
                  m2 = { x: pb.x, y };
                if (out(A, sa, m1) && out(B, sb, m2)) cands.push([pa, m1, m2, pb]);
              }
    for (const sa of H)
      for (const sb of V)
        for (const oa of ps)
          for (const ob of ps) {
            const pa = port(A, sa, oa),
              pb = port(B, sb, ob),
              m = { x: pb.x, y: pa.y };
            if (out(A, sa, m) && out(B, sb, m)) cands.push([pa, m, pb]);
          }
    for (const sa of V)
      for (const sb of H)
        for (const oa of ps)
          for (const ob of ps) {
            const pa = port(A, sa, oa),
              pb = port(B, sb, ob),
              m = { x: pa.x, y: pb.y };
            if (out(A, sa, m) && out(B, sb, m)) cands.push([pa, m, pb]);
          }
    /* Blueprint-style patching: out of the right-hand pin, round through gutters, into the left-hand pin */
    {
      const gR = vg.filter(x => x > A._p.x + BOX_W / 2 + 6),
        gL = vg.filter(x => x < B._p.x - BOX_W / 2 - 6);
      const x1s = gR.slice(0, 1),
        x2s = gL.slice(-1);
      for (const gx1 of x1s)
        for (const gx2 of x2s)
          for (const gy of hg)
            for (const l1 of offs)
              for (const l2 of offs)
                for (const l3 of [0, SPACE.lane, -SPACE.lane]) {
                  const pa = port(A, 'R', 0),
                    pb = port(B, 'L', 0);
                  cands.push([
                    pa,
                    { x: gx1 + l1, y: pa.y },
                    { x: gx1 + l1, y: gy + l3 },
                    { x: gx2 + l2, y: gy + l3 },
                    { x: gx2 + l2, y: pb.y },
                    pb,
                  ]);
                }
    }
    if (TB) {
      const gB = hg.filter(y => y > A._p.y + BOX_H / 2 + A._res.b + 6),
        gT = hg.filter(y => y < B._p.y - BOX_H / 2 - B._res.t - 6);
      const y1s = gB.slice(0, 1),
        y2s = gT.slice(-1);
      for (const gy1 of y1s)
        for (const gy2 of y2s)
          for (const gx of vg)
            for (const l1 of offs)
              for (const l2 of offs)
                for (const l3 of [0, SPACE.lane, -SPACE.lane]) {
                  const pa = port(A, 'B', 0),
                    pb = port(B, 'T', 0);
                  cands.push([
                    pa,
                    { x: pa.x, y: gy1 + l1 },
                    { x: gx + l3, y: gy1 + l1 },
                    { x: gx + l3, y: gy2 + l2 },
                    { x: pb.x, y: gy2 + l2 },
                    pb,
                  ]);
                }
    }
    let best = null,
      bs = Infinity;
    for (const c of cands) {
      const pts = tidyPath(c);
      if (pts.length < 2) continue;
      let s = pathLength(pts) + 26 * (pts.length - 2);
      /* a port on a side that carries chips (top: runtime pill, bottom: state/query chips) costs extra */
      const sideOf = (n, p) =>
        Math.abs(p.y - (n._p.y - BOX_H / 2 - n._res.t)) < 0.5
          ? 'T'
          : Math.abs(p.y - (n._p.y + BOX_H / 2 + n._res.b)) < 0.5
            ? 'B'
            : 'S';
      if (sideOf(A, pts[0]) === 'B' && A._res.b) s += 60;
      if (sideOf(A, pts[0]) === 'T' && A._res.t) s += 40;
      const le = pts[pts.length - 1];
      if (sideOf(B, le) === 'B' && B._res.b) s += 60;
      if (sideOf(B, le) === 'T' && B._res.t) s += 40;
      /* prefer out-pins on the right and in-pins on the left; a top/bottom pin is allowed but costs extra */
      const sx = (n, p) =>
        Math.abs(p.x - (n._p.x + BOX_W / 2)) < 0.5 ? 'R' : Math.abs(p.x - (n._p.x - BOX_W / 2)) < 0.5 ? 'L' : 'V';
      if (!TB) {
        if (sx(A, pts[0]) !== 'R') s += sx(A, pts[0]) === 'L' ? 260 : 170;
        if (sx(B, le) !== 'L') s += sx(B, le) === 'R' ? 260 : 170;
        /* a pin on the top edge would sit on the title bar: almost never */
        if (sideOf(A, pts[0]) === 'T') s += 700;
        if (sideOf(B, le) === 'T') s += 700;
      }
      /* top-to-bottom (portrait phone): out of the bottom, into the top edge above the title bar */
      else {
        if (sideOf(A, pts[0]) !== 'B') s += sideOf(A, pts[0]) === 'T' ? 700 : 170;
        if (sideOf(B, le) !== 'T') s += sideOf(B, le) === 'B' ? 260 : 170;
      }
      for (let i = 1; i < pts.length && s < bs; i++) {
        const p = pts[i - 1],
          q = pts[i];
        for (const h of gr._lay.heads) if (segHits(p, q, h, 3)) s += 2500;
        /* a wire should not cut through a comment group it has no end in */
        for (const f of gr._lay.frames)
          if (!f.ids.includes(A.id) && !f.ids.includes(B.id) && segHits(p, q, f, 2)) s += 450;
        /* nor run alongside a group's border, where its label would end up on the dashed edge */
        for (const f of BRD) {
          if (p.x === q.x) {
            const ov = Math.min(Math.max(p.y, q.y), f.b) - Math.max(Math.min(p.y, q.y), f.t);
            if (ov > 12)
              for (const x of [f.l, f.r]) {
                const d = Math.abs(p.x - x);
                if (d > 0.5 && d < 24) s += 120 + ov * 0.8;
              }
          } else if (p.y === q.y) {
            const ov = Math.min(Math.max(p.x, q.x), f.r) - Math.max(Math.min(p.x, q.x), f.l);
            if (ov > 12)
              for (const y of [f.t, f.b]) {
                const d = Math.abs(p.y - y);
                if (d > 0.5 && d < 24) s += 120 + ov * 0.8;
              }
          }
        }
        for (const n of gr.nodes) {
          const own = n === A || n === B;
          for (const [ri, b] of rects(n).entries())
            if (segHits(p, q, b, own ? (ri ? 4 : -2) : SPACE.pad)) s += own ? 900 : 3000;
        }
        for (const o of done)
          for (let j = 1; j < o.length; j++) {
            const ov = segOverlap(p, q, o[j - 1], o[j]);
            if (ov) s += 80 + ov * 4;
            else {
              const nr = segNear(p, q, o[j - 1], o[j]);
              if (nr) s += 60 + nr * 1.5;
            }
            if (segCross(p, q, o[j - 1], o[j])) s += 90;
          }
      }
      if (s < bs) {
        bs = s;
        best = pts;
      }
    }
    return best || tidyPath([A._p, B._p]);
  };
  /* pass 1 routes edges shortest first against the ones already placed; pass 2 rips up each edge and re-routes it against
    all the others (negotiated routing, as in PathFinder / ELK's libavoid post-pass), which removes most crossings and shared runs */
  const es = order.filter(e => by[e.f] && by[e.t]);
  for (const e of es) {
    e._pts = one(e, done);
    done.push(e._pts);
  }
  for (let pass = 0; pass < 2; pass++)
    for (const e of es) {
      const others = es.filter(o => o !== e).map(o => o._pts);
      e._pts = one(e, others);
    }
  placeLabels(gr);
}
