/** The timeline: one mark for every commit, the newest on the right, and the words that say the page shows the past. */

import { $, app, esc } from '../core/dom.js';
import { S } from '../core/state.js';
import { LIVE } from '../data/index.js';
import { setGraph } from '../map/navigate.js';
import { dayOf, markDays, markHeight, markText } from '../model/timeline.js';
import { compareMarks, goToMark, isFilling, isWaiting, readStops, stepMark } from '../views/past.js';
import { layout } from './frame.js';
import { icon24 } from './icons.js';

/** How wide a mark is with the space around it, in pixels. The style sheet has it too. */
const MARK_W = 14;

/** How many marks apart two days are written. */
const DAYS_APART = Math.ceil(96 / MARK_W);

/** How long the film stays on a commit, in milliseconds. */
const FILM_MS = 900;

/** How often to look for more commits while they are being mapped, in milliseconds. */
const FILLING_MS = 3000;

/** Goes to the next commit of the film. */
let filmTimer = null;

/** The marks that are drawn. */
let drawn = null;

/** Draw the timeline, and say on the map when it is of an old commit. */
export function drawTimeline() {
  const at = S.past?.at ?? 0,
    mark = S.marks[at];
  app.classList.toggle('past', !!S.past);
  if ($('tline').hidden || !mark) return drawEmpty(!mark);
  drawEmpty(S.marks.length < 2);
  $('tlTitle').textContent = mark.title;
  $('tlAbout').textContent = [mark.id !== 'now' && mark.id.slice(0, 7), at ? `${at} commit${at > 1 ? 's' : ''} ago` : '', S.since && `compared with ${S.since.id.slice(0, 7)}`].filter(Boolean).join(' · ');
  $('tlLive').hidden = !!at;
  $('tlNow').hidden = !at;
  $('tlOlder').disabled = at === S.marks.length - 1;
  $('tlNewer').disabled = !at;
  $('tlPlay').innerHTML = icon24(S.film ? 'pause' : 'play', 18);
  $('tlPlay').setAttribute('aria-label', S.film ? 'Pause' : 'Play the commits');
  drawMarks(at);
}

/**
 * Say why there are no marks.
 *
 * Parameters
 * ----------
 * isEmpty : boolean
 *     Whether there are none.
 */
function drawEmpty(isEmpty) {
  $('tline').classList.toggle('empty', isEmpty);
  const why = isFilling() ? 'The past commits are being mapped. Each one appears here when it is done.' : 'No past commits are mapped yet. `whorl history` maps them.';
  $('tlNone').textContent = isEmpty ? why : '';
}

/**
 * Draw the marks, and light the one the map is of.
 *
 * Parameters
 * ----------
 * at : number
 *     Its place in `S.marks`.
 */
function drawMarks(at) {
  const strip = $('tlStrip'),
    last = S.marks.length - 1;
  if (drawn !== S.marks) {
    drawn = S.marks;
    const days = markDays(S.marks, DAYS_APART);
    strip.innerHTML = `<div class="tlm">${S.marks.map((mark, i) => markHTML(mark, i, days.get(i))).reverse().join('')}</div>`;
  }
  strip.querySelector('.on')?.classList.remove('on');
  strip.querySelectorAll('.later').forEach(el => el.classList.remove('later'));
  const marks = strip.firstChild.children,
    on = marks[last - at];
  on.classList.add('on');
  for (let i = last - at + 1; i <= last; i++) marks[i].classList.add('later');
  [...marks].forEach((el, i) => {
    el.classList.toggle('base', last - i === S.since?.at);
    el.classList.toggle('between', !!S.since && last - i < S.since.at && last - i > at);
  });
  strip.setAttribute('aria-valuemin', 1);
  strip.setAttribute('aria-valuemax', last + 1);
  strip.setAttribute('aria-valuenow', last - at + 1);
  strip.setAttribute('aria-valuetext', markText(S.marks[at]));
  const left = on.offsetLeft - strip.scrollLeft;
  if (left < MARK_W * 3 || left > strip.clientWidth - MARK_W * 3) strip.scrollLeft = at ? on.offsetLeft - strip.clientWidth / 2 : 1e6;
}

