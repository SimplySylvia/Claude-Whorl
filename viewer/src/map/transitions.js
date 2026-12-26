/**
 * How the map changes from one drawing to the next: a crossfade, or a lens that comes and goes. `render` draws
 * everything afresh, so each change compares now with last time.
 */

import { reducedMotion } from '../core/dom.js';
import { S } from '../core/state.js';
import { busy, detailLock } from './camera.js';
import { svg, world } from './surface.js';

/** The lenses that are drawn on the map, besides hiding wires. */
const LENSES = ['heat', 'mod', 'only'];

/** What the last drawing showed: the picture, its place and its lenses. */
let look = null;
/** Which lenses the last drawing had on. */
let lenses = null;
/** Ends the entrance of a lens. */
let lensTimer = 0;
/** Ends the pulse of a selected box. */
let selectTimer = 0;
/** The box that was selected in the last drawing. */
let lastSelected;
/** The groups of wires being shown again, or null. */
export let wiresEntering = null;
/** The boxes that a lens had dimmed and that now come back, or null. */
let undimmed = null;

/**
 * Fade the old drawing out over the new one.
 *
 * Notes
 * -----
 * It puts a copy of the old drawing on top, so call it before the new one is drawn.
 */
function crossfade() {
  svg.querySelectorAll('g.xold').forEach(o => o.remove());
  const o = world.cloneNode(true);
  o.removeAttribute('id');
  o.setAttribute('class', 'xold');
  o.setAttribute('aria-hidden', 'true');
  o.querySelectorAll('[id]').forEach(e => e.removeAttribute('id'));
  world.after(o);
  const a = o.animate([{ opacity: 1 }, { opacity: 0 }], {
    duration: 220,
    easing: 'cubic-bezier(.2,0,0,1)',
    fill: 'forwards',
  });
  a.onfinish = () => o.remove();
}

/**
 * Take a lens away the way it came, while the new drawing is already below.
 *
 * Parameters
 * ----------
 * off : Array<string>
 *     The lenses switched off.
 * wout : Array<string>
 *     The groups of wires being hidden.
 *
 * Notes
 * -----
 * A copy of the old drawing shows only the parts the lens added, and plays its entrance backwards. Boxes the lens had
 * dimmed ease back to full strength.
 */
function playLensExit(off, wout) {
  svg.querySelectorAll('g.xold').forEach(o => o.remove());
  const o = world.cloneNode(true);
  o.removeAttribute('id');
  o.querySelectorAll('[id]').forEach(e => e.removeAttribute('id'));
  o.setAttribute('aria-hidden', 'true');
  o.setAttribute('class', 'xold lx ' + off.map(k => 'lx-' + k).join(' '));
  if (wout.length) o.querySelectorAll(wout.map(gq => '.e.wg-' + gq).join(',')).forEach(e => e.classList.add('wout'));
  if (off.includes('only')) {
    undimmed = new Set([...world.querySelectorAll('.n.dim,.n.dimp')].map(n => n.dataset.id));
  }
  world.after(o);
  setTimeout(() => o.remove(), 620);
  off.forEach(k => svg.classList.add('lout-' + k));
  clearTimeout(playLensExit._t);
  playLensExit._t = setTimeout(() => {
    ['heat', 'mod', 'only', 'wire'].forEach(k => svg.classList.remove('lout-' + k));
  }, 700);
  if (undimmed)
    queueMicrotask(() => {
      (undimmed || []).forEach(id => world.querySelector(`.n[data-id="${CSS.escape(id)}"]`)?.classList.add('undim'));
      undimmed = null;
    });
}

/** Play what changed since the last drawing. `render` calls it first. */
export function playChanges() {
  const before = lenses,
    now = { heat: !!S.heat, mod: !!S.mod, only: !!S.only, hiddenWires: new Set(S.wHide || []) };
  playExit(before, now);
  if (before && !reducedMotion) playEntrance(before, now);
  lenses = now;
  if (S.selNode !== lastSelected) {
    lastSelected = S.selNode;
    if (S.selNode && !reducedMotion) pulseSelection();
  }
}

