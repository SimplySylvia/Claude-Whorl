

/** A finding's severity as a shape as well as a colour: a square for high, a diamond for medium, a ring for low. */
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

export const severityIcon = s =>
  `<svg class="sev" viewBox="0 0 28 28" aria-hidden="true">${severityShape(s, 14, 14, 11)}</svg>`;
