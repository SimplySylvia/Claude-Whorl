/** The keys to the two lenses, modules and heat. */

import { $, esc } from '../core/dom.js';
import { S } from '../core/state.js';
import { focusOn, tween, view } from '../map/camera.js';
import { render } from '../map/render.js';
import { findingsAt, findingsBeneath, isOpen } from '../model/findings.js';
import { graphOf, kids } from '../model/graph.js';
import { moduleWord } from '../model/modules.js';
import { heatRank } from '../model/health.js';
import { refresh } from './header.js';

/** List the modules on this picture. A click shows one alone. */
export function drawModuleKey() {
  const el = $('modkey');
  if (!el) return;
  const M = S.mod && S._mods;
  el.classList.toggle('on', !!(M && M.list.length));
  if (!M || !M.list.length) {
    el.innerHTML = '';
    return;
  }
  const gr = graphOf(S.cur),
    fc = id =>
      findingsAt(S.cur, id).filter(isOpen).length +
      (() => {
        const nd = gr.nodes.find(q => q.id === id);
        if (!nd || !kids(nd).length) return 0;
        const r = findingsBeneath(nd);
        return (r.high || 0) + (r.med || 0);
      })();
  // A circle's name has a number of files in it, so the number of boxes needs a word.
  const here = moduleWord(S.cur) === 'Imports' ? ' here' : '';
  el.innerHTML = `<b class="mkh">${moduleWord(S.cur)}</b>${M.list
    .map(m => {
      const f = m.ids.reduce((a, id) => a + fc(id), 0);
      return `<button class="mkb" style="--mc:var(--m${m.c})" data-mk="${esc(m.name)}" title="${esc(m.name)}" aria-pressed="${S.modF === m.name}"><i></i>${esc(m.label)}<span>${m.ids.length}${here}${f ? ` · <em>${f} ⚑</em>` : ''}</span></button>`;
    })
    .join('')}${S.modF ? '<button class="mkb clr" data-mk="">Show all</button>' : ''}`;
  el.querySelectorAll('[data-mk]').forEach(
    b =>
      (b.onclick = () => {
        const v = b.dataset.mk;
        S.modF = v && S.modF !== v ? v : null;
        render();
        refresh();
      }),
  );
}

/** Explain the heat, and name the three worst boxes. It is hidden while the Health tab says the same. */
export function drawHeatKey() {
  const el = $('heatkey');
  if (!el) return;
  const inPanel = !S.mobile && S.rp && S.itab === 'health' && !S.bare;
  el.classList.toggle('on', !!S.heat && !inPanel);
  if (!S.heat) {
    el.innerHTML = '';
    return;
  }
  const R = heatRank(),
    bad = R.filter(x => x.h.b >= 2).slice(0, 3),
    good = R.filter(x => x.h.b === 0).length;
  el.innerHTML = `<span class="hmfield" aria-hidden="true"></span><span class="hmends"><span>cool: nothing wrong</span><span>hot: slow, failing or full of findings, weighted by traffic</span></span><span class="hmw">${bad.length ? 'Hottest: ' + bad.map(x => `<button class="hmgo" data-hm="${esc(x.n.id)}" title="${esc(x.h.why.join(' · '))}">${esc(x.n.label)} <b>${x.h.score}</b></button>`).join('') : 'Nothing hot at this layer.'}</span><span class="note">${good} of ${R.length} boxes working well. Score 0-100 from p95 vs budget, errors and open findings.</span>`;
  el.querySelectorAll('.hmgo').forEach(
    b =>
      (b.onclick = () => {
        S.selNode = b.dataset.hm;
        S.focus = b.dataset.hm;
        render();
        refresh();
        const n = graphOf(S.cur).nodes.find(m => m.id === b.dataset.hm);
        if (n) tween(focusOn(n, Math.max(view.k, 0.8)), 320);
      }),
  );
}
