/** The Code tab. */

import { $, esc } from '../core/dom.js';
import { S } from '../core/state.js';
import { F, G, LAYERS, MARKS } from '../data/index.js';
import { boxesIn, isOpen, severityOf, status, visible } from '../model/findings.js';
import { codeOf, graphOf } from '../model/graph.js';
import { OVERLAY_KEY, sourceHTML } from './source.js';

/** The picture and the finding whose cause was last scrolled to. */
let causeShown = '';

/**
 * Scroll to the line that causes the chosen finding, when it is out of sight. A long function would otherwise open at its
 * first line. It happens once for each finding on each picture, so it never takes the code away from someone reading.
 */
export function showCause() {
  const now = `${S.cur} ${S.sel}`,
    pane = $('ibody'),
    line = $('codep').querySelector('.ln.tr-high, .ln.tr-med, .ln.tr-low');
  if (causeShown === now || !S.sel || !line) return;
  causeShown = now;
  const at = line.getBoundingClientRect(),
    box = pane.getBoundingClientRect();
  if (at.top < box.top || at.bottom > box.bottom) pane.scrollTop += at.top - box.top - box.height / 3;
}

/**
 * Draw the code of the current picture, with the chosen finding's marks and a sign beside each line another finding
 * starts at.
 */
export function drawCode() {
  const gr = graphOf(S.cur),
    c = codeOf(S.cur);
  if (!c) {
    $('codep').innerHTML =
      `<p class="empty">No code at the ${gr.name ?? LAYERS[gr.layer]} layer. Open a ${G.system ? 'Function or Loop' : 'file'} box to see its source here, with the trouble overlays.</p>`;
    return;
  }
  const f = F.find(x => x.id === S.sel);
  const fw = f && visible(f) ? boxesIn(f, S.cur) : null,
    wl = new Set(),
    hv = new Set();
  if (fw) gr.nodes.filter(n => fw.has(n.id)).forEach(n => (n.lines || []).forEach(l => wl.add(l)));
  const hn = gr.nodes.find(n => n.id === (S.hover || S.selNode));
  if (hn) (hn.lines || []).forEach(l => hv.add(l));
  let marks = [],
    sev = null;
  if (S.ov) {
    if (f && visible(f) && (MARKS[f.id] || []).some(m => m.f === c.file)) {
      marks = MARKS[f.id];
      sev = status(f) === 'open' ? severityOf(f).s : 'low';
    }
  }
  const other = S.ov
    ? F.filter(x => isOpen(x) && x.id !== (f && f.id))
        .map(x => {
          const m = (MARKS[x.id] || []).find(m => m.f === c.file && m.k === 'cause');
          return m ? { line: m.l, f: x } : null;
        })
        .filter(Boolean)
    : [];
  $('codep').innerHTML =
    `<h3>${esc(c.file)}</h3><div class="ovleg"><label><input type="checkbox" id="ovt" ${S.ov ? 'checked' : ''}> Trouble overlays</label>${S.ov ? OVERLAY_KEY : ''}</div>${sourceHTML({ start: c.start, lines: c.lines }, { file: c.file, marks, sev, cur: S.step, other, witness: wl, hover: hv })}${S.ov && other.length ? '<p class="note" style="padding:0 12px">Gutter shapes mark other findings in this file. Click one to open it.</p>' : ''}`;
}
