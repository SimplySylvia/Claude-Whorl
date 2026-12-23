// The map this page shows. `data.js`, which sits beside index.html, puts both files on `window.WHORL` before this runs.
// A classic script rather than fetch(), because a page opened from disk (file://) may not fetch its neighbours.
import { load } from './load.js';

const tables = load(window.WHORL.graph, window.WHORL.findings);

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

/** Which play-through to start with on this picture: one that names it, or the first. */
export const PLAYFOR = gid => tables.PLAYFOR[gid] ?? Object.keys(PLAY)[0];
