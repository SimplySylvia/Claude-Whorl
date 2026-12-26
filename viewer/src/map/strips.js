/**
 * The row of chips at the bottom of a box. Near, they are small and say what the box does. Far, they are large and
 * only say what matters.
 *
 * Notes
 * -----
 * A chip is `{ t, cl, health, way }`: its text, its CSS classes, the health it shows a ring for, if any, and for a count of
 * findings the attributes that say where a click on it goes. Chips are
 * listed most important first, and the row stops at the first that doesn't fit.
 */

import { esc } from '../core/dom.js';
import { formatMs, formatRate } from '../core/format.js';
import { S } from '../core/state.js';
import { G, MEASURED, RT, SMSYS, SMW } from '../data/index.js';
import { SEVERITIES, findingsAt, findingsBeneath, severityOf, wayTo } from '../model/findings.js';
import { kids } from '../model/graph.js';
import { healthOf, scoredBy } from '../model/health.js';
import { saidName } from '../model/names.js';
import { logoFor, techOf } from '../model/tech.js';
import { kindBadge } from './boxes.js';
import { scoreRing } from './heat.js';
import { logoTile } from './icons.js';
import { LOGO } from './logos.js';
import { severityShape } from './severity.js';
import { MONO, SANS, fitText, textWidth } from './text.js';

/**
 * Write the note for a chip on a box.
 *
 * Parameters
 * ----------
 * t : string
 *     The chip's text.
 * cl : string
 *     Its classes.
 * n : Object
 *     The box.
 * gr : Object
 *     The picture.
 *
 * Returns
 * -------
 * string
 *     A title and a detail, with a `|` between them.
 */
function chipTip(t, cl, n, gr) {
  t = String(t).trim();
  if (/^hm/.test(cl))
    return `Health ${t} of 100|From ${scoredBy()} in and beneath this box.`;
  if (cl === 'kind') return `${t[0] + t.slice(1).toLowerCase()} box|What kind of code this box stands for.`;
  if (/^mchip/.test(cl))
    return `Module ${t}|${S.cur === 'system' ? 'The repo this service lives in.' : 'The folder this code lives in.'}`;
  if (cl === 'nw') return 'New on this branch|This box has a finding that is not on main.';
  if (cl === 'br') return 'Touched by this branch|The branch changes code in or beneath this box.';
  if (/^⚑/.test(t)) return `Finding ${t.slice(2)}|Open the box's findings in the panel to read it.`;
  if (t === '↻ loop') return 'Part of a loop|A wire from this box leads back into the same loop.';
  if (/inside$/.test(t)) return `${t.replace('▸ ', '')}|Open the box to go one layer down.`;
  if (cl === 'io') return `Wires: ${t}|Calls into and out of this box on this layer.`;
  if (cl === 'bad' || cl === 'warn' || /p95|rps|err/.test(t)) return `Runtime: ${t}|From ${MEASURED}.`;
  return t;
}

/** The kinds of wire that lead back. */
const LOOP_KINDS = ['back', 'retry', 'continue'];

/**
 * Tell whether a wire that leads back touches a box.
 *
 * Parameters
 * ----------
 * gr : Object
 *     A picture.
 * n : Object
 *     A box on it.
 *
 * Returns
 * -------
 * boolean
 *     Whether one does.
 */
const inLoop = (gr, n) => gr.edges.some(e => (e.f === n.id || e.t === n.id) && LOOP_KINDS.includes(e.k));

/**
 * Count the boxes on the picture a box opens.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 *
 * Returns
 * -------
 * number|undefined
 *     How many, or undefined when it opens none.
 */
const boxesInside = n => (n.runs ? undefined : G[kids(n)[0]]?.nodes?.length);

/** The chip that says what is new about a box: a finding main doesn't have, or what the last commit did to it. */
const MARK_CHIPS = { finding: { t: 'new', cl: 'nw' }, new: { t: 'new', cl: 'added' }, changed: { t: 'changed', cl: 'sm' } };

/**
 * Draw the row of small chips.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 * gr : Object
 *     The picture.
 * x : number
 *     The row's left edge.
 * y : number
 *     The baseline of its text.
 * wmax : number
 *     The width there is.
 * mark : string|undefined
 *     A key of `MARK_CHIPS`: what is new about the box.
 *
 * Returns
 * -------
 * string
 *     SVG.
 */
export function detailStrip(n, gr, x, y, wmax, mark) {
  let o = '',
    cx = x;
  for (let chip of detailChips(n, gr, mark)) {
    const wide = text => Math.round(textWidth(text, `500 12px ${MONO}`) + (chip.cl.startsWith('mchip') ? 30 : 18));
    if (chip.short && cx + wide(chip.t) > x + wmax) chip = { ...chip, t: chip.short };
    const w = wide(chip.t);
    if (cx + w > x + wmax) break;
    o += detailChip(chip, cx, y, w, chipTip(chip.t, chip.cl, n, gr));
    cx += w + 7;
  }
  return `<g class="kb">${o}</g>`;
}

