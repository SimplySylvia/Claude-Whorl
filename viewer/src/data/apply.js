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
 * Put everything about each picture together.
 *
 * Parameters
 * ----------
 * graph : Object
 *     The parsed graph.json.
 *
 * Returns
 * -------
 * Map<string, Object>
 *     By the picture's id: `graph`, `nodes`, `edges`, and `loop` when it is of a loop.
 */
function takeApart(graph) {
  const pictures = new Map(graph.graphs.map(g => [g.id, { graph: g, nodes: [], edges: [] }]));
  for (const n of graph.nodes) pictures.get(pictureOf(n.id)).nodes.push(n);
  for (const e of graph.edges) pictures.get(pictureOf(e.from)).edges.push(e);
  for (const l of graph.loops) pictures.get(l.id).loop = l;
  return pictures;
}

/**
 * Add a change to a map.
 *
 * Parameters
 * ----------
 * graph : Object
 *     The parsed graph.json that the page has.
 * change : Object
 *     What the next map changes, from `engine/whorl_core/page/parts.py`.
 *
 * Returns
 * -------
 * Object
 *     The next graph.json. The old one stays as it was.
 */
export function applyChange(graph, change) {
  const pictures = takeApart(graph);
  for (const picture of change.pictures) pictures.set(picture.graph.id, picture);
  const kept = change.order.map(id => pictures.get(id));
  return {
    ...change.rest,
    graphs: kept.map(p => p.graph),
    nodes: kept.flatMap(p => p.nodes),
    edges: kept.flatMap(p => p.edges),
    loops: kept.flatMap(p => p.loop ?? []),
    sources: Object.fromEntries(change.files.map(file => [file, change.sources[file] ?? graph.sources[file]])),
  };
}
