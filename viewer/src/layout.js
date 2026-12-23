import { G, QCHIP, RT, RTE, SMFNS, SMLOOP, SMSYS, SMW } from './data/index.js';
import { NH, NW, backSet, loopHull } from './map.js';
import { SMN, frps, rtText } from './views.js';
import { app } from './shell.js';
import { cycles } from './state.js';

/* ================= LAYOUT AND ORTHOGONAL ROUTING =================
   Ideas taken from ELK Layered / Graphviz dot, simplified for small grid graphs:
   1. Reserve space before routing: a column gap grows to fit the widest label that must sit in it, and a row gap grows to fit
      the chips drawn under its boxes (the "label dummy node" idea: labels are part of layout, not pasted on afterwards).
   2. Route edges orthogonally through the gutters between rows and columns. Each candidate route is scored on length, bends,
      boxes it would cross (forbidden), segments it would share with an earlier edge (lanes are offset instead) and crossings.
   3. Place each label ON its edge with a solid backing (on-edge strategy), trying positions along every segment and keeping the
      first one that touches no box, chip or other label. Spacing values follow ELK's defaults scaled up for touch (see SPACE). */
export const SPACE = { col: 100, row: 84, pad: 14, lane: 16, label: 6, r: 10, ch: 28, cp: 18 };
export const LW = t => Math.round(String(t).length * 6.9 + 22),
  LH = 22;
const CHW = t => Math.min(250, t.length * 6.9 + 22);
function reserveOf(gid, n, gr) {
  const k = gid + '#' + n.id;
  let b = 0,
    t = 0,
    w = NW;
  const W = x => {
    w = Math.max(w, x);
  };
  if (SMFNS[gid] && gr.nodes[0] === n) {
    b += 22;
    W(CHW(SMFNS[gid]));
  }
  if (SMW[k]) {
    b += 22;
    const v = SMW[k];
    W(CHW(`◆ ${SMN[v[0]] || G[v[0]].title}: ${v[3] || ''} → ${v[1]}`));
  }
  if (gid === 'system' && SMSYS[n.id]) {
    b += 22;
    W(CHW(`◆ ${G[SMSYS[n.id][0]].title} · 2 issues`));
  }
  if (gr.lens === 'index' && n.child) b += 22;
  if (QCHIP[k]) {
    b += 22;
    W(CHW('⛁ ' + QCHIP[k][0]));
  }
  if (SMLOOP[k]) {
    b += 26;
    W(214);
  }
  let wt = NW;
  if (RT[k]) {
    t = 40;
    wt = Math.max(NW, CHW(rtText(RT[k])));
  }
  return { t, b: b ? b + 6 : 0, w, wt };
}
function edgeText(e, gid) {
  const base = (e.l || '') + (e.max ? ' (max ' + e.max + ')' : '');
  const r = gid && RTE[gid + '#' + e.f + '>' + e.t];
  return r ? base + (base ? ' · ' : '') + frps(r) : base;
}
/* orientation: left-to-right everywhere, except on a portrait phone, where a graph is laid out top-to-bottom when that
   lets it fit the screen at a larger, readable scale (ELK's "direction" option, picked per graph from the viewport) */
