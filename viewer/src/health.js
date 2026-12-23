import { $, esc } from './env.js';
import { S, g } from './state.js';
import { focusOn, render, tween, view } from './map.js';
import { HM_T, heatRank } from './heat.js';
import { ui } from './chrome.js';
import { layout } from './shell.js';

/* ---------- Health tab: the heat map as a ranked list for this layer ---------- */
export function healthPanel() {
  const gr = g(S.cur),
    R = heatRank(),
    n = R.length,
    avg = n ? Math.round(R.reduce((a, x) => a + x.h.score, 0) / n) : 100,
    cnt = [0, 1, 2, 3, 4].map(b => R.filter(x => x.h.b === b).length);
  const bar = cnt
    .map((c, b) => (c ? `<span class="hseg hm${b}" style="flex:${c}" title="${c} ${HM_T[b]}"></span>` : ''))
    .join('');
  const row = ({ n: nd, h }) =>
    `<button class="hrow" data-hgo="${esc(nd.id)}"><span class="hsc hm${h.b}">${h.score}</span><span class="hmain"><b>${esc(nd.label)}</b><span class="hwhy">${h.why.length ? esc(h.why.join(' · ')) : h.rt ? 'Within budget, no open findings' : 'No open findings · no runtime data'}</span><span class="hbar"><i class="hm${h.b}" style="width:${Math.max(4, h.score)}%"></i></span></span><span class="hst">${HM_T[h.b]}</span></button>`;
  $('pHealth').innerHTML =
    `<div class="dh"><h2 style="flex:1">Health</h2><button class="hb2" id="hHeatT" aria-pressed="${!!S.heat}">${S.heat ? 'Hide heat on map' : 'Show heat on map'}</button></div>
 <div class="hsum"><div class="havg hm${avg >= 85 ? 0 : avg >= 65 ? 1 : avg >= 45 ? 2 : avg >= 25 ? 3 : 4}"><b>${avg}</b><span>layer score</span></div><div class="hdist"><div class="hstack">${bar}</div><div class="hleg">${cnt.map((c, b) => (c ? `<span><i class="hm${b}"></i>${c} ${HM_T[b]}</span>` : '')).join('')}</div></div></div>
 <div class="hfk"><span class="hmfield" aria-hidden="true"></span><div class="hmends"><span>cool</span><span>hot</span></div><p class="note">On the map: the glow builds up where boxes are failing, weighted by their traffic. Wires turn hot when they call into a struggling or failing box. The ring on each box is its score.</p></div>
 <p class="note">${esc(gr.title)} · score 0-100 from p95 against budget, error rate, queue lag and open findings in and beneath each box. Pick a row to jump to it.</p>
 <div class="hlist">${R.map(row).join('')}</div>`;
  $('hHeatT').onclick = () => $('bHeat').click();
  $('pHealth')
    .querySelectorAll('[data-hgo]')
    .forEach(
      b =>
        (b.onclick = () => {
          const id = b.dataset.hgo,
            nd = g(S.cur).nodes.find(m => m.id === id);
          S.selNode = id;
          S.focus = id;
          render();
          ui();
          if (nd) tween(focusOn(nd, Math.max(view.k, 0.8)), 320);
          if (S.mobile && S.snap !== 'peek') {
            S.snap = 'peek';
            layout(false);
          }
        }),
    );
}
