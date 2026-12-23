import { $ } from '../core/dom.js';
import { announce } from '../core/messages.js';
import { S } from '../core/state.js';
import { applyView } from '../map/camera.js';
import { app, layout } from './frame.js';
import { drawTabs } from './tabs.js';

/* ---------- inspector width: wider by default, drag the left edge to resize, or open it full screen ---------- */
function maxInspectorWidth() {
  return Math.max(320, app.clientWidth - (S.lp ? 292 : 12) - 380);
}

export function inspectorWidth() {
  const W = app.clientWidth,
    def = W < 1100 ? 380 : Math.min(620, Math.max(460, Math.round(W * 0.34)));
  let w = S.rpUser || def;
  return Math.round(Math.max(320, Math.min(maxInspectorWidth(), w)));
}

function setInspectorWidth(w, save) {
  S.rpUser = Math.round(w);
  layout(false);
  applyView();
  const h = $('rsz');
  if (h) {
    h.setAttribute('aria-valuenow', S.rpw);
    h.setAttribute('aria-valuemax', maxInspectorWidth());
  }
  if (save)
    try {
      localStorage.setItem('whorl-rpw', S.rpw);
    } catch (e) {}
}

export function initInspector() {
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
      setInspectorWidth(d.w + (d.x - e.clientX));
    });
    const end = () => {
      if (!d) return;
      d = null;
      app.classList.remove('rsizing');
      setInspectorWidth(S.rpw, true);
    };
    h.addEventListener('pointerup', end);
    h.addEventListener('pointercancel', end);
    h.addEventListener('dblclick', () => {
      S.rpUser = null;
      try {
        localStorage.removeItem('whorl-rpw');
      } catch (e) {}
      layout(false);
      applyView();
    });
    h.addEventListener('keydown', e => {
      if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
        e.preventDefault();
        setInspectorWidth(S.rpw + (e.key === 'ArrowLeft' ? 32 : -32), true);
      }
    });
  })();
  document.addEventListener('click', e => {
    if (e.target.closest('#bRpFull')) {
      S.rpFull = !S.rpFull;
      layout(false);
      drawTabs();
      announce(S.rpFull ? 'Inspector full screen' : 'Inspector beside the map');
    }
  });
}
