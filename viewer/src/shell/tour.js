/** The tour for someone who is new here. */

import { $, MODK } from '../core/dom.js';
import { S } from '../core/state.js';

/**
 * List the steps, which differ on a phone.
 *
 * Returns
 * -------
 * Array<Array<string>>
 *     What each points at, its title and its text.
 */
const tourSteps = () =>
  S.mobile
    ? [
        [
          '#board',
          'The map is the app',
          'Drag to pan, pinch to zoom. A red octagon or amber triangle counts the findings beneath a box. Double-tap a box to go down a layer; the back gesture or ‹ goes up.',
        ],
        [
          '#vsegc',
          'Four views',
          'Logic, Runtime (Datadog), Data (Postgres) and States. Tap the title to jump to another system. Long-press a box for its menu.',
        ],
        [
          '#side',
          'Everything else is in the sheet',
          'Drag the handle up for findings, code with trouble overlays, the layer tree and what Claude sees. Drag it down to get the map back.',
        ],
        ['#bSearch', 'Find anything', 'Search boxes, findings, files and commands from one place.'],
      ]
    : [
        [
          '#board',
          'The map is the app',
          'Scroll wheel or pinch to zoom, drag to pan. Badges count the findings beneath a box. Double-click a box (or keep zooming into it) to go down a layer; Esc goes up.',
        ],
        [
          '#tbar',
          'Views and play-through',
          '▶ Play walks a real trace through the map, step by step. The Logic, Runtime, Data and States tabs at the top switch views (keys 1 to 4). Right-click any box for its menu.',
        ],
        [
          '#side',
          'Inspector: facts and Claude, kept apart',
          'The solid box is what the scripts proved; the dashed box is Claude’s explanation with citations. The Code tab shows the source with trouble overlays.',
        ],
        ['#bSearch', MODK + 'K finds anything', 'Boxes, findings, files and every command, from the keyboard.'],
      ];

/**
 * Show a step of the tour. Beyond the last one it ends, and isn't offered again in this browser.
 *
 * Parameters
 * ----------
 * i : number
 *     The step's number, from 0.
 */
export function tour(i) {
  const tb = $('tour'),
    TS = tourSteps();
  if (i >= TS.length) {
    tb.hidden = true;
    try {
      localStorage.setItem('whorl-tour', '1');
    } catch (e) {}
    return;
  }
  const [sel, t, p] = TS[i],
    r = document.querySelector(sel).getBoundingClientRect();
  tb.innerHTML = `<h3>${i + 1} of ${TS.length} · ${t}</h3><p>${p}</p><button class="pri" id="tn">${i === TS.length - 1 ? 'Done' : 'Next'}</button><button id="tx">Skip</button>`;
  tb.hidden = false;
  const W = innerWidth,
    H = innerHeight,
    w = Math.min(330, W - 32);
  let x = Math.min(Math.max(16, r.left + 20), W - w - 16),
    y = r.top + 20;
  if (y + 200 > H) y = Math.max(16, r.top - 210);
  if (y < 16) y = 16;
  tb.style.left = x + 'px';
  tb.style.top = Math.min(y, H - 220) + 'px';
  $('tn').onclick = () => tour(i + 1);
  $('tx').onclick = () => tour(99);
  $('tn').focus();
}
