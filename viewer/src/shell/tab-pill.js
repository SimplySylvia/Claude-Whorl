/** The pill behind the chosen tab, which slides from one to the next, and the panel's own small fade. */

import { $, reducedMotion } from '../core/dom.js';
import { S } from '../core/state.js';
import { app } from './frame.js';

/** Where each row's pill was last, to start from there when the row is drawn again. */
const lastPill = new Map();

/** Move the pill of every row to its chosen tab. */
function slidePills() {
  document.querySelectorAll('.vseg,.itabs,.tabs,.dtabs').forEach(tl => {
    if (!tl.offsetParent) return;
    const sel = tl.querySelector('[role=tab][aria-selected=true]');
    let ind = tl.querySelector(':scope>i.tind');
    if (!sel) {
      if (ind) ind.style.opacity = 0;
      return;
    }
    const key = tl.id || tl.className.split(' ')[0];
    const pos = { x: sel.offsetLeft, w: sel.offsetWidth, y: sel.offsetTop, h: sel.offsetHeight };
    const set = p => {
      ind.style.transform = `translateX(${p.x}px)`;
      ind.style.width = p.w + 'px';
      ind.style.top = p.y + 'px';
      ind.style.height = p.h + 'px';
    };
    if (!ind) {
      ind = document.createElement('i');
      ind.className = 'tind';
      ind.setAttribute('aria-hidden', 'true');
      tl.prepend(ind);
      tl.classList.add('hasind');
      const prev = lastPill.get(key);
      if (prev && !reducedMotion) {
        ind.style.transition = 'none';
        set(prev);
        void ind.offsetWidth;
        ind.style.transition = '';
      }
    }
    ind.style.opacity = 1;
    set(pos);
    lastPill.set(key, pos);
  });
}

/** Move the pills whenever a tab is chosen or the page changes size. */
export function initTabPill() {
  const mo = new MutationObserver(() => {
    cancelAnimationFrame(slidePills.r);
    slidePills.r = requestAnimationFrame(slidePills);
  });
  document
    .querySelectorAll('.vseg,.itabs,.tabs,.dtabs,#vsegc')
    .forEach(el =>
      mo.observe(el, { childList: true, subtree: true, attributes: true, attributeFilter: ['aria-selected'] }),
    );
  const ro2 = new ResizeObserver(() => requestAnimationFrame(slidePills));
  ro2.observe(app);
  requestAnimationFrame(slidePills);
}

/** Fade the inspector's content in when it turns to something else. */
export function initInspectorFade() {
  const ib = $('ibody');
  if (ib && !reducedMotion) {
    let last = '';
    new MutationObserver(() => {
      const h = (S.sel || '') + '|' + (S.selNode || '') + '|' + S.itab;
      if (h === last) return;
      last = h;
      ib.classList.remove('swapin');
      void ib.offsetWidth;
      ib.classList.add('swapin');
    }).observe(ib, { childList: true });
  }
}
