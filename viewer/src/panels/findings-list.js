import { $, esc } from '../core/dom.js';
import { S } from '../core/state.js';
import { F, G, LOOPS, RULES, SAMPLE } from '../data/index.js';
import { severityIcon } from '../map/severity.js';
import { SEVERITIES, SEVERITY_NAMES, isOpen, severityOf, status, visible } from '../model/findings.js';
import { graphsUnder } from '../model/graph.js';
import { drawDetail } from './detail.js';

/* ================= FINDINGS PANEL ================= */
const TABS = [
  ['new', 'New on branch'],
  ['open', 'Open'],
  ['base', 'Baselined'],
  ['dis', 'Dismissed'],
  ['fixed', 'Fixed'],
];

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

export function drawFindings() {
  $('guess').hidden = !SAMPLE;
  const open = F.filter(isOpen),
    hi = open.filter(f => severityOf(f).s === 'high').length,
    md = open.filter(f => severityOf(f).s === 'med').length,
    nw = open.filter(f => f.isNew).length;
  $('tally').innerHTML =
    `<div class="c"><b>${hi}</b>high</div><div class="w"><b>${md}</b>medium</div>${S.diff ? `<div class="n"><b>${nw}</b>new on branch</div>` : ''}<div><b>${LOOPS}</b>loop${LOOPS === 1 ? '' : 's'} checked</div>`;
  if (!S.diff && S.tab === 'new') S.tab = 'open';
  $('ftabs').innerHTML = TABS.filter(t => t[0] !== 'new' || S.diff)
    .map(([k, l]) => {
      const n = F.filter(f => inTab(f, k)).length;
      return k === 'fixed' && !n
        ? ''
        : `<button role="tab" aria-selected="${S.tab === k}" data-tab="${k}">${l} (${n})</button>`;
    })
    .join('');
  const chip = (k, v, l) =>
    `<button class="chip" data-fk="${k}" data-fv="${v}" aria-pressed="${S.fs[k] === v}">${l}</button>`;
  $('chips').innerHTML =
    chip('sev', 'high', 'High') +
    chip('sev', 'med', 'Medium') +
    chip('conf', 'low', 'Low confidence') +
    `<button class="chip" data-inview aria-pressed="${S.fs.inview}">In this view</button><button class="chip" data-group aria-pressed="false">Group: ${S.group === 'rule' ? 'by rule' : 'by place'}</button>`;
  const L = shownFindings();
  let html = '';
  if (!L.length) {
    const hidden = F.filter(f => inTab(f, S.tab)).length - L.length;
    html = `<p class="empty">${hidden ? `No findings match these filters. ${hidden} hidden; clear a filter to see them.` : S.tab === 'new' ? 'Nothing new on this branch.' : S.tab === 'dis' ? 'Nothing dismissed yet. Dismiss a finding with a reason and it stays dismissed after rebuilds.' : 'No findings here. 24 rules ran over 611 loops.'}</p>`;
  } else {
    const key = f =>
      S.group === 'rule' ? `${f.rule} · ${RULES[f.rule].t}` : G[f.stack[Math.min(1, f.stack.length - 1)][0]].title;
    const groups = {};
    L.forEach(f => (groups[key(f)] = groups[key(f)] || []).push(f));
    for (const [k, fs] of Object.entries(groups)) {
      html +=
        `<p class="grp">${esc(k)} (${fs.length})</p><ul class="list">` +
        fs
          .map(f => {
            const sv = severityOf(f),
              st = status(f);
            return `<li><button class="find ${st === 'fixed' ? 'fixed' : ''}" data-f="${f.id}" aria-pressed="${f.id === S.sel}">${severityIcon(sv.s)}<span>${esc(f.title)}<span class="sr">, ${SEVERITY_NAMES[sv.s]}</span></span>${S.diff && f.isNew && st === 'open' ? '<span class="pill new">new</span>' : st === 'baselined' ? '<span class="pill base">baselined</span>' : st === 'dismissed' ? '<span class="pill dis">dismissed</span>' : st === 'fixed' ? '<span class="pill fixed">fixed</span>' : '<span></span>'}<small>${esc(f.file)} · ${f.rule}${sv.unc ? ' · unconfirmed' : ''}</small></button></li>`;
          })
          .join('') +
        '</ul>';
    }
  }
  $('list').innerHTML = html;
  drawDetail();
}
