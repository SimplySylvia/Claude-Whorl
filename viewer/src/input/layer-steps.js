/** The two buttons that change layer. */

import { $ } from '../core/dom.js';
import { toast } from '../core/messages.js';
import { S } from '../core/state.js';
import { centre } from '../layout/geometry.js';
import { view } from '../map/camera.js';
import { enter, up } from '../map/navigate.js';
import { svg } from '../map/surface.js';
import { graphOf, kids } from '../model/graph.js';

/** Wire up the buttons: up a layer, and down into the selected box or the nearest one that opens. */
export function initLayerSteps() {
  $('bLUp').addEventListener('click', () => {
    if (S.trail.length > 1) up();
    else toast('Already at the top layer.');
  });
  $('bLDn').addEventListener('click', () => {
    const gr = graphOf(S.cur);
    let n = gr.nodes.find(m => m.id === S.selNode && kids(m).length);
    if (!n) {
      const r = svg.getBoundingClientRect(),
        cx = (r.width / 2 - view.x) / view.k,
        cy = (r.height / 2 - view.y) / view.k;
      n = gr.nodes
        .filter(m => kids(m).length)
        .sort(
          (a, b) => Math.hypot(centre(a).x - cx, centre(a).y - cy) - Math.hypot(centre(b).x - cx, centre(b).y - cy),
        )[0];
    }
    if (n) enter(n.id);
    else toast('Nothing opens from this layer.');
  });
}
