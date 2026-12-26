/** Read the page's state once per drawing, into everything the drawing parts need to know. */

import { S } from '../core/state.js';
import { BLAST, F } from '../data/index.js';
import { SEVERITIES, boxesIn, findingsBeneath, isOpen, severityOf, visible } from '../model/findings.js';
import { backWires, cycles, graphOf, kids } from '../model/graph.js';

/**
 * Work out what the current picture looks like now.
 *
 * Returns
 * -------
 * Object
 *     The scene, which every part of the drawing takes.
 *
 * Notes
 * -----
 * `gr` is the picture, `loops` its loops and `back` the wires that lead back. `frames` are its groups, `isCollapsed`
 * tells whether one is closed, and `hidden` holds the boxes in closed ones.
 *
 * `picked` is the chosen finding, `lit` the boxes it touches here, and `stepBox` the box of the chosen step. `through`
 * is every way through the selected box. `fresh` holds the boxes with a finding that isn't on main. `touched` says which
 * boxes the commit made `new` or `changed`, and `addedWires` which wires it added. `boxSeverity` and
 * `wireSeverity` say what colour a finding gives each box and wire.
 */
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
  const stop = S.lit ? (S.since ?? S.past ?? { stop: S.stops[0] }).stop : null;
  return {
    gr,
    picked,
    touched: stop?.boxes[S.cur] ?? new Map(),
    addedWires: stop?.wires[S.cur] ?? new Set(),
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

/**
 * Follow the wires from a box in both directions, as far as they go.
 *
 * Parameters
 * ----------
 * gr : Object
 *     A picture.
 * id : string
 *     Id of a box on it.
 *
 * Returns
 * -------
 * Object
 *     `wires` and `boxes`, the sets of everything on a way through that box.
 */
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

/**
 * Find the worst open finding of each box and wire.
 *
 * Parameters
 * ----------
 * gr : Object
 *     A picture.
 * loops : Array<Array<string>>
 *     Its loops.
 * lit : Set<string>|null
 *     The boxes of the chosen finding.
 *
 * Returns
 * -------
 * Object
 *     `boxSeverity`, a map from a box's id, and `wireSeverity`, a map from a wire.
 */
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
