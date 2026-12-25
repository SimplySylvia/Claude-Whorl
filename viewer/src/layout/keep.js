/** Keep the boxes of a picture where they are when the picture changes, so that nobody has to learn it again. */

/**
 * Give a new version of a picture the places of the old one.
 *
 * Parameters
 * ----------
 * old : Object
 *     The picture as it is on the page.
 * gr : Object
 *     Its new version. The boxes both have get the old column and row, and a new box takes the free place nearest to its own.
 *
 * Notes
 * -----
 * `gr._held` keeps the old gaps too, which `grid.js` never makes smaller. Without it a wire's label that is gone, or a row that is
 * now empty, would pull the boxes behind it closer.
 */
export function keepPlaces(old, gr) {
  const was = new Map(old.nodes.map(n => [n.id, n])),
    taken = new Set(),
    key = (x, y) => `${x},${y}`;
  for (const n of gr.nodes) {
    const before = was.get(n.id);
    if (!before) continue;
    n.x = before.x;
    n.y = before.y;
    taken.add(key(n.x, n.y));
  }
  for (const n of gr.nodes) {
    if (was.has(n.id)) continue;
    [n.x, n.y] = nearestFree(n, (x, y) => taken.has(key(x, y)));
    taken.add(key(n.x, n.y));
  }
  if (old._lay) gr._held = { ...old._lay.tracks, dir: old._lay.dir };
}

/**
 * Find the free place nearest to a box's own.
 *
 * Parameters
 * ----------
 * n : Object
 *     The box, with the column and row the map gives it.
 * isTaken : Function
 *     Takes a column and a row.
 *
 * Returns
 * -------
 * Array<number>
 *     The column and row. In its own column if there is a free row within two of it, else in the next.
 */
function nearestFree(n, isTaken) {
  for (let x = n.x; ; x++)
    for (const y of [n.y, n.y + 1, n.y - 1, n.y + 2, n.y - 2]) if (y >= 0 && !isTaken(x, y)) return [x, y];
}
