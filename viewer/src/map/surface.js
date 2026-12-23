/** The three SVG elements the map is drawn in. */

import { $ } from '../core/dom.js';

/** The whole drawing area. */
export const svg = $('svg');

/** What `render` draws. It moves and scales with the camera. */
export const world = $('world');

/**
 * Passing effects drawn over the map, such as the ring that fills while you keep zooming. It moves with the camera
 * too.
 */
export const fx = $('fx');
