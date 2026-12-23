import { toast } from '../core/messages.js';
import { S } from '../core/state.js';
import { DATA_MAP, FIRST_FLOW, G, RT, SMW, STATES_MAP } from '../data/index.js';
import { setGraph } from '../map/navigate.js';
import { render } from '../map/render.js';
import { defaultTrail } from '../model/graph.js';
import { refresh } from '../shell/header.js';
import { closeMenus } from '../shell/menus.js';

export const MODES = [
  ['logic', 'Logic', '1'],
  ['runtime', 'Runtime', '2'],
  ['data', 'Data', '3'],
  ['states', 'States', '4'],
];

const isPlace = id => !G[id].lens;

export function syncMode() {
  const l = G[S.cur].lens;
  if (l === 'data') S.mode = 'data';
  else if (l === 'state' || l === 'index') S.mode = 'states';
  else {
    S._place = S.cur;
    if (S.mode === 'states') S.mode = 'logic';
  }
}

export function setMode(m) {
  closeMenus();
  const missing = {
    runtime: !Object.keys(RT).length && 'This map has no production data. Connect a source to see it here.',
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
    if (m === 'runtime' && was !== 'runtime')
      toast('Runtime from Datadog: env:prod, last 24 h. Boxes over their latency budget glow.');
  }
}

export function openMachine(gid, state) {
  S.mode = 'states';
  setGraph(gid, { trail: [STATES_MAP, gid].filter(Boolean), node: state || null });
}

export function viewTabs() {
  return `<div class="vseg" role="tablist" aria-label="View">${MODES.map(([k, l, key]) => `<button role="tab" data-mode="${k}" aria-selected="${S.mode === k}" title="${l} (${key})">${l}</button>`).join('')}</div>`;
}

export function initModes() {
  /* ================= VIEWS, STATE CALLOUTS, RUNTIME OVERLAY, PLAY-THROUGH ================= */
  Object.assign(S, { mode: 'logic', play: null, tok: null, wf: false, _place: null });
}
