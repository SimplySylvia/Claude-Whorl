/**
 * The map this page shows, as the tables the viewer reads. `README.md` says what each one holds.
 *
 * Notes
 * -----
 * `data.js`, which sits beside index.html, puts both files on `window.WHORL` before this runs. It is a script and not
 * a `fetch()`, because a page opened from disk may not fetch its neighbours.
 */

import { applyChange, takeApart } from './apply.js';
import { load, loadFrom } from './load.js';

/** The map as it was read, taken apart: `rest`, `pictures` and `sources`. */
let map = takeApart(window.WHORL.graph);
/** Its findings, as they were read. */
let { findings } = window.WHORL;
/** Every table, from `load`. */
let tables = load(window.WHORL.graph, findings);

/** The app the map is of: its name, commit and branch. */
export let APP = map.rest.app;
/** Where to start: the id of a picture, a box or a finding. */
export const START = window.WHORL.at;
/** Which map of the repo this is, for a page that keeps up with it: `run`, `number` and `commit`. Else nothing. */
export const LIVE = window.WHORL.live;
/** Whether this is the demo's sample app, which also gets the demo's invented notes. */
export const SAMPLE = map.rest.graph_rev === 'shopfront-1';
/** Where the production numbers come from and the time they cover, or nothing when the map has none. */
export let MEASURED = measured();

/** What said the numbers of the Data view, when that isn't the same. */
export let DB_SOURCE = map.rest.runtime?.db_source;

/** How many loops the map has. */
export let LOOPS = window.WHORL.graph.loops.length;

/** The names of the four layers, from the top. A map with no System picture has folders and files there. */
export let LAYERS = layers();

/** The tables, by the short names the demo gave them. `README.md` says what each one holds. */
export let {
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
  TRACES,
  SEEN,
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
export let DATA_MAP;
/** The picture the States view opens. A map with no state machine has none. */
export let STATES_MAP;
/** The picture at the top of the map: the System picture, or else the front page of folders and files. */
export let TOP;
/** The picture of what the app runs on, or the list of them. A repo whose files don't say has none. */
export let PLATFORM;
/** The picture the Logic view opens when it was never open before. */
export let FIRST_FLOW;
findWaysIn();

/** Find the pictures that the views open. */
function findWaysIn() {
  DATA_MAP = first(g => g.lens === 'data');
  STATES_MAP = first(g => g.lens === 'index');
  TOP = G.system ? 'system' : (first(g => g.layer === 0 && !g.lens) ?? first(g => !g.lens));
  PLATFORM = first(g => g.layer < 0);
  FIRST_FLOW = G.system ? (first(g => g.layer === 1 && !g.lens) ?? TOP) : TOP;
}

/**
 * Say where the production numbers come from.
 *
 * Returns
 * -------
 * string
 *     The source and the time, or nothing.
 */
function measured() {
  const { runtime } = map.rest;
  return runtime ? `${runtime.source} · ${runtime.window}` : '';
}

/**
 * Name the four layers.
 *
 * Returns
 * -------
 * Array<string>
 *     The names, from the top.
 */
function layers() {
  return [...(tables.G.system ? ['System', 'Flow'] : ['Folder', 'File']), 'Function', 'Loop'];
}

/**
 * Bring every table up to the next map. Whatever imports one sees the new one from then on.
 *
 * Parameters
 * ----------
 * change : Object
 *     What the next map changes, as `applyChange` takes it.
 *
 * Returns
 * -------
 * Object
 *     The tables as they were before.
 *
 * Notes
 * -----
 * A picture that is the same, and whose code is, stays the same object, with the layout it already has.
 */
export function replaceMap(change) {
  const next = applyChange(map, change);
  return showMap({ map: next, findings: change.findings, tables: loadFrom(next, change.findings, [shownMap()]) });
}

/**
 * Get the map that every table is of now, to come back to it with `showMap`.
 *
 * Returns
 * -------
 * Object
 *     `map`, taken apart, `findings` and `tables`.
 */
export const shownMap = () => ({ map, findings, tables });

/**
 * Put another map in the place of this one. Whatever imports a table sees the new one from then on.
 *
 * Parameters
 * ----------
 * next : Object
 *     The map, as `shownMap` gives it.
 *
 * Returns
 * -------
 * Object
 *     The tables as they were before.
 */
export function showMap(next) {
  const was = tables;
  ({ map, findings, tables } = next);
  APP = map.rest.app;
  MEASURED = measured();
  DB_SOURCE = map.rest.runtime?.db_source;
  LOOPS = [...map.pictures.values()].filter(p => p.loop).length;
  LAYERS = layers();
  ({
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
    TRACES,
    SEEN,
    PLAY,
  } = tables);
  findWaysIn();
  return was;
}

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
export const PLAYFOR = gid => PLAYOF(gid) ?? Object.keys(PLAY)[0];

/**
 * Get the play-through that names a picture.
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
export const PLAYOF = gid => tables.PLAYFOR[gid];
