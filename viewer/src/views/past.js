/** Going back in time: the page shows the map of an older commit, and comes back to the newest one just as it was. */

import { announce, toast } from '../core/messages.js';
import { runScript } from '../core/script.js';
import { S } from '../core/state.js';
import { G, LIVE, showMap, shownMap } from '../data/index.js';
import { loadFrom } from '../data/load.js';
import { NOTHING, changedFiles, shareParts, stepBack, unpack, withVerdicts } from '../data/past.js';
import { writeAddress } from '../map/navigate.js';
import { compare } from '../model/changes.js';
import { indexModel } from '../model/findings.js';
import { defaultTrail } from '../model/graph.js';
import { dayOf, follow, marksOf, namesBefore } from '../model/timeline.js';
import { layout } from '../shell/frame.js';
import { indexBoxes } from '../shell/palette.js';
import { drawTimeline } from '../shell/timeline.js';
import { stay } from './follow.js';
import { playClose } from './play.js';

/** Where `whorl history` keeps its scripts, seen from the page. */
const FOLDER = '../history';

/** How many maps are kept once they are made. Going on from one is quicker than from the newest. */
const MOST_KEPT = 24;

/** How many of them keep their tables, which take more room. */
const MOST_TABLES = 4;

/** What `stops.js` says, or nothing when there is no history. */
let said = null;

/** How many more times to look for a history when there is none. `whorl open` starts one, and the page can be quicker. */
let looks = 20;

/** The newest map, from `shownMap`, while the page shows another one. */
let live = null;

/** The maps that are made, by commit: `map`, `findings` and, once it was on the page, `tables`. The one used last is at the end. */
const made = new Map();

/** The place on the timeline to go to, and whether the page is on its way. */
let wanted = 0,
  going = false;

/** Whether to show the commit again that the page is on already, since something else is to be said about it. */
let again = false;

/** What a person had open, and what the page opened in its place on another commit: `cur`, `trail` and the mark, `at`. */
let opened = null;

/**
 * Tell what the newest map is of.
 *
 * Returns
 * -------
 * Object
 *     `commit` and `edited`, as `marksOf` takes them.
 */
const newest = () => ({ commit: S.stops[0]?.commit ?? LIVE?.commit, edited: !!(live ?? shownMap()).map.rest.app.edited });

/** Read which commits there are, unless the page shows one that the new list no longer has in the same place. A promise. */
export async function readStops() {
  looks--;
  if (!(await runScript(`${FOLDER}/stops.js`))) return drawTimeline();
  const next = window.WHORL_HISTORY,
    marks = marksOf(next.stops, newest());
  if (S.past && marks[S.past.at]?.id !== S.past.id) return;
  if (said?.made_by !== next.made_by) made.clear();
  said = next;
  S.marks = marks;
  drawTimeline();
}

/**
 * Tell whether to look for more commits.
 *
 * Returns
 * -------
 * boolean
 *     Whether some are on their way, or it is too early to say that there is no history.
 */
export const isWaiting = () => isFilling() || (!said && looks > 0);

/**
 * Tell whether more commits may be on their way.
 *
 * Returns
 * -------
 * boolean
 *     Whether the list isn't done, or doesn't have the newest commit yet.
 */
export const isFilling = () => !!said && (said.start === 'filling' || (S.marks[0].id === 'now' && !newest().edited));

/**
 * Go to a commit. A promise, settled once the page is there. When it is asked for another one on the way, it goes there.
 *
 * Parameters
 * ----------
 * at : number
 *     Its place in `S.marks`: 0 for the newest map. Beyond either end, the first or the last.
 */
export async function goToMark(at) {
  wanted = Math.max(0, Math.min(S.marks.length - 1, at));
  if (going) return;
  going = true;
  try {
    while (again || wanted !== (S.past?.at ?? 0)) {
      again = false;
      await show(wanted);
    }
  } catch (e) {
    wanted = S.past?.at ?? 0;
    if (!S.since?.stop) S.since = null;
    toast('That commit can’t be shown. Run `whorl history` to map it again.');
    readStops();
  } finally {
    going = false;
    drawTimeline();
  }
}

