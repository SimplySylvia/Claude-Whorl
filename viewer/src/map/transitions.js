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
  const sig = [
    S.cur,
    S.mode,
    !!S.heat,
    !!S.mod,
    S.modF || '',
    !!S.only,
    S.wHide ? [...S.wHide].join(',') : '',
    !!S.diff,
    !!S.far,
    !!S.vfar,
  ].join('|');
  const can =
    look &&
    sig !== look &&
    sig.split('|')[0] === look.split('|')[0] &&
    !busy &&
    !reducedMotion &&
    detailLock == null &&
    world.firstChild;
  /* v4.26 lens entrances / v4.28 lens exits: what was switched on plays an entrance; what was switched off plays the reverse */
  const was = lenses || {},
    now = { heat: !!S.heat, mod: !!S.mod, only: !!S.only, wh: new Set(S.wHide || []) };
  const off = [],
    wout = lenses ? [...now.wh].filter(x => !was.wh.has(x)) : [];
  if (lenses) {
    if (was.heat && !now.heat) off.push('heat');
    if (was.mod && !now.mod) off.push('mod');
    if (was.only && !now.only) off.push('only');
    if (wout.length) off.push('wire');
  }
  /* only the lens fields changed? then the exit animations carry it; anything else (level, view, compare) gets the plain crossfade */
  const rest = x => {
    const q = x.split('|');
    return [q[0], q[1], q[7], q[8], q[9]].join('|');
  };
  if (can) {
    if (off.length && rest(sig) === rest(look)) playLensExit(off, wout);
    else crossfade();
  }
  look = sig;
  if (lenses && !reducedMotion) {
    const on = [];
    if (now.heat && !was.heat) on.push('heat');
    if (now.mod && !was.mod) on.push('mod');
    if (now.only && !was.only) on.push('only');
    wiresEntering = new Set([...was.wh].filter(x => !now.wh.has(x)));
    if (wiresEntering.size) on.push('wire');
    if (on.length) {
      ['heat', 'mod', 'only', 'wire'].forEach(k => svg.classList.toggle('lin-' + k, on.includes(k)));
      clearTimeout(lensTimer);
      lensTimer = setTimeout(() => {
        ['heat', 'mod', 'only', 'wire'].forEach(k => svg.classList.remove('lin-' + k));
        wiresEntering = null;
      }, 1100);
    }
  }
  lenses = now;
  if (S.selNode !== lastSelected) {
    lastSelected = S.selNode;
    if (S.selNode && !reducedMotion) {
      svg.classList.remove('selx');
      void svg.getBoundingClientRect;
      svg.classList.add('selx');
      clearTimeout(selectTimer);
      selectTimer = setTimeout(() => svg.classList.remove('selx'), 400);
    }
  }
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
