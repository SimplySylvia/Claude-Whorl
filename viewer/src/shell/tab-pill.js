import { $, reducedMotion } from '../core/dom.js';
import { S } from '../core/state.js';
import { app } from './frame.js';

/* v4.25 tab indicators: one pill that glides to the chosen tab */
const lastPill = new Map();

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

export function initInspectorFade() {
  /* v4.25 inspector body: a short fade-up when its content changes to another item */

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
