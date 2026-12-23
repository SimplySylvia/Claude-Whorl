// The map this page shows. `data.js`, which sits beside index.html, puts both files on `window.WHORL` before this runs.
// A classic script rather than fetch(), because a page opened from disk (file://) may not fetch its neighbours.
import { load } from './load.js';

const { graph, findings, at } = window.WHORL;
const tables = load(graph, findings);

export const APP = graph.app;
/** Where to start: the id of a picture, a box or a finding. */
export const START = at;
/** The sample app from the demo, which also gets the demo's invented console sessions and notes. */
export const SAMPLE = graph.graph_rev === 'shopfront-1';
export const LOOPS = graph.loops.length;

export const LAYERS = ['System', 'Flow', 'Function', 'Loop'];
export const {
  G,
  F,
  RULES,
  MARKS,
  RTEV,
  CODE,
  BLAST,
  INTEG,
  TECH,
  REPO,
  SYSLOGO,
  SYSICO,
  SMW,
  SMLOOP,
  SMSYS,
  SMFN,
  SMFNS,
  RT,
  RTE,
  LOGS,
  DBQ,
  QCHIP,
  TABLES,
  TRACE,
  PLAY,
} = tables;

const first = test => Object.keys(G).find(id => test(G[id]));
/** The pictures the view switch goes to. Any of them can be missing. */
export const DATA_MAP = first(g => g.lens === 'data');
export const STATES_MAP = first(g => g.lens === 'index');
export const FIRST_FLOW = first(g => g.layer === 1 && !g.lens) ?? first(g => !g.lens);

/** Which play-through to start with on this picture: one that names it, or the first. */
export const PLAYFOR = gid => tables.PLAYFOR[gid] ?? Object.keys(PLAY)[0];
