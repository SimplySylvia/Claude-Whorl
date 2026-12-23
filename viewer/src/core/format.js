

/* number formatting */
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

export const formatRate = r =>
  r >= 100
    ? Math.round(r) + '/s'
    : r >= 1
      ? r.toFixed(1).replace(/\.0$/, '') + '/s'
      : r > 0
        ? (r * 60).toFixed(0) + '/min'
        : '';

/* one string for a box's runtime pill, used for drawing and for reserving its space in layout */
export function runtimeText(r) {
  const over = r.budget && r.p95 > r.budget;
  return r.note && !r.rps
    ? r.note
    : `p95 ${formatMs(r.p95)}${over ? ` (${Math.round(r.p95 / r.budget)}×)` : ''}${r.rps ? ' · ' + formatRate(r.rps) : ''}${r.err ? ' · ' + r.err + '% err' : ''}`;
}