/**
 * Play what is going away.
 *
 * Parameters
 * ----------
 * before : Object|null
 *     The lenses that were on.
 * now : Object
 *     The lenses that are on.
 *
 * Notes
 * -----
 * A lens that went away on its own plays its own exit. Any other change of the same picture crossfades. A new picture
 * has the camera's own move, and nothing plays here.
 */
function playExit(before, now) {
  const place = [S.cur, S.mode, !!S.diff, !!S.far, !!S.vfar, S.stops.length, S.past?.id, S.since?.id, S.lit].join('|'),
    lens = [!!S.heat, !!S.mod, S.modF || '', !!S.only, [...(S.wHide || [])].join(',')].join('|'),
    was = look;
  look = { graph: S.cur, place, lens };
  if (!was || was.graph !== S.cur || (was.place === place && was.lens === lens)) return;
  if (busy || reducedMotion || detailLock != null || !world.firstChild) return;
  const off = before ? LENSES.filter(k => before[k] && !now[k]) : [],
    wiresOff = before ? [...now.hiddenWires].filter(kind => !before.hiddenWires.has(kind)) : [];
  if (wiresOff.length) off.push('wire');
  if (off.length && was.place === place) playLensExit(off, wiresOff);
  else crossfade();
}

/**
 * Play the entrance of the lenses that came on.
 *
 * Parameters
 * ----------
 * before : Object
 *     The lenses that were on.
 * now : Object
 *     The lenses that are on.
 */
function playEntrance(before, now) {
  const on = LENSES.filter(k => now[k] && !before[k]);
  wiresEntering = new Set([...before.hiddenWires].filter(kind => !now.hiddenWires.has(kind)));
  if (wiresEntering.size) on.push('wire');
  if (!on.length) return;
  const all = [...LENSES, 'wire'];
  all.forEach(k => svg.classList.toggle(`lin-${k}`, on.includes(k)));
  clearTimeout(lensTimer);
  lensTimer = setTimeout(() => {
    all.forEach(k => svg.classList.remove(`lin-${k}`));
    wiresEntering = null;
  }, 1100);
}

/** Pulse the box that was just selected. */
function pulseSelection() {
  svg.classList.remove('selx');
  void svg.getBoundingClientRect;
  svg.classList.add('selx');
  clearTimeout(selectTimer);
  selectTimer = setTimeout(() => svg.classList.remove('selx'), 400);
}

/**
 * Keep the flowing dashes in step across a redraw.
 *
 * Notes
 * -----
 * A new drawing would start every animation again. Each loop's delay is set to where the clock is in it.
 */
export function keepPhase() {
  const t = performance.now();
  svg.style.setProperty('--fd16', (-(t % 1600)).toFixed(0) + 'ms');
  svg.style.setProperty('--fd1', (-(t % 1000)).toFixed(0) + 'ms');
  svg.style.setProperty('--fd24', (-(t % 2400)).toFixed(0) + 'ms');
  svg.style.setProperty('--fd11', (-(t % 1100)).toFixed(0) + 'ms');
  svg.style.setProperty('--fd08', (-(t % 800)).toFixed(0) + 'ms');
}

/** The picture whose opening is playing. */
let introOf = null;
/** When it began. */
let introStart = 0;
/** Ends it. */
let introTimer = 0;
/** Play a picture's opening, in which boxes appear and wires draw themselves, once for each visit. */
export function playIntro() {
  if (introOf !== S.cur) {
    introOf = S.cur;
    introStart = performance.now();
    svg.classList.add('intro');
    clearTimeout(introTimer);
    introTimer = setTimeout(() => svg.classList.remove('intro'), 1500);
  }
  svg.style.setProperty('--introD', (-(performance.now() - introStart)).toFixed(0) + 'ms');
}