/**
 * List the small chips: what kind of box it is, its health, what the branch did, and then what production or the code
 * says.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 * gr : Object
 *     The picture.
 * mark : string|undefined
 *     A key of `MARK_CHIPS`: what is new about the box.
 *
 * Returns
 * -------
 * Array<Object>
 *     The chips.
 */
function detailChips(n, gr, mark) {
  const module = S.mod && S._mods?.of[n.id],
    chips = [module ? { t: module.label, cl: `mchip m${module.c}` } : { t: kindBadge(n, gr), cl: 'kind' }];
  if (S.heat) {
    const health = healthOf(S.cur, n);
    chips.push({ t: `  ${health.score}`, cl: `hm hm${health.b}`, health });
  }
  if (mark) chips.push(MARK_CHIPS[mark]);
  if (S._bl?.has(n.id)) chips.push({ t: '⑂', cl: 'br' });
  const runtime = S.mode === 'runtime' && RT[`${S.cur}#${n.id}`];
  return chips.concat(runtime ? runtimeChips(runtime) : logicChips(n, gr));
}

/**
 * List what production says about a box.
 *
 * Parameters
 * ----------
 * r : Object
 *     The box's entry in `RT`.
 *
 * Returns
 * -------
 * Array<Object>
 *     Chips for its p95, its rate and its errors. `short` is what a chip says where there is no room for all of it.
 */
function runtimeChips(r) {
  const over = r.budget && r.p95 > r.budget,
    times = over ? ` · ${Math.round(r.p95 / r.budget)}×` : '';
  const chips = [r.note && !r.rps ? { t: r.note } : { t: `p95 ${formatMs(r.p95)}${times}`, short: formatMs(r.p95) }];
  chips[0].cl = over ? 'bad' : '';
  if (r.rps) chips.push({ t: formatRate(r.rps), cl: '' });
  if (r.err >= 0.5) chips.push({ t: `${r.err}% err`, cl: r.err >= 2 ? 'bad' : 'warn' });
  return chips;
}

/**
 * List what the code says about a box.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 * gr : Object
 *     The picture.
 *
 * Returns
 * -------
 * Array<Object>
 *     Chips for its worst finding, whether it is in a loop, what is inside, and its wires in and out.
 */
function logicChips(n, gr) {
  const chips = [],
    found = findingsAt(S.cur, n.id),
    inside = boxesInside(n),
    into = gr.edges.filter(e => e.t === n.id && e.f !== n.id).length,
    out = gr.edges.filter(e => e.f === n.id && e.t !== n.id).length;
  if (found.length && !kids(n).length) {
    const rank = f => SEVERITIES.indexOf(severityOf(f).s),
      worst = [...found].sort((a, b) => rank(b) - rank(a))[0],
      more = found.length > 1 ? ` +${found.length - 1}` : '';
    chips.push({ t: `⚑ ${worst.rule}${more}`, cl: severityOf(worst).s === 'high' ? 'bad' : 'warn' });
  }
  if (inLoop(gr, n)) chips.push({ t: '↻ loop', cl: '' });
  if (inside != null) chips.push({ t: `▸ ${inside} inside`, cl: '' });
  if (into || out) chips.push({ t: `${into} in · ${out} out`, cl: 'io' });
  return chips;
}

/**
 * Draw one small chip.
 *
 * Parameters
 * ----------
 * chip : Object
 *     The chip.
 * x : number
 *     Its left edge.
 * y : number
 *     The baseline of its text.
 * w : number
 *     Its width.
 * tip : string
 *     From `chipTip`.
 *
 * Returns
 * -------
 * string
 *     SVG.
 */
function detailChip({ t, cl, health }, x, y, w, tip) {
  const open = `<g class="dc${cl ? ` ${cl}` : ''}${health ? ' hrc' : ''}" data-tip="${esc(tip)}"><rect x="${x}" y="${y - 14}" width="${w}" height="20" rx="10"/>`;
  if (cl.startsWith('mchip'))
    return `${open}<circle class="mdot" cx="${x + 11}" cy="${y - 4}" r="4"/><text x="${x + 19}" y="${y}">${esc(t)}</text></g>`;
  if (health)
    return `${open}${scoreRing(x + 10, y - 4, 5, health)}<text x="${x + w / 2 + 6}" y="${y}" text-anchor="middle">${esc(t.trim())}</text></g>`;
  return `${open}<text x="${x + w / 2}" y="${y}" text-anchor="middle">${esc(t)}</text></g>`;
}

/**
 * Draw the row of large chips.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 * gr : Object
 *     The picture.
 * x : number
 *     The row's left edge.
 * y : number
 *     The bottom of its text.
 * wmax : number
 *     The width there is.
 * mark : string|undefined
 *     A key of `MARK_CHIPS`: what is new about the box.
 *
 * Returns
 * -------
 * string
 *     SVG.
 */
