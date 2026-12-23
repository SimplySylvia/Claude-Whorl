import { render } from './render.js';
import { svg, world } from './surface.js';

/* crossfade for a detail-level switch while the person zooms: a copy of the old drawing sits on top and fades out over the new one */
export function crossfade() {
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
export function playLensExit(off, wout) {
  svg.querySelectorAll('g.xold').forEach(o => o.remove());
  const o = world.cloneNode(true);
  o.removeAttribute('id');
  o.querySelectorAll('[id]').forEach(e => e.removeAttribute('id'));
  o.setAttribute('aria-hidden', 'true');
  o.setAttribute('class', 'xold lx ' + off.map(k => 'lx-' + k).join(' '));
  if (wout.length) o.querySelectorAll(wout.map(gq => '.e.wg-' + gq).join(',')).forEach(e => e.classList.add('wout'));
  if (off.includes('only')) {
    render._undim = new Set([...world.querySelectorAll('.n.dim,.n.dimp')].map(n => n.dataset.id));
  }
  world.after(o);
  setTimeout(() => o.remove(), 620);
  off.forEach(k => svg.classList.add('lout-' + k));
  clearTimeout(playLensExit._t);
  playLensExit._t = setTimeout(() => {
    ['heat', 'mod', 'only', 'wire'].forEach(k => svg.classList.remove('lout-' + k));
  }, 700);
  if (render._undim)
    queueMicrotask(() => {
      (render._undim || []).forEach(id =>
        world.querySelector(`.n[data-id="${CSS.escape(id)}"]`)?.classList.add('undim'),
      );
      render._undim = null;
    });
}
