/** Modules: the folders the code lives in, or on the System picture the repo each service lives in. */

import { REPO, TECH } from '../data/index.js';

/**
 * Name the module a box belongs to.
 *
 * Parameters
 * ----------
 * gid : string
 *     Id of a picture.
 * n : Object
 *     A box on it.
 *
 * Returns
 * -------
 * string|null
 *     A folder, a repo, or `external` for a service nobody here wrote.
 */
export function moduleOf(gid, n) {
  return gid === 'system'
    ? REPO[n.id]
      ? REPO[n.id][0]
      : TECH[n.id] && TECH[n.id].l === 'ext'
        ? 'external'
        : null
    : n.mod || null;
}

/**
 * List the modules on a picture and give each a colour.
 *
 * Parameters
 * ----------
 * gid : string
 *     Id of a picture.
 * gr : Object
 *     The picture.
 *
 * Returns
 * -------
 * Object
 *     `list`, each module's `name`, `ids` and colour `c` from 0 to 7, by name, and `of`, the colour of each box by its
 *     id.
 */
export function modulesOf(gid, gr) {
  const by = {};
  gr.nodes.forEach(n => {
    const m = moduleOf(gid, n);
    if (m) (by[m] = by[m] || []).push(n.id);
  });
  const names = Object.keys(by).sort();
  return {
    list: names.map((name, i) => ({ name, ids: by[name], c: i % 8 })),
    of: Object.fromEntries(names.flatMap((nm, i) => by[nm].map(id => [id, i % 8]))),
  };
}
