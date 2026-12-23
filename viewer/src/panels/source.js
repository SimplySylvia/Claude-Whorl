/** Code as HTML: coloured, with line numbers and a finding's marks. */

import { esc } from '../core/dom.js';
import { S } from '../core/state.js';
import { CODE, MARKS } from '../data/index.js';
import { severityIcon } from '../map/severity.js';
import { severityOf } from '../model/findings.js';

/** The words of the language, for colouring. */
const KEYWORDS = new Set(
  'export async function const let var while for of in if else return await try catch throw new do break continue import from type interface typeof instanceof true false null undefined'.split(
    ' ',
  ),
);

/** One piece of code: a comment, a string, a number, a tag, a name, a space or a sign. */
const TOKEN =
  /(\/\/.*$)|("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`)|(\b\d[\d_]*(?:\.\d+)?\b)|(<\/?[A-Z][\w.]*)|([A-Za-z_$][\w$]*)|(\s+)|([^\w\s])/gy;

/**
 * Split a line of code into coloured pieces.
 *
 * Parameters
 * ----------
 * line : string
 *     The line.
 *
 * Returns
 * -------
 * Array<Array>
 *     The start, end and CSS class of each piece.
 */
function tokens(line) {
  const out = [];
  TOKEN.lastIndex = 0;
  let m;
  while (TOKEN.lastIndex < line.length && (m = TOKEN.exec(line))) {
    const s = m.index,
      e = TOKEN.lastIndex;
    let c = '';
    if (m[1]) c = 'cm';
    else if (m[2]) c = 'st';
    else if (m[3]) c = 'nu';
    else if (m[4]) c = 'ty';
    else if (m[5]) {
      const w = m[5];
      c = KEYWORDS.has(w) ? 'kw' : /^[A-Z]/.test(w) ? 'ty' : /^\s*\(/.test(line.slice(e)) ? 'fn' : 'id';
    }
    out.push([s, e, c]);
  }
  return out;
}

/**
 * Colour a line of code, with marks across it.
 *
 * Parameters
 * ----------
 * line : string
 *     The line.
 * ranges : Array<Array>, optional
 *     Each mark as its start, its end, a 0 and the mark itself.
 * cur : number|null, optional
 *     The chosen step.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function highlightLine(line, ranges = [], cur = null) {
  // Ranges: [start,end,markIndex,mark].
  const cuts = new Set([0, line.length]);
  const tk = tokens(line);
  tk.forEach(t => {
    cuts.add(t[0]);
    cuts.add(t[1]);
  });
  ranges.forEach(r => {
    cuts.add(r[0]);
    cuts.add(r[1]);
  });
  const pts = [...cuts].sort((a, b) => a - b);
  let html = '',
    open = null;
  for (let i = 0; i < pts.length - 1; i++) {
    const a = pts[i],
      b = pts[i + 1];
    if (a === b) continue;
    const t = tk.find(x => x[0] <= a && x[1] >= b),
      r = ranges.find(x => x[0] <= a && x[1] >= b) || null;
    if (open !== r) {
      if (open) html += '</mark>';
      if (r) {
        const mk = r[3];
        html += `<mark class="ov ${mk.k} ${mk.sev || ''}${cur != null && mk.n === cur + 1 ? ' cur' : ''}"${mk.n ? ` data-step="${mk.n - 1}"` : ''} title="${esc(mk.note || '')}">`;
      }
      open = r;
    }
    const txt = esc(line.slice(a, b));
    html += t && t[2] ? `<span class="${t[2]}">${txt}</span>` : txt;
  }
  if (open) html += '</mark>';
  return html;
}

/**
 * Draw a piece of code.
 *
 * Parameters
 * ----------
 * src : Object
 *     `start`, the first line's number, and `lines`.
 * o : Object
 *     `file`, `from` and `to`, the lines to show, `marks`, `sev`, their severity, `cur`, the chosen step, `other`,
 *     findings to point at from the margin, `witness` and `hover`, lines to light, by number.
 *
 * Returns
 * -------
 * string
 *     HTML. A mark for something that isn't there gets a line of its own, below the line it belongs to.
 */
export function sourceHTML(src, o) {
  const { start, lines } = src,
    from = o.from ?? start,
    to = o.to ?? start + lines.length - 1,
    marks = (o.marks || []).filter(m => m.f === o.file);
  const spans = marks.filter(m => m.span);
  let h = '';
  for (let n = from; n <= to; n++) {
    const raw = lines[n - start];
    if (raw === undefined) continue;
    const lm = marks.filter(m => m.l === n && !m.span);
    const ranges = [];
    lm.filter(m => m.t).forEach(m => {
      const s = raw.indexOf(m.t);
      if (s >= 0) ranges.push([s, s + m.t.length, 0, { ...m, sev: o.sev }]);
    });
    const inl = spans.some(s => n >= s.span[0] && n <= s.span[1]),
      ls = spans.some(s => n === s.span[0]),
      le = spans.some(s => n === s.span[1]);
    const cause = lm.some(m => m.k === 'cause'),
      guard = lm.length && lm.every(m => m.k === 'guard');
    const cls = [
      'ln',
      inl ? 'inloop ' + (o.sev || '') : '',
      ls ? 'ls' : '',
      le ? 'le' : '',
      cause ? 'tr-' + (o.sev || 'med') : guard ? 'tr-ok' : '',
      o.hover && o.hover.has(n) ? 'hov' : '',
      !marks.length && o.witness && o.witness.has(n) ? (o.sev === 'high' ? 'on' : 'onw') : '',
    ].join(' ');
    const steps = lm
      .filter(m => m.n)
      .map(
        m =>
          `<b class="stepb${o.cur != null && m.n === o.cur + 1 ? ' cur' : ''}" data-step="${m.n - 1}" title="Step ${m.n}">${m.n}</b>`,
      )
      .join('');
    const oth = (o.other || [])
      .filter(x => x.line === n)
      .map(
        x =>
          `<button class="gdot" data-f="${x.f.id}" title="${esc(x.f.title)} (${x.f.rule})">${severityIcon(severityOf(x.f).s)}</button>`,
      )
      .join('');
    const notes = lm
      .filter(m => m.note && m.k !== 'missing')
      .map(m => `<span class="callout ${m.k} ${o.sev || ''}">◂ ${esc(m.note)}</span>`)
      .join('');
    h += `<span class="${cls}" data-line="${n}"><i class="no">${n}</i><span class="gut">${steps}${oth}${le ? '<b class="lp" title="loop back-edge">↺</b>' : ''}</span><span class="src">${highlightLine(raw, ranges, o.cur)}</span>${notes}</span>`;
    lm.filter(m => m.k === 'missing').forEach(m => {
      const ind = (lines[n - start + 1] || raw).match(/^\s*/)[0];
      h += `<span class="ln ghostl"><i class="no"></i><span class="gut"><b class="plus">+</b></span><span class="src"><span class="ghost">${esc(ind)}${esc(m.note)}</span></span></span>`;
    });
  }
  return `<pre class="code" tabindex="0">${h}</pre>`;
}

/**
 * Draw the lines each of a finding's marks is on, file by file.
 *
 * Parameters
 * ----------
 * f : Object
 *     A finding.
 *
 * Returns
 * -------
 * string
 *     HTML. Nothing when the map holds no code for them.
 */
export function findingExcerpts(f) {
  const ms = MARKS[f.id] || [];
  const files = [...new Set(ms.map(m => m.f))];
  return files
    .map(file => {
      const src = CODE[file];
      if (!src) return '';
      const ls = ms.filter(m => m.f === file).flatMap(m => (m.span ? m.span : [m.l]));
      const from = Math.max(src.start, Math.min(...ls) - 1),
        to = Math.min(src.start + src.lines.length - 1, Math.max(...ls) + 1);
      return (
        `<div class="exh"><span>${esc(file.replace('@main', ''))}${file.endsWith('@main') ? ' · on main' : ''}</span><span>whorl excerpt · L${from}–${to}</span></div>` +
        sourceHTML(src, { file, from, to, marks: ms, sev: severityOf(f).s, cur: S.step })
      );
    })
    .join('');
}

/** The key to the marks. */
export const OVERLAY_KEY = `<span class="ovleg"><mark class="ov cause med">cause</mark> <mark class="ov effect med">consequence</mark> <span class="ghost">not there</span> <span class="lpk">┃ loop body ↺</span> <mark class="ov guard">guard</mark></span>`;
