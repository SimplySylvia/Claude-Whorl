/** The mouse wheel and the trackpad. */

import { S } from '../core/state.js';
import { applyView, busy, view } from '../map/camera.js';
import { zoomAt } from '../map/navigate.js';
import { svg } from '../map/surface.js';

/**
 * Zoom with a mouse wheel, and move the map with two fingers on a trackpad.
 *
 * Notes
 * -----
 * A trackpad sends small steps, or some that go sideways. Its pinch arrives as a wheel with Ctrl held.
 */
export function initWheel() {
  svg.addEventListener(
    'wheel',
    e => {
      e.preventDefault();
      const r = svg.getBoundingClientRect(),
        dy = e.deltaMode === 1 ? e.deltaY * 16 : e.deltaY,
        dx = e.deltaMode === 1 ? e.deltaX * 16 : e.deltaX;
      const pad = e.deltaMode === 0 && (Math.abs(dx) > 0 || (Math.abs(dy) < 16 && dy !== 0));
      if (e.ctrlKey || e.metaKey || (S.wheelZoom && !e.shiftKey && !pad)) {
        zoomAt(e.clientX - r.left, e.clientY - r.top, Math.exp(-dy * (e.ctrlKey ? 0.01 : 0.0015)));
        return;
      }
      if (busy) return;
      if (e.shiftKey && !dx) {
        view.x -= dy;
      } else {
        view.x -= dx;
        view.y -= dy;
      }
      applyView();
    },
    { passive: false },
  );
}
