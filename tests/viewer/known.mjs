/**
 * What the checks find that the v4.28 demo has too. The port keeps the demo as it is, so these are written down here
 * instead of fixed.
 */

/** A pattern for each known problem, and what it is. */
const KNOWN = [
  // Overlaps
  [/^system, .*wire ow→s3 through label "order\.paid"$/, 'desktop: the Order worker → Receipts wire passes under a label'],
  [/^system, runtime, .*wire pay→stripe through label "score · 6\/s"$/, 'phone: the charge wire passes under a label'],
  [/^st-order, logic, 1: label "chargeCard\(\)" on box CHARGING$/, 'desktop: a label touches the box it leads to'],
  [/^st-cart, logic, 1: wire loading→error through label "↺ retry\(\)"$/, 'phone: the error wire passes under the retry label'],
  // Text under 7 px when a picture is fitted to the window: long titles on wide pictures
  [/^(system|f-checkout|f-order), logic, fit: title of \w+ is (5\.9|6\.\d) px$/, 'long titles shrink to about 6 px at the fit zoom'],
  // Targets under 24 px
  [/^target-size: .*(\.gdot|title="[^"]+ \(WH\d+\w?\)")/, 'the dots beside the code that open another finding'],
];

/**
 * Leave out the known problems.
 *
 * Parameters
 * ----------
 * found : Array<string>
 *     What a check found.
 *
 * Returns
 * -------
 * Array<string>
 *     What is new.
 */
export const unknown = found => found.filter(line => !KNOWN.some(([pattern]) => pattern.test(line)));
