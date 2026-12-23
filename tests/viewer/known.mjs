// What the checks find that the v4.28 demo has too. The port keeps the demo as it is, so these are written down here instead of
// fixed. The new look (PRD.md, Phase 0, step 6) sets its own colours and sizes: delete each line it settles.
const KNOWN = [
  // Overlaps
  [/^system, .*wire ow→s3 through label "order\.paid"$/, 'desktop: the Order worker → Receipts wire passes under a label'],
  [/^system, runtime, .*wire pay→stripe through label "score · 6\/s"$/, 'phone: the charge wire passes under a label'],
  [/^st-order, logic, 1: label "chargeCard\(\)" on box CHARGING$/, 'desktop: a label touches the box it leads to'],
  [/^st-cart, logic, 1: wire loading→error through label "↺ retry\(\)"$/, 'phone: the error wire passes under the retry label'],
  // Text under 7 px when a picture is fitted to the window: long titles on wide pictures
  [/^(system|f-checkout|f-order), logic, fit: title of \w+ is (5\.9|6\.\d) px$/, 'long titles shrink to about 6 px at the fit zoom'],
  // Colours below 4.5:1
  [/^color-contrast: .*\.cnt$/, 'dark: the count on the Findings tab'],
  [/^color-contrast: .*\.hsc\.hm4$/, 'dark: the worst health score'],
  [/^color-contrast: \.cause$/, 'dark: the cause mark in code'],
  [/^color-contrast: \.cm$/, 'light: comments in code on a marked line'],
  // Targets under 24 px
  [/^target-size: .*(\.gdot|title="[^"]+ \(WH\d+\w?\)")/, 'the dots beside the code that open another finding'],
];

export const unknown = found => found.filter(line => !KNOWN.some(([pattern]) => pattern.test(line)));
