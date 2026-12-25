/** Keep up with the repo: look for a newer map four times a second, and bring the page to it without moving anything. */

import { $ } from '../core/dom.js';
import { announce, toast } from '../core/messages.js';
import { S } from '../core/state.js';
import { CODE, F, G, LIVE, TOP, replaceMap } from '../data/index.js';
import { pointers } from '../input/pointer.js';
import { keepPlaces } from '../layout/keep.js';
import { busy, fit, fitView, putFitView, tween, view } from '../map/camera.js';
import { setGraph } from '../map/navigate.js';
import { render } from '../map/render.js';
import { compare } from '../model/changes.js';
import { indexModel } from '../model/findings.js';
import { defaultTrail } from '../model/graph.js';
import { refresh } from '../shell/header.js';
import { indexBoxes } from '../shell/palette.js';

/** How often to look, in milliseconds. */
const EVERY = 250;

/** After this many looks that find no file, the page has no folder to follow, and stops. */
const MOST_MISSES = 20;

/** The number of the map the page shows. */
let number = LIVE?.number;

/** How many looks in a row found nothing. */
let misses = 0;

/** The longest title of a commit the passing message says in full, in characters. The Changes tab always has all of it. */
const LONGEST = 72;

/** Whether a look is under way. */
let looking = false;

/**
 * Run a script that sits beside the page. A promise of whether it was there.
 *
 * Parameters
 * ----------
 * file : string
 *     Its path from the page.
 *
 * Returns
 * -------
 * Promise<boolean>
 *     Whether it ran.
 */
function run(file) {
  return new Promise(done => {
    const script = document.createElement('script');
    // Without a new address each time, the browser would answer with the script it already has.
    script.src = `${file}?${Date.now()}`;
    script.onload = script.onerror = e => {
      script.remove();
      done(e.type === 'load');
    };
    document.head.append(script);
  });
}

/**
 * Tell whether the page can change now without getting in someone's way.
 *
 * Returns
 * -------
 * boolean
 *     False while the camera moves, a pointer is down, the play-through runs, or a form, the search or a dialog is open.
 */
function isFree() {
  const typing = document.activeElement?.matches('input:not([type=checkbox]), textarea');
  return !busy && !S.play && !S.dis && !pointers.size && !typing && $('pal').hidden && !$('dlg').classList.contains('on');
}

/** Look for newer maps, and show each one in turn. A promise, settled once the page is up to date. */
async function look() {
  if (looking || !S.following || document.hidden) return;
  looking = true;
  try {
    const found = await run('newest.js');
    misses = found ? 0 : misses + 1;
    if (misses >= MOST_MISSES) S.following = false;
    if (found && isFree()) await catchUp(window.WHORL_NEWEST);
  } finally {
    looking = false;
  }
}

/**
 * Bring the page to the newest map. A promise, settled once it is there.
 *
 * Parameters
 * ----------
 * newest : Object
 *     What `newest.js` says: `run`, `number` and `first`.
 *
 * Notes
 * -----
 * The page loads itself again when it is another page by now, or slept through more changes than are kept.
 */
async function catchUp(newest) {
  if (newest.run !== LIVE.run || number < newest.first || number > newest.number) return location.reload();
  while (number < newest.number) {
    window.WHORL_CHANGES = {};
    if (!(await run(`changes/${number + 1}.js`))) return location.reload();
    number++;
    show(window.WHORL_CHANGES[number]);
  }
}

/**
 * Show the next map.
 *
 * Parameters
 * ----------
 * change : Object
 *     What it changes, as `whorl` wrote it.
 */
function show(change) {
  const was = replaceMap(change);
  for (const { graph } of change.pictures) {
    const old = was.G[graph.id],
      gr = G[graph.id];
    // A function or a loop is read from top to bottom, so its boxes follow the order of the code.
    if (old && gr.layer < 2 && !gr.lens) keepPlaces(old, gr);
  }
  indexModel(was.F);
  indexBoxes();
  const now = { G, F, CODE };
  const files = new Set([...Object.keys(change.sources), ...Object.keys(was.CODE).filter(file => !CODE[file])]);
  S.lit = true;
  S.stops.unshift({ commit: change.commit, ...compare(was, now, files) });
  stay();
  tell(S.stops[0]);
}

/**
 * Draw the picture that is open again, where it was. When it is gone, open the nearest one above it that isn't.
 *
 * Notes
 * -----
 * The camera stays too, unless it shows the whole picture. Then it goes on showing all of it, so a new box is never out of sight.
 */
function stay() {
  if (!F.some(f => f.id === S.sel)) Object.assign(S, { sel: null, step: null, drill: false, ask: null });
  if (S._place && !G[S._place]) S._place = null;
  if (!G[S.cur]) {
    S.hover = null;
    return setGraph(S.trail.filter(id => G[id]).at(-1) ?? TOP);
  }
  if (!S.trail.every(id => G[id])) S.trail = defaultTrail(S.cur);
  if (S.from && !G[S.from.g]?.nodes.some(n => n.id === S.from.n)) S.from = null;
  const here = id => G[S.cur].nodes.some(n => n.id === id);
  if (!here(S.selNode)) S.selNode = null;
  if (!here(S.hover)) S.hover = null;
  const wasFitted = Math.abs(view.k / fitView.k - 1) < 0.01 && Math.hypot(view.x - fitView.x, view.y - fitView.y) < 4;
  render();
  refresh();
  putFitView(fit());
  if (wasFitted) tween(fitView, 320);
}

/**
 * Say that the page has a newer map.
 *
 * Parameters
 * ----------
 * stop : Object
 *     The entry of `S.stops`.
 */
function tell({ commit, functions, findings }) {
  const parts = [
    [functions.new.length, 'new'],
    [functions.changed.length, 'changed'],
    [functions.gone.length, 'gone'],
  ].filter(([n]) => n);
  const said = parts.length ? parts.map(([n, how]) => `${n} ${how}`).join(', ') : 'no function changed';
  const found = findings.new.length ? `, ${findings.new.length} new finding${findings.new.length > 1 ? 's' : ''}` : '';
  const title = commit ? commit.title : 'Map updated';
  const text = `${title.length > LONGEST ? `${title.slice(0, LONGEST).replace(/\s+\S*$/, '')}…` : title}: ${said}${found}.`;
  toast(text);
  announce(`The map was updated. ${text}`);
}

/** Start keeping up. A page that was made without a repo has nothing to follow. */
export function initFollow() {
  Object.assign(S, { stops: [], lit: true, following: !!LIVE });
  if (!LIVE) return;
  setInterval(look, EVERY);
  document.addEventListener('visibilitychange', look);
}
