import { F, G } from './data/index.js';
import { AFTER, FIXED } from './demo/sample.js';
import { layoutGraph } from './layout.js';

/* ================= STATE AND DERIVED DATA ================= */
export const S = {
  cur: 'system',
  trail: ['system'],
  from: null,
  sel: null,
  selNode: null,
  step: null,
  hover: null,
  diff: true,
  only: false,
  mod: false,
  view: 'map',
  fixed: false,
  preview: null,
  tab: 'new',
  fs: { sev: null, conf: null, inview: false },
  group: 'rule',
  ask: null,
  askA: null,
  dis: null,
  fixOpen: false,
  rej: false,
  dtab: 'term',
  charge: null,
  focus: null,
  ov: true,
};
export const ST = {};
export const g = id => {
  const b = G[id];
  if ((S.fixed || S.preview === 'after') && AFTER[id]) {
    const a = AFTER[id];
    if (!a._m) a._m = { ...b, ...a };
    return layoutGraph(a._m, id);
  }
  return layoutGraph(b, id);
};
export const codeOf = id => {
  const b = G[id];
  if (!b) return null;
  const src = b.codeOf || id;
  if (!G[src].code) return null;
  const after = (S.fixed || S.preview === 'after') && src === 'fn-chargeCard';
  return { lines: after ? AFTER.code : G[src].code, start: G[src].start, file: G[src].file, src };
};
export const kids = n => n.flows || (n.child ? [n.child] : []);
export const parentsOf = {};
const underC = {};
function under(id, seen = new Set()) {
  if (seen.has(id)) return seen;
  seen.add(id);
  for (const n of G[id].nodes) for (const c of kids(n)) under(c, seen);
  return seen;
}
export const U = id => underC[id] || (underC[id] = under(id));
export const status = f => (S.fixed && FIXED.has(f.id) ? 'fixed' : ST[f.id]);
export const visible = f => !(f.branchFixed && !S.diff);
export const isOpen = f => visible(f) && status(f) === 'open';
export const SEVS = ['low', 'med', 'high'],
  SN = { high: 'High', med: 'Medium', low: 'Low' },
  CL = { high: 'crit', med: 'warn', low: 'info' };
export function sevOf(f) {
  let i = SEVS.indexOf(f.base),
    unc = false;
  if (f.reach === 'test') i--;
  if (f.conf === 'low') {
    i--;
    unc = true;
  }
  i = Math.max(0, i);
  return {
    s: SEVS[i],
    unc,
    expl: `base ${SN[f.base]} × reach ${f.reach === 'entry' ? 'on a flow from an entry point' : 'test or dead code'} × confidence ${SN[f.conf].toLowerCase()} = ${SN[SEVS[i]]}${unc ? ' (unconfirmed)' : ''}`,
  };
}
export const witness = (f, gid) => {
  const e = f.stack.find(s => s[0] === gid);
  return e ? new Set(e[1]) : null;
};
function rollup(gids) {
  const c = { high: 0, med: 0, low: 0 };
  for (const f of F) if (isOpen(f) && f.stack.some(s => gids.has(s[0]))) c[sevOf(f).s]++;
  return c;
}
export function nodeRoll(n) {
  const set = new Set();
  for (const c of kids(n)) U(c).forEach(x => set.add(x));
  return rollup(set);
}
export function direct(gid, nid) {
  return F.filter(f => isOpen(f) && witness(f, gid)?.has(nid));
}
export function fromFor(t) {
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

export function init() {
  F.forEach(f => (ST[f.id] = f.status));
  for (const [id, gr] of Object.entries(G))
    for (const n of gr.nodes) for (const c of kids(n)) (parentsOf[c] = parentsOf[c] || []).push({ g: id, n: n.id });
}
