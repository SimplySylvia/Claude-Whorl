import { cycles } from '../model/graph.js';
import { reserveOf, wireText } from './reserve.js';
import { BOX_H, BOX_W, SPACE, labelWidth } from './sizes.js';

export function placeBoxes(gr, gid, TB) {
  gr.nodes.forEach(n => (n._res = reserveOf(gid, n, gr)));
  const grid = readGrid(gr, gid, TB),
    gaps = { columns: columnGaps(gr, grid), rows: rowGaps(gr, grid) },
    { lefts, tops } = trackStarts(gr, grid, gaps);
  gr.nodes.forEach(n => {
    n._p = { x: between(lefts, grid.column(n)) + BOX_W / 2, y: between(tops, grid.row(n)) + BOX_H / 2 };
  });
  const frames = groupFrames(gr, grid.by),
    all = gr.nodes.flatMap(rects).concat(frames);
  return {
    ...gutters(gr, grid, gaps, lefts, tops),
    rects,
    frames,
    // The title sits across the frame's top edge.
    heads: frames.map(f => ({ l: f.l, r: f.r, t: f.t - 14, b: f.t + SPACE.ch })),
    dir: TB ? 'TB' : 'LR',
    ext: bounds(all),
  };
}

function readGrid(gr, gid, TB) {
  const column = n => (TB ? n.y : n.x),
    row = n => (TB ? n.x : n.y),
    by = Object.fromEntries(gr.nodes.map(n => [n.id, n]));
  const wires = gr.edges
    .map(e => ({ a: by[e.f], b: by[e.t], text: wireText(e, gid) }))
    .filter(({ a, b, text }) => a && b && text)
    .map(({ a, b, text }) => ({
      a,
      b,
      level: row(a) === row(b),
      from: Math.min(column(a), column(b)),
      to: Math.max(column(a), column(b)),
      width: labelWidth(text),
    }));
  return {
    column,
    row,
    by,
    wires,
    lastColumn: Math.max(...gr.nodes.map(n => Math.ceil(column(n)))),
    lastRow: Math.max(...gr.nodes.map(n => Math.ceil(row(n)))),
  };
}

function columnGaps(gr, { column, wires, lastColumn }) {
  const gaps = Array(lastColumn + 1).fill(SPACE.col);
  for (const w of wires) if (w.level && w.to - w.from === 1) gaps[w.from] = Math.max(gaps[w.from], w.width + 28);
  // Chips wider than their box spill into the gap to its right, and have to stay clear of the next column and of group frames.
  for (let i = 0; i <= lastColumn; i++) {
    const inColumn = gr.nodes.filter(n => Math.floor(column(n)) === i),
      spill = Math.max(0, ...inColumn.map(n => Math.max(n._res.w, n._res.wt) - BOX_W));
    if (spill) gaps[i] = Math.max(gaps[i], SPACE.col + spill + (gr.comments ? 2 * SPACE.cp : 0));
  }
  // On a function or loop picture, a label has to fit between a box and the border of the group or loop its wire leaves.
  if (gr.layer >= 2) {
    const loops = cycles(gr),
      groupOf = id => gr.comments?.find(c => c.ids.includes(id))?.id,
      loopOf = id => loops.findIndex(c => c.includes(id));
    const crossing = wires.filter(({ a, b }) => groupOf(a.id) !== groupOf(b.id) || loopOf(a.id) !== loopOf(b.id));
    const widen = crossing
      .map(({ from, to }) => [Math.floor(from), Math.floor(to)])
      .filter(([from, to]) => to - from === 1)
      .map(([from]) => from);
    new Set(widen).forEach(i => (gaps[i] += 28));
  }
  return gaps;
}

function rowGaps(gr, { row, by, lastRow }) {
  const inRow = j => gr.nodes.filter(n => Math.floor(row(n)) === j);
  const gaps = Array.from(
    { length: lastRow + 1 },
    (_, j) => SPACE.row + Math.max(0, ...inRow(j).map(n => n._res.b)) + Math.max(0, ...inRow(j + 1).map(n => n._res.t)),
  );
  // A group needs room for its title above it and a margin below it.
  for (const c of gr.comments ?? []) {
    const rows = c.ids.filter(id => by[id]).map(id => Math.floor(row(by[id])));
    if (!rows.length) continue;
    const top = Math.min(...rows),
      bottom = Math.max(...rows),
      holdsLoop = cycles(gr).some(cycle => cycle.every(id => c.ids.includes(id)));
    if (top > 0) gaps[top - 1] += SPACE.ch + SPACE.cp + 8 + (holdsLoop ? 12 : 0);
    if (bottom < lastRow) gaps[bottom] += SPACE.cp + 6 + (holdsLoop ? 34 : 0);
  }
  return gaps;
}

