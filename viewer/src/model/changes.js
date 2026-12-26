/** What a commit changed: which functions, which boxes and wires on each picture, and which findings. */

import { openersOf } from './openers.js';

/**
 * Name a wire within its picture.
 *
 * Parameters
 * ----------
 * e : Object
 *     A wire.
 *
 * Returns
 * -------
 * string
 *     The boxes it joins and its kind.
 */
export const wireKey = e => `${e.f}>${e.t}>${e.k ?? ''}`;

/**
 * Compare the map before a commit with the map after it.
 *
 * Parameters
 * ----------
 * was : Object
 *     The tables before: `G`, `F` and `CODE`.
 * now : Object
 *     The same tables after.
 * files : Set<string>
 *     The files of code that differ.
 * before : function(string): string
 *     Gives the id that a picture had on the map before, when its file or function had another name there.
 *
 * Returns
 * -------
 * Object
 *     `boxes`, by picture, a map from a box's id to `new` or `changed`. `wires`, by picture, the set of new ones, each by
 *     `wireKey`. `functions` with `new`, `changed` and `gone`. `findings` with `new` and `gone`. A function or finding that is
 *     gone is given as it was, with its `id`; the others by their ids.
 *
 * Notes
 * -----
 * Code that only moved up or down a file hasn't changed. A box that leads to something new or changed counts as changed, all
 * the way up to the front page. A function that only has another place isn't listed.
 */
export function compare(was, now, files, before = id => id) {
  const boxes = {},
    wires = {},
    functions = compareFunctions(was.G, now.G, files, before),
    parents = openersOf(now.G);
  const mark = (gid, nid, how) => {
    const on = (boxes[gid] ??= new Map());
    if (on.get(nid) !== 'new') on.set(nid, how);
  };
  for (const [gid, gr] of Object.entries(now.G)) {
    const old = was.G[before(gid)];
    if (!old || old === gr) continue;
    const boxesOf = new Map(old.nodes.map(n => [n.id, n])),
      joined = new Set(old.edges.map(wireKey));
    for (const n of gr.nodes) {
      if (!boxesOf.has(n.id)) mark(gid, n.id, 'new');
      else if (gr.layer < 0 && JSON.stringify(boxesOf.get(n.id).res) !== JSON.stringify(n.res)) mark(gid, n.id, 'changed');
      else if (gr.layer >= 2 && looks(was.CODE, old, boxesOf.get(n.id)) !== looks(now.CODE, gr, n)) mark(gid, n.id, 'changed');
    }
    const added = gr.edges.map(wireKey).filter(key => !joined.has(key));
    if (added.length) wires[gid] = new Set(added);
  }
  const seen = new Set();
  const markAbove = gid => {
    if (seen.has(gid)) return;
    seen.add(gid);
    for (const p of parents[gid] ?? []) {
      mark(p.g, p.n, was.G[before(p.g)] ? 'changed' : 'new');
      markAbove(p.g);
    }
  };
  [...functions.new, ...functions.changed].forEach(markAbove);
  const above = openersOf(was.G);
  for (const f of functions.gone) for (const p of above[f.id] ?? []) if (now.G[p.g]) markAbove(p.g);
  for (const [gid, gr] of Object.entries(now.G)) if ((gr.layer === 3 || gr.layer < 0) && boxes[gid]) markAbove(gid);
  return { boxes, wires, functions, findings: compareFindings(was.F, now.F, before) };
}

/**
 * Compare the functions of some files.
 *
 * Parameters
 * ----------
 * older : Object
 *     The pictures before.
 * newer : Object
 *     The pictures after.
 * files : Set<string>
 *     The files.
 * before : function(string): string
 *     As in `compare`.
 *
 * Returns
 * -------
 * Object
 *     `new` and `changed`, by id, and `gone`, each the old picture with its `id`.
 */
function compareFunctions(older, newer, files, before) {
  const was = ownCode(older, files),
    now = ownCode(newer, files),
    ids = [...now.keys()],
    still = new Set(ids.map(before));
  return {
    new: ids.filter(id => !was.has(before(id))),
    changed: ids.filter(id => was.has(before(id)) && was.get(before(id)) !== now.get(id)),
    gone: [...was.keys()].filter(id => !still.has(id)).map(id => ({ ...older[id], id })),
  };
}

/**
 * Get the code that is each function's own.
 *
 * Parameters
 * ----------
 * G : Object
 *     The pictures.
 * files : Set<string>
 *     The files to look in.
 *
 * Returns
 * -------
 * Map<string, string>
 *     By the function's picture. Functions inside it that have a picture of their own are left out, and so are blank lines and
 *     the space around each line.
 */
function ownCode(G, files) {
  const inFile = {};
  for (const [id, gr] of Object.entries(G))
    if (gr.layer === 2 && files.has(gr.file)) (inFile[gr.file] ??= []).push({ id, from: gr.start, code: gr.code ?? [] });
  const own = new Map();
  for (const list of Object.values(inFile))
    for (const f of list) {
      const inside = list.filter(
        o => o.code.length < f.code.length && o.from >= f.from && o.from + o.code.length <= f.from + f.code.length,
      );
      const lines = f.code.filter((_, i) => !inside.some(o => f.from + i >= o.from && f.from + i < o.from + o.code.length));
      own.set(f.id, plain(lines));
    }
  return own;
}

/**
 * Write lines of code so that a new indent or a blank line makes no difference.
 *
 * Parameters
 * ----------
 * lines : Array<string>
 *     The lines.
 *
 * Returns
 * -------
 * string
 *     The code.
 */
const plain = lines =>
  lines
    .map(line => line.trim())
    .filter(Boolean)
    .join('\n');

/**
 * Write what a box shows, without the numbers of its lines.
 *
 * Parameters
 * ----------
 * CODE : Object
 *     The code, by file.
 * gr : Object
 *     The box's picture.
 * n : Object
 *     The box.
 *
 * Returns
 * -------
 * string
 *     Its kind, its name and its lines of code.
 */
function looks(CODE, gr, n) {
  const file = CODE[gr.file];
  return [n.kind, n.label, plain((n.lines ?? []).map(l => file?.lines[l - file.start] ?? ''))].join('\n');
}

/**
 * Compare the open findings.
 *
 * Parameters
 * ----------
 * older : Array<Object>
 *     The findings before.
 * newer : Array<Object>
 *     The findings after.
 * before : function(string): string
 *     As in `compare`. A finding in a function that has another place is still the same one.
 *
 * Returns
 * -------
 * Object
 *     `new`, the ids of those that weren't open before, and `gone`, those that were and no longer are.
 */
function compareFindings(older, newer, before) {
  const open = list => new Map(list.filter(f => f.status === 'open').map(f => [f.id, f])),
    was = open(older),
    now = open(newer),
    gone = new Map([...was].filter(([id]) => !now.has(id))),
    added = [];
  for (const f of now.values()) {
    if (was.has(f.id)) continue;
    const places = (f.stack ?? []).map(([id]) => id).filter(id => before(id) !== id).map(before),
      same = [...gone.values()].find(old => old.rule === f.rule && (old.stack ?? []).some(([id]) => places.includes(id)));
    if (same) gone.delete(same.id);
    else added.push(f.id);
  }
  return { new: added, gone: [...gone.values()] };
}
