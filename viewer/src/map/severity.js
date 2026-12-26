/** How severe a finding is, as a shape as well as a colour. */

/**
 * Draw a severity: a square for high, a diamond for medium, a ring for low.
 *
 * Parameters
 * ----------
 * s : string
 *     The severity.
 * cx : number
 *     The middle's x.
 * cy : number
 *     Its y.
 * r : number, optional
 *     About half its size. By default 11.
 *
 * Returns
 * -------
 * string
 *     SVG.
 */
export function severityShape(s, cx, cy, r = 11) {
  if (s === 'high') {
    const a = r * 0.86;
    return `<rect class="sq" x="${(cx - a).toFixed(1)}" y="${(cy - a).toFixed(1)}" width="${(2 * a).toFixed(1)}" height="${(2 * a).toFixed(1)}" rx="${(r * 0.36).toFixed(1)}"/>`;
  }
  if (s === 'med') {
    const a = r * 0.76;
    return `<rect class="di" x="${(cx - a).toFixed(1)}" y="${(cy - a).toFixed(1)}" width="${(2 * a).toFixed(1)}" height="${(2 * a).toFixed(1)}" rx="${(r * 0.22).toFixed(1)}" transform="rotate(45 ${cx} ${cy})"/>`;
  }
  return `<circle class="ri" cx="${cx}" cy="${cy}" r="${(r * 0.8).toFixed(1)}"/>`;
}

/**
 * Draw a severity as an icon for a panel.
 *
 * Parameters
 * ----------
 * s : string
 *     The severity.
 *
 * Returns
 * -------
 * string
 *     An `<svg>`.
 */
export const severityIcon = s =>
  `<svg class="sev" viewBox="0 0 28 28" aria-hidden="true">${severityShape(s, 14, 14, 11)}</svg>`;

/**
 * Mark a button that leads to findings.
 *
 * Parameters
 * ----------
 * s : string|undefined
 *     How severe the worst of them is.
 *
 * Returns
 * -------
 * string
 *     The icon, with words for a screen reader. Nothing when there are none.
 */
export const severityNote = s =>
  s ? `${severityIcon(s)}<span class="sr">Has a ${s === 'high' ? 'high' : 'medium'} finding. </span> ` : '';
