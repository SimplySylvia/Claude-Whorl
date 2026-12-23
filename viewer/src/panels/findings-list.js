/** The Findings tab: a count, filters, and the list. */

import { $, esc } from '../core/dom.js';
import { S } from '../core/state.js';
import { F, G, LOOPS, RULES, SAMPLE } from '../data/index.js';
import { severityIcon } from '../map/severity.js';
import { SEVERITIES, SEVERITY_NAMES, isOpen, severityOf, status, visible } from '../model/findings.js';
import { graphsUnder } from '../model/graph.js';
import { drawDetail } from './detail.js';

/** The tabs above the list: an id and a name. */
const TABS = [
  ['new', 'New on branch'],
  ['open', 'Open'],
  ['base', 'Baselined'],
  ['dis', 'Dismissed'],
  ['fixed', 'Fixed'],
];

/**
 * Tell whether a finding belongs under a tab.
 *
 * Parameters
 * ----------
 * f : Object
 *     A finding.
 * t : string
 *     The tab.
 *
 * Returns
 * -------
 * boolean
 *     Whether it does.
 */
function inTab(f, t) {
  const s = status(f);
  if (!visible(f)) return false;
  return t === 'new'
    ? s === 'open' && f.isNew
    : t === 'open'
      ? s === 'open'
      : t === 'base'
        ? s === 'baselined'
        : t === 'dis'
          ? s === 'dismissed'
          : s === 'fixed';
}

/**
 * List the findings that pass the tab and the filters.
 *
 * Returns
 * -------
 * Array<Object>
 *     The findings, most severe first, and new ones first among equals.
 */
export function shownFindings() {
  const inv = S.fs.inview ? graphsUnder(S.cur) : null;
  return F.filter(
    f =>
      inTab(f, S.tab) &&
      (!S.fs.sev || severityOf(f).s === S.fs.sev) &&
      (!S.fs.conf || f.conf === S.fs.conf) &&
      (!inv || f.stack.some(s => inv.has(s[0]))),
  ).sort((a, b) => SEVERITIES.indexOf(severityOf(b).s) - SEVERITIES.indexOf(severityOf(a).s) || b.isNew - a.isNew);
}

/** Draw the whole tab, details included. */
export function drawFindings() {
  if (!S.diff && S.tab === 'new') S.tab = 'open';
  const list = shownFindings();
  $('guess').hidden = !SAMPLE;
  drawTally();
  drawFilters();
  $('list').innerHTML = list.length ? groupedRows(list) : `<p class="empty">${whyEmpty()}</p>`;
  drawDetail();
}

/** Draw the counts at the top. */
function drawTally() {
  const open = F.filter(isOpen),
    count = severity => open.filter(f => severityOf(f).s === severity).length;
  $('tally').innerHTML =
    `<div class="c"><b>${count('high')}</b>high</div><div class="w"><b>${count('med')}</b>medium</div>` +
    (S.diff ? `<div class="n"><b>${open.filter(f => f.isNew).length}</b>new on branch</div>` : '') +
    `<div><b>${LOOPS}</b>loop${LOOPS === 1 ? '' : 's'} checked</div>`;
}

/** Draw the tabs and the filters. */
function drawFilters() {
  const tab = ([id, name]) => {
    const n = F.filter(f => inTab(f, id)).length;
    if ((id === 'new' && !S.diff) || (id === 'fixed' && !n)) return '';
    return `<button role="tab" aria-selected="${S.tab === id}" data-tab="${id}">${name} (${n})</button>`;
  };
  const chip = (field, value, name) =>
    `<button class="chip" data-fk="${field}" data-fv="${value}" aria-pressed="${S.fs[field] === value}">${name}</button>`;
  $('ftabs').innerHTML = TABS.map(tab).join('');
  $('chips').innerHTML =
    chip('sev', 'high', 'High') +
    chip('sev', 'med', 'Medium') +
    chip('conf', 'low', 'Low confidence') +
    `<button class="chip" data-inview aria-pressed="${S.fs.inview}">In this view</button>` +
    `<button class="chip" data-group aria-pressed="false">Group: ${S.group === 'rule' ? 'by rule' : 'by place'}</button>`;
}

/**
 * Say why the list is empty.
 *
 * Returns
 * -------
 * string
 *     A sentence.
 */
function whyEmpty() {
  const hidden = F.filter(f => inTab(f, S.tab)).length;
  if (hidden) return `No findings match these filters. ${hidden} hidden; clear a filter to see them.`;
  if (S.tab === 'new') return 'Nothing new on this branch.';
  if (S.tab === 'dis')
    return 'Nothing dismissed yet. Dismiss a finding with a reason and it stays dismissed after rebuilds.';
  return `No findings here. ${Object.keys(RULES).length} rules ran over ${LOOPS} loops.`;
}

/**
 * Write the list, by place or by rule.
 *
 * Parameters
 * ----------
 * list : Array<Object>
 *     The findings.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function groupedRows(list) {
  const groupOf = f =>
    S.group === 'rule' ? `${f.rule} · ${RULES[f.rule].t}` : G[f.stack[Math.min(1, f.stack.length - 1)][0]].title;
  const groups = {};
  list.forEach(f => (groups[groupOf(f)] ??= []).push(f));
  return Object.entries(groups)
    .map(
      ([name, rows]) =>
        `<p class="grp">${esc(name)} (${rows.length})</p><ul class="list">${rows.map(findingRow).join('')}</ul>`,
    )
    .join('');
}

/** The class and word of the label for each status but open. */
const PILLS = { baselined: ['base', 'baselined'], dismissed: ['dis', 'dismissed'], fixed: ['fixed', 'fixed'] };

/**
 * Write one finding.
 *
 * Parameters
 * ----------
 * f : Object
 *     The finding.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function findingRow(f) {
  const { s: severity, unc } = severityOf(f),
    now = status(f),
    pill = S.diff && f.isNew && now === 'open' ? ['new', 'new'] : PILLS[now];
  return (
    `<li><button class="find ${now === 'fixed' ? 'fixed' : ''}" data-f="${f.id}" aria-pressed="${f.id === S.sel}">` +
    `${severityIcon(severity)}<span>${esc(f.title)}<span class="sr">, ${SEVERITY_NAMES[severity]}</span></span>` +
    (pill ? `<span class="pill ${pill[0]}">${pill[1]}</span>` : '<span></span>') +
    `<small>${esc(f.file)} · ${f.rule}${unc ? ' · unconfirmed' : ''}</small></button></li>`
  );
}
