/** What a person can do with a finding. */

import { $ } from '../core/dom.js';
import { copy, toast } from '../core/messages.js';
import { S, STATUS } from '../core/state.js';
import { F, SAMPLE } from '../data/index.js';
import { setGraph } from '../map/navigate.js';
import { render } from '../map/render.js';
import { findingText } from '../model/findings.js';
import { mermaid } from '../model/mermaid.js';
import { layout } from '../shell/frame.js';
import { refresh } from '../shell/header.js';
import { indexBoxes } from '../shell/palette.js';
import { drawTabs, openConsole, showTab } from '../shell/tabs.js';
import { drawCode } from './code.js';
import { drawDetail } from './detail.js';
import { drawFindings } from './findings-list.js';

/**
 * Choose a finding: light it on the map and open its details.
 *
 * Parameters
 * ----------
 * id : string
 *     The finding's id.
 *
 * Notes
 * -----
 * When it isn't on the current picture, the deepest picture it is on opens.
 */
export function pickFinding(id) {
  const f = F.find(x => x.id === id);
  if (!f) return;
  S.drill = true;
  S.itab = 'find';
  if (S.mobile && S.snap === 'peek') S.snap = 'half';
  else if (!S.mobile) S.rp = true;
  layout();
  $('ibody').scrollTop = 0;
  if (S.sel === id) {
    render();
    refresh();
    return;
  }
  S.sel = id;
  S.step = null;
  S.ask = null;
  S.askA = null;
  S.dis = null;
  const inStack = f.stack.some(s => s[0] === S.cur);
  if (inStack) {
    render();
    refresh();
  } else {
    const last = f.stack[f.stack.length - 1][0];
    setGraph(last);
  }
}

/**
 * Choose a finding on the map. A second click on it brings its details back.
 *
 * Parameters
 * ----------
 * id : string
 *     The finding's id.
 */
export function selectFinding(id) {
  if (S.sel === id) {
    S.drill = true;
    showTab('find');
    drawFindings();
    $('ibody').scrollTop = 0;
    return;
  }
  pickFinding(id);
}

/**
 * Run one of the buttons in a finding's details.
 *
 * Parameters
 * ----------
 * a : string
 *     The button's `data-act`.
 */
export function runAction(a) {
  const f = F.find(x => x.id === S.sel);
  if (a === 'handoff') copy(findingText(f), 'the finding, with its evidence');
  else if (a === 'ask') {
    S.ask = S.ask === f.id ? null : f.id;
    S.askA = null;
    drawDetail();
  } else if (a === 'copyask')
    copy(
      `Using whorl, explain finding ${f.id} (${f.rule}, ${f.file}). Is it real, what calls it, and what does it lead to?`,
      'the prompt',
    );
  else if (a === 'dismiss') {
    S.dis = S.dis === f.id ? null : f.id;
    drawDetail();
    setTimeout(() => $('disf')?.querySelector('input')?.focus(), 0);
  } else if (a === 'discancel') {
    S.dis = null;
    drawDetail();
  } else if (a === 'restore') {
    STATUS[f.id] = 'open';
    delete f.dismiss;
    render();
    refresh();
    if (SAMPLE) toast('Restored. It will show on the next rebuild too.');
    else copy(`Using whorl, restore finding ${f.id}: it should no longer be dismissed.`, TO_KEEP);
  } else if (a === 'mer') copy(mermaid(), 'Mermaid for this layer');
  else if (a === 'ctx') {
    openConsole();
  } else if (a === 'back') {
    S.drill = false;
    S.step = null;
    drawFindings();
    drawTabs();
    $('ibody').scrollTop = 0;
  }
}

/** What a page can't do itself: it is a file on disk, and only Whorl's own command can write in the repo. */
const TO_KEEP = 'the line that keeps this. Paste it into Claude Code';

/** Listen to the dismiss form and to the two switches in the panels. */
export function initFindingForms() {
  document.addEventListener('submit', e => {
    e.preventDefault();
    const f = F.find(x => x.id === S.sel);
    if (!f) return;
    if (e.target.id === 'disf') {
      const r = e.target.querySelector('input[name=dr]:checked').value,
        n = $('dn').value.trim();
      STATUS[f.id] = 'dismissed';
      f.dismiss = { reason: r, note: n || 'no note', by: 'you · just now' };
      S.dis = null;
      render();
      refresh();
      if (SAMPLE) toast(`Dismissed as “${r}”. It stays dismissed after rebuilds.`);
      else copy(`Using whorl, dismiss finding ${f.id}. Reason: ${r}.${n ? ` Note: ${n}` : ''}`, TO_KEEP);
    }
  });
  document.addEventListener('change', e => {
    if (e.target.id === 'ovt') {
      S.ov = e.target.checked;
      drawCode();
      drawDetail();
    }
  });
  $('noai').addEventListener('change', e => {
    S.noai = e.target.checked;
    $('side').classList.toggle('noai', S.noai);
    render();
    refresh();
    indexBoxes();
  });
}