/**
 * Write a mark.
 *
 * Parameters
 * ----------
 * mark : Object
 *     From `marksOf`.
 * i : number
 *     Its place in `S.marks`.
 * day : string|undefined
 *     The day to write below it.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function markHTML(mark, i, day) {
  const has = counts => Object.keys(counts ?? {}).length > 0;
  return (
    `<span class="tlk${mark.files === 0 ? ' none' : ''}" data-mark="${i}" title="${esc(markText(mark))}">` +
    `${has(mark.came) ? '<i class="k2"></i>' : ''}${has(mark.went) ? '<i class="k3"></i>' : ''}` +
    `<i class="k1" style="height:${markHeight(mark.lines)}px"></i>${day ? `<small>${esc(day)}</small>` : ''}</span>`
  );
}

/**
 * Write over the map when it is from, unless it is the newest one, and what it is compared with.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
export function pastNote() {
  const time = { hour: '2-digit', minute: '2-digit' };
  if (S.since) return `<span class="pastn">What changed from ${dayOf(S.marks[S.since.at].at)} to ${S.past ? dayOf(S.past.stop.commit.at) : 'now'}</span>`;
  return S.past ? `<span class="pastn">You’re looking at ${dayOf(S.past.stop.commit.at, time)}</span>` : '';
}

/** Open or close the timeline, and remember it in this browser. */
export function toggleTimeline() {
  if (!LIVE || S.mobile) return;
  S.tl = !S.tl;
  // The drawer stands where the timeline goes.
  if (S.tl) S.cons = false;
  else filmStop();
  try {
    localStorage.setItem('whorl-timeline', S.tl ? '1' : '0');
  } catch (e) {}
  layout();
  drawTimeline();
  layout(true); // now that it has its height
}

/** Stop going on by itself. */
export function filmStop() {
  clearTimeout(filmTimer);
  if (!S.film) return;
  S.film = false;
  drawTimeline();
}

/** Go through the commits up to the newest one, from the one the page shows or else from the oldest. */
async function filmStart() {
  S.film = true;
  if (!S.past) await goToMark(S.marks.length - 1);
  else drawTimeline();
  if (S.film) filmTimer = setTimeout(filmNext, FILM_MS);
}

/** Go on to the next commit that changed code. */
async function filmNext() {
  let next = (S.past?.at ?? 0) - 1;
  while (next > 0 && S.marks[next + 1].same) next--;
  await goToMark(next);
  if (!S.past) return filmStop();
  if (S.film) filmTimer = setTimeout(filmNext, FILM_MS);
}

/**
 * Run a key pressed on the marks.
 *
 * Parameters
 * ----------
 * e : KeyboardEvent
 *     The key.
 */
function onStripKey(e) {
  const at = S.past?.at ?? 0,
    to = { ArrowLeft: at + 1, ArrowDown: at + 1, ArrowRight: at - 1, ArrowUp: at - 1, PageDown: at + 10, PageUp: at - 10, Home: 1e9, End: 0 }[e.key];
  if (to === undefined) return;
  e.preventDefault();
  e.stopPropagation();
  filmStop();
  if (Math.abs(to - at) === 1) stepMark(to - at);
  else goToMark(to);
}

/** Go to the commit in the address the page was opened with, on the picture it names. */
async function openAddress() {
  const [id, commit] = S.address,
    at = commit ? S.marks.findIndex(mark => mark.id.startsWith(commit)) : 0;
  if (at < 1) return;
  await goToMark(at);
  setGraph(id);
}

/** Wire up the timeline. A page that was made without a repo has none. */
export function initTimeline() {
  $('bTime').hidden = !LIVE;
  if (!LIVE) return;
  try {
    S.tl = localStorage.getItem('whorl-timeline') === '1';
  } catch (e) {}
  const wire = (id, run) => ($(id).onclick = () => (filmStop(), run()));
  $('bTime').onclick = toggleTimeline;
  wire('tlOlder', () => stepMark(1));
  wire('tlNewer', () => stepMark(-1));
  wire('tlNow', () => {
    goToMark(0);
    $('tlStrip').focus({ preventScroll: true });
  });
  $('tlPlay').onclick = () => (S.film ? filmStop() : filmStart());
  $('tlStrip').onclick = e => {
    const mark = e.target.closest('[data-mark]');
    if (!mark) return;
    filmStop();
    if (e.shiftKey) compareMarks(+mark.dataset.mark, S.past?.at ?? 0);
    else goToMark(+mark.dataset.mark);
  };
  $('tlStrip').onkeydown = onStripKey;
  setInterval(() => isWaiting() && !document.hidden && readStops(), FILLING_MS);
  layout();
  readStops().then(openAddress);
}
