/** The key to the map. */

import { $ } from '../core/dom.js';
import { severityShape } from '../map/severity.js';

/** Draw the key: kinds of box, kinds of wire and severities. */
export function drawLegend() {
  const line = cls => `<svg viewBox="0 0 34 12"><g class="e ${cls}"><path class="wire" d="M2 6H32"/></g></svg>`,
    shape = s => `<svg viewBox="0 0 34 14">${severityShape(s, 17, 7, 6)}</svg>`,
    kinds = [
      ['entry', 'entry, queue, event, state'],
      ['fn', 'service, step, loop'],
      ['db', 'database, table'],
      ['timer', 'timer, wait'],
      ['ext', 'outside this repo'],
    ].map(([k, t]) => [`<i class="lg-sw" style="background:var(--k-${k})"></i>`, t]),
    wires = [
      [line('call'), 'waits for an answer'],
      [line('async'), 'event or queue, nobody waits'],
      [line('crit'), 'part of a high finding'],
      [line('warn'), 'part of a medium finding'],
    ],
    findings = [
      [shape('high'), 'high'],
      [shape('med'), 'medium'],
      [shape('low'), 'low'],
    ];
  $('legend').innerHTML = [...kinds, ...wires, ...findings]
    .map(([mark, text]) => `${mark}<span>${text}</span>`)
    .join('');
}
