/** How numbers from production are written. */

/**
 * Write a duration in the unit that keeps it short.
 *
 * Parameters
 * ----------
 * ms : number|null
 *     Milliseconds.
 *
 * Returns
 * -------
 * string
 *     For example `<1 ms`, `850 ms`, `2.4 s` or `3 min`, and `–` when there is none.
 */
export const formatMs = ms =>
  ms == null
    ? '–'
    : ms < 1
      ? '<1 ms'
      : ms < 1000
        ? Math.round(ms) + ' ms'
        : ms < 60000
          ? (ms / 1000).toFixed(1) + ' s'
          : Math.round(ms / 60000) + ' min';

/**
 * Write how often something is called.
 *
 * Parameters
 * ----------
 * r : number|null
 *     Calls a second.
 *
 * Returns
 * -------
 * string
 *     For example `120/s` or `2.5/s`, `30/min` below one a second, and nothing for none.
 */
export const formatRate = r =>
  r >= 100
    ? Math.round(r) + '/s'
    : r >= 1
      ? r.toFixed(1).replace(/\.0$/, '') + '/s'
      : r > 0
        ? (r * 60).toFixed(0) + '/min'
        : '';

/**
 * Write what production says about a box.
 *
 * Parameters
 * ----------
 * r : Object
 *     The box's entry in `RT`.
 *
 * Returns
 * -------
 * string
 *     For example `p95 5.2 s (7×) · 12/s · 3% err`, or the entry's own note when it has no rate.
 *
 * Notes
 * -----
 * The map draws this text under a box, and layout measures it to keep that space free, so both use this one function.
 */
export function runtimeText(r) {
  const over = r.budget && r.p95 > r.budget;
  return r.note && !r.rps
    ? r.note
    : `p95 ${formatMs(r.p95)}${over ? ` (${Math.round(r.p95 / r.budget)}×)` : ''}${r.rps ? ' · ' + formatRate(r.rps) : ''}${r.err ? ' · ' + r.err + '% err' : ''}`;
}
