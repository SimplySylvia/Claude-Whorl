/** Clicks on the chips around the boxes. */

import { setGraph } from '../map/navigate.js';
import { svg } from '../map/surface.js';
import { openMachine, setMode } from '../views/modes.js';
import { moved, pointers, putDrag } from './pointer.js';

/** Listen for chips before the map does, since the map takes any click on a box as selecting it. */
export function initChipClicks() {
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
