import { setGraph } from '../map/navigate.js';
import { svg } from '../map/surface.js';
import { openMachine, setMode } from '../views/modes.js';
import { moved, pointers, putDrag } from './pointer.js';

export function initChipClicks() {
  /* clicks on SVG chips: the map's own pointer handler selects boxes, so catch chips first */
  svg.addEventListener(
    'pointerup',
    e => {
      const c = document
        .elementFromPoint(e.clientX, e.clientY)
        ?.closest('.chipg[data-csm],.chipg[data-cgo],.smmini[data-csm]');
      if (!c || moved > 4) return;
      e.stopImmediatePropagation();
      pointers.delete(e.pointerId);
      putDrag(null);
      if (c.dataset.csm) {
        if (c.dataset.csm === 'index') setMode('states');
        else {
          const [m, st] = c.dataset.csm.split('|');
          openMachine(m, st);
        }
      } else {
        const [gg, nn] = c.dataset.cgo.split(':');
        setGraph(gg, { node: nn });
      }
    },
    true,
  );
}
