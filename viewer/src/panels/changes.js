/** The Changes tab: the commit the map is of, and what each new one changed while the page was open. */

import { $, esc } from '../core/dom.js';
import { S } from '../core/state.js';
import { APP, F, G, LIVE } from '../data/index.js';
import { goToBox, setGraph } from '../map/navigate.js';
import { render } from '../map/render.js';
import { severityOf } from '../model/findings.js';
import { parentsOf } from '../model/graph.js';
import { dayOf, largest } from '../model/timeline.js';
import { severityIcon } from '../map/severity.js';
import { refresh } from '../shell/header.js';
import { compareMarks, goToMark, stopComparing } from '../views/past.js';
import { selectFinding } from './finding-actions.js';

/** How many functions are listed. The rest are counted. */
const MOST_LISTED = 12;

/**
 * Write how long ago something was.
 *
 * Parameters
 * ----------
 * at : number
 *     When, in seconds since 1970.
 *
 * Returns
 * -------
 * string
 *     Such as `4 minutes ago`.
 */
function ago(at) {
  const seconds = Math.max(0, Date.now() / 1000 - at),
    [size, word] = [
      [86400, 'day'],
      [3600, 'hour'],
      [60, 'minute'],
    ].find(([size]) => seconds >= size) ?? [0, ''];
  if (!word) return 'just now';
  const n = Math.floor(seconds / size);
  return `${n} ${word}${n > 1 ? 's' : ''} ago`;
}

/**
 * Write a commit's short hash, its age and its size.
 *
 * Parameters
 * ----------
 * commit : Object
 *     From `describe` in the engine.
 *
 * Returns
 * -------
 * string
 *     Text.
 */
function aboutCommit({ id, at, branch, files, commits }) {
  return [
    id.slice(0, 7),
    branch,
    ago(at),
    commits > 1 && `${commits} commits`,
    files != null && `${files} file${files === 1 ? '' : 's'}`,
  ]
    .filter(Boolean)
    .join(' · ');
}

/**
 * Write one row of what changed.
 *
 * Parameters
 * ----------
 * how : string
 *     `new`, `changed` or `gone`.
 * id : string
 *     Id of the function's picture.
 * gr : Object
 *     The picture.
 *
 * Returns
 * -------
 * string
 *     HTML. One that is gone can't be opened.
 */
function functionRow(how, id, gr) {
  const text = `<span class="chw ${how}">${how}</span><span class="chn"><b>${esc(gr.title)}</b><span>${esc(gr.file)}</span></span>`;
  return how === 'gone' ? `<div class="chr">${text}</div>` : `<button class="chr" data-chg="${esc(id)}">${text}</button>`;
}

/**
 * Write what a stop changed.
 *
 * Parameters
 * ----------
 * stop : Object
 *     An entry of `S.stops`.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function stopHTML({ functions, findings }) {
  const added = functions.new.filter(id => G[id]),
    changed = functions.changed.filter(id => G[id]);
  const rows = [
    ...added.map(id => functionRow('new', id, G[id])),
    ...changed.map(id => functionRow('changed', id, G[id])),
    ...functions.gone.map(gr => functionRow('gone', gr.id, gr)),
  ];
  const more = rows.length - MOST_LISTED;
  const found = findings.new
    .map(id => F.find(f => f.id === id))
    .filter(Boolean)
    .map(f => `<button class="chr" data-chf="${esc(f.id)}">${severityIcon(severityOf(f).s)}<span class="chn"><b>${esc(f.title)}</b><span>${esc(f.file)}</span></span></button>`);
  const closed = findings.gone.map(f => `<div class="chr"><span class="chw gone">closed</span><span class="chn"><b>${esc(f.title)}</b><span>${esc(f.file)}</span></span></div>`);
  return (
    `<div class="tally"><div class="n"><b>${functions.new.length}</b>new</div><div><b>${functions.changed.length}</b>changed</div><div><b>${functions.gone.length}</b>gone</div></div>` +
    `<h3 class="cap">Functions</h3>` +
    (rows.length ? `<div class="chl">${rows.slice(0, MOST_LISTED).join('')}</div>` : '<p class="note">No function changed.</p>') +
    (more > 0 ? `<p class="note">And ${more} more.</p>` : '') +
    (found.length || closed.length ? `<h3 class="cap">Findings</h3><div class="chl">${[...found, ...closed].join('')}</div>` : '<p class="note">No finding appeared or closed.</p>')
  );
}

/** The longest title of a commit that is set in large type, in characters. */
const LONGEST_BIG = 72;

