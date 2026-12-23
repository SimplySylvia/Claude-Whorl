/** The page's address, and the browser's back and forward buttons. */

import { S } from '../core/state.js';
import { F, G } from '../data/index.js';
import { setGraph, up } from '../map/navigate.js';

/** Show the picture the address names, going up when it is the one above. */
const onAddressChange = () => {
  const id = location.hash.slice(1);
  if (!G[id] || id === S.cur) return;
  const i = S.trail.indexOf(id);
  if (i >= 0 && i === S.trail.length - 2) up();
  else if (i >= 0) setGraph(id, { trail: S.trail.slice(0, i + 1), keepFrom: true });
  else setGraph(id);
};

/**
 * Tell what an id names, to open the page there.
 *
 * Parameters
 * ----------
 * id : string
 *     A picture, a box on one (`picture#box`) or a finding.
 *
 * Returns
 * -------
 * Object|null
 *     `g`, the picture, with `n`, the box, or `f`, the finding, or null when nothing has that id.
 */
export function place(id) {
  if (!id) return null;
  if (G[id]) return { g: id };
  const f = F.find(x => x.id === id);
  if (f) return { g: f.stack.at(-1)[0], f: id };
  const [g, n] = id.split('#');
  return G[g]?.nodes.some(m => m.id === n) ? { g, n } : null;
}

/** Listen for changes of the address. */
export function initHistory() {
  addEventListener('popstate', onAddressChange);
  addEventListener('hashchange', onAddressChange);
}
