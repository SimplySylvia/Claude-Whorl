import { F } from '../data/index.js';
import { isOpen, severityOf } from './findings.js';

/* state machine health: open findings whose stack reaches the machine */
export const MACHINE_SHORT = { 'st-order': 'status', 'st-cart': 'cart view', 'st-session': 'session' };

function machineIssues(m) {
  const fs = F.filter(f => isOpen(f) && f.stack.some(s => s[0] === m));
  return { n: fs.length, hi: fs.some(f => severityOf(f).s === 'high') };
}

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
