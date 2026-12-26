/** Add a change to a map: the pictures and files of code that differ, as `whorl` writes them for a page that is open. */

/**
 * Get the picture a box or a wire's end is on.
 *
 * Parameters
 * ----------
 * id : string
 *     `picture#box`.
 *
 * Returns
 * -------
 * string
 *     The picture's id.
 */
const pictureOf = id => id.slice(0, id.indexOf('#'));

/**
 * Take a map apart, so that a part of it can be replaced without a look at the others.
 *
 * Parameters
 * ----------
 * graph : Object
 *     The parsed graph.json.
 *
 * Returns
 * -------
 * Object
 *     `pictures`, a map in graph.json's order from a picture's id to its `graph`, `nodes`, `edges` and, when it is of a loop, `loop`.
 *     `sources`, the code by file. `rest`, everything else.
 */
export function takeApart(graph) {
  const { graphs, nodes, edges, loops, sources = {}, ...rest } = graph;
  const pictures = new Map(graphs.map(g => [g.id, { graph: g, nodes: [], edges: [] }]));
  for (const n of nodes) pictures.get(pictureOf(n.id)).nodes.push(n);
  for (const e of edges) pictures.get(pictureOf(e.from)).edges.push(e);
  for (const l of loops) pictures.get(l.id).loop = l;
  return { rest, pictures, sources };
}

/**
 * Add a change to a map.
 *
 * Parameters
 * ----------
 * map : Object
 *     The map that the page has, from `takeApart`.
 * change : Object
 *     What the next map changes, from `engine/whorl_core/page/parts.py`.
 *
 * Returns
 * -------
 * Object
 *     The next map, in the same form. The old one stays as it was, and what is the same is the same object in both.
 */
export function applyChange(map, change) {
  const given = new Map(change.pictures.map(picture => [picture.graph.id, picture]));
  return {
    rest: change.rest,
    pictures: new Map(change.order.map(id => [id, given.get(id) ?? map.pictures.get(id)])),
    sources: Object.fromEntries(change.files.map(file => [file, change.sources[file] ?? map.sources[file]])),
  };
}
