/** The Code tab. */

import { $, esc } from '../core/dom.js';
import { S } from '../core/state.js';
import { F, LAYERS, MARKS } from '../data/index.js';
import { boxesIn, isOpen, severityOf, status, visible } from '../model/findings.js';
import { codeOf, graphOf } from '../model/graph.js';
import { OVERLAY_KEY, sourceHTML } from './source.js';

/**
 * Draw the code of the current picture, with the chosen finding's marks and a sign beside each line another finding
 * starts at.
 */
export function drawCode() {
  const gr = graphOf(S.cur),
    c = gr.layer >= 2 ? codeOf(S.cur) : null;
  if (!c) {
    $('codep').innerHTML =
      `<p class="empty">No code at the ${LAYERS[gr.layer]} layer. Open a Function or Loop box to see its source here, with the trouble overlays.</p>`;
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