function trackStarts(gr, { column, row, wires, lastColumn, lastRow }, gaps) {
  const usedColumns = new Set(gr.nodes.map(n => Math.floor(column(n)))),
    usedRows = new Set(gr.nodes.map(n => Math.floor(row(n)))),
    laneWidth = Array(lastColumn + 1).fill(24);
  // An empty column still has to hold the labels of the wires that cross it.
  for (const w of wires)
    for (let i = Math.floor(w.from) + 1; i < Math.floor(w.to); i++)
      if (!usedColumns.has(i)) laneWidth[i] = Math.max(laneWidth[i], w.width + 40 - SPACE.col);
  const lefts = [0],
    tops = [0];
  for (let i = 0; i <= lastColumn; i++)
    lefts.push(lefts[i] + (usedColumns.has(i) ? BOX_W : laneWidth[i]) + gaps.columns[i]);
  for (let j = 0; j <= lastRow; j++) tops.push(tops[j] + (usedRows.has(j) ? BOX_H : 12) + gaps.rows[j]);
  return { lefts, tops };
}

function between(starts, at) {
  const whole = Math.floor(at);
  return starts[whole] + (at - whole) * (starts[whole + 1] - starts[whole]);
}

function gutters(gr, { row, lastColumn, lastRow }, gaps, lefts, tops) {
  const top = n => n._p.y - BOX_H / 2 - n._res.t,
    bottom = n => n._p.y + BOX_H / 2 + n._res.b,
    inRow = j => gr.nodes.filter(n => Math.floor(row(n)) === j);
  const vg = [lefts[0] - SPACE.col / 2],
    hg = [tops[0] - SPACE.row / 2 - 26];
  for (let i = 0; i < lastColumn; i++) vg.push(lefts[i] + BOX_W + gaps.columns[i] / 2);
  vg.push(lefts[lastColumn] + BOX_W + SPACE.col / 2);
  for (let j = 0; j < lastRow; j++) {
    const above = Math.max(tops[j] + BOX_H, ...inRow(j).map(bottom)),
      below = Math.min(tops[j + 1], ...inRow(j + 1).map(top));
    hg.push((above + below) / 2);
  }
  hg.push(Math.max(...gr.nodes.map(bottom)) + SPACE.row / 2);
  return { vg, hg };
}

function rects(n) {
  const { x, y } = n._p,
    { t, b, w, wt } = n._res,
    left = x - BOX_W / 2,
    top = y - BOX_H / 2,
    bottom = y + BOX_H / 2,
    out = [{ l: left, r: x + BOX_W / 2, t: top, b: bottom }];
  if (t) out.push({ l: left, r: left + wt, t: top - t, b: top });
  if (b) out.push({ l: left, r: left + w, t: bottom, b: bottom + b });
  return out;
}

const bounds = list => ({
  l: Math.min(...list.map(r => r.l)),
  r: Math.max(...list.map(r => r.r)),
  t: Math.min(...list.map(r => r.t)),
  b: Math.max(...list.map(r => r.b)),
});

function groupFrames(gr, by) {
  const frames = [];
  for (const c of gr.comments ?? []) {
    const inside = c.ids.map(id => by[id]).filter(Boolean);
    if (!inside.length) continue;
    const parts = inside.flatMap(rects);
    // A loop's outline is 16 px out with a caption below it, and has to sit 8 px inside the frame.
    for (const cycle of cycles(gr).filter(ids => ids.every(id => c.ids.includes(id)))) {
      const { l, r, t, b } = bounds(cycle.map(id => by[id]).flatMap(rects));
      parts.push({ l: l - 24, r: r + 24, t: t - 24, b: b + 42 });
    }
    const { l, r, t, b } = bounds(parts);
    frames.push({
      ...c,
      n: inside.length,
      l: l - SPACE.cp,
      r: r + SPACE.cp,
      t: t - SPACE.cp - SPACE.ch,
      b: b + SPACE.cp,
    });
  }
  return frames;
}
