/**
 * The map this page shows, as the tables the viewer reads. `README.md` says what each one holds.
 *
 * Notes
 * -----
 * `data.js`, which sits beside index.html, puts both files on `window.WHORL` before this runs. It is a script and not
 * a `fetch()`, because a page opened from disk may not fetch its neighbours.
 */

import { load } from './load.js';

const { graph, findings, at } = window.WHORL;
/** Every table, from `load`. */
const tables = load(graph, findings);

/** The app the map is of: its name, commit and branch. */
export const APP = graph.app;
/** Where to start: the id of a picture, a box or a finding. */
export const START = at;
/** Whether this is the demo's sample app, which also gets the demo's invented notes. */
export const SAMPLE = graph.graph_rev === 'shopfront-1';
/** Where the production numbers come from and the time they cover, or nothing when the map has none. */
export const MEASURED = graph.runtime ? `${graph.runtime.source} · ${graph.runtime.window}` : '';

/** How many loops the map has. */
export const LOOPS = graph.loops.length;

/** The names of the four layers, from the top. A map with no System picture has folders and files there. */
export const LAYERS = [...(tables.G.system ? ['System', 'Flow'] : ['Folder', 'File']), 'Function', 'Loop'];

/** The tables, by the short names the demo gave them. `README.md` says what each one holds. */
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

/**
 * Find the first picture that passes a test.
 *
 * Parameters
 * ----------
 * test : Function
 *     Takes a picture.
 *
 * Returns
 * -------
 * string|undefined
 *     The picture's id.
 */
const first = test => Object.keys(G).find(id => test(G[id]));

/** The picture the Data view opens. A map with no database has none. */
export const DATA_MAP = first(g => g.lens === 'data');
/** The picture the States view opens. A map with no state machine has none. */
export const STATES_MAP = first(g => g.lens === 'index');
/** The picture at the top of the map: the System picture, or else the front page of folders and files. */
export const TOP = G.system ? 'system' : (first(g => g.layer === 0 && !g.lens) ?? first(g => !g.lens));
/** The picture the Logic view opens when it was never open before. */
export const FIRST_FLOW = G.system ? (first(g => g.layer === 1 && !g.lens) ?? TOP) : TOP;

/**
 * Choose the play-through to start with on a picture: one that names it, or the first.
 *
 * Parameters
 * ----------
 * gid : string
 *     The picture's id.
 *
 * Returns
 * -------
 * string|undefined
 *     The play-through's id.
 */
export const PLAYFOR = gid => tables.PLAYFOR[gid] ?? Object.keys(PLAY)[0];
