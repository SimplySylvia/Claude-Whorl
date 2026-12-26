/** Which boxes open each picture, worked out once for every map. */

/** What was worked out, by the table of pictures it is about. */
const known = new WeakMap();

/**
 * Find the boxes that open each picture.
 *
 * Parameters
 * ----------
 * G : Object
 *     The pictures.
 *
 * Returns
 * -------
 * Object
 *     By picture, a list of `{ g, n }`.
 */
export function openersOf(G) {
  if (known.has(G)) return known.get(G);
  const found = {};
  for (const g in G)
    for (const n of G[g].nodes) {
      if (n.runs) continue; // the apps are the top of the map, whatever they run on
      if (n.child) (found[n.child] ??= []).push({ g, n: n.id });
      else if (n.flows) for (const id of n.flows) (found[id] ??= []).push({ g, n: n.id });
    }
  known.set(G, found);
  return found;
}
