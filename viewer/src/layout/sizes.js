/** How big things are, in map units. One unit is one pixel at 100% zoom. */

/** The width of a grid cell, for a box that hasn't been placed yet. */
export const GRID_W = 256;

/** The height of a grid cell, for a box that hasn't been placed yet. */
export const GRID_H = 140;

/** The width of a box. */
export const BOX_W = 200;

/** The height of a box. */
export const BOX_H = 108;

/** The height of the strip across the top of a box. */
export const TITLE_H = 28;

/**
 * The space kept between things.
 *
 * Attributes
 * ----------
 * col : number
 *     Between two columns of boxes.
 * row : number
 *     Between two rows.
 * pad : number
 *     Between a wire and a box it passes.
 * lane : number
 *     Between two wires that run side by side.
 * label : number
 *     Between a wire's label and a box.
 * r : number
 *     The radius of a wire's corners.
 * ch : number
 *     The height of a group's title.
 * cp : number
 *     Between a group's edge and the boxes in it.
 */
export const SPACE = { col: 100, row: 84, pad: 14, lane: 16, label: 6, r: 10, ch: 28, cp: 18 };

/**
 * Work out how wide a wire's label is.
 *
 * Parameters
 * ----------
 * t : string
 *     Its text.
 *
 * Returns
 * -------
 * number
 *     The width, padding included.
 */
export const labelWidth = t => Math.round(String(t).length * 6.9 + 22);

/** The height of a wire's label. */
export const LABEL_H = 22;

/**
 * Work out how wide a chip under a box is.
 *
 * Parameters
 * ----------
 * t : string
 *     Its text.
 *
 * Returns
 * -------
 * number
 *     The width, padding included, and never more than 250.
 */
export const chipWidth = t => Math.min(250, t.length * 6.9 + 22);
