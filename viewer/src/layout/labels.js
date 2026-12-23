import { backWires, cycles } from '../model/graph.js';
import { segHits } from './geometry.js';
import { loopHull } from './hulls.js';
import { wireText } from './reserve.js';
import { LABEL_H, SPACE, labelWidth } from './sizes.js';

const SPOTS = [0.5, 0.35, 0.65, 0.2, 0.8, 0.1, 0.9, 0.45, 0.55, 0.25, 0.75, 0.15, 0.85, 0.05, 0.95];
const SIDES = [0, -1, 1, -2, 2];

const grow = (r, by) => ({ l: r.l - by, r: r.r + by, t: r.t - by, b: r.b + by });
const touches = (a, b) => a.l < b.r && a.r > b.l && a.t < b.b && a.b > b.t;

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

function bestSpot(pts, size, taken) {
  const segments = pts
    .slice(1)
    .map((b, i) => ({ a: pts[i], b, length: Math.abs(b.x - pts[i].x) + Math.abs(b.y - pts[i].y) }))
    .sort((x, y) => y.length - x.length);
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

function labelAt({ a, b }, t, side, { w, h }) {
  let x = a.x + (b.x - a.x) * t,
    y = a.y + (b.y - a.y) * t;
  if (a.y === b.y) y += side * (h / 2 + 3);
  else x += side * (w / 2 + 4);
  return { x, y, w, h, r: { l: x - w / 2, r: x + w / 2, t: y - h / 2, b: y + h / 2 } };
}

function spotCost({ x, y, r }, { a, b, length }, { w, h, drawn }, { solid, edges, placed, others }) {
  let cost = 0;
  if (a.x === b.x && w > length) cost += 40;
  if (a.y === b.y && w > length - 16) cost += 220;
  for (const s of solid) if (touches(r, s)) cost += 2000;
  for (const p of placed) if (touches(r, p)) cost += 1500;
  for (const line of edges) {
    const gap = Math.abs(line.upright ? line.at - x : line.at - y),
      near = line.upright
        ? gap < drawn / 2 + 6 && r.b > line.from && r.t < line.to
        : gap < h / 2 + 6 && r.r > line.from && r.l < line.to;
    if (near) cost += gap <= (line.upright ? w : h) / 6 ? 25 : 1200;
  }
  for (const other of others)
    for (let i = 1; i < other.length; i++) if (segHits(other[i - 1], other[i], r, 0)) cost += 60;
  return cost;
}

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
    ...ends.map(({ x, y }) => grow({ l: x, r: x, t: y, b: y }, 6)),
  ];
}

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