/** Draw the tab. */
export function drawChanges() {
  if (S.since) return drawComparison();
  if (S.past) return drawPastChanges(S.past.stop);
  const [stop, ...earlier] = S.stops,
    commit = stop?.commit ?? LIVE.commit,
    changed = stop && (stop.functions.new.length || stop.functions.changed.length || stop.functions.gone.length);
  $('pChanges').innerHTML =
    `<h2${commit.title.length > LONGEST_BIG ? ' class="long"' : ''}>${esc(commit.title)}</h2><p class="chc">${esc(aboutCommit(commit))}</p>` +
    (APP.edited ? '<p class="note">Changes that weren’t committed yet are on this map too.</p>' : '') +
    (stop ? stopHTML(stop) : '<p class="note">Leave this page open. What your next commit changes will be listed here and lit on the map.</p>') +
    `<div class="chb">${changed ? `<button class="chip" id="chLit" aria-pressed="${S.lit}">Lit on the map</button>` : ''}` +
    `<button class="chip" id="chFollow" aria-pressed="${S.following}">Follow commits</button></div>` +
    (earlier.length
      ? `<h3 class="cap">Earlier, since this page was opened</h3><ul class="che">${earlier.map(s => `<li><code>${esc(s.commit?.id.slice(0, 7) ?? '')}</code><span>${esc(s.commit?.title ?? '')}</span></li>`).join('')}</ul>`
      : '');
  listen();
}

/**
 * Draw the tab for an old commit.
 *
 * Parameters
 * ----------
 * stop : Object
 *     What it changed, from `S.past`.
 */
function drawPastChanges(stop) {
  const { title, id, at, files } = stop.commit,
    about = [id.slice(0, 7), dayOf(at), files != null && `${files} file${files === 1 ? '' : 's'}`].filter(Boolean).join(' · ');
  $('pChanges').innerHTML =
    `<h2${title.length > LONGEST_BIG ? ' class="long"' : ''}>${esc(title)}</h2><p class="chc">${esc(about)}</p>` +
    thenAndNow(S.past) +
    `<div class="chb"><button class="go" id="chSince">What changed since then</button><button class="chip" id="chLit" aria-pressed="${S.lit}">Lit on the map</button></div>` +
    `<h3 class="cap">In this commit</h3>` +
    (S.past.isKnown ? stopHTML(stop) : '<p class="note">What this commit changed isn’t known, since the one before it has no map.</p>');
  listen();
}

/**
 * Write how much there was, and how much there is.
 *
 * Parameters
 * ----------
 * counts : Object
 *     `then` and `now`, each with `functions` and `findings`.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
const thenAndNow = ({ then, now }) =>
  `<div class="tally"><div><b>${then.functions}</b>functions then</div><div><b>${now.functions}</b>now</div>` +
  `<div><b>${then.findings}</b>findings then</div><div><b>${now.findings}</b>now</div></div>`;

/** How many of the commits between two are listed. */
const MOST_BETWEEN = 8;

/** Draw the tab for two commits that are compared: what is different, and the largest commits that made it so. */
function drawComparison() {
  const { at, files, stop } = S.since,
    to = S.past?.at ?? 0,
    [older, newer] = [S.marks[at], S.marks[to]],
    n = at - to,
    until = to ? dayOf(newer.at) : 'now';
  const row = i =>
    `<button class="chr" data-chm="${i}"><code>${esc(dayOf(S.marks[i].at, { month: 'short' }))}</code><span class="chn"><b>${esc(S.marks[i].title)}</b></span></button>`;
  $('pChanges').innerHTML =
    `<h2>From ${esc(dayOf(older.at))} to ${esc(until)}</h2>` +
    `<p class="chc">${esc([`${older.id.slice(0, 7)} to ${to ? newer.id.slice(0, 7) : 'now'}`, `${n} commit${n > 1 ? 's' : ''}`, `${files} file${files === 1 ? '' : 's'}`].join(' · '))}</p>` +
    thenAndNow(S.since) +
    `<div class="chb"><button class="go" id="chStop">Stop comparing</button><button class="chip" id="chLit" aria-pressed="${S.lit}">Lit on the map</button></div>` +
    (n > 1 ? `<h3 class="cap">The largest commits in between</h3><div class="chl">${largest(S.marks, to, at, MOST_BETWEEN).map(row).join('')}</div>` : '') +
    `<h3 class="cap">What is different</h3>${stopHTML(stop)}`;
  listen();
}

/** Make the tab's buttons work. */
function listen() {
  const flip = (id, field) => {
    if (!$(id)) return;
    $(id).onclick = () => {
      S[field] = !S[field];
      render();
      refresh();
      $(id)?.focus();
    };
  };
  flip('chLit', 'lit');
  flip('chFollow', 'following');
  if ($('chSince')) $('chSince').onclick = () => compareMarks(S.past.at, 0);
  if ($('chStop')) $('chStop').onclick = stopComparing;
  for (const b of $('pChanges').querySelectorAll('[data-chm]')) b.onclick = () => goToMark(+b.dataset.chm);
  for (const b of $('pChanges').querySelectorAll('[data-chg]')) b.onclick = () => openFunction(b.dataset.chg);
  for (const b of $('pChanges').querySelectorAll('[data-chf]')) b.onclick = () => selectFinding(b.dataset.chf);
}

/**
 * Show a function: its box, on the picture of its file. One with no such box opens by itself.
 *
 * Parameters
 * ----------
 * id : string
 *     Id of the function's picture.
 */
function openFunction(id) {
  const above = parentsOf[id]?.find(p => G[p.g].layer < 2);
  if (above) goToBox(above.g, above.n);
  else setGraph(id);
}
