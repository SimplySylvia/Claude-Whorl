/** The current picture as Mermaid text. */

import { S } from '../core/state.js';
import { F } from '../data/index.js';
import { boxesIn, isOpen } from './findings.js';
import { backWires, graphOf } from './graph.js';

/**
 * Write the current picture as a Mermaid flowchart.
 *
 * Returns
 * -------
 * string
 *     The flowchart. Wires that lead back or run on their own are dotted, and boxes with an open finding are red.
 */
export const mermaid = () => {
  const gr = graphOf(S.cur),
    id = s => s.replace(/[^A-Za-z0-9_]/g, '_');
  let m = `flowchart LR\n`;
  gr.nodes.forEach(n => (m += `  ${id(n.id)}["${n.label.replace(/"/g, "'")}"]\n`));
  const back = backWires(gr);
  gr.edges.forEach(e => {
    const a = back.has(e) || ['async', 'emits', 'subscribes', 'effect'].includes(e.k) ? '-.->' : '-->';
    m += `  ${id(e.f)} ${a}${e.l ? `|${e.l.replace(/[|"]/g, ' ')}|` : ''} ${id(e.t)}\n`;
  });
  const bad = new Set();
  F.filter(isOpen).forEach(f => boxesIn(f, S.cur)?.forEach(n => bad.add(n)));
  if (bad.size) m += `  classDef bad stroke:#d81f14,stroke-width:3px\n  class ${[...bad].map(id).join(',')} bad\n`;
  return m;
};
