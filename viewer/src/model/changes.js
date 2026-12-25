/** What a commit changed: which functions, which boxes and wires on each picture, and which findings. */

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
 *     Their ids.
 */
const opens = n => n.flows ?? (n.child ? [n.child] : []);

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
 * the way up to the front page.
 */
export function compare(was, now, files) {
  const boxes = {},
    wires = {},
    functions = compareFunctions(was.G, now.G, files),
    parents = openersOf(now.G);
  const mark = (gid, nid, how) => {
    const on = (boxes[gid] ??= new Map());
    if (on.get(nid) !== 'new') on.set(nid, how);
  };
  for (const [gid, gr] of Object.entries(now.G)) {
    const old = was.G[gid];
    if (!old || old === gr) continue;
    const before = new Map(old.nodes.map(n => [n.id, n])),
      joined = new Set(old.edges.map(wireKey));
    for (const n of gr.nodes) {
      if (!before.has(n.id)) mark(gid, n.id, 'new');
      else if (gr.layer >= 2 && looks(was.CODE, old, before.get(n.id)) !== looks(now.CODE, gr, n)) mark(gid, n.id, 'changed');
    }
    const added = gr.edges.map(wireKey).filter(key => !joined.has(key));
    if (added.length) wires[gid] = new Set(added);
  }
  const seen = new Set();
  const markAbove = gid => {
    if (seen.has(gid)) return;
    seen.add(gid);
    for (const p of parents[gid] ?? []) {
      mark(p.g, p.n, was.G[p.g] ? 'changed' : 'new');
      markAbove(p.g);
    }
  };
  [...functions.new, ...functions.changed].forEach(markAbove);
  const before = openersOf(was.G);
  for (const f of functions.gone) for (const p of before[f.id] ?? []) if (now.G[p.g]) markAbove(p.g);
  for (const [gid, gr] of Object.entries(now.G)) if (gr.layer === 3 && boxes[gid]) markAbove(gid);
  return { boxes, wires, functions, findings: compareFindings(was.F, now.F) };
}

/**
 * Find the boxes that open each picture.
 *
 * Parameters
 * ----------
 * G : Object
 *     The pictures.
 *
 * Returns
 * -------
 * Object
 *     By picture, a list of `{ g, n }`.
 */
function openersOf(G) {
  const found = {};
  for (const [g, gr] of Object.entries(G)) for (const n of gr.nodes) for (const id of opens(n)) (found[id] ??= []).push({ g, n: n.id });
  return found;
}

/**
 * Compare the functions of some files.
 *
 * Parameters
 * ----------
 * before : Object
 *     The pictures before.
 * after : Object
 *     The pictures after.
 * files : Set<string>
 *     The files.
 *
 * Returns
 * -------
 * Object
 *     `new` and `changed`, by id, and `gone`, each the old picture with its `id`.
 */
function compareFunctions(before, after, files) {
  const was = ownCode(before, files),
    now = ownCode(after, files),
    ids = [...now.keys()];
  return {
    new: ids.filter(id => !was.has(id)),
    changed: ids.filter(id => was.has(id) && was.get(id) !== now.get(id)),
    gone: [...was.keys()].filter(id => !now.has(id)).map(id => ({ ...before[id], id })),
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
 * before : Array<Object>
 *     The findings before.
 * after : Array<Object>
 *     The findings after.
 *
 * Returns
 * -------
 * Object
 *     `new`, the ids of those that weren't open before, and `gone`, those that were and no longer are.
 */
function compareFindings(before, after) {
  const open = list => new Map(list.filter(f => f.status === 'open').map(f => [f.id, f])),
    was = open(before),
    now = open(after);
  return { new: [...now.keys()].filter(id => !was.has(id)), gone: [...was.values()].filter(f => !now.has(f.id)) };
}
