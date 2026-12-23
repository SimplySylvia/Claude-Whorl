import { G, LAYERS } from '../data/index.js';
import { layoutGraph } from '../layout/index.js';

export const graphOf = id => layoutGraph(G[id], id);

export const codeOf = id => {
  const b = G[id];
  if (!b) return null;
  const src = b.codeOf || id;
  if (!G[src].code) return null;
  return { lines: G[src].code, start: G[src].start, file: G[src].file, src };
};

export const kids = n => n.flows || (n.child ? [n.child] : []);

export const parentsOf = {};

const underCache = {};

function under(id, seen = new Set()) {
  if (seen.has(id)) return seen;
  seen.add(id);
  for (const n of G[id].nodes) for (const c of kids(n)) under(c, seen);
  return seen;
}

export const graphsUnder = id => underCache[id] || (underCache[id] = under(id));

export function parentBox(t) {
  if (t.length < 2) return null;
  const p = t[t.length - 2],
    n = G[p].nodes.find(m => kids(m).includes(t[t.length - 1]));
  return n ? { g: p, n: n.id } : null;
}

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

export function layerName(gr) {
  return gr.lens === 'state'
    ? 'State machine'
    : gr.lens === 'index'
      ? 'States'
      : gr.lens === 'data'
        ? 'Data'
        : LAYERS[gr.layer];
}