/**
 * Go some commits on from the one that is asked for.
 *
 * Parameters
 * ----------
 * by : number
 *     1 for the next older one, -1 for the next newer one.
 */
export const stepMark = by => goToMark((going ? wanted : (S.past?.at ?? 0)) + by);

/**
 * Compare two commits: go to the newer one, with everything lit that changed since the older one. A promise, settled once it is there.
 *
 * Parameters
 * ----------
 * a, b : number
 *     Their places in `S.marks`.
 */
export function compareMarks(a, b) {
  if (a === b) return;
  S.since = { id: S.marks[Math.max(a, b)].id };
  S.lit = again = true;
  S.itab = 'changes';
  return goToMark(Math.min(a, b));
}

/** Stop comparing, and stay on the commit. A promise. */
export function stopComparing() {
  S.since = null;
  again = true;
  return goToMark(S.past?.at ?? 0);
}

/**
 * Show the map of a commit. A promise, settled once the page shows it.
 *
 * Parameters
 * ----------
 * at : number
 *     Its place in `S.marks`.
 */
async function show(at) {
  const mark = S.marks[at];
  live ??= shownMap();
  // What is compared with a commit is older. Going back to that one or beyond ends it.
  const base = S.since ? S.marks.findIndex(({ id }) => id === S.since.id) : -1,
    isComparing = base > at,
    olderAt = isComparing ? base : at ? at + 1 : 0,
    isSame = !S.marks[olderAt] || (!isComparing && S.marks[olderAt].same);
  const now = at ? await tablesAt(at) : live,
    older = olderAt && !isSame ? await tablesAt(olderAt).catch(e => (isComparing ? Promise.reject(e) : null)) : null;
  if (S.play) playClose(); // its steps are boxes of the map that goes
  const from = S.past?.at ?? 0,
    before = showMap(now);
  // A finding that a person dealt with on this page is still dealt with on the way back.
  indexModel([...before.F, ...live.tables.F]);
  indexBoxes();
  const files = older && changedFiles(older.map, now.map),
    changed = older ? compare(older.tables, now.tables, files, namesBefore(S.marks, at, olderAt)) : NO_CHANGE,
    stop = { commit: mark, ...changed };
  S.past = at ? { at, id: mark.id, isKnown: !!(older || S.marks[at + 1]?.same), stop, then: countOf(now.tables), now: countOf(live.tables) } : null;
  S.since = isComparing ? { id: S.since.id, at: base, files: files.size, stop, then: countOf(older.tables), now: countOf(now.tables) } : null;
  // What a commit changed is the first thing to know about it, unless something else is being read.
  if (!from && S.itab === 'find' && !S.sel) S.itab = 'changes';
  open(from, at);
  if (!at) live = null;
  layout();
  writeAddress('replaceState');
  drawTimeline();
  announce(at ? `${mark.title}, ${dayOf(mark.at)}. The map shows this commit.` : 'The map shows the newest code again.');
}

/**
 * Count what is on a map.
 *
 * Parameters
 * ----------
 * tables : Object
 *     Its tables.
 *
 * Returns
 * -------
 * Object
 *     How many `functions` and open `findings` there are.
 */
const countOf = ({ G, F }) => ({
  functions: Object.values(G).filter(gr => gr.layer === 2).length,
  findings: F.filter(f => f.status === 'open').length,
});

/** What `compare` says when nothing changed. */
const NO_CHANGE = { boxes: {}, wires: {}, functions: { new: [], changed: [], gone: [] }, findings: { new: [], gone: [] } };

/**
 * Open the picture that a person had open on the last commit.
 *
 * Parameters
 * ----------
 * from : number
 *     The place in `S.marks` of the commit the page showed.
 * to : number
 *     The place of the one it shows now.
 *
 * Notes
 * -----
 * On a commit without that picture the page opens the nearest one above it, and it goes back to the picture itself on a commit that
 * has it.
 */
