/** The Health tab. */

import { $, esc } from '../core/dom.js';
import { S } from '../core/state.js';
import { focusOn, tween, view } from '../map/camera.js';
import { render } from '../map/render.js';
import { graphOf } from '../model/graph.js';
import { HEAT_WORDS, heatRank, scoredBy } from '../model/health.js';
import { layout } from '../shell/frame.js';
import { refresh } from '../shell/header.js';

/** Draw the current picture's boxes as a list, worst first, with an average on top. */
export function drawHealth() {
  const gr = graphOf(S.cur),
    R = heatRank(),
    n = R.length,
    avg = n ? Math.round(R.reduce((a, x) => a + x.h.score, 0) / n) : 100,
    cnt = [0, 1, 2, 3, 4].map(b => R.filter(x => x.h.b === b).length);
  const bar = cnt
    .map((c, b) => (c ? `<span class="hseg hm${b}" style="flex:${c}" title="${c} ${HEAT_WORDS[b]}"></span>` : ''))
    .join('');
  const row = ({ n: nd, h }) =>
    `<button class="hrow" data-hgo="${esc(nd.id)}"><span class="hsc hm${h.b}">${h.score}</span><span class="hmain"><b>${esc(nd.label)}</b><span class="hwhy">${h.why.length ? esc(h.why.join(' · ')) : h.rt ? `${h.budget ? 'Within budget' : 'Hardly any errors'}, no open findings` : 'No open findings · no runtime data'}</span><span class="hbar"><i class="hm${h.b}" style="width:${Math.max(4, h.score)}%"></i></span></span><span class="hst">${HEAT_WORDS[h.b]}</span></button>`;
  $('pHealth').innerHTML =
    `<div class="dh"><h2 style="flex:1">Health</h2><button class="hb2" id="hHeatT" aria-pressed="${!!S.heat}">${S.heat ? 'Hide heat on map' : 'Show heat on map'}</button></div>
 <div class="hsum"><div class="havg hm${avg >= 85 ? 0 : avg >= 65 ? 1 : avg >= 45 ? 2 : avg >= 25 ? 3 : 4}"><b>${avg}</b><span>layer score</span></div><div class="hdist"><div class="hstack">${bar}</div><div class="hleg">${cnt.map((c, b) => (c ? `<span><i class="hm${b}"></i>${c} ${HEAT_WORDS[b]}</span>` : '')).join('')}</div></div></div>
 <div class="hfk"><span class="hmfield" aria-hidden="true"></span><div class="hmends"><span>cool</span><span>hot</span></div><p class="note">On the map: the glow builds up where boxes are failing, weighted by their traffic. Wires turn hot when they call into a struggling or failing box. The ring on each box is its score.</p></div>
 <p class="note">${esc(gr.title)} · score 0-100 from ${scoredBy()} in and beneath each box. Pick a row to jump to it.</p>
 <div class="hlist">${R.map(row).join('')}</div>`;
  $('hHeatT').onclick = () => $('bHeat').click();
  $('pHealth')
    .querySelectorAll('[data-hgo]')
    .forEach(
      b =>
        (b.onclick = () => {
          const id = b.dataset.hgo,
            nd = graphOf(S.cur).nodes.find(m => m.id === id);
          S.selNode = id;
          S.focus = id;
          render();
          refresh();
          if (nd) tween(focusOn(nd, Math.max(view.k, 0.8)), 320);
          if (S.mobile && S.snap !== 'peek') {
            S.snap = 'peek';
            layout(false);
          }
        }),
    );
}
