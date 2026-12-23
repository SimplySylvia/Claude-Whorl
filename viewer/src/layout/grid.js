import { cycles } from '../model/graph.js';
import { reserveOf, wireText } from './reserve.js';
import { BOX_H, BOX_W, SPACE, labelWidth } from './sizes.js';

export function placeBoxes(gr, gid, TB) {
  const X = o => (TB ? o.y : o.x),
    Y = o => (TB ? o.x : o.y);
  const mx = Math.max(...gr.nodes.map(n => Math.ceil(X(n)))),
    my = Math.max(...gr.nodes.map(n => Math.ceil(Y(n))));
  gr.nodes.forEach(n => (n._res = reserveOf(gid, n, gr)));
  const cg = Array(mx + 1).fill(SPACE.col),
    rg = Array(my + 1).fill(SPACE.row);
  const by = Object.fromEntries(gr.nodes.map(n => [n.id, n]));
  for (const e of gr.edges) {
    const a = by[e.f],
      b = by[e.t];
    if (!a || !b || !wireText(e, gid)) continue;
    const w = labelWidth(wireText(e, gid)) + 28;
    if (Y(a) === Y(b) && Math.abs(X(a) - X(b)) === 1) cg[Math.min(X(a), X(b))] = Math.max(cg[Math.min(X(a), X(b))], w);
  }
  /* chips and pills wider than a box spill into the gap to their right: widen that gap so they stay clear of the next column and of comment frames */
  for (let i = 0; i <= mx; i++) {
    const ex = Math.max(
      0,
      ...gr.nodes.filter(n => Math.floor(X(n)) === i).map(n => Math.max(n._res.w, n._res.wt) - BOX_W),
    );
    if (ex) cg[i] = Math.max(cg[i], SPACE.col + ex + (gr.comments ? 2 * SPACE.cp : 0));
  }
  for (let j = 0; j <= my; j++) {
    const rb = Math.max(0, ...gr.nodes.filter(n => Math.floor(Y(n)) === j).map(n => n._res.b)),
      rt = Math.max(0, ...gr.nodes.filter(n => Math.floor(Y(n)) === j + 1).map(n => n._res.t));
    rg[j] = SPACE.row + rb + rt;
  }
  /* at Function and Loop layers a labelled wire that leaves its comment group or loop outline gets a little more gap, so its label fits between the box and the group's border */
  if (gr.layer >= 2) {
    const grp = id => {
        const c = (gr.comments || []).find(c => c.ids.includes(id));
        return c ? c.id : null;
      },
      wid = new Set();
    for (const e of gr.edges) {
      const a = by[e.f],
        b = by[e.t],
        t = wireText(e, gid);
      const cy = cycles(gr),
        inCy = id => cy.findIndex(c => c.includes(id));
      if (!a || !b || !t || (grp(e.f) === grp(e.t) && inCy(e.f) === inCy(e.t))) continue;
      const ia = Math.floor(X(a)),
        ib = Math.floor(X(b));
      if (Math.abs(ia - ib) === 1) wid.add(Math.min(ia, ib));
    }
    wid.forEach(i => (cg[i] += 28));
  }
  /* comment boxes: room for the header above the group and a margin below it */
  const CH = SPACE.ch,
    CP = SPACE.cp;
  (gr.comments || []).forEach(c => {
    const ns = c.ids.map(i => by[i]).filter(Boolean);
    if (!ns.length) return;
    const top = Math.floor(Math.min(...ns.map(n => Y(n)))),
      bot = Math.floor(Math.max(...ns.map(n => Y(n))));
    const hasCy = cycles(gr).some(cy => cy.every(i => c.ids.includes(i)));
    if (top > 0) rg[top - 1] += CH + CP + 8 + (hasCy ? 12 : 0);
    if (bot < my) rg[bot] += CP + 6 + (hasCy ? 34 : 0);
  });
  /* an empty grid column or row (no box starts in it) shrinks to a narrow lane instead of a full box width */
  const usedC = new Set(gr.nodes.map(n => Math.floor(X(n)))),
    usedR = new Set(gr.nodes.map(n => Math.floor(Y(n))));
  /* an empty column still has to hold the labels of the wires that cross it */
  const ew = Array(mx + 1).fill(24);
  for (const e of gr.edges) {
    const a = by[e.f],
      b = by[e.t];
    if (!a || !b || !wireText(e, gid)) continue;
    const lo = Math.floor(Math.min(X(a), X(b))),
      hi = Math.floor(Math.max(X(a), X(b)));
    for (let i = lo + 1; i < hi; i++)
      if (!usedC.has(i)) ew[i] = Math.max(ew[i], labelWidth(wireText(e, gid)) + 40 - SPACE.col);
  }
  const cx = [0],
    ry = [0];
  for (let i = 1; i <= mx + 1; i++) cx[i] = cx[i - 1] + (usedC.has(i - 1) ? BOX_W : ew[i - 1]) + cg[i - 1];
  for (let j = 1; j <= my + 1; j++) ry[j] = ry[j - 1] + (usedR.has(j - 1) ? BOX_H : 12) + rg[j - 1];
  const at = (arr, v) => {
    const f = Math.floor(v);
    return arr[f] + (v - f) * (arr[f + 1] - arr[f]);
  };
  gr.nodes.forEach(n => {
    n._p = { x: at(cx, X(n)) + BOX_W / 2, y: at(ry, Y(n)) + BOX_H / 2 };
  });
  /* gutters: the middle of every gap, plus one outside each edge of the graph */
  const box = n => ({
    l: n._p.x - BOX_W / 2,
    r: n._p.x - BOX_W / 2 + n._res.w,
    t: n._p.y - BOX_H / 2 - n._res.t,
    b: n._p.y + BOX_H / 2 + n._res.b,
  });
  const vg = [cx[0] - SPACE.col / 2],
    hg = [ry[0] - SPACE.row / 2 - 26];
  for (let i = 0; i < mx; i++) vg.push(cx[i] + BOX_W + cg[i] / 2);
  vg.push(cx[mx] + BOX_W + SPACE.col / 2);
  for (let j = 0; j < my; j++) {
    const bot = Math.max(ry[j] + BOX_H, ...gr.nodes.filter(n => Math.floor(Y(n)) === j).map(n => box(n).b)),
      top = Math.min(ry[j + 1], ...gr.nodes.filter(n => Math.floor(Y(n)) === j + 1).map(n => box(n).t));
    hg.push((bot + top) / 2);
  }
  hg.push(Math.max(...gr.nodes.map(n => box(n).b)) + SPACE.row / 2);
  const rects = n => {
    const p = n._p,
      R = n._res,
      o = [{ l: p.x - BOX_W / 2, r: p.x + BOX_W / 2, t: p.y - BOX_H / 2, b: p.y + BOX_H / 2 }];
    if (R.t) o.push({ l: p.x - BOX_W / 2, r: p.x - BOX_W / 2 + R.wt, t: p.y - BOX_H / 2 - R.t, b: p.y - BOX_H / 2 });
    if (R.b) o.push({ l: p.x - BOX_W / 2, r: p.x - BOX_W / 2 + R.w, t: p.y + BOX_H / 2, b: p.y + BOX_H / 2 + R.b });
    return o;
  };
  const frames = (gr.comments || [])
    .map(c => {
      const ns = c.ids.map(i => by[i]).filter(Boolean);
      if (!ns.length) return null;
      const rs = ns.flatMap(rects);
      /* a loop outline (hull, 16 px out, caption below) inside the group must sit fully inside its frame, 8 px clear */
      const ids = new Set(c.ids);
      for (const cy of cycles(gr))
        if (cy.every(i => ids.has(i))) {
          const cr = cy.map(i => by[i]).flatMap(rects);
          rs.push({
            l: Math.min(...cr.map(r => r.l)) - 24,
            r: Math.max(...cr.map(r => r.r)) + 24,
            t: Math.min(...cr.map(r => r.t)) - 24,
            b: Math.max(...cr.map(r => r.b)) + 42,
          });
        }
      return {
        ...c,
        n: ns.length,
        l: Math.min(...rs.map(r => r.l)) - CP,
        r: Math.max(...rs.map(r => r.r)) + CP,
        t: Math.min(...rs.map(r => r.t)) - CP - CH,
        b: Math.max(...rs.map(r => r.b)) + CP,
      };
    })
    .filter(Boolean);
  const all = gr.nodes.flatMap(rects).concat(frames);
  return {
    vg,
    hg,
    box,
    rects,
    frames,
    // The title sits across the frame's top edge.
    heads: frames.map(f => ({ l: f.l, r: f.r, t: f.t - 14, b: f.t + CH })),
    dir: TB ? 'TB' : 'LR',
    ext: {
      l: Math.min(...all.map(r => r.l)),
      r: Math.max(...all.map(r => r.r)),
      t: Math.min(...all.map(r => r.t)),
      b: Math.max(...all.map(r => r.b)),
    },
  };
}
