import { G } from '../data/index.js';
import { app } from '../shell/frame.js';
import { placeBoxes } from './grid.js';
import { route } from './router.js';
import { SPACE } from './sizes.js';

/* orientation: left-to-right everywhere, except on a portrait phone, where a graph is laid out top-to-bottom when that
   lets it fit the screen at a larger, readable scale (ELK's "direction" option, picked per graph from the viewport) */
export function viewKey() {
  const a = app;
  if (!a || !a.clientWidth) return 'LR';
  return a.clientWidth <= 760 && a.clientHeight > a.clientWidth * 1.15 ? 'P' : 'LR';
}

export function layoutGraph(gr, gid) {
  if (!gr || !gr.nodes) return gr;
  const vk = viewKey();
  if (gr._lay && gr._vk === vk) return gr;
  gr._gid = gid;
  gr._vk = vk;
  /* portrait phones keep the tighter v4.15 gaps between columns: the width is what decides the readable fit scale there */
  SPACE.col = vk === 'P' ? 84 : 100;
  SPACE.row = vk === 'P' ? 76 : 84;
  /* a phone fits the width and scrolls the height, so the orientation that is narrower wins */
  const fitK = l => Math.min(1, (app.clientWidth - 16) / (l.ext.r - l.ext.l + 60));
  const snap = () => gr.nodes.map(n => ({ ...n._p }));
  let lay = placeBoxes(gr, gid, false);
  if (vk === 'P' && !gr.noFlip) {
    const lt = placeBoxes(gr, gid, true);
    if (fitK(lt) > fitK(lay) * 1.08) lay = lt;
    else {
      lay = placeBoxes(gr, gid, false);
    }
  }
  gr._lay = lay;
  gr._dir = lay.dir;
  route(gr);
  return gr;
}

/* every graph is laid out at boot (8-events.js), after all data and chip tables exist */
export function ensureLayout(gid) {
  return layoutGraph(G[gid], gid);
}
