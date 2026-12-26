/**
 * Modules: the folders the code lives in. On the System picture they are the repo each service lives in, and on a folder's
 * picture the circles of files that import each other.
 */

import { REPO, TECH } from '../data/index.js';
import { graphOf } from './graph.js';

/** How many modules a picture has at most. There are as many colours. */
const MOST = 8;

/** How many letters of a folder's path are shown without a cut. */
const LONGEST = 22;

/** What the packages from outside are called when there are too many modules to name each. */
const OUTSIDE = 'packages from outside';

/**
 * Name the module a box belongs to.
 *
 * Parameters
 * ----------
 * gid : string
 *     Id of a picture.
 * n : Object
 *     A box on it.
 *
 * Returns
 * -------
 * string|null
 *     A folder, a repo, or `external` for a service nobody here wrote.
 */
function moduleOf(gid, n) {
  return gid === 'system'
    ? REPO[n.id]
      ? REPO[n.id][0]
      : TECH[n.id] && TECH[n.id].l === 'ext'
        ? 'external'
        : null
    : n.mod || null;
}

/**
 * Say what the modules on a picture are.
 *
 * Parameters
 * ----------
 * gid : string
 *     Id of a picture.
 *
 * Returns
 * -------
 * string
 *     The heading of their list.
 */
export function moduleWord(gid) {
  if (gid === 'system') return 'Repos';
  return graphOf(gid).layer === 0 ? 'Imports' : 'Modules';
}

/**
 * List the modules on a picture and give each a colour.
 *
 * Parameters
 * ----------
 * gid : string
 *     Id of a picture.
 * gr : Object
 *     The picture.
 *
 * Returns
 * -------
 * Object
 *     `list`, each module's `name`, the short `label` to show, `ids` and colour `c` from 0 to 7, by name, and `of`, the
 *     module of each box by its id. With more than eight, folders are put together under the folder they share.
 */
export function modulesOf(gid, gr) {
  const named = gr.nodes.map(n => [n.id, moduleOf(gid, n)]).filter(([, name]) => name);
  const all = [...new Set(named.map(([, name]) => name))].sort();
  const wider = gr.layer === 0 ? Object.fromEntries(all.map(name => [name, name])) : widen(all);
  const by = {};
  for (const [id, name] of named) (by[wider[name]] ??= []).push(id);
  const names = Object.keys(by).sort(), labels = shorten(names);
  const list = names.map((name, i) => ({ name, label: labels[i], ids: by[name], c: i % MOST }));
  return { list, of: Object.fromEntries(list.flatMap(m => m.ids.map(id => [id, m]))) };
}

/**
 * Put modules together until there are few enough to tell apart.
 *
 * Parameters
 * ----------
 * names : Array<string>
 *     The modules. A folder ends with `/`.
 *
 * Returns
 * -------
 * Object
 *     The module to show for each name. First the packages become one, and then those folders that share the most.
 */
function widen(names) {
  const to = Object.fromEntries(names.map(name => [name, name]));
  const shown = () => [...new Set(Object.values(to))].sort();
  if (names.length > MOST) for (const name of names) if (!name.endsWith('/')) to[name] = OUTSIDE;
  while (shown().length > MOST) {
    const folders = shown().filter(name => name.endsWith('/'));
    const shared = folders.slice(1).map((name, i) => sharedFolder(folders[i], name));
    const deepest = shared.reduce((a, b) => (depth(b) > depth(a) ? b : a), '');
    if (!deepest) break;
    for (const name of names) if (to[name].startsWith(deepest)) to[name] = deepest;
  }
  return to;
}

/**
 * Count the folders in a path.
 *
 * Parameters
 * ----------
 * path : string
 *     A folder.
 *
 * Returns
 * -------
 * number
 *     How many there are.
 */
const depth = path => path.split('/').length;

/**
 * Find the folder that two folders are in.
 *
 * Parameters
 * ----------
 * a, b : string
 *     Their paths.
 *
 * Returns
 * -------
 * string
 *     Its path. It is one of the two when that one holds the other, and empty when they share nothing.
 */
function sharedFolder(a, b) {
  const one = a.split('/'), other = b.split('/');
  let same = 0;
  while (same < one.length - 1 && one[same] === other[same]) same++;
  return one.slice(0, same).map(part => `${part}/`).join('');
}

/**
 * Cut long paths to their last folders.
 *
 * Parameters
 * ----------
 * names : Array<string>
 *     The modules.
 *
 * Returns
 * -------
 * Array<string>
 *     What to show for each: a short one as it is, and a long one as `…/auth/lib/`, with as many folders as it takes to
 *     tell it from the others.
 */
function shorten(names) {
  const tail = (name, count) => `/${name}`.split('/').slice(-count - 1).join('/');
  return names.map(name => {
    if (name.length <= LONGEST || !name.endsWith('/')) return name;
    const parts = name.split('/').length - 1;
    let count = Math.min(2, parts);
    while (count < parts && names.some(other => other !== name && tail(other, count) === tail(name, count))) count++;
    return count < parts ? `…/${tail(name, count)}` : name;
  });
}
