/** Draw the boxes. */

import { esc } from '../core/dom.js';
import { S } from '../core/state.js';
import { G, RT } from '../data/index.js';
import { centre } from '../layout/geometry.js';
import { BOX_H, BOX_W, TITLE_H } from '../layout/sizes.js';
import { SEVERITY_CLASSES, SEVERITY_NAMES, findingsBeneath, wayTo } from '../model/findings.js';
import { kids } from '../model/graph.js';
import { HEAT_WORDS, healthOf } from '../model/health.js';
import { saidName, saidOf } from '../model/names.js';
import { techOf } from '../model/tech.js';
import { playStep } from '../views/play.js';
import { boxTitle, subtitleSVG, titleSVG } from './box-title.js';
import { boxLogo, icon, logoTile, pictogramFor } from './icons.js';
import { LOGO } from './logos.js';
import { severityShape } from './severity.js';
import { detailStrip, farStrip } from './strips.js';

/**
 * Tell how round a box's corners are, so that every ring around it follows them.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 *
 * Returns
 * -------
 * number
 *     The radius.
 */
export function boxRadius(n) {
  return n.kind === 'state' ? 22 : 16;
}

/**
 * Draw a box's card: a fill in the colour of its kind, an outline a finding can colour, and the ring that shows it is
 * selected.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 * p : Object
 *     Its centre.
 *
 * Returns
 * -------
 * string
 *     SVG.
 */
function boxShape(n, p) {
  const x = p.x - BOX_W / 2,
    y = p.y - BOX_H / 2;
  if (isStore(n)) return dbShape(x, y);
  const rx = boxRadius(n),
    card = cls => `<rect class="${cls}" x="${x}" y="${y}" width="${BOX_W}" height="${BOX_H}" rx="${rx}"/>`;
  return `${card('body')}${card('hd')}${card('ol')}<rect class="selr" x="${x - 6}" y="${y - 6}" width="${BOX_W + 12}" height="${BOX_H + 12}" rx="${rx + 6}"/>`;
}

/**
 * Draw a database as a cylinder. The title sits on the drum, below the lid.
 *
 * Parameters
 * ----------
 * x : number
 *     The left edge.
 * y : number
 *     The top edge.
 *
 * Returns
 * -------
 * string
 *     SVG.
 */
function dbShape(x, y) {
  const R = BOX_W / 2,
    ry = 11,
    cx = x + R,
    d = `M${x} ${y + ry}a${R} ${ry} 0 0 1 ${BOX_W} 0v${BOX_H - 2 * ry}a${R} ${ry} 0 0 1 ${-BOX_W} 0z`;
  return `<path class="body" d="${d}"/><path class="hd" d="${d}"/><ellipse class="lid" cx="${cx}" cy="${y + ry}" rx="${R - 1}" ry="${ry - 1}"/><path class="ol" d="${d}M${x} ${y + ry}a${R} ${ry} 0 0 0 ${BOX_W} 0"/><rect class="selr" x="${x - 5}" y="${y - 5}" width="${BOX_W + 10}" height="${BOX_H + 10}" rx="16"/>`;
}

