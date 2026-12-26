/** The pictograms and logos drawn on boxes and in panels. */

import { esc } from '../core/dom.js';
import { SYSICO, SYSLOGO } from '../data/index.js';
import { LOGO } from './logos.js';

/** A pictogram for each sort of service, as a path to stroke on a grid of 24. */
export const PICTOGRAMS = {
  browser: 'M3 5h18v14H3zM3 9h18M6 7h.01M8.5 7h.01',
  gate: 'M3 12h5M16 12h5M10 6l-3 6 3 6M14 6l3 6-3 6',
  key: 'M8 15a4 4 0 1 1 2.8-6.8L20 9v3h-2v2h-2v2h-3.2A4 4 0 0 1 8 15zM7 12h.01',
  cart: 'M3 4h2l2.4 10h10L20 7H6.2M9 19h.01M17 19h.01',
  card: 'M3 6h18v12H3zM3 10h18M7 15h4',
  ext: 'M14 4h6v6M20 4l-8 8M18 14v5H5V6h5',
  queue: 'M4 6h16M4 12h16M4 18h10M18 16l2 2-2 2',
  cog: 'M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6zM12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M5 19l2-2M17 7l2-2',
  db: 'M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zM4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3',
  clock: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 7v5l3 2',
  box: 'M3 7l9-4 9 4v10l-9 4-9-4zM3 7l9 4 9-4M12 11v10',
  bolt: 'M13 2L4 14h7l-1 8 9-12h-7z',
  pct: 'M19 5L5 19M7 5a2 2 0 1 0 0 4 2 2 0 0 0 0-4zM17 15a2 2 0 1 0 0 4 2 2 0 0 0 0-4z',
  mail: 'M3 6h18v12H3zM3 7l9 6 9-6',
  bucket: 'M4 6h16l-2 14H6zM4 6c0-1.1 3.6-2 8-2s8 .9 8 2',
  gauge: 'M4 16a8 8 0 1 1 16 0M12 16l4-5M8 20h8',
  folder: 'M3 6h6l2 2h10v11H3z',
  file: 'M6 3h8l4 4v14H6zM14 3v4h4',
  flow: 'M3 12h12M11 8l4 4-4 4M14 4h6v16h-6',
  server: 'M4 4h16v7H4zM4 13h16v7H4zM7 7.5h.01M7 16.5h.01',
  bell: 'M6 16V11a6 6 0 1 1 12 0v5l2 2H4zM10 20a2 2 0 0 0 4 0',
};

/**
 * Find the pictogram for a box.
 *
 * Parameters
 * ----------
 * gid : string
 *     Id of a picture.
 * n : Object
 *     A box on it.
 *
 * Returns
 * -------
 * string|null
 *     The path, or null.
 */
export const pictogramFor = (gid, n) =>
  gid === 'system' && SYSICO[n.id]
    ? PICTOGRAMS[SYSICO[n.id]]
    : n.icon
      ? PICTOGRAMS[n.icon]
    : n.kind === 'db' || n.kind === 'table'
      ? PICTOGRAMS.db
      : n.kind === 'folder' || n.kind === 'file' || n.kind === 'flow'
        ? PICTOGRAMS[n.kind]
        : null;

/**
 * Draw a pictogram.
 *
 * Parameters
 * ----------
 * d : string
 *     Its path.
 * cx : number
 *     The middle's x.
 * cy : number
 *     Its y.
 * sz : number
 *     Its size.
 * cls : string, optional
 *     Its CSS class. By default `ico`.
 *
 * Returns
 * -------
 * string
 *     SVG.
 */
export function icon(d, cx, cy, sz, cls = 'ico') {
  const s = sz / 24;
  return `<path class="${cls}" d="${d}" transform="translate(${(cx - sz / 2).toFixed(1)} ${(cy - sz / 2).toFixed(1)}) scale(${s.toFixed(3)})"/>`;
}

/**
 * Tell whether a colour is too dark to see on a dark ground.
 *
 * Parameters
 * ----------
 * h : string
 *     The colour, as six hex digits.
 *
 * Returns
 * -------
 * boolean
 *     Whether it is.
 */
const darkHex = h => {
  const v = parseInt(h, 16);
  return 0.2126 * (v >> 16) + 0.7152 * ((v >> 8) & 255) + 0.0722 * (v & 255) < 70;
};

/**
 * Draw a brand's logo.
 *
 * Parameters
 * ----------
 * sl : string
 *     Its name in `LOGO`.
 * cx : number
 *     The middle's x.
 * cy : number
 *     Its y.
 * sz : number
 *     Its size.
 *
 * Returns
 * -------
 * string
 *     SVG. Nothing for a name `LOGO` doesn't have.
 */
export function logo(sl, cx, cy, sz) {
  const L = LOGO[sl];
  if (!L) return '';
  return `<path class="lgo${darkHex(L[1]) ? ' dk' : ''}" style="--b:#${L[1]}" d="${L[2]}" transform="translate(${(cx - sz / 2).toFixed(1)} ${(cy - sz / 2).toFixed(1)}) scale(${(sz / 24).toFixed(3)})"/>`;
}

/**
 * Draw a logo on a light tile, where its colours can be seen on any ground.
 *
 * Parameters
 * ----------
 * sl : string
 *     Its name in `LOGO`.
 * cx : number
 *     The middle's x.
 * cy : number
 *     Its y.
 * sz : number
 *     The logo's size. The tile is larger.
 * round : boolean, optional
 *     Whether the tile is a circle.
 *
 * Returns
 * -------
 * string
 *     SVG.
 */
export function logoTile(sl, cx, cy, sz, round) {
  const t = sz * 1.42;
  return `<g class="lt"><rect class="ltile" x="${(cx - t / 2).toFixed(1)}" y="${(cy - t / 2).toFixed(1)}" width="${t.toFixed(1)}" height="${t.toFixed(1)}" rx="${round ? t / 2 : t * 0.24}"/>${logo(sl, cx, cy, sz)}</g>`;
}

/**
 * Write a logo as HTML, for a panel.
 *
 * Parameters
 * ----------
 * sl : string
 *     Its name in `LOGO`.
 * cls : string, optional
 *     More CSS classes, such as `sm` or `lg`.
 *
 * Returns
 * -------
 * string
 *     HTML. Nothing for a name `LOGO` doesn't have.
 */
export const logoTag = (sl, cls = '') => {
  const L = LOGO[sl];
  return L
    ? `<span class="lgt${darkHex(L[1]) ? ' dk' : ''} ${cls}" title="${esc(L[0])}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="${L[2]}" style="fill:#${L[1]}"/></svg></span>`
    : '';
};

/**
 * Find the logo for a box.
 *
 * Parameters
 * ----------
 * gid : string
 *     Id of a picture.
 * n : Object
 *     A box on it.
 *
 * Returns
 * -------
 * string|null
 *     The logo's name in `LOGO`. Only boxes on the System picture have one.
 */
export const boxLogo = (gid, n) => (gid === 'system' ? SYSLOGO[n.id] : null);
