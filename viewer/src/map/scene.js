import { S } from '../core/state.js';
import { BLAST, F } from '../data/index.js';
import { SEVERITIES, boxesIn, findingsBeneath, isOpen, severityOf, visible } from '../model/findings.js';
import { backWires, cycles, graphOf, kids } from '../model/graph.js';

export function readScene() {
  const gr = graphOf(S.cur),
    picked = F.find(x => x.id === S.sel),
    lit = picked && visible(picked) ? boxesIn(picked, S.cur) : null,
    step = S.step != null && picked ? picked.path[S.step] : null,
    loops = cycles(gr),
    frames = gr._lay?.frames ?? [];
  const isCollapsed = c => S.cmt?.[`${S.cur}#${c.id}`] ?? !!S.vfar;
  const hidden = new Set(frames.filter(isCollapsed).flatMap(c => c.ids));
  const fresh = new Set();
  if (S.diff) F.filter(x => x.isNew && isOpen(x)).forEach(x => boxesIn(x, S.cur)?.forEach(n => fresh.add(n)));
  S._hide = hidden;
  S._bl = S.diff ? new Set(BLAST[S.cur] || []) : new Set();
  return {
    gr,
    picked,
    lit,
    stepBox: step && step[0] === S.cur ? step[1] : null,
    loops,
    frames,
    isCollapsed,
    hidden,
    fresh,
    back: backWires(gr),
    through: S.selNode && !lit && gr.nodes.some(n => n.id === S.selNode) ? pathsThrough(gr, S.selNode) : null,
    ...severities(gr, loops, lit),
  };
}

function pathsThrough(gr, id) {
  const wires = new Set(),
    boxes = new Set([id]);
  for (const [near, far] of [
    ['f', 't'],
    ['t', 'f'],
  ]) {
    const queue = [id],
      seen = new Set(queue);
    while (queue.length) {
      const at = queue.shift();
      for (const e of gr.edges) {
        if (e[near] !== at) continue;
        wires.add(e);
        boxes.add(e[far]);
        if (seen.has(e[far])) continue;
        seen.add(e[far]);
        queue.push(e[far]);
      }
    }
  }
  return { wires, boxes };
}

function severities(gr, loops, lit) {
  const boxSeverity = new Map(),
    wireSeverity = new Map();
  const raise = (map, key, s) => {
    const now = map.get(key);
    if (!now || SEVERITIES.indexOf(s) > SEVERITIES.indexOf(now)) map.set(key, s);
  };
  for (const x of F) {
    const w = isOpen(x) && boxesIn(x, S.cur);
    if (!w) continue;
    const s = severityOf(x).s;
    w.forEach(id => raise(boxSeverity, id, s));
    gr.edges.filter(e => w.has(e.f) && w.has(e.t)).forEach(e => raise(wireSeverity, e, s));
  }
  // Boxes in a finding are outlined. A wire is coloured only where it closes a suspect loop, or belongs to the chosen finding.
  for (const e of wireSeverity.keys())
    if (!(lit?.has(e.f) && lit.has(e.t)) && !loops.some(c => c.includes(e.f) && c.includes(e.t)))
      wireSeverity.delete(e);
  // What is beneath a box shows on its edge too, so that a red one can be followed down.
  for (const n of gr.nodes) {
    const beneath = kids(n).length ? findingsBeneath(n) : {},
      s = beneath.high ? 'high' : beneath.med ? 'med' : null;
    if (s) raise(boxSeverity, n.id, s);
  }
  return { boxSeverity, wireSeverity };
}
