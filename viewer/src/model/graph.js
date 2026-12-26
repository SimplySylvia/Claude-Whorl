/** Questions about the pictures themselves: what is in them, what opens what, and where they loop. */

import { S } from '../core/state.js';
import { G, LAYERS, PLATFORM, TOP } from '../data/index.js';
import { layoutGraph } from '../layout/index.js';
import { openersOf } from './openers.js';

/**
 * Get a picture with its boxes placed and its wires routed.
 *
 * Parameters
 * ----------
 * id : string
 *     Id of a picture.
 *
 * Returns
 * -------
 * Object
 *     The picture.
 */
export const graphOf = id => layoutGraph(G[id], id);

/**
 * Get the code a picture is drawn from.
 *
 * Parameters
 * ----------
 * id : string
 *     Id of a picture.
 *
 * Returns
 * -------
 * Object|null
 *     `lines`, `start` (the first line's number), `file` and `src` (the picture that holds the code), or null when
 *     there is none.
 */
export const codeOf = id => {
  const b = G[id];
  if (!b) return null;
  const src = b.codeOf || id;
  if (!G[src].code) return null;
  return { lines: G[src].code, start: G[src].start, file: G[src].file, src };
};

/**
 * List the pictures a box opens.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 *
 * Returns
 * -------
 * Array<string>
 *     Their ids. Most boxes open one or none.
 */
export const kids = n => n.flows || (n.child ? [n.child] : []);

/**
 * List the pictures to offer when a person asks what is in a box.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 *
 * Returns
 * -------
 * Array<string>
 *     Their ids. The flows of a service are named above each other, so the first one stands for all. Lists and folders aren't, and
 *     neither are the flows of what picks up the work of a queue.
 */
export const openings = n => (['flow', 'queue', 'emit'].includes(n.kind) || kids(n).some(id => G[id]?.name) ? kids(n) : kids(n).slice(0, 1));

/** The boxes that open each picture, as `{ g, n }` by the picture's id. `indexPictures` fills it. */
export let parentsOf = {};

/** What `graphsUnder` has worked out so far. */
let underCache = {};

/** Work out what opens what on the map that the page has now. */
export function indexPictures() {
  parentsOf = openersOf(G);
  underCache = {};
}

/**
 * Collect a picture and everything below it.
 *
 * Parameters
 * ----------
 * id : string
 *     Id of a picture.
 * seen : Set<string>, optional
 *     The pictures collected so far.
 *
 * Returns
 * -------
 * Set<string>
 *     The same set, filled.
 */
function under(id, seen = new Set()) {
  if (seen.has(id)) return seen;
  seen.add(id);
  for (const n of G[id].nodes) if (!n.runs) for (const c of kids(n)) under(c, seen);
  return seen;
}

/**
 * List a picture and every picture below it.
 *
 * Parameters
 * ----------
 * id : string
 *     Id of a picture.
 *
 * Returns
 * -------
 * Set<string>
 *     Their ids.
 */
export const graphsUnder = id => underCache[id] || (underCache[id] = under(id));

/**
 * Find the box that was opened to get to the end of a trail.
 *
 * Parameters
 * ----------
 * t : Array<string>
 *     Ids of pictures, from the top down.
 *
 * Returns
 * -------
 * Object|null
 *     `g`, the picture above, and `n`, the box on it, or null at the top.
 */
export function parentBox(t) {
  if (t.length < 2) return null;
  const p = t[t.length - 2],
    n = G[p].nodes.find(m => kids(m).includes(t[t.length - 1]));
  return n ? { g: p, n: n.id } : null;
}

/**
 * Find the way to the picture above the one that is open.
 *
 * Returns
 * -------
 * Array<string>|null
 *     Ids of pictures from the top to that one. Above the top of the map is what the app runs on: the platform that was open
 *     last, or else the first. Null when nothing is above.
 */
export function above() {
  if (S.trail.length > 1) return S.trail.slice(0, -1);
  if (!PLATFORM || S.cur !== TOP) return null;
  return S.from && G[S.from.g]?.layer < 0 ? defaultTrail(S.from.g) : [PLATFORM];
}