function open(from, to) {
  if (S.cur !== opened?.shown) opened = { cur: S.cur, trail: S.trail, at: from };
  const [cur, ...above] = [opened.cur, ...opened.trail].map(id => follow(S.marks, id, opened.at, to));
  if (G[cur]) {
    S.cur = cur;
    S.trail = above.every(id => G[id]) ? above : defaultTrail(cur);
  } else S.trail = above;
  stay();
  opened.shown = S.cur;
}

/**
 * Get the tables of an old commit.
 *
 * Parameters
 * ----------
 * at : number
 *     Its place in `S.marks`.
 *
 * Returns
 * -------
 * Promise<Object>
 *     `map`, `findings` and `tables`, as `showMap` takes them.
 */
async function tablesAt(at) {
  const commit = await mapAt(at);
  keep(at, commit);
  if (!commit.tables) {
    // Commits with the same code share one map, which counts once, at its latest use.
    const near = [...new Set([...made.values()].reverse())].filter(other => other.tables);
    for (const old of near.splice(MOST_TABLES - 1)) delete old.tables;
    commit.tables = loadFrom(commit.map, withVerdicts(commit.findings, live.findings), [live, ...near]);
    // Every box that is still there stands where it stands today. A function or a loop is read from top to bottom.
    for (const [id, gr] of Object.entries(commit.tables.G)) {
      const today = live.tables.G[id];
      if (today && today !== gr && !gr._lay && gr.layer < 2 && !gr.lens) gr._today = today;
    }
  }
  return commit;
}

/**
 * Get the map of an old commit: from the nearest newer one that is made, one commit at a time.
 *
 * Parameters
 * ----------
 * at : number
 *     Its place in `S.marks`.
 *
 * Returns
 * -------
 * Promise<Object>
 *     `map` and `findings`. The object stays the same as long as it is kept.
 */
async function mapAt(at) {
  let i = at;
  while (i > 0 && !made.has(S.marks[i].id)) i--;
  let commit = made.get(S.marks[i].id) ?? (await newestCommit());
  if (!i && S.marks[0].id === 'now') keep(1, commit), (i = 1);
  while (i < at) {
    const mark = S.marks[++i];
    if (!mark.same) commit = stepBack(commit, await read(mark.id));
    // On a long way, some maps are kept to go on from later.
    if (i % 10 === 0) keep(i, commit);
  }
  return commit;
}

/**
 * Get the map of the newest commit that the history has.
 *
 * Returns
 * -------
 * Promise<Object>
 *     `map` and `findings`: today's when it is of that commit, else the one that is kept whole.
 */
async function newestCommit() {
  if (S.marks[0].id !== 'now') return { map: live.map, findings: live.findings, tables: live.tables };
  if (!(await runScript(`${FOLDER}/whole.js`))) throw new Error('no whole map');
  const { map, findings } = stepBack({ ...NOTHING, findings: { ...live.findings, findings: [] } }, await unpack(window.WHORL_WHOLE));
  delete window.WHORL_WHOLE;
  return { map: shareParts(map, live.map), findings };
}

/**
 * Read how to get to a commit from the next newer one.
 *
 * Parameters
 * ----------
 * id : string
 *     Its hash.
 *
 * Returns
 * -------
 * Promise<Object>
 *     The step, for `stepBack`.
 */
async function read(id) {
  if (!(await runScript(`${FOLDER}/${id}.js`))) throw new Error(`no step to ${id}`);
  const packed = window.WHORL_BACK[id];
  delete window.WHORL_BACK[id];
  return unpack(packed);
}

/**
 * Keep a map, and let go of the one that wasn't used for the longest time.
 *
 * Parameters
 * ----------
 * at : number
 *     Its place in `S.marks`.
 * commit : Object
 *     The map.
 */
function keep(at, commit) {
  const { id } = S.marks[at];
  made.delete(id);
  made.set(id, commit);
  if (made.size > MOST_KEPT) made.delete(made.keys().next().value);
}

/** Forget the maps that are made. Their boxes stand where they stood on the newest map, and that is another one now. */
export function forgetPast() {
  made.clear();
  S.since = null;
}
