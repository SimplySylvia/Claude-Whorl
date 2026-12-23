/** How healthy a state machine is. */

import { F } from '../data/index.js';
import { isOpen, severityOf } from './findings.js';

/** Short names for the machines whose title is too long for a chip. */
export const MACHINE_SHORT = { 'st-order': 'status', 'st-cart': 'cart view', 'st-session': 'session' };

/**
 * Count the open findings that reach a machine.
 *
 * Parameters
 * ----------
 * m : string
 *     Id of the machine's picture.
 *
 * Returns
 * -------
 * Object
 *     `n`, how many, and `hi`, whether one of them is high.
 */
function machineIssues(m) {
  const fs = F.filter(f => isOpen(f) && f.stack.some(s => s[0] === m));
  return { n: fs.length, hi: fs.some(f => severityOf(f).s === 'high') };
}

/**
 * Sum up several machines.
 *
 * Parameters
 * ----------
 * ms : Array<string>
 *     Ids of the machines' pictures.
 *
 * Returns
 * -------
 * Object
 *     `n`, how many issues, `hi`, whether one is high, and `t`, the same in words.
 */
export function machineHealth(ms) {
  let n = 0,
    hi = false;
  ms.forEach(m => {
    const r = machineIssues(m);
    n += r.n;
    hi = hi || r.hi;
  });
  return { n, hi, t: n ? `${n} issue${n > 1 ? 's' : ''}` : 'healthy' };
}
