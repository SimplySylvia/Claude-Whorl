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
    const saved = +localStorage.getItem('whorl-rpw');
    if (saved > 0) S.rpUser = saved;
  } catch (e) {}
  const edge = addResizeEdge();
  dragEdge(edge);
  edge.addEventListener('dblclick', resetInspectorWidth);
  edge.addEventListener('keydown', e => {
    if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
    e.preventDefault();
    setInspectorWidth(S.rpw + (e.key === 'ArrowLeft' ? 32 : -32), true);
  });
  document.addEventListener('click', e => {
    if (e.target.closest('#bRpFull')) toggleFullScreen();
  });
}

function addResizeEdge() {
  const edge = document.createElement('div');
  edge.className = 'rsz';
  edge.id = 'rsz';
  edge.setAttribute('role', 'separator');
  edge.setAttribute('aria-orientation', 'vertical');
  edge.setAttribute('aria-label', 'Resize the inspector');
  edge.setAttribute('aria-valuemin', '320');
  edge.tabIndex = 0;
  edge.title = 'Drag to resize. Double-click to reset.';
  edge.innerHTML = '<span></span>';
  $('side').appendChild(edge);
  return edge;
}

function dragEdge(edge) {
  let start = null;
  edge.addEventListener('pointerdown', e => {
    if (S.mobile || S.rpFull) return;
    e.preventDefault();
    edge.setPointerCapture(e.pointerId);
    start = { x: e.clientX, w: S.rpw };
    app.classList.add('rsizing');
  });
  edge.addEventListener('pointermove', e => {
    if (start) setInspectorWidth(start.w + (start.x - e.clientX));
  });
  const end = () => {
    if (!start) return;
    start = null;
    app.classList.remove('rsizing');
    setInspectorWidth(S.rpw, true);
  };
  edge.addEventListener('pointerup', end);
  edge.addEventListener('pointercancel', end);
}

function resetInspectorWidth() {
  S.rpUser = null;
  try {
    localStorage.removeItem('whorl-rpw');
  } catch (e) {}
  layout(false);
  applyView();
}

function toggleFullScreen() {
  S.rpFull = !S.rpFull;
  layout(false);
  drawTabs();
  announce(S.rpFull ? 'Inspector full screen' : 'Inspector beside the map');
}
