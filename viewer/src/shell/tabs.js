import { $, esc } from '../core/dom.js';
import { S } from '../core/state.js';
import { F } from '../data/index.js';
import { isOpen, severityOf, visible } from '../model/findings.js';
import { codeOf, graphOf } from '../model/graph.js';
import { heatRank } from '../model/health.js';
import { drawConsole } from '../panels/console.js';
import { drawHealth } from '../panels/health.js';
import { drawStack } from '../panels/stack.js';
import { layout } from './frame.js';
import { icon24 } from './icons.js';
import { drawHeatKey } from './lens-keys.js';

export function drawTabs() {
  const open = F.filter(isOpen),
    hi = open.filter(f => severityOf(f).s === 'high').length,
    md = open.filter(f => severityOf(f).s === 'med').length,
    nw = open.filter(f => f.isNew).length;
  const hasCode = graphOf(S.cur).layer >= 2 && !!codeOf(S.cur);
  const T = [
    ['find', 'Findings', open.length ? `<span class="cnt">${open.length}</span>` : ''],
    ['code', 'Code', hasCode ? '<span class="dot" title="Code for this layer"></span>' : ''],
    [
      'health',
      'Health',
      (() => {
        const R = heatRank(),
          w = R.filter(x => x.h.b >= 3).length;
        return w ? `<span class="cnt hm">${w}</span>` : '';
      })(),
    ],
    ['stack', 'Stack', ''],
  ];
  if (S.mobile) T.push(['layers', 'Layers', ''], ['cons', 'Console', '']);
  // The full-screen button sits in the same row, and a tablist may hold nothing but tabs.
  $('itabs').innerHTML =
    '<div role="tablist" aria-label="Inspector" style="display:contents">' +
    T.map(
      ([k, l, x]) =>
        `<button role="tab" data-itab="${k}" aria-selected="${S.itab === k}" aria-controls="${{ find: 'pFind', code: 'pCode', health: 'pHealth', stack: 'pStack', layers: 'pLayers', cons: 'pCons' }[k]}">${l}${x}</button>`,
    ).join('') +
    '</div>' +
    (S.mobile
      ? ''
      : `<button class="rpx" id="bRpFull" aria-pressed="${!!S.rpFull}" title="${S.rpFull ? 'Exit full screen (Esc)' : 'Open the panel full screen'}" aria-label="${S.rpFull ? 'Exit full screen' : 'Full screen panel'}">${icon24(S.rpFull ? 'shrink' : 'expand')}</button>`);
  $('pFind').hidden = S.itab !== 'find';
  $('pCode').hidden = S.itab !== 'code';
  $('pHealth').hidden = S.itab !== 'health';
  if (S.itab === 'health') drawHealth();
  $('pStack').hidden = S.itab !== 'stack';
  if (S.itab === 'stack') drawStack();
  drawHeatKey();
  $('pLayers').hidden = S.itab !== 'layers';
  $('pCons').hidden = S.itab !== 'cons';
  $('pFind').classList.toggle(
    'drill',
    !!(S.drill && S.sel && F.find(f => f.id === S.sel) && visible(F.find(f => f.id === S.sel))),
  );
  $('peek').innerHTML =
    `<span><b class="c">${hi}</b> high</span><span><b class="w">${md}</b> medium</span>${S.diff ? `<span><b class="n">${nw}</b> new</span>` : ''}<span style="margin-left:auto">${S.sel && S.drill ? esc((F.find(f => f.id === S.sel) || {}).rule || '') : '611 loops'}</span>`;
}

export function showTab(t, o = {}) {
  S.itab = t;
  if (S.mobile) {
    if (S.snap === 'peek' || o.snap) S.snap = o.snap || 'half';
  } else if (t === 'find' || t === 'code' || t === 'health' || t === 'stack') S.rp = true;
  layout(o.refit);
}

export function openConsole(tab) {
  if (tab) S.dtab = tab;
  if (S.mobile) {
    S.itab = 'cons';
    if (S.snap === 'peek') S.snap = 'half';
  } else S.cons = true;
  layout(!S.mobile);
  drawConsole();
}
