/** The tabs of the panel on the right, which are the sheet's on a phone. */

import { $, esc } from '../core/dom.js';
import { S } from '../core/state.js';
import { F, LIVE, LOOPS } from '../data/index.js';
import { isOpen, severityOf, visible } from '../model/findings.js';
import { codeOf } from '../model/graph.js';
import { heatRank } from '../model/health.js';
import { showCause } from '../panels/code.js';
import { drawChanges } from '../panels/changes.js';
import { drawConsole } from '../panels/console.js';
import { drawHealth } from '../panels/health.js';
import { drawStack } from '../panels/stack.js';
import { layout } from './frame.js';
import { icon24 } from './icons.js';
import { drawHeatKey } from './lens-keys.js';

/** The element of each tab. */
const PANELS = { find: 'pFind', changes: 'pChanges', code: 'pCode', health: 'pHealth', stack: 'pStack', layers: 'pLayers', cons: 'pCons' };

/**
 * Get the chosen finding.
 *
 * Returns
 * -------
 * Object|undefined
 *     The finding.
 */
const selected = () => F.find(f => f.id === S.sel);

/** Draw the tabs, show the open one and draw what only it needs. */
export function drawTabs() {
  const f = selected();
  $('itabs').innerHTML =
    `<div role="tablist" aria-label="Inspector" style="display:contents">${tabList().map(tabButton).join('')}</div>` +
    // The full-screen button sits in the same row, and a tablist may hold nothing but tabs.
    (S.mobile ? '' : fullScreenButton());
  Object.entries(PANELS).forEach(([tab, id]) => ($(id).hidden = S.itab !== tab));
  if (S.itab === 'changes') drawChanges();
  if (S.itab === 'health') drawHealth();
  if (S.itab === 'stack') drawStack();
  if (S.itab === 'code') showCause();
  drawHeatKey();
  $('pFind').classList.toggle('drill', !!(S.drill && f && visible(f)));
  drawPeekLine();
}

/**
 * List the tabs.
 *
 * Returns
 * -------
 * Array<Array<string>>
 *     Each one's id, name and mark. A phone has two more.
 */
function tabList() {
  const open = F.filter(isOpen).length,
    failing = heatRank().filter(x => x.h.b >= 3).length,
    hasCode = codeOf(S.cur);
  const tabs = [
    ['find', 'Findings', open ? `<span class="cnt">${open}</span>` : ''],
    ...(LIVE?.commit ? [['changes', 'Changes', S.stops.length ? '<span class="dot" title="The map changed"></span>' : '']] : []),
    ['code', 'Code', hasCode ? '<span class="dot" title="Code for this layer"></span>' : ''],
    ['health', 'Health', failing ? `<span class="cnt hm">${failing}</span>` : ''],
    ['stack', 'Stack', ''],
  ];
  return S.mobile ? [...tabs, ['layers', 'Layers', ''], ['cons', 'Console', '']] : tabs;
}

/**
 * Write a tab.
 *
 * Parameters
 * ----------
 * tab : Array<string>
 *     From `tabList`.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function tabButton([id, name, mark]) {
  return `<button role="tab" data-itab="${id}" aria-selected="${S.itab === id}" aria-controls="${PANELS[id]}">${name}${mark}</button>`;
}

/**
 * Write the button that opens the panel over the whole page.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function fullScreenButton() {
  const [title, label, icon] = S.rpFull
    ? ['Exit full screen (Esc)', 'Exit full screen', 'shrink']
    : ['Open the panel full screen', 'Full screen panel', 'expand'];
  return `<button class="rpx" id="bRpFull" aria-pressed="${!!S.rpFull}" title="${title}" aria-label="${label}">${icon24(icon)}</button>`;
}

/** Draw the line that stays when the sheet is down. */
function drawPeekLine() {
  const open = F.filter(isOpen),
    count = severity => open.filter(f => severityOf(f).s === severity).length;
  $('peek').innerHTML =
    `<span><b class="c">${count('high')}</b> high</span><span><b class="w">${count('med')}</b> medium</span>${S.diff ? `<span><b class="n">${open.filter(f => f.isNew).length}</b> new</span>` : ''}<span style="margin-left:auto">${S.sel && S.drill ? esc(selected()?.rule || '') : `${LOOPS} loops`}</span>`;
}

/**
 * Open a tab, and the panel with it.
 *
 * Parameters
 * ----------
 * t : string
 *     Its id.
 * o : Object, optional
 *     `snap`, a height for the sheet, and `refit`, whether to fit the map again.
 */
export function showTab(t, o = {}) {
  S.itab = t;
  if (S.mobile) {
    if (S.snap === 'peek' || o.snap) S.snap = o.snap || 'half';
  } else if (!['layers', 'cons'].includes(t)) S.rp = true;
  layout(o.refit);
}

/** Open the drawer that shows what Claude sees. */
export function openConsole() {
  if (S.mobile) {
    S.itab = 'cons';
    if (S.snap === 'peek') S.snap = 'half';
  } else S.cons = true;
  layout(!S.mobile);
  drawConsole();
}
