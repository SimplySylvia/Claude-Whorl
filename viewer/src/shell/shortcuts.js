/** The list of shortcuts. `input/keyboard.js` is where they work. */

import { MODK } from '../core/dom.js';
import { dialog } from '../core/messages.js';

/** Open the list. */
export function showShortcuts() {
  const K = [
    ['Navigate', ''],
    ['Drag the canvas, Shift + scroll, or two-finger scroll', 'Pan'],
    ['Scroll wheel, or pinch', 'Zoom (keep zooming into a box to enter it)'],
    ['Space + drag, or H', 'Hand tool: pan without selecting'],
    ['V', 'Select tool'],
    ['Double-click a box, or Enter', 'Go down a layer'],
    ['Esc', 'Close, deselect, then go up a layer'],
    ['⇧1 / ⇧2 / ⇧0', 'Zoom to fit / to selection / to 100%'],
    [MODK + '+ / ' + MODK + '−', 'Zoom in, out'],
    ['← ↑ → ↓', 'Move between boxes'],
    ['Panels', ''],
    [MODK + 'K or /', 'Search and commands'],
    ['O', 'Layers panel'],
    ['I', 'Inspector'],
    ['`', 'What Claude sees'],
    ['M', 'Minimap'],
    ['F', 'Findings only'],
    ['T', 'Health heat map'],
    ['1 2 3 4', 'Views: Logic, Runtime, Data, States'],
    ['L', 'Timeline'],
    [', .', 'Older or newer commit'],
    ['Shift-click a commit', 'Compare it with the one you see'],
    ['P', 'Play through (Space pauses, ← → step)'],
    ['[ ]', 'Previous or next finding'],
    [MODK + '\\', 'Hide the interface'],
    ['Right-click a box', 'Its menu'],
    ['?', 'This list'],
  ];
  dialog(
    'Keyboard shortcuts',
    `<table><tbody>${K.map(r => (r[1] ? `<tr><td><span class="kbd">${r[0]}</span></td><td>${r[1]}</td></tr>` : `<tr><th colspan="2">${r[0]}</th></tr>`)).join('')}</tbody></table><p class="note">On a phone: drag to pan, pinch to zoom, double-tap to go down, long-press for a box's menu, back gesture to go up.</p>`,
  );
}
