/**
 * Passing effects over the map: the ring that fills while you zoom into a box, the hint that you are about to go up,
 * and the token of a play-through.
 */

import { S } from '../core/state.js';
import { centre } from '../layout/geometry.js';
import { BOX_H, BOX_W } from '../layout/sizes.js';
import { graphOf } from '../model/graph.js';
import { boxRadius } from './boxes.js';
import { view } from './camera.js';
import { fx, svg } from './surface.js';

/** Draw the effects as they are now. */
export function drawEffects() {
  const extra =
    playToken() +
    (S.upc > 0
      ? `<g class="uphint"><text x="${((svg.clientWidth / 2 - view.x) / view.k).toFixed(0)}" y="${((90 - view.y) / view.k).toFixed(0)}" text-anchor="middle" style="font-size:${(15 / view.k).toFixed(1)}px">${S.upc >= 1 ? 'Release to go up a layer' : 'Keep pinching out to go up a layer'}</text></g>`
      : '');
  if (!S.charge) {
    fx.innerHTML = extra;
    return;
  }
  const n = graphOf(S.cur).nodes.find(m => m.id === S.charge.id);
  if (!n) {
    fx.innerHTML = extra;
    return;
  }
  // The charge ring sits 6 px outside the card, so its radius is the card's + 6 (cylinders keep 14, like their selection ring).
  const p = centre(n),
    per = 2 * (BOX_W + BOX_H + 24),
    crx = n.kind === 'db' || n.kind === 'table' ? 16 : boxRadius(n) + 6;
  fx.innerHTML = `<rect class="charge" x="${p.x - BOX_W / 2 - 6}" y="${p.y - BOX_H / 2 - 6}" width="${BOX_W + 12}" height="${BOX_H + 12}" rx="${crx}" stroke-dasharray="${(S.charge.p * per).toFixed(0)} ${per}"/><text x="${p.x}" y="${p.y + BOX_H / 2 + 24}" text-anchor="middle" font-size="12.5" fill="var(--text-accent)">keep zooming to enter</text>`;
}

/**
 * Draw the play-through's token where it has got to.
 *
 * Returns
 * -------
 * string
 *     SVG. Nothing when none is playing.
 */
function playToken() {
  if (!S.play || !S.tok) return '';
  return `<circle class="tok${S.tok.err ? ' err' : ''}" cx="${S.tok.x.toFixed(1)}" cy="${S.tok.y.toFixed(1)}" r="9"/><circle class="tokr" cx="${S.tok.x.toFixed(1)}" cy="${S.tok.y.toFixed(1)}" r="16"/>`;
}
