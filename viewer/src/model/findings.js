import { S, STATUS } from '../core/state.js';
import { F, G, MARKS, RULES } from '../data/index.js';
import { graphsUnder, kids, parentsOf } from './graph.js';

export const status = f => STATUS[f.id];

export const visible = f => !(f.branchFixed && !S.diff);

export const isOpen = f => visible(f) && status(f) === 'open';

export const SEVERITIES = ['low', 'med', 'high'];

export const SEVERITY_NAMES = { high: 'High', med: 'Medium', low: 'Low' };

export const SEVERITY_CLASSES = { high: 'crit', med: 'warn', low: 'info' };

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

export const boxesIn = (f, gid) => {
  const e = f.stack.find(s => s[0] === gid);
  return e ? new Set(e[1]) : null;
};

function countOpen(gids) {
  const c = { high: 0, med: 0, low: 0 };
  for (const f of F) if (isOpen(f) && f.stack.some(s => gids.has(s[0]))) c[severityOf(f).s]++;
  return c;
}

export function findingsBeneath(n) {
  const set = new Set();
  for (const c of kids(n)) graphsUnder(c).forEach(x => set.add(x));
  return countOpen(set);
}

export function findingsAt(gid, nid) {
  return F.filter(f => isOpen(f) && boxesIn(f, gid)?.has(nid));
}

/** The finding as text, to paste into Quorum or anywhere else: what is wrong, where, and what was checked. */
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

export function initModel() {
  F.forEach(f => (STATUS[f.id] = f.status));
  for (const [id, gr] of Object.entries(G))
    for (const n of gr.nodes) for (const c of kids(n)) (parentsOf[c] = parentsOf[c] || []).push({ g: id, n: n.id });
}
