/** The four ways to look at the app: its logic, how it runs, its data and its state machines. */

import { toast } from '../core/messages.js';
import { S } from '../core/state.js';
import { DATA_MAP, FIRST_FLOW, G, MEASURED, RT, SMW, STATES_MAP } from '../data/index.js';
import { setGraph } from '../map/navigate.js';
import { render } from '../map/render.js';
import { defaultTrail } from '../model/graph.js';
import { anyBudget } from '../model/health.js';
import { refresh } from '../shell/header.js';
import { closeMenus } from '../shell/menus.js';

/** Each view's id, name and shortcut. */
export const MODES = [
  ['logic', 'Logic', '1'],
  ['runtime', 'Runtime', '2'],
  ['data', 'Data', '3'],
  ['states', 'States', '4'],
];

/**
 * Tell whether a picture is part of the logic map, and not a lens on it.
 *
 * Parameters
 * ----------
 * id : string
 *     Id of a picture.
 *
 * Returns
 * -------
 * boolean
 *     Whether it is.
 */
const isPlace = id => !G[id].lens;

/**
 * Make the view follow the picture that is open.
 *
 * Notes
 * -----
 * It also remembers the last place on the logic map, to come back to.
 */
export function syncMode() {
  const l = G[S.cur].lens;
  if (l === 'data') S.mode = 'data';
  else if (l === 'state' || l === 'index') S.mode = 'states';
  else {
    S._place = S.cur;
    if (S.mode === 'states') S.mode = 'logic';
  }
}

/**
 * Switch to a view.
 *
 * Parameters
 * ----------
 * m : string
 *     `logic`, `runtime`, `data` or `states`.
 *
 * Notes
 * -----
 * When this map has nothing for that view, a message says what is missing and nothing changes. From a box that writes
 * a state, States opens that state's machine.
 */
export function setMode(m) {
  closeMenus();
  const missing = {
    runtime:
      !Object.keys(RT).length &&
      (MEASURED
        ? `${MEASURED.split(' · ')[0]} says nothing about requests and jobs. Its numbers are in the Data view.`
        : 'This map has no production data. Connect a source to see it here.'),
    data: !DATA_MAP && 'This map has no database in it.',
    states: !STATES_MAP && 'No state machines were found in this app.',
  }[m];
  if (missing) return toast(missing);
  const was = S.mode;
  S.mode = m;
  if (m === 'data') {
    if (G[S.cur].lens !== 'data') setGraph(DATA_MAP, { trail: [DATA_MAP] });
  } else if (m === 'states') {
    const w = S.selNode && SMW[S.cur + '#' + S.selNode];
    if (w) openMachine(w[0], w[1]);
    else if (!['state', 'index'].includes(G[S.cur].lens)) setGraph(STATES_MAP, { trail: [STATES_MAP] });
  } else {
    if (!isPlace(S.cur)) setGraph(S._place || FIRST_FLOW, { trail: defaultTrail(S._place || FIRST_FLOW) });
    else {
      render();
      refresh();
    }
    if (m === 'runtime' && was !== 'runtime') toast(`Runtime from ${MEASURED}.${anyBudget() ? ' Boxes over their latency budget glow.' : ''}`);
  }
}

/**
 * Open a state machine.
 *
 * Parameters
 * ----------
 * gid : string
 *     Id of its picture.
 * state : string, optional
 *     A state to select.
 */
export function openMachine(gid, state) {
  S.mode = 'states';
  setGraph(gid, { trail: [STATES_MAP, gid].filter(Boolean), node: state || null });
}

/**
 * Write the switch between the views.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
export function viewTabs() {
  return `<div class="vseg" role="tablist" aria-label="View">${MODES.map(([k, l, key]) => `<button role="tab" data-mode="${k}" aria-selected="${S.mode === k}" title="${l} (${key})">${l}</button>`).join('')}</div>`;
}

/** Set the state this folder keeps in `S`. */
export function initModes() {
  Object.assign(S, { mode: 'logic', play: null, tok: null, _place: null });
}
