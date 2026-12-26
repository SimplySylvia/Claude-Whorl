/** Fit a box's name and the line below it into the box, near and far. */

import { esc } from '../core/dom.js';
import { S } from '../core/state.js';
import { centre } from '../layout/geometry.js';
import { BOX_H, BOX_W, TITLE_H } from '../layout/sizes.js';
import { saidName } from '../model/names.js';
import { LANGUAGES, LANGUAGE_LOGOS, techOf } from '../model/tech.js';
import { boxLogo, logo } from './icons.js';
import { LOGO } from './logos.js';
import { SANS, fitText, wrapLines } from './text.js';

/**
 * Fit a box's name at the current level of detail.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 * gr : Object
 *     The picture.
 * badges : number
 *     How many badges share its first line.
 *
 * Returns
 * -------
 * Object
 *     `size`, the size of the letters, `lines`, and `y`, the first line's baseline.
 */
export function boxTitle(n, gr, badges) {
  return S.far ? farTitle(n, gr) : nearTitle(n, badges);
}

/**
 * Fit the name into the strip across the top, smaller if it must be, and then over two lines.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 * badges : number
 *     How many badges share its first line.
 *
 * Returns
 * -------
 * Object
 *     As `boxTitle`.
 */
function nearTitle(n, badges) {
  const room = BOX_W - 38 - badges * 34,
    top = centre(n).y - BOX_H / 2;
  let size = Math.max(11, Math.min(13.5, room / (n.label.length * 0.6))),
    lines = [n.label];
  if (n.label.length > Math.floor(room / (size * 0.6))) {
    size = 12;
    lines = wrapLines(n.label, [Math.floor(room / 7.2), Math.floor((BOX_W - 24) / 7.6)]);
  }
  return { size, lines, y: top + TITLE_H / 2 + 5 };
}

/**
 * Fit the name into the whole box, as large as it goes: one line, or two, or three.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 * gr : Object
 *     The picture.
 *
 * Returns
 * -------
 * Object
 *     As `boxTitle`.
 */
function farTitle(n, gr) {
  const capitals = (n.label.match(/[A-Z_]/g) || []).length / n.label.length,
    top = centre(n).y - BOX_H / 2;
  let size, lines;
  // The name of a product, such as ClickHouse, stays whole.
  const whole = ['db', 'ext', 'queue'].includes(n.kind) && /^\w+$/.test(n.label) ? [[19, 1]] : [];
  for (const [tryout, rows] of [
    [26, 1],
    ...whole,
    [23, 2],
    [22, 2],
    [18, 3],
  ]) {
    size = tryout;
    const letter = size * (0.6 + 0.14 * capitals),
      first = Math.floor((BOX_W - 60) / letter),
      rest = Math.floor((BOX_W - 24) / letter);
    lines = wrapLines(n.label, [first, rest, rest].slice(0, rows));
    if (!lines.at(-1)?.endsWith('…') && !lines.some(line => line.endsWith('-') && !n.label.includes(line))) break;
  }
  return { size, lines, y: top + (gr._dir === 'TB' ? 37 : 34) + size * 0.35 - ((lines.length - 1) * size * 1.1) / 2 };
}

/**
 * Draw a box's name.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 * title : Object
 *     From `boxTitle`.
 * drop : number
 *     How far to move it down, for a cylinder's lid.
 *
 * Returns
 * -------
 * string
 *     SVG.
 */
export function titleSVG(n, title, drop) {
  const { size, lines, y } = title,
    x = centre(n).x - BOX_W / 2,
    top = centre(n).y - BOX_H / 2,
    [first = '', ...rest] = lines;
  if (S.far) {
    const row = (text, i) =>
      `<text class="t" x="${x + 12}" y="${(y + drop + size * 1.1 * (i + 1)).toFixed(1)}" style="font-size:min(var(--fz),${size}px)">${esc(text)}</text>`;
    return (
      `<text class="t" x="${x + 40}" y="${y + drop}" style="font-size:min(var(--fz),${size}px)">${esc(first)}</text>` +
      rest.map(row).join('')
    );
  }
  return (
    `<text class="t" x="${x + 31}" y="${y + drop}" style="font-size:${size.toFixed(1)}px">${esc(first)}</text>` +
    rest
      .map(
        text => `<text class="t t2" x="${x + 12}" y="${top + TITLE_H + 25}" style="font-size:13px">${esc(text)}</text>`,
      )
      .join('')
  );
}

/**
 * Draw the line below a box's name: what Claude calls it, or what it is built with, or else its own description.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 * title : Object
 *     From `boxTitle`.
 * drop : number
 *     How far to move it down, for a cylinder's lid.
 *
 * Returns
 * -------
 * string
 *     SVG. Nothing when the name takes both lines.
 */
export function subtitleSVG(n, title, drop) {
  const name = saidName(n);
  // When a step is taken matters more than another name for it.
  if (name && !n.sub?.startsWith('if ')) return nameSVG(name, n, drop);
  const tech = techOf(S.cur, n),
    stack = tech ? tech.s.slice(0, 3).join(' · ') : '',
    full = stack || n.sub;
  if (!full || (title.lines.length > 1 && !S.far)) return '';
  // 8 px a letter: some systems round each letter of this font up from 7.6.
  const max = Math.floor((BOX_W - 38) / 8),
    text = full.length > max ? full.slice(0, max - 1) + '…' : full,
    x = centre(n).x - BOX_W / 2,
    y = centre(n).y - BOX_H / 2 + TITLE_H,
    shift = drop * 0.55;
  if (!stack || boxLogo(S.cur, n)) return `<text class="s" x="${x + 14}" y="${y + 25 + shift}">${esc(text)}</text>`;
  const language = LANGUAGE_LOGOS[tech.l];
  const mark = LOGO[language]
    ? logo(language, x + 18, y + 20.5 + shift, 12)
    : `<circle class="ldot" cx="${x + 17}" cy="${y + 21 + shift}" r="4" style="fill:${LANGUAGES[tech.l][1]}"/>`;
  return `${mark}<text class="s tech" x="${x + 26}" y="${y + 25 + shift}">${esc(text)}</text>`;
}

/**
 * Draw what Claude calls a box, in the dashed frame that marks all of Claude's words.
 *
 * Parameters
 * ----------
 * name : string
 *     The name.
 * n : Object
 *     The box.
 * drop : number
 *     How far to move it down, for a cylinder's lid.
 *
 * Returns
 * -------
 * string
 *     SVG. Nothing from afar, where the name is among the large chips.
 */
function nameSVG(name, n, drop) {
  if (S.far) return '';
  const x = centre(n).x - BOX_W / 2,
    y = centre(n).y - BOX_H / 2 + TITLE_H + drop * 0.55,
    text = fitText(name, `600 13px ${SANS}`, BOX_W - 36);
  return (
    `<g class="said"><rect x="${x + 9}" y="${y + 9}" width="${BOX_W - 18}" height="23" rx="7"/>` +
    `<text x="${x + 17}" y="${y + 25}">${esc(text)}</text></g>`
  );
}