export function viewKey() {
  const a = typeof app !== 'undefined' && app;
  if (!a || !a.clientWidth) return 'LR';
  return a.clientWidth <= 760 && a.clientHeight > a.clientWidth * 1.15 ? 'P' : 'LR';
}
export function layoutGraph(gr, gid) {
  if (!gr || !gr.nodes) return gr;
  const vk = viewKey();
  if (gr._lay && gr._vk === vk) return gr;
  gr._gid = gid;
  gr._vk = vk;
  /* portrait phones keep the tighter v4.15 gaps between columns: the width is what decides the readable fit scale there */
  SPACE.col = vk === 'P' ? 84 : 100;
  SPACE.row = vk === 'P' ? 76 : 84;
  /* a phone fits the width and scrolls the height, so the orientation that is narrower wins */
  const fitK = l => Math.min(1, (app.clientWidth - 16) / (l.ext.r - l.ext.l + 60));
  const snap = () => gr.nodes.map(n => ({ ...n._p }));
  let lay = layoutDir(gr, gid, false);
  if (vk === 'P' && !gr.noFlip) {
    const lt = layoutDir(gr, gid, true);
    if (fitK(lt) > fitK(lay) * 1.08) lay = lt;
    else {
      lay = layoutDir(gr, gid, false);
    }
  }
  gr._lay = lay;
  gr._dir = lay.dir;
  route(gr);
  return gr;
}
function layoutDir(gr, gid, TB) {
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
    if (!a || !b || !edgeText(e, gid)) continue;
    const w = LW(edgeText(e, gid)) + 28;
    if (Y(a) === Y(b) && Math.abs(X(a) - X(b)) === 1) cg[Math.min(X(a), X(b))] = Math.max(cg[Math.min(X(a), X(b))], w);
  }
  /* chips and pills wider than a box spill into the gap to their right: widen that gap so they stay clear of the next column and of comment frames */
  for (let i = 0; i <= mx; i++) {
    const ex = Math.max(
      0,
      ...gr.nodes.filter(n => Math.floor(X(n)) === i).map(n => Math.max(n._res.w, n._res.wt) - NW),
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
        t = edgeText(e, gid);
      const cy = typeof cycles === 'function' ? cycles(gr) : [],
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
    const hasCy = (typeof cycles === 'function' ? cycles(gr) : []).some(cy => cy.every(i => c.ids.includes(i)));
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
    if (!a || !b || !edgeText(e, gid)) continue;
    const lo = Math.floor(Math.min(X(a), X(b))),
      hi = Math.floor(Math.max(X(a), X(b)));
    for (let i = lo + 1; i < hi; i++) if (!usedC.has(i)) ew[i] = Math.max(ew[i], LW(edgeText(e, gid)) + 40 - SPACE.col);
  }
  const cx = [0],
    ry = [0];
  for (let i = 1; i <= mx + 1; i++) cx[i] = cx[i - 1] + (usedC.has(i - 1) ? NW : ew[i - 1]) + cg[i - 1];
  for (let j = 1; j <= my + 1; j++) ry[j] = ry[j - 1] + (usedR.has(j - 1) ? NH : 12) + rg[j - 1];
  const at = (arr, v) => {
    const f = Math.floor(v);
    return arr[f] + (v - f) * (arr[f + 1] - arr[f]);
  };
  gr.nodes.forEach(n => {
    n._p = { x: at(cx, X(n)) + NW / 2, y: at(ry, Y(n)) + NH / 2 };
  });
  /* gutters: the middle of every gap, plus one outside each edge of the graph */
  const box = n => ({
    l: n._p.x - NW / 2,
    r: n._p.x - NW / 2 + n._res.w,
    t: n._p.y - NH / 2 - n._res.t,
    b: n._p.y + NH / 2 + n._res.b,
  });
  const vg = [cx[0] - SPACE.col / 2],
    hg = [ry[0] - SPACE.row / 2 - 26];
  for (let i = 0; i < mx; i++) vg.push(cx[i] + NW + cg[i] / 2);
  vg.push(cx[mx] + NW + SPACE.col / 2);
  for (let j = 0; j < my; j++) {
    const bot = Math.max(ry[j] + NH, ...gr.nodes.filter(n => Math.floor(Y(n)) === j).map(n => box(n).b)),
      top = Math.min(ry[j + 1], ...gr.nodes.filter(n => Math.floor(Y(n)) === j + 1).map(n => box(n).t));
    hg.push((bot + top) / 2);
  }
  hg.push(Math.max(...gr.nodes.map(n => box(n).b)) + SPACE.row / 2);
  const rects = n => {
    const p = n._p,
      R = n._res,
      o = [{ l: p.x - NW / 2, r: p.x + NW / 2, t: p.y - NH / 2, b: p.y + NH / 2 }];
    if (R.t) o.push({ l: p.x - NW / 2, r: p.x - NW / 2 + R.wt, t: p.y - NH / 2 - R.t, b: p.y - NH / 2 });
    if (R.b) o.push({ l: p.x - NW / 2, r: p.x - NW / 2 + R.w, t: p.y + NH / 2, b: p.y + NH / 2 + R.b });
    return o;
  };
  const frames = (gr.comments || [])
    .map(c => {
      const ns = c.ids.map(i => by[i]).filter(Boolean);
      if (!ns.length) return null;
      const rs = ns.flatMap(rects);
      /* a loop outline (hull, 16 px out, caption below) inside the group must sit fully inside its frame, 8 px clear */
      const ids = new Set(c.ids);
      for (const cy of typeof cycles === 'function' ? cycles(gr) : [])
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
const segNear = (p, q, s, u) => {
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
const segOverlap = (p, q, s, u) => {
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
const segCross = (p, q, s, u) => {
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
function clean(pts) {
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
const plen = pts => {
  let s = 0;
  for (let i = 1; i < pts.length; i++) s += Math.abs(pts[i].x - pts[i - 1].x) + Math.abs(pts[i].y - pts[i - 1].y);
  return s;
};
export function along(pts, u) {
  const L = plen(pts);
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
/* ---------- router ---------- */
function route(gr) {
  const TB = gr._lay.dir === 'TB';
  const { vg, hg, box, rects } = gr._lay,
    by = Object.fromEntries(gr.nodes.map(n => [n.id, n])),
    done = [];
  /* v4.20: loop outlines count as borders too, so a wire never runs right alongside one */
  const BRD = gr._lay.frames.concat(
    (typeof cycles === 'function' ? cycles(gr) : [])
      .map(c => loopHull(gr, new Set(c)))
      .filter(Boolean)
      .map(r => ({ l: r.x, r: r.x + r.w, t: r.y, b: r.y + r.h + 16 })),
  );
  const offs = [0, SPACE.lane, -SPACE.lane, 2 * SPACE.lane, -2 * SPACE.lane];
  /* side pins stay below the title bar so they never touch the title */
  const port = (n, side, o) => {
    const p = n._p;
    return side === 'L'
      ? { x: p.x - NW / 2, y: p.y + o }
      : side === 'R'
        ? { x: p.x + NW / 2, y: p.y + o }
        : side === 'T'
          ? { x: p.x + o * 2, y: p.y - NH / 2 - n._res.t }
          : { x: p.x + o * 2, y: p.y + NH / 2 + n._res.b };
  };
  const out = (n, side, pt) => {
    const b = { l: n._p.x - NW / 2, r: n._p.x + NW / 2, t: n._p.y - NH / 2 - n._res.t, b: n._p.y + NH / 2 + n._res.b };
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
        x = p.x + NW / 2,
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
      const gR = vg.filter(x => x > A._p.x + NW / 2 + 6),
        gL = vg.filter(x => x < B._p.x - NW / 2 - 6);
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
      const gB = hg.filter(y => y > A._p.y + NH / 2 + A._res.b + 6),
        gT = hg.filter(y => y < B._p.y - NH / 2 - B._res.t - 6);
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
      const pts = clean(c);
      if (pts.length < 2) continue;
      let s = plen(pts) + 26 * (pts.length - 2);
      /* a port on a side that carries chips (top: runtime pill, bottom: state/query chips) costs extra */
      const sideOf = (n, p) =>
        Math.abs(p.y - (n._p.y - NH / 2 - n._res.t)) < 0.5
          ? 'T'
          : Math.abs(p.y - (n._p.y + NH / 2 + n._res.b)) < 0.5
            ? 'B'
            : 'S';
      if (sideOf(A, pts[0]) === 'B' && A._res.b) s += 60;
      if (sideOf(A, pts[0]) === 'T' && A._res.t) s += 40;
      const le = pts[pts.length - 1];
      if (sideOf(B, le) === 'B' && B._res.b) s += 60;
      if (sideOf(B, le) === 'T' && B._res.t) s += 40;
      /* prefer out-pins on the right and in-pins on the left; a top/bottom pin is allowed but costs extra */
      const sx = (n, p) =>
        Math.abs(p.x - (n._p.x + NW / 2)) < 0.5 ? 'R' : Math.abs(p.x - (n._p.x - NW / 2)) < 0.5 ? 'L' : 'V';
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
    return best || clean([A._p, B._p]);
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
function placeLabels(gr) {
  const { rects } = gr._lay,
    placed = [];
  const hitR = (a, b) => a.l < b.r && a.r > b.l && a.t < b.b && a.b > b.t;
  /* the 'loop checked' caption under each cycle's hull is an obstacle too */
  const capB = (typeof cycles === 'function' ? cycles(gr) : [])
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
  const rimB = (typeof cycles === 'function' ? cycles(gr) : [])
    .flatMap(c => {
      const r = loopHull(gr, new Set(c));
      return r ? rimOf(r.x, r.y, r.x + r.w, r.y + r.h).concat(rimOf(r.x, r.y, r.x + r.w, r.y + r.h + 16)) : [];
    })
    .concat(((gr._lay && gr._lay.frames) || []).flatMap(f => rimOf(f.l, f.t, f.r, f.b)));
  const es = [...gr.edges].sort((a, b) => (edgeText(b, gr._gid) ? 1 : 0) - (edgeText(a, gr._gid) ? 1 : 0));
  const BS = typeof backSet === 'function' ? backSet(gr) : new Set();
  for (const e of es) {
    const pts = e._pts;
    if (!pts) continue;
    const txt = edgeText(e, gr._gid),
      dw = txt ? LW((BS.has(e) ? '↺ ' : '') + txt) : 0;
    const w = txt ? LW(txt) + 15 : 22,
      h = txt ? LH : 18;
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
/* every graph is laid out at boot (8-events.js), after all data and chip tables exist */
export function ensureLayout(gid) {
  return layoutGraph(G[gid], gid);
}
