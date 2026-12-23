/* chip widths from the real font, so text never runs past its pill */
export const MONO = '"Atkinson Hyperlegible Mono"';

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

/* split a title over two lines at word, camelCase, slash or bracket boundaries; the second line ends in … only if it must */
export function wrapLines(t, caps) {
  const parts = t.split(/(?<=[\s\/·.])|(?=[A-Z(][a-z(])(?<=[a-z])|(?=\()/).filter(Boolean),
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

export function wrapTwo(t, c1, c2) {
  const r = wrapLines(t, [c1, c2]);
  return [r[0] || '', r[1] || ''];
}
