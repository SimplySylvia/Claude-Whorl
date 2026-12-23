import { $ } from './env.js';
import { S } from './state.js';
import { app, itabs, layout } from './shell.js';
import { announce, apply, render } from './map.js';

/* ---------- inspector width: wider by default, drag the left edge to resize, or open it full screen ---------- */
function rpMax() {
  return Math.max(320, app.clientWidth - (S.lp ? 292 : 12) - 380);
}
export function rpWidth() {
  const W = app.clientWidth,
    def = W < 1100 ? 380 : Math.min(620, Math.max(460, Math.round(W * 0.34)));
  let w = S.rpUser || def;
  return Math.round(Math.max(320, Math.min(rpMax(), w)));
}
function setRpw(w, save) {
  S.rpUser = Math.round(w);
  layout(false);
  if (typeof render === 'function') apply();
  const h = $('rsz');
  if (h) {
    h.setAttribute('aria-valuenow', S.rpw);
    h.setAttribute('aria-valuemax', rpMax());
  }
  if (save)
    try {
      localStorage.setItem('whorl-rpw', S.rpw);
    } catch (e) {}
}

export function init() {
  try {
    const v = +localStorage.getItem('whorl-rpw');
    if (v > 0) S.rpUser = v;
  } catch (e) {}
  (() => {
    const h = document.createElement('div');
    h.className = 'rsz';
    h.id = 'rsz';
    h.setAttribute('role', 'separator');
    h.setAttribute('aria-orientation', 'vertical');
    h.setAttribute('aria-label', 'Resize the inspector');
    h.setAttribute('aria-valuemin', '320');
    h.tabIndex = 0;
    h.title = 'Drag to resize. Double-click to reset.';
    h.innerHTML = '<span></span>';
    $('side').appendChild(h);
    let d = null;
    h.addEventListener('pointerdown', e => {
      if (S.mobile || S.rpFull) return;
      e.preventDefault();
      h.setPointerCapture(e.pointerId);
      d = { x: e.clientX, w: S.rpw };
      app.classList.add('rsizing');
    });
    h.addEventListener('pointermove', e => {
      if (!d) return;
      setRpw(d.w + (d.x - e.clientX));
    });
    const end = () => {
      if (!d) return;
      d = null;
      app.classList.remove('rsizing');
      setRpw(S.rpw, true);
    };
    h.addEventListener('pointerup', end);
    h.addEventListener('pointercancel', end);
    h.addEventListener('dblclick', () => {
      S.rpUser = null;
      try {
        localStorage.removeItem('whorl-rpw');
      } catch (e) {}
      layout(false);
      apply();
    });
    h.addEventListener('keydown', e => {
      if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
        e.preventDefault();
        setRpw(S.rpw + (e.key === 'ArrowLeft' ? 32 : -32), true);
      }
    });
  })();
  document.addEventListener('click', e => {
    if (e.target.closest('#bRpFull')) {
      S.rpFull = !S.rpFull;
      layout(false);
      itabs();
      announce && announce(S.rpFull ? 'Inspector full screen' : 'Inspector beside the map');
    }
  });
}
