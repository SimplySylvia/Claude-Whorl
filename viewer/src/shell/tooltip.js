/** The card that explains a mark on the map. */

import { esc } from '../core/dom.js';
import { svg } from '../map/surface.js';

/**
 * Show an element's `data-tip`, a title and a detail with a `|` between them, after a short rest on it. Not for
 * fingers.
 */
export function initTooltip() {
  const tip = document.createElement('div');
  tip.id = 'tip';
  tip.setAttribute('role', 'tooltip');
  tip.setAttribute('aria-hidden', 'true');
  document.body.appendChild(tip);
  let tT = 0,
    cur = null;
  const hide = () => {
    clearTimeout(tT);
    tip.classList.remove('on');
    tip.setAttribute('aria-hidden', 'true');
    cur = null;
  };
  svg.addEventListener('pointerover', e => {
    if (e.pointerType === 'touch') return;
    const el = e.target.closest && e.target.closest('[data-tip]');
    if (el === cur) return;
    hide();
    if (!el) return;
    cur = el;
    tT = setTimeout(() => {
      const [h, d] = el.dataset.tip.split('|');
      tip.innerHTML = `<b>${esc(h)}</b>${d ? `<span>${esc(d)}</span>` : ''}`;
      const r = el.getBoundingClientRect();
      tip.classList.add('on');
      tip.removeAttribute('aria-hidden');
      const w = tip.offsetWidth,
        hh = tip.offsetHeight;
      let x = r.left + r.width / 2 - w / 2,
        y = r.top - hh - 10;
      if (y < 8) y = r.bottom + 10;
      x = Math.max(8, Math.min(innerWidth - w - 8, x));
      tip.style.left = x + 'px';
      tip.style.top = y + 'px';
    }, 280);
  });
  svg.addEventListener('pointerleave', hide);
  svg.addEventListener('pointerdown', hide);
  svg.addEventListener('wheel', hide, { passive: true });
}
