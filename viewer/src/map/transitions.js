import { reducedMotion } from '../core/dom.js';
import { S } from '../core/state.js';
import { busy, detailLock } from './camera.js';
import { svg, world } from './surface.js';

/* crossfade for a detail-level switch while the person zooms: a copy of the old drawing sits on top and fades out over the new one */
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

/* v4.28: a lens switched off leaves the way it came. A copy of the old drawing shows only the lens parts and plays the entrance backwards over the new drawing;
   boxes and wires that were dimmed or stepped back by the lens ease back to full strength */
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

let look = null;
let lenses = null;
let lensTimer = 0;
let selectTimer = 0;
let lastSelected;
export let wiresEntering = null;
let undimmed = null;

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

const LENSES = ['heat', 'mod', 'only'];

function playExit(before, now) {
  const place = [S.cur, S.mode, !!S.diff, !!S.far, !!S.vfar].join('|'),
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

function pulseSelection() {
  svg.classList.remove('selx');
  void svg.getBoundingClientRect;
  svg.classList.add('selx');
  clearTimeout(selectTimer);
  selectTimer = setTimeout(() => svg.classList.remove('selx'), 400);
}

export function keepPhase() {
  const t = performance.now();
  svg.style.setProperty('--fd16', (-(t % 1600)).toFixed(0) + 'ms');
  svg.style.setProperty('--fd1', (-(t % 1000)).toFixed(0) + 'ms');
  svg.style.setProperty('--fd24', (-(t % 2400)).toFixed(0) + 'ms');
  svg.style.setProperty('--fd11', (-(t % 1100)).toFixed(0) + 'ms');
  svg.style.setProperty('--fd08', (-(t % 800)).toFixed(0) + 'ms');
}

let introOf = null;
let introStart = 0;
let introTimer = 0;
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
