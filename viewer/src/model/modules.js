import { REPO, TECH } from '../data/index.js';

/* the detail strip: kind first, then what the box does, in priority order, while it fits */
/* modules: folders on Flow/Function layers; on the System layer the repo each service lives in (the indexer reads several repos) */
export function moduleOf(gid, n) {
  return gid === 'system'
    ? REPO[n.id]
      ? REPO[n.id][0]
      : TECH[n.id] && TECH[n.id].l === 'ext'
        ? 'external'
        : null
    : n.mod || null;
}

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