export function farStrip(n, gr, x, y, wmax, mark) {
  let o = '',
    cx = x;
  for (const chip of farChips(n, gr, mark)) {
    if (chip.cl === 'said') {
      const room = x + wmax - cx;
      if (room > 60) o += farChip({ ...chip, t: fitText(chip.t, `600 17px ${SANS}`, room - 18) }, cx, y, room);
      break;
    }
    const logo = chip.cl === 'tech' && logoFor(chip.t),
      pad = isSeverity(chip.cl) ? 34 : logo ? 38 : 20,
      w = Math.round(textWidth(chip.t, `600 ${chip.cl === 'kind' ? 15 : 17}px ${MONO}`) + pad);
    if (cx + w > x + wmax) break;
    o += farChip(chip, cx, y, w, logo);
    cx += w + 8;
  }
  return `<g class="fstrip">${o}</g>`;
}

/**
 * Tell whether a chip counts findings.
 *
 * Parameters
 * ----------
 * cl : string
 *     The chip's classes.
 *
 * Returns
 * -------
 * boolean
 *     Whether it does.
 */
const isSeverity = cl => cl === 'high' || cl === 'med';

/**
 * List the large chips.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 * gr : Object
 *     The picture.
 * mark : string|undefined
 *     A key of `MARK_CHIPS`: what is new about the box.
 *
 * Returns
 * -------
 * Array<Object>
 *     The chips. Claude's name for the box takes the place of those that only say what kind of box it is.
 */
function farChips(n, gr, mark) {
  const chips = [],
    k = `${S.cur}#${n.id}`,
    { high, med } = findingCounts(n),
    r = S.mode === 'runtime' && RT[k],
    inside = boxesInside(n),
    tech = techOf(S.cur, n);
  if (S.heat) {
    const health = healthOf(S.cur, n);
    chips.push({ cl: `hm hm${health.b}`, t: `  ${health.score}`, health });
  }
  const way = severity => (kids(n).length ? `data-enter="${esc(n.id)}" data-into="${esc(wayTo(n, severity))}"` : '');
  if (high) chips.push({ cl: 'high', t: String(high), way: way('high') });
  if (med) chips.push({ cl: 'med', t: String(med), way: way('med') });
  if (mark) chips.push(MARK_CHIPS[mark]);
  if (S._bl?.has(n.id)) chips.push({ cl: 'br', t: '⑂' });
  if (r && r.p95 != null && !(r.note && !r.rps))
    chips.push({ cl: r.budget && r.p95 > r.budget ? 'bad' : '', t: formatMs(r.p95) });
  if (inLoop(gr, n)) chips.push({ cl: '', t: '↻' });
  if (SMW[k] || (S.cur === 'system' && SMSYS[n.id])) chips.push({ cl: 'sm', t: '◆' });
  const name = saidName(n);
  if (name) return [...chips, { cl: 'said', t: name }];
  if (inside != null) chips.push({ cl: '', t: `▸${inside}` });
  if (tech?.s.length) chips.push({ cl: 'tech', t: tech.s[0].split(' · ')[0].replace(/ \d.*$/, '') });
  else if (!chips.length) chips.push({ cl: 'kind', t: kindBadge(n, gr) });
  return chips;
}

/**
 * Count a box's findings: the ones beneath it, or its own when it opens nothing.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 *
 * Returns
 * -------
 * Object
 *     `high` and `med`.
 */
function findingCounts(n) {
  if (kids(n).length) return findingsBeneath(n);
  const found = findingsAt(S.cur, n.id),
    high = found.filter(f => severityOf(f).s === 'high').length;
  return { high, med: found.length - high };
}

/**
 * Draw one large chip.
 *
 * Parameters
 * ----------
 * chip : Object
 *     The chip.
 * x : number
 *     Its left edge.
 * y : number
 *     The bottom of its text.
 * w : number
 *     Its width.
 * logo : string|null
 *     The logo to show in it.
 *
 * Returns
 * -------
 * string
 *     SVG.
 */
function farChip({ cl, t, health, way = '' }, x, y, w, logo) {
  const frame = `<rect x="${x}" y="${y - 19}" width="${w}" height="24" rx="12"/>`;
  if (logo && LOGO[logo])
    return `<g class="fc tech tlg">${frame}${logoTile(logo, x + 14, y - 7, 11, true)}<text x="${x + 28}" y="${y - 1}">${esc(t)}</text></g>`;
  if (health)
    return `<g class="fc ${cl} hrc">${frame}${scoreRing(x + 13, y - 7, 7, health)}<text x="${x + w / 2 + 8}" y="${y - 1}" text-anchor="middle">${esc(t.trim())}</text></g>`;
  if (cl === 'said') return `<g class="said">${frame}<text x="${x + 9}" y="${y - 1}">${esc(t)}</text></g>`;
  const open = `<g class="fc${cl ? ` ${cl}` : ''}" ${way}>${frame}`;
  return isSeverity(cl)
    ? `${open}${severityShape(cl, x + 14, y - 7, 8)}<text x="${x + 26}" y="${y - 1}">${esc(t)}</text></g>`
    : `${open}<text x="${x + w / 2}" y="${y - 1}" text-anchor="middle">${esc(t)}</text></g>`;
}
