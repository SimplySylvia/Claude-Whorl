/** Lay out a picture: place its boxes, then route its wires. This is the way in to the folder. */

import { G } from '../data/index.js';
import { app } from '../shell/frame.js';
import { placeBoxes } from './grid.js';
import { route } from './router.js';
import { SPACE } from './sizes.js';

/**
 * Tell which way pictures are laid out on this screen.
 *
 * Returns
 * -------
 * string
 *     `P` on an upright phone, where a picture may run from top to bottom, else `LR`.
 */
export function viewKey() {
  return app.clientWidth && app.clientWidth <= 760 && app.clientHeight > app.clientWidth * 1.15 ? 'P' : 'LR';
}

/**
 * Lay out a picture, unless it already is for this kind of screen.
 *
 * Parameters
 * ----------
 * gr : Object
 *     A picture.
 * gid : string
 *     Its id.
 *
 * Returns
 * -------
 * Object
 *     The same picture. `_lay` holds the layout, each box has its place in `_p`, and each wire its corners in `_pts`.
 *
 * Notes
 * -----
 * On an upright phone both directions are tried, and top to bottom wins when it can be shown at least 8% larger.
 */
export function layoutGraph(gr, gid) {
  if (!gr?.nodes) return gr;
  const vk = viewKey();
  if (gr._lay && gr._vk === vk) return gr;
  gr._gid = gid;
  gr._vk = vk;
  // On a phone the width decides how large the map can be, so columns stand closer together.
  SPACE.col = vk === 'P' ? 84 : 100;
  SPACE.row = vk === 'P' ? 76 : 84;
  const fitted = lay => Math.min(1, (app.clientWidth - 16) / (lay.ext.r - lay.ext.l + 60));
  gr._lay = placeBoxes(gr, gid, false);
  if (vk === 'P' && !gr.noFlip) {
    const across = fitted(gr._lay),
      down = placeBoxes(gr, gid, true);
    // Each try moves the boxes, so going back means placing them again.
    gr._lay = fitted(down) > across * 1.08 ? down : placeBoxes(gr, gid, false);
  }
  gr._dir = gr._lay.dir;
  route(gr);
  return gr;
}

/**
 * Lay out a picture by its id.
 *
 * Parameters
 * ----------
 * gid : string
 *     Id of a picture.
 *
 * Returns
 * -------
 * Object
 *     The picture.
 */
export function ensureLayout(gid) {
  return layoutGraph(G[gid], gid);
}
