import { backWires, cycles } from '../model/graph.js';
import { segHits } from './geometry.js';
import { loopHull } from './hulls.js';
import { wireText } from './reserve.js';
import { LABEL_H, SPACE, labelWidth } from './sizes.js';

export function placeLabels(gr) {
  const { rects } = gr._lay,
    placed = [];
  const hitR = (a, b) => a.l < b.r && a.r > b.l && a.t < b.b && a.b > b.t;
  /* the 'loop checked' caption under each cycle's hull is an obstacle too */
  const capB = cycles(gr)
    .map(c => {
      const r = loopHull(gr, new Set(c));
      return r ? { l: r.x + 4, r: r.x + 300, t: r.y + r.h + 16 - 24, b: r.y + r.h + 16 } : null;
    })
    .filter(Boolean);
  const nodesB = capB
    .concat(gr._lay.heads)
    .map(h => ({ l: h.l - 4, r: h.r + 4, t: h.t - 4, b: h.b + 4 }))
    .concat(
      gr.nodes.flatMap(n =>
        rects(n).map(b => ({ l: b.l - SPACE.label, r: b.r + SPACE.label, t: b.t - SPACE.label, b: b.b + SPACE.label })),
      ),
    );
  /* v4.20: pin marks at both ends of every wire (the end triangle sits 8 px back from the box) are obstacles too */
  for (const e of gr.edges) {
    const P2 = e._pts;
    if (!P2 || P2.length < 2) continue;
    const z = P2[P2.length - 1],
      a = P2[P2.length - 2],
      ul = Math.hypot(z.x - a.x, z.y - a.y) || 1,
      ex = { x: z.x - ((z.x - a.x) / ul) * 8, y: z.y - ((z.y - a.y) / ul) * 8 };
    for (const q of [P2[0], ex]) nodesB.push({ l: q.x - 6, r: q.x + 6, t: q.y - 6, b: q.y + 6 });
  }
  /* a wire label either keeps clear of loop-outline and comment-frame borders or sits centred on one, like a gate where the wire leaves the group; it never half-touches a border */
  const rimOf = (l, t, rr, bb) => [
    { v: 0, y: t, a: l, b: rr },
    { v: 0, y: bb, a: l, b: rr },
    { v: 1, x: l, a: t, b: bb },
    { v: 1, x: rr, a: t, b: bb },
  ];
  const rimB = cycles(gr)
    .flatMap(c => {
      const r = loopHull(gr, new Set(c));
      return r ? rimOf(r.x, r.y, r.x + r.w, r.y + r.h).concat(rimOf(r.x, r.y, r.x + r.w, r.y + r.h + 16)) : [];
    })
    .concat(((gr._lay && gr._lay.frames) || []).flatMap(f => rimOf(f.l, f.t, f.r, f.b)));
  const es = [...gr.edges].sort((a, b) => (wireText(b, gr._gid) ? 1 : 0) - (wireText(a, gr._gid) ? 1 : 0));
  const BS = backWires(gr);
  for (const e of es) {
    const pts = e._pts;
    if (!pts) continue;
    const txt = wireText(e, gr._gid),
      dw = txt ? labelWidth((BS.has(e) ? '↺ ' : '') + txt) : 0;
    const w = txt ? labelWidth(txt) + 15 : 22,
      h = txt ? LABEL_H : 18;
    let best = null,
      bs = Infinity;
    const segs = [];
    for (let i = 1; i < pts.length; i++) {
      const a = pts[i - 1],
        b = pts[i];
      segs.push({ a, b, len: Math.abs(b.x - a.x) + Math.abs(b.y - a.y) });
    }
    const rank = [...segs].sort((x, y) => y.len - x.len);
    rank.forEach((sg, ri) => {
      const hz = sg.a.y === sg.b.y;
      for (const t of [0.5, 0.35, 0.65, 0.2, 0.8, 0.1, 0.9, 0.45, 0.55, 0.25, 0.75, 0.15, 0.85, 0.05, 0.95])
        for (const side of [0, -1, 1, -2, 2]) {
          const c0 = { x: sg.a.x + (sg.b.x - sg.a.x) * t, y: sg.a.y + (sg.b.y - sg.a.y) * t },
            c = hz ? { x: c0.x, y: c0.y + side * (h / 2 + 3) } : { x: c0.x + side * (w / 2 + 4), y: c0.y };
          const r = { l: c.x - w / 2, r: c.x + w / 2, t: c.y - h / 2, b: c.y + h / 2 };
          let s = ri * 30 + Math.abs(t - 0.5) * 40 + Math.abs(side) * 45;
          if (sg.a.x === sg.b.x && w > sg.len) s += 40;
          if (sg.a.y === sg.b.y && w > sg.len - 16) s += 220;
          nodesB.forEach(b => {
            if (hitR(r, b)) s += 2000;
          });
          const hw = txt ? dw / 2 : w / 2;
          rimB.forEach(L => {
            const m = 6;
            if (L.v) {
              if (L.x > c.x - hw - m && L.x < c.x + hw + m && r.b > L.a && r.t < L.b)
                s += Math.abs(L.x - c.x) <= w / 6 ? 25 : 1200;
            } else if (L.y > r.t - m && L.y < r.b + m && r.r > L.a && r.l < L.b)
              s += Math.abs(L.y - c.y) <= h / 6 ? 25 : 1200;
          });
          placed.forEach(b => {
            if (hitR(r, b)) s += 1500;
          });
          for (const o of gr.edges)
            if (o !== e && o._pts)
              for (let j = 1; j < o._pts.length; j++) {
                const p = o._pts[j - 1],
                  q = o._pts[j];
                if (segHits(p, q, r, 0)) s += 60;
              }
          if (s < bs) {
            bs = s;
            best = { x: c.x, y: c.y, w, h, r };
          }
        }
    });
    if (best) {
      e._lab = best;
      placed.push({ l: best.r.l - 3, r: best.r.r + 3, t: best.r.t - 3, b: best.r.b + 3 });
    }
  }
}