/**
 * Say how deep a picture is.
 *
 * Parameters
 * ----------
 * gr : Object
 *     A picture.
 *
 * Returns
 * -------
 * Array<number>
 *     The number of its layer, from 1, and how many there are.
 */
export const depthOf = gr => (PLATFORM ? [gr.layer + 2, 5] : [gr.layer + 1, 4]);

/**
 * Find a way down to a picture, for when nobody walked there.
 *
 * Parameters
 * ----------
 * id : string
 *     Id of a picture.
 *
 * Returns
 * -------
 * Array<string>
 *     Ids of pictures from the top to this one, by the first box that opens each.
 */
export function defaultTrail(id) {
  const t = [id];
  let p;
  const seen = new Set([id]);
  while ((p = parentsOf[t[0]]) && p.length && !seen.has(p[0].g)) {
    t.unshift(p[0].g);
    seen.add(p[0].g);
  }
  return t;
}

/**
 * Find the wires that lead back, which are drawn going round.
 *
 * Parameters
 * ----------
 * gr : Object
 *     A picture.
 *
 * Returns
 * -------
 * Set<Object>
 *     The wires that close a loop, and every wire of a kind that says so (back, retry, continue).
 *
 * Notes
 * -----
 * A depth-first walk from the top left: a wire to a box the walk is still inside leads back.
 */
export function backWires(gr) {
  const order = {};
  let i = 0;
  const adj = {};
  gr.nodes.forEach(n => (adj[n.id] = []));
  gr.edges.forEach(e => adj[e.f].push(e));
  const roots = [...gr.nodes].sort((a, b) => a.x - b.x || a.y - b.y),
    st = {},
    out = new Set();
  const dfs = v => {
    st[v] = 1;
    order[v] = i++;
    for (const e of adj[v]) {
      if (st[e.t] === 1) out.add(e);
      else if (!st[e.t]) dfs(e.t);
    }
    st[v] = 2;
  };
  roots.forEach(r => {
    if (!st[r.id]) dfs(r.id);
  });
  gr.edges.forEach(e => {
    if (['back', 'retry', 'continue'].includes(e.k)) out.add(e);
  });
  return out;
}

/**
 * Find the loops in a picture.
 *
 * Parameters
 * ----------
 * gr : Object
 *     A picture.
 *
 * Returns
 * -------
 * Array<Array<string>>
 *     The boxes of each loop, by id. A box that only calls itself isn't one.
 *
 * Notes
 * -----
 * Tarjan's strongly connected components.
 */
export function cycles(gr) {
  const adj = {},
    idx = {},
    low = {},
    on = {},
    st = [],
    out = [];
  let i = 0;
  gr.nodes.forEach(n => (adj[n.id] = []));
  gr.edges.forEach(e => adj[e.f] && adj[e.f].push(e.t));
  const go = v => {
    idx[v] = low[v] = i++;
    st.push(v);
    on[v] = 1;
    for (const w of adj[v]) {
      if (idx[w] === undefined) {
        go(w);
        low[v] = Math.min(low[v], low[w]);
      } else if (on[w]) low[v] = Math.min(low[v], idx[w]);
    }
    if (low[v] === idx[v]) {
      const c = [];
      let w;
      do {
        w = st.pop();
        on[w] = 0;
        c.push(w);
      } while (w !== v);
      if (c.length > 1) out.push(c);
    }
  };
  gr.nodes.forEach(n => {
    if (idx[n.id] === undefined) go(n.id);
  });
  return out;
}

/**
 * Name the layer a picture is on.
 *
 * Parameters
 * ----------
 * gr : Object
 *     A picture.
 *
 * Returns
 * -------
 * string
 *     System, Flow, Function or Loop, Flows for a list of them, or the name of its lens: State machine, States or Data.
 */
export function layerName(gr) {
  return gr.lens === 'state'
    ? 'State machine'
    : gr.lens === 'index'
      ? 'States'
      : gr.lens === 'data'
        ? 'Data'
        : (gr.name ?? LAYERS[gr.layer]);
}
