/** Measure and break text, so that it never runs past its box. */

/** The font of Claude's names, without its size. */
export const SANS = 'Urbanist';

/** The font of code and chips. */
export const MONO = '"Atkinson Hyperlegible Mono"';

/**
 * Measure text in the font it will be drawn in. Each answer is kept.
 *
 * Notes
 * -----
 * It takes the text and a CSS font, and gives the width in pixels.
 */
export const textWidth = (() => {
  const cv = document.createElement('canvas').getContext('2d'),
    m = {};
  return (t, f) => {
    const k = f + '|' + t;
    if (m[k] == null) {
      cv.font = f;
      m[k] = cv.measureText(t).width;
    }
    return m[k];
  };
})();

/**
 * Cut text to the room there is.
 *
 * Parameters
 * ----------
 * text : string
 *     The text.
 * font : string
 *     The CSS font it will be drawn in.
 * room : number
 *     The width there is.
 *
 * Returns
 * -------
 * string
 *     The text, ending in … when a part of it is left out. With no room at all, only the ….
 */
export function fitText(text, font, room) {
  let fits = text;
  while (fits.length > 1 && textWidth(fits, font) > room) fits = `${fits.replace(/…$/, '').slice(0, -1).trimEnd()}…`;
  return fits;
}

/**
 * Break a name over lines at a space, slash, dot, underscore, hyphen, bracket or capital letter.
 *
 * Parameters
 * ----------
 * t : string
 *     The name.
 * caps : Array<number>
 *     How many letters fit on each line.
 *
 * Returns
 * -------
 * Array<string>
 *     The lines. The last one ends in … when the name doesn't fit, and a part too long for a line is split with a
 *     hyphen.
 */
export function wrapLines(t, caps) {
  const parts = t.split(/(?<=[\s\/·.]|[A-Za-z0-9][_-])|(?=[A-Z(][a-z(])(?<=[a-z])|(?=\()/).filter(Boolean),
    out = [];
  let li = 0,
    cur = '';
  for (let w of parts) {
    while (li < caps.length) {
      const cap = caps[li];
      if ((cur + w).trimEnd().length <= cap) {
        cur += w;
        break;
      }
      if (!cur.trim()) {
        cur = w.slice(0, cap - 1) + '-';
        w = w.slice(cap - 1);
        out.push(cur);
        cur = '';
        li++;
        continue;
      }
      out.push(cur.trimEnd());
      cur = '';
      w = w.trimStart();
      li++;
    }
    if (li >= caps.length) break;
  }
  if (li < caps.length && cur.trim()) out.push(cur.trimEnd());
  const used = out.join('').replace(/\s|-$/g, '').length,
    full = t.replace(/\s/g, '').length;
  if (used < full && out.length) {
    const L = out.length - 1,
      cap = caps[L];
    out[L] = (out[L].length >= cap ? out[L].slice(0, cap - 1) : out[L]) + '…';
  }
  return out;
}
