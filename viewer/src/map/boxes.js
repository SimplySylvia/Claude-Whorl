import { S } from '../core/state.js';
import { RT } from '../data/index.js';
import { BOX_H, BOX_W } from '../layout/sizes.js';
import { playStep } from '../views/play.js';

/* corner radius of a box card, shared by nodeShape and drawFx so every ring and overlay stays concentric with it */
export function boxRadius(n) {
  return n.kind === 'state' ? 22 : 16;
}

/** A box: a card tinted by its kind, its outline (which a finding colours) and the ring that shows it is selected. */
export function boxShape(n, p) {
  const x = p.x - BOX_W / 2,
    y = p.y - BOX_H / 2;
  if (n.kind === 'db' || n.kind === 'table') return dbShape(x, y);
  const rx = boxRadius(n),
    card = cls => `<rect class="${cls}" x="${x}" y="${y}" width="${BOX_W}" height="${BOX_H}" rx="${rx}"/>`;
  return `${card('body')}${card('hd')}${card('ol')}<rect class="selr" x="${x - 6}" y="${y - 6}" width="${BOX_W + 12}" height="${BOX_H + 12}" rx="${rx + 6}"/>`;
}

/** A database is a real cylinder. Its lid is its own ellipse, and the title sits on the drum below it. */
function dbShape(x, y) {
  const R = BOX_W / 2,
    ry = 11,
    cx = x + R,
    d = `M${x} ${y + ry}a${R} ${ry} 0 0 1 ${BOX_W} 0v${BOX_H - 2 * ry}a${R} ${ry} 0 0 1 ${-BOX_W} 0z`;
  return `<path class="body" d="${d}"/><path class="hd" d="${d}"/><ellipse class="lid" cx="${cx}" cy="${y + ry}" rx="${R - 1}" ry="${ry - 1}"/><path class="ol" d="${d}M${x} ${y + ry}a${R} ${ry} 0 0 0 ${BOX_W} 0"/><rect class="selr" x="${x - 5}" y="${y - 5}" width="${BOX_W + 10}" height="${BOX_H + 10}" rx="16"/>`;
}

export const KIND_GLYPHS = {
  entry: '▶',
  emit: '⇢',
  state: '◆',
  timer: '◷',
  wait: '‖',
  exit: '↩',
  fn: 'ƒ',
  loop: '↻',
  ext: '⇄',
  queue: '≡',
  table: '⛁',
};

/* node kinds → colour family + badge (Blueprint-style title bars, in our own palette) */
export const kindClass = n =>
  n.kind === 'entry'
    ? 'entry'
    : n.kind === 'loop'
      ? 'loop'
      : n.kind === 'state'
        ? 'state'
        : n.kind === 'db' || n.kind === 'table'
          ? 'db'
          : n.kind === 'queue' || n.kind === 'emit'
            ? 'async'
            : n.kind === 'ext'
              ? 'ext'
              : n.kind === 'timer' || n.kind === 'wait'
                ? 'timer'
                : n.io
                  ? 'io'
                  : 'fn';

export const kindBadge = (n, gr) =>
  ({
    table: 'TABLE',
    entry: 'ENTRY',
    loop: 'LOOP',
    state: 'STATE',
    db: n.kind === 'table' ? 'TABLE' : 'DB',
    queue: 'QUEUE',
    emit: 'EVENT',
    ext: n.traceOnly ? 'TRACE' : 'EXT',
    timer: 'TIMER',
    wait: 'WAIT',
    exit: /^enter/.test(n.label) ? 'ENTER' : 'EXIT',
    fn: 'FN',
  })[n.kind] || (n.io ? 'I/O' : gr && gr.layer === 0 ? 'SERVICE' : gr && gr.layer === 3 ? 'STEP' : 'STEP');

/* ---------- drawing hooks used by render() ---------- */
export function boxClasses(n) {
  const st = S.play && playStep();
  let c = '';
  if (st && st.g === S.cur && st.n === n.id) c += ' playing' + (st.err ? ' perr' : '');
  if (S.mode === 'runtime') {
    const r = RT[S.cur + '#' + n.id];
    if (r && r.budget && r.p95 > r.budget) c += ' slow';
  }
  if (n.terminal) c += ' term';
  if (n.dead) c += ' dead';
  if (n.unknown) c += ' unk';
  if (n.possible) c += ' poss';
  return c;
}
