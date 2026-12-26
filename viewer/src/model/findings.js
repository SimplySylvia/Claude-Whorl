/** Questions about findings: how severe, whether open, and which boxes they touch. */

import { S, STATUS } from '../core/state.js';
import { F, G, MARKS, RULES } from '../data/index.js';
import { graphsUnder, indexPictures, kids } from './graph.js';

/**
 * Look up where a finding stands.
 *
 * Parameters
 * ----------
 * f : Object
 *     A finding.
 *
 * Returns
 * -------
 * string
 *     open, dismissed, baselined or fixed.
 */
export const status = f => STATUS[f.id];

/**
 * Tell whether a finding belongs on the map now.
 *
 * Parameters
 * ----------
 * f : Object
 *     A finding.
 *
 * Returns
 * -------
 * boolean
 *     False only for one the branch fixes, while the branch isn't compared with main.
 */
export const visible = f => !(f.branchFixed && !S.diff);

/**
 * Tell whether a finding is on the map and still open.
 *
 * Parameters
 * ----------
 * f : Object
 *     A finding.
 *
 * Returns
 * -------
 * boolean
 *     Whether it is.
 */
export const isOpen = f => visible(f) && status(f) === 'open';

/** The severities, least first. */
export const SEVERITIES = ['low', 'med', 'high'];

/** How each severity is written. */
export const SEVERITY_NAMES = { high: 'High', med: 'Medium', low: 'Low' };

/** The CSS class each severity is drawn with. */
export const SEVERITY_CLASSES = { high: 'crit', med: 'warn', low: 'info' };

/**
 * Work out how severe a finding is, and why.
 *
 * Parameters
 * ----------
 * f : Object
 *     A finding.
 *
 * Returns
 * -------
 * Object
 *     `s`, the severity, `unc`, whether it is unconfirmed, and `expl`, the sum in words.
 *
 * Notes
 * -----
 * It starts at the rule's own severity and goes down a step for code only tests reach, and another for low confidence.
 */
export function severityOf(f) {
  let i = SEVERITIES.indexOf(f.base),
    unc = false;
  if (f.reach === 'test') i--;
  if (f.conf === 'low') {
    i--;
    unc = true;
  }
  i = Math.max(0, i);
  return {
    s: SEVERITIES[i],
    unc,
    expl: `base ${SEVERITY_NAMES[f.base]} × reach ${f.reach === 'entry' ? 'on a flow from an entry point' : 'test or dead code'} × confidence ${SEVERITY_NAMES[f.conf].toLowerCase()} = ${SEVERITY_NAMES[SEVERITIES[i]]}${unc ? ' (unconfirmed)' : ''}`,
  };
}

/**
 * List the boxes a finding touches on one picture.
 *
 * Parameters
 * ----------
 * f : Object
 *     A finding.
 * gid : string
 *     Id of a picture.
 *
 * Returns
 * -------
 * Set<string>|null
 *     The boxes' ids, or null when the finding isn't on that picture.
 */
export const boxesIn = (f, gid) => {
  const e = f.stack.find(s => s[0] === gid);
  return e ? new Set(e[1]) : null;
};

/**
 * Count the open findings on some pictures, by severity.
 *
 * Parameters
 * ----------
 * gids : Set<string>
 *     Ids of the pictures.
 *
 * Returns
 * -------
 * Object
 *     `high`, `med` and `low`.
 */
function countOpen(gids) {
  const c = { high: 0, med: 0, low: 0 };
  for (const f of F) if (isOpen(f) && f.stack.some(s => gids.has(s[0]))) c[severityOf(f).s]++;
  return c;
}

/**
 * Count the open findings in everything a box opens, all the way down.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 *
 * Returns
 * -------
 * Object
 *     `high`, `med` and `low`.
 */
export function findingsBeneath(n) {
  if (n.runs) return findingsBeneath(G.system.nodes.find(app => app.id === n.runs) ?? {});
  const set = new Set();
  for (const c of kids(n)) graphsUnder(c).forEach(x => set.add(x));
  return countOpen(set);
}

/**
 * Find the picture inside a box that leads to its findings.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 * severity : string
 *     How severe a finding is looked for.
 *
 * Returns
 * -------
 * string|undefined
 *     The first picture that has one in it or beneath it. A box can open several, such as an app its routes and its folders.
 */
export const wayTo = (n, severity) => kids(n).find(id => countOpen(graphsUnder(id))[severity]);

/**
 * Tell how severe the worst finding in or beneath a picture is.
 *
 * Parameters
 * ----------
 * id : string
 *     Id of a picture.
 *
 * Returns
 * -------
 * string|undefined
 *     `high` or `med`. Nothing when there is none that a badge would count.
 */
export function worstUnder(id) {
  const count = countOpen(graphsUnder(id));
  return ['high', 'med'].find(severity => count[severity]);
}

/**
 * List the open findings that touch a box.
 *
 * Parameters
 * ----------
 * gid : string
 *     Id of a picture.
 * nid : string
 *     Id of a box on it.
 *
 * Returns
 * -------
 * Array<Object>
 *     The findings.
 */
export function findingsAt(gid, nid) {
  return F.filter(f => isOpen(f) && boxesIn(f, gid)?.has(nid));
}

/**
 * Write a finding as text, to paste into Quorum or anywhere else.
 *
 * Parameters
 * ----------
 * f : Object
 *     A finding.
 *
 * Returns
 * -------
 * string
 *     Markdown: what is wrong, where in the code, what the rule checked and why it might be wrong.
 *
 * Notes
 * -----
 * It says what is there and what isn't. It never says what to write instead.
 */
export function findingText(f) {
  const at = m => `${m.f.replace('@main', '')}:${m.span ? m.span.join('-') : m.l}`;
  const marks = (MARKS[f.id] || []).filter(m => m.note);
  return [
    `# ${f.title}`,
    `${f.rule} · ${SEVERITY_NAMES[severityOf(f).s]} · ${f.conf} confidence · ${f.file} · ${f.id}`,
    '## How it goes wrong',
    f.path.map((p, i) => `${i + 1}. ${p[2]} (${p[0]}#${p[1]})`).join('\n'),
    '## In the code',
    marks.map(m => `- ${at(m)}: ${m.note}`).join('\n'),
    '## What the rule checked',
    f.why.map(w => `- ${w}`).join('\n'),
    '## Why it might be wrong',
    RULES[f.rule].lim.map(w => `- ${w}`).join('\n'),
  ].join('\n\n');
}

/**
 * Note where each finding stands, and which boxes open each picture.
 *
 * Parameters
 * ----------
 * before : Array<Object>, optional
 *     The findings of the map this one replaces. What a person did with one on this page stands until its file says otherwise.
 */
export function indexModel(before = []) {
  const was = Object.fromEntries(before.map(f => [f.id, f.status]));
  for (const f of F) if (f.status !== was[f.id]) STATUS[f.id] = f.status;
  indexPictures();
}