/** The sign for each kind of box, for one with no logo or pictogram. */
const KIND_GLYPHS = {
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

/**
 * Tell which colour family a box belongs to.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 *
 * Returns
 * -------
 * string
 *     The family, used in a CSS class.
 */
const kindClass = n =>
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

/**
 * Name a box's kind in a word, for its first chip.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 * gr : Object
 *     The picture it is on.
 *
 * Returns
 * -------
 * string
 *     For example QUEUE, or SERVICE or STEP for a box of no special kind.
 */
export const kindBadge = (n, gr) =>
  n.res?.sort.toUpperCase() ||
  {
    table: 'TABLE',
    entry: 'ENTRY',
    loop: 'LOOP',
    state: 'STATE',
    db: 'DB',
    queue: 'QUEUE',
    emit: 'EVENT',
    ext: n.traceOnly ? 'TRACE' : 'EXT',
    timer: 'TIMER',
    wait: 'WAIT',
    exit: /^enter/.test(n.label) ? 'ENTER' : 'EXIT',
    fn: 'FN',
    folder: 'FOLDER',
    file: 'FILE',
    flow: 'FLOW',
  }[n.kind] ||
  (n.io ? 'I/O' : gr?.layer === 0 ? 'SERVICE' : gr?.layer < 0 ? 'PLATFORM' : 'STEP');

/**
 * List a box's classes from the play-through, production data and state machines.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 *
 * Returns
 * -------
 * string
 *     CSS classes.
 */
function boxClasses(n) {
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

/**
 * Draw every box that isn't in a closed group.
 *
 * Parameters
 * ----------
 * scene : Object
 *     From `readScene`.
 *
 * Returns
 * -------
 * string
 *     SVG.
 */
export function boxes(scene) {
  return scene.gr.nodes
    .filter(n => !scene.hidden.has(n.id))
    .map(n => box(scene, n))
    .join('');
}

/**
 * List every class a box is drawn with.
 *
 * Parameters
 * ----------
 * scene : Object
 *     From `readScene`.
 * n : Object
 *     A box.
 *
 * Returns
 * -------
 * string
 *     CSS classes.
 */
function boxState({ boxSeverity, lit, through, stepBox, touched }, n) {
  const severity = SEVERITY_CLASSES[boxSeverity.get(n.id)],
    opens = kids(n).length > 0,
    clean = !severity && !(opens && Object.values(findingsBeneath(n)).some(Boolean));
  return [
    'n',
    S.mod && S.modF && S._mods?.of[n.id]?.name !== S.modF ? 'mout' : '',
    opens ? 'open' : '',
    n.kind === 'ext' ? 'ext' : '',
    severity && severity !== 'info' ? severity : '',
    touched.has(n.id) ? `t-${touched.get(n.id)}` : '',
    S.selNode === n.id ? 'sel' : '',
    stepBox === n.id || S.hover === n.id ? 'kf' : '',
    (lit && !lit.has(n.id)) || (S.only && clean) ? 'dim' : '',
    n.traceOnly ? 'tonly' : '',
    isStore(n) ? 'dbn' : '',
    boxClasses(n),
    through && !through.boxes.has(n.id) ? 'dimp' : '',
    through?.boxes.has(n.id) && n.id !== S.selNode ? 'onp' : '',
  ].join(' ');
}

/**
 * Draw one box: its card, sign, title, line below it, chips and badges.
 *
 * Parameters
 * ----------
 * scene : Object
 *     From `readScene`.
 * n : Object
 *     A box.
 *
 * Returns
 * -------
 * string
 *     SVG.
 */
function box(scene, n) {
  const { gr } = scene,
    p = centre(n),
    x = p.x - BOX_W / 2,
    y = p.y - BOX_H / 2,
    opens = kids(n).length > 0,
    fresh = scene.fresh.has(n.id) ? 'finding' : scene.touched.get(n.id),
    badges = opens && !S.far ? severityBadges(n) : [],
    title = boxTitle(n, gr, badges.length),
    drop = isStore(n) ? (S.far ? 7 : 19) : 0;
  const strip = S.far
    ? farStrip(n, gr, x + 10 + (drop ? 6 : 0), y + BOX_H - 14 - (drop ? 8 : 0), BOX_W - 20 - (drop ? 12 : 0), fresh)
    : detailStrip(n, gr, x + 12, y + TITLE_H + 56 + (drop ? 6 : 0), BOX_W - 24 - (opens ? 30 : 0), fresh);
  return (
    `<g class="${boxState(scene, n)} k-${kindClass(n)}" style="--rd:${Math.round(n.x * 90)}ms" data-id="${esc(n.id)}" ` +
    `tabindex="${S.focus === n.id ? 0 : -1}" role="button" aria-label="${esc(boxName(scene, n))}">` +
    boxShape(n, p) +
    boxMark(n, gr, title.y + drop) +
    titleSVG(n, title, drop) +
    subtitleSVG(n, title, drop) +
    strip +
    `<title>${esc(boxTooltip(n))}</title>` +
    badges.join('') +
    (opens && !S.far ? drillButton(n) : '') +
    '</g>'
  );
}

/**
 * Write what a screen reader says for a box.
 *
 * Parameters
 * ----------
 * scene : Object
 *     From `readScene`.
 * n : Object
 *     A box.
 *
 * Returns
 * -------
 * string
 *     Its name, Claude's name for it, its line below, its worst finding and what it opens.
 */
function boxName({ boxSeverity, touched }, n) {
  const severity = SEVERITY_NAMES[boxSeverity.get(n.id)],
    views = kids(n).length;
  return (
    n.label +
    (saidName(n) ? `, called ${saidName(n)} by Claude` : '') +
    (n.sub ? `, ${n.sub}` : '') +
    (touched.has(n.id) ? `, ${touched.get(n.id)} in the last commit` : '') +
    (severity ? `, in a loop with a ${severity} finding` : '') +
    (views ? `, opens ${views} layer view${views > 1 ? 's' : ''}` : '')
  );
}

/**
 * Write the note that shows when you rest on a box.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 *
 * Returns
 * -------
 * string
 *     Its name, its line below, what it is built with, what Claude says it does, and its health while the heat map is on.
 */
function boxTooltip(n) {
  const tech = techOf(S.cur, n),
    said = saidOf(n),
    parts = [n.label, n.sub, tech?.s.join(', '), said && !said.old && `Claude: ${said.name}${said.does ? `. ${said.does}` : ''}`];
  if (S.heat) {
    const { score, b, why } = healthOf(S.cur, n);
    parts.push(`health ${score}/100, ${HEAT_WORDS[b]}${why.length ? `: ${why.join(', ')}` : ''}`);
  }
  return parts.filter(Boolean).join(' · ');
}

/**
 * Draw the sign in a box's top left corner.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 * gr : Object
 *     The picture.
 * y : number
 *     The baseline of its title.
 *
 * Returns
 * -------
 * string
 *     SVG: a logo, else a pictogram, else the sign for its kind.
 */
function boxMark(n, gr, y) {
  const x = centre(n).x - BOX_W / 2,
    brand = boxLogo(S.cur, n),
    pictogram = pictogramFor(S.cur, n);
  if (LOGO[brand]) return S.far ? logoTile(brand, x + 21, y - 7.5, 17, true) : logoTile(brand, x + 18, y - 4.5, 12);
  if (pictogram) return S.far ? icon(pictogram, x + 21, y - 7.5, 17) : icon(pictogram, x + 18, y - 4.5, 14);
  const glyph = KIND_GLYPHS[n.kind] || (n.io ? '⇅' : gr.layer === 0 ? '▣' : 'ƒ');
  return S.far
    ? `<text class="gl" x="${x + 21}" y="${y}" text-anchor="middle">${glyph}</text>`
    : `<text class="gl" x="${x + 12}" y="${y}">${glyph}</text>`;
}

/**
 * Draw the count of findings beneath a box, one badge for high and one for medium.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 *
 * Returns
 * -------
 * Array<string>
 *     SVG for each badge.
 */
function severityBadges(n) {
  const beneath = findingsBeneath(n),
    { x, y } = centre(n),
    cy = y - BOX_H / 2 + TITLE_H / 2 + 1;
  return ['high', 'med']
    .filter(s => beneath[s])
    .map((s, i) => {
      const count = beneath[s],
        right = x + BOX_W / 2 - 15 - i * 34;
      return (
        `<g class="badge" data-enter="${esc(n.id)}" data-into="${esc(wayTo(n, s))}" data-tip="${count} ${s === 'high' ? 'high' : 'medium'}-severity finding${count > 1 ? 's' : ''} inside this box|Rolled up from the layers beneath. Click to go where they are.">` +
        `<rect x="${right - 20}" y="${cy - 10}" width="31" height="20" rx="10"/>${severityShape(s, right - 11, cy, 5)}` +
        `<text x="${right + 2}" y="${cy + 4.2}" text-anchor="middle">${count}</text></g>`
      );
    });
}

/**
 * Draw the button that opens a box.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box with something inside.
 *
 * Returns
 * -------
 * string
 *     SVG.
 */
function drillButton(n) {
  const x = centre(n).x + BOX_W / 2 - 21,
    y = centre(n).y - BOX_H / 2 + TITLE_H + 52,
    views = kids(n)
      .map(id => G[id])
      .filter(Boolean),
    inside = views.reduce((sum, view) => sum + view.nodes.length, 0);
  const lens = `M${x - 4.5} ${y - 1.5}a4.2 4.2 0 1 0 8.4 0a4.2 4.2 0 1 0-8.4 0M${x + 2.6} ${y + 1.4}l3.6 3.6M${x - 2.4} ${y - 1.5}h4.2M${x - 0.3} ${y - 3.6}v4.2`;
  return (
    `<g class="drill" data-enter="${esc(n.id)}" role="button" aria-label="Open ${esc(n.label)}" ` +
    `data-tip="Open this box|Go one layer down to the ${inside} boxes inside${views.length > 1 ? ` (${views.length} views)` : ''}. Or double-click the box, or keep zooming in.">` +
    `<circle cx="${x}" cy="${y}" r="12"/><path d="${lens}"/></g>`
  );
}

/**
 * Tell whether a box is a database or a table.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 *
 * Returns
 * -------
 * boolean
 *     Whether it is.
 */
const isStore = n => n.kind === 'db' || n.kind === 'table';
