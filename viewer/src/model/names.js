/** The names that Claude gave: which one a box has, and whether to show it. */

import { S } from '../core/state.js';
import { G } from '../data/index.js';

/** The box that stands for a whole picture: where a flow starts, the function itself, or the head of a loop. */
const FIRST = ['entry', 'fn', 'head'];

/**
 * Get what Claude calls a box.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 *
 * Returns
 * -------
 * Object|undefined
 *     `name`, `does`, what it does in a sentence, and `old` when the code changed since. A box that opens a flow, a function or a loop
 *     has the name of that one. Nothing when it has no name, or Claude's text is hidden.
 */
export function saidOf(n) {
  if (S.noai) return undefined;
  if (n.said || !n.child || n.kind === 'queue') return n.said;
  return G[n.child]?.nodes.find(first => FIRST.includes(first.id))?.said;
}

/**
 * Get Claude's name for a box, for the places that show no more than a name.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 *
 * Returns
 * -------
 * string|undefined
 *     The name. Nothing when it was given to older code.
 */
export function saidName(n) {
  const said = saidOf(n);
  return said?.old ? undefined : said?.name;
}
