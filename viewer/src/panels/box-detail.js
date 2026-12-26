/** What the Findings tab says about a box, below its name. */

import { esc } from '../core/dom.js';
import { formatMs, formatRate } from '../core/format.js';
import {
  DBQ,
  DB_SOURCE,
  F,
  G,
  LOGS,
  MEASURED,
  PLAY,
  PLAYFOR,
  QCHIP,
  RT,
  SAMPLE,
  SMFN,
  SMSYS,
  SMW,
  TABLES,
  TRACES,
} from '../data/index.js';
import { isOpen } from '../model/findings.js';
import { spark, waterfall } from './runtime.js';

/**
 * Write a small heading.
 *
 * Parameters
 * ----------
 * text : string
 *     The heading.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
const heading = text => `<p style="margin:10px 0 4px;font-weight:600">${text}</p>`;

/**
 * Write everything known about a box.
 *
 * Parameters
 * ----------
 * gid : string
 *     Id of its picture.
 * n : Object
 *     The box.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
export function boxFacts(gid, n) {
  const gr = G[gid];
  return [
    stateNotes(n),
    candidateScore(gr, n),
    candidateUses(n),
    platformFacts(gr, n),
    flagTable(gr),
    functionMachines(gid),
    boxMachines(gid, n),
    gr.lens === 'state' ? stateWriters(gid, n) : '',
    gr.lens === 'data' ? tableFacts(n) : queryLink(gid, n),
    runtimeCard(gid, n),
  ].join('');
}

/** What the special kinds of state are. */
const STATE_NOTES = {
  terminal: 'Terminal state (double border): no code moves it on from here.',
  dead: 'Dead state (dashed grey): declared but never written (WH035).',
  unknown:
    'Unknown state (red dashed): written by code but not in the declared set (WH034), or an impossible flag combination (WH031).',
  possible: 'Possible machine (score 3 to 4): drawn faint, never reported as a finding on its own.',
};

/**
 * Explain how a state is drawn.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box.
 *
 * Returns
 * -------
 * string
 *     HTML. Nothing for an ordinary one.
 */
function stateNotes(n) {
  return Object.keys(STATE_NOTES)
    .filter(flag => n[flag])
    .map(flag => `<p class="note">${STATE_NOTES[flag]}</p>`)
    .join('');
}

/**
 * Say how sure the engine is that this is a state machine.
 *
 * Parameters
 * ----------
 * gr : Object
 *     The picture.
 * n : Object
 *     The box.
 *
 * Returns
 * -------
 * string
 *     HTML. Nothing outside the States view.
 */
function candidateScore(gr, n) {
  const sg = gr.lens === 'state' ? gr : gr.lens === 'index' ? (n.cand ?? G[n.child]) : null;
  if (sg?.vendor)
    return `<div class="smbox"><b>◆ Kept by ${esc(sg.vendor.name)}</b><span class="meta">${esc(sg.vendor.name)} changes this state, not your code. The states and moves are from ${esc(sg.vendor.told)}.</span></div>`;
  if (!sg?.score) return '';
  return `<div class="smbox"><b>◆ Candidate score ${sg.score} · ${sg.score >= 5 ? 'machine' : 'possible'}</b><span class="meta">${esc(sg.scoreWhy || '')}</span><span class="meta">5 or more is a machine; 3 to 4 is drawn faint as possible.</span></div>`;
}

/** How many places a list shows before the rest is folded. */
const FIRST_USES = 12;

/**
 * List the names of a value that acts as a state, and the code that sets it or compares it.
 *
 * Parameters
 * ----------
 * n : Object
 *     The box on the list of state machines.
 *
 * Returns
 * -------
 * string
 *     HTML. Nothing for a box without them.
 */
function candidateUses(n) {
  if (!n.cand) return '';
  const { at, states, uses, vendor } = n.cand,
    file = at?.replace(/:\d+$/, '');
  const row = u => {
    // In the file named above, the line is enough.
    const label = esc(file && u.at.startsWith(`${file}:`) ? `line ${u.at.slice(file.length + 1)}` : u.at),
      place = u.go ? `<button class="cite" data-go="${esc(u.go)}" title="${esc(u.at)}">${label}</button>` : `<code>${label}</code>`;
    return `<li>${place} <span class="meta">${esc(u.state ?? 'another value')}</span></li>`;
  };
  return (
    (at ? `<p class="meta">Made at ${esc(at)}</p>` : '') +
    (states.length > 1 ? heading(`Names (${states.length})`) + `<p>${states.map(s => `<code>${esc(s)}</code>`).join(' ')}</p>` : '') +
    placeList('Set in', uses.filter(u => u.sets).map(row)) +
    placeList(vendor ? 'Asked for in' : 'Compared in', uses.filter(u => !u.sets).map(row))
  );
}

/**
 * Write a row for each fact about something.
 *
 * Parameters
 * ----------
 * rows : Array<Array<string>>
 *     What each is about, what it says, and where that is written or nothing.
 *
 * Returns
 * -------
 * string
 *     HTML. Rows that say nothing are left out.
 */
const factRows = rows =>
  `<dl class="facts">${rows
    .filter(([, says]) => says)
    .map(([about, says, at]) => `<dt>${esc(about)}</dt><dd>${esc(says)}${at ? ` <code>${esc(at)}</code>` : ''}</dd>`)
    .join('')}</dl>`;

/**
 * Say what the files tell about a part of the platform.
 *
 * Parameters
 * ----------
 * gr : Object
 *     The picture.
 * n : Object
 *     The box.
 *
 * Returns
 * -------
 * string
 *     HTML. Nothing on other pictures. Of settings and secrets it has only the names.
 */
function platformFacts(gr, n) {
  const { res } = n;
  if (!res) return '';
  const labels = ids => [...new Set(ids)].map(id => gr.nodes.find(m => m.id === id).label).join(', ');
  const rows = [
    ['Called', res.name],
    ['What it is', res.about],
    ...res.says.map(fact => [fact.about, fact.says, fact.at]),
    ['Copies', res.copies],
    ['Used by', labels(gr.edges.filter(e => e.t === n.id).map(e => e.f))],
    ['Uses', labels(gr.edges.filter(e => e.f === n.id).map(e => e.t))],
    ['Read by', res.read_by?.join(', ')],
    ['Runs the app', n.runs && `${G.system.nodes.find(app => app.id === n.runs).label}, since ${res.why}`],
    [res.made === false ? 'Looked up in' : 'Written in', res.at],
  ];
  const unread = res.unread && `<p class="note">It runs <code>${esc(res.unread)}</code>, since ${esc(res.why)}. That isn't on this map: Whorl found no code it can read in it.</p>`;
  const unmatched = res.unmatched ? '<p class="note">No app on this map is known to run here.</p>' : '';
  return factRows(rows) + (unread || unmatched) + (res.programs ?? []).map(programFacts).join('') + placeList('Stands for', (res.all ?? []).map(one => `<li>${esc(one.name)} <code>${esc(one.at)}</code></li>`));
}

/**
 * Describe a program that is started on a part of the platform.
 *
 * Parameters
 * ----------
 * program : Object
 *     An entry of `programs`.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function programFacts({ name, image, ports, settings, secrets }) {
  const names = (title, list) => placeList(title, (list ?? []).map(one => `<li><code>${esc(one)}</code></li>`));
  return heading(esc(name || 'Program')) + factRows([['Image', image], ['Listens on', ports?.join(', ')]]) + names('Settings', settings) + names('Settings from a secret', secrets);
}

/**
 * Write a list of places in the code, with the end of a long one folded.
 *
 * Parameters
 * ----------
 * title : string
 *     What the places have in common.
 * items : Array<string>
 *     HTML of each place.
 *
 * Returns
 * -------
 * string
 *     HTML. Nothing for an empty list.
 */
function placeList(title, items) {
  if (!items.length) return '';
  const rest = items.slice(FIRST_USES);
  const more = rest.length ? `<details><summary>${rest.length} more</summary><ul class="why">${rest.join('')}</ul></details>` : '';
  return `${heading(`${title} (${items.length})`)}<ul class="why">${items.slice(0, FIRST_USES).join('')}</ul>${more}`;
}

/**
 * List which combinations of a machine's flags can happen.
 *
 * Parameters
 * ----------
 * gr : Object
 *     The picture.
 *
 * Returns
 * -------
 * string
 *     HTML. Nothing for a machine that isn't made of flags.
 */
function flagTable(gr) {
  if (!gr.flags || gr.lens !== 'state') return '';
  return `<p style="margin:10px 0 4px;font-weight:600">Flag combinations (${gr.flags.rows.length})</p><table class="fgrid"><tr>${gr.flags.names.map(x => `<th>${esc(x)}</th>`).join('')}<th>state</th></tr>${gr.flags.rows.map(r => `<tr class="${/impossible/.test(r[3]) ? (/WH031/.test(r[3]) ? 'bad' : 'imp') : /unnamed/.test(r[3]) ? 'unn' : ''}">${r.map(c => `<td>${esc(c)}</td>`).join('')}</tr>`).join('')}</table>`;
}

/**
 * Say which state machines the function on this picture changes.
 *
 * Parameters
 * ----------
 * gid : string
 *     Id of the picture.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function functionMachines(gid) {
  return (SMFN[gid] ?? [])
    .map(
      c =>
        `<div class="smbox"><b>◆ ${esc(G[c[0]].title)}</b><span class="meta">${esc(c[1])}</span><button class="go2" data-sm="${c[0]}">Open the state machine</button></div>`,
    )
    .join('');
}

/**
 * Say which state a box writes, and which machines a service owns.
 *
 * Parameters
 * ----------
 * gid : string
 *     Id of the picture.
 * n : Object
 *     The box.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function boxMachines(gid, n) {
  const w = SMW[`${gid}#${n.id}`],
    owns = gid === 'system' && SMSYS[n.id];
  const writes = w
    ? `<div class="smbox"><b>◆ Writes ${esc(G[w[0]].title)} → ${esc(w[1])}</b><span class="meta">${esc(w[2])}</span><button class="go2" data-sm="${w[0]}|${w[1]}">Open the state machine</button></div>`
    : '';
  return (
    writes +
    (owns
      ? `<div class="smbox"><b>◆ Owns ${owns.map(m => esc(G[m].title)).join(', ')}</b>${owns.map(m => `<button class="go2" data-sm="${m}">${esc(G[m].title)}</button>`).join('')}</div>`
      : '')
  );
}

/**
 * List the code that sets a state.
 *
 * Parameters
 * ----------
 * gid : string
 *     Id of the machine's picture.
 * n : Object
 *     The state.
 *
 * Returns
 * -------
 * string
 *     HTML. Nothing for a state that another company changes.
 */
function stateWriters(gid, n) {
  if (G[gid].vendor) return '';
  const writers = Object.entries(SMW).filter(([, [machine, state]]) => machine === gid && state === n.id);
  const row = ([key, [, , at]]) => {
    const [graph, box] = key.split('#'),
      { label } = G[graph].nodes.find(m => m.id === box);
    return `<li><button class="cite" data-go="${graph}:${box}">${esc(label)}</button> <span class="meta">${esc(at)}</span></li>`;
  };
  const list = n.writer ? `<li><code>${esc(n.writer)}</code></li>` : writers.map(row).join('');
  return (
    heading('Written by') +
    (list
      ? `<ul class="why">${list}</ul>`
      : '<p class="note">No code writes this state directly. It may be set by SQL or another service.</p>')
  );
}

/**
 * Describe a table: its columns, its indexes and the queries on it.
 *
 * Parameters
 * ----------
 * n : Object
 *     The box on the data map.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function tableFacts(n) {
  const T = TABLES[n.id],
    queries = Object.entries(DBQ).filter(([key]) => key.endsWith(`>${n.id}`) || key.startsWith(`${n.id}>`));
  const link = n.go ? `<div class="acts"><button class="go" data-go="${esc(n.go)}">Show in the flow</button></div>` : '';
  if (!T && !queries.length) return link;
  const part = (title, items) => (items?.length ? `${heading(title)}<p class="meta">${items.map(esc).join(' · ')}</p>` : '');
  const shape = T
    ? `${T.stored ? `<p class="meta">Called <code>${esc(T.stored)}</code> in the database</p>` : ''}${part('Columns', T.cols)}${part('Indexes', T.idx)}${T.note ? `<p class="note">${esc(T.note)}</p>` : ''}${T.sm ? `<button class="go2" data-sm="${T.sm}">◆ Open ${esc(G[T.sm].title)}</button>` : ''}`
    : '';
  const asked = queries.length || !T?.uses ? `${heading(`Queries (${queries.length})`)}${DB_SOURCE ? `<p class="meta">${esc(DB_SOURCE)}</p>` : ''}${queries.map(([, q]) => queryCard(q)).join('')}` : '';
  return link + shape + asked + (T?.uses ? tableUses(T.uses) : '');
}

/**
 * List the code that changes a table or reads it.
 *
 * Parameters
 * ----------
 * uses : Array<Object>
 *     The places, as `TABLES` has them.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function tableUses(uses) {
  const row = u => {
    const at = esc(u.at.replace(/^.*\//, ''));
    const place = u.go ? `<button class="cite" data-go="${esc(u.go)}" title="${esc(u.at)}">${at}</button>` : `<code title="${esc(u.at)}">${at}</code>`;
    return `<li>${place} <span class="meta">${esc(u.does)}</span></li>`;
  };
  if (!uses.length) return '<p class="note">No query for it was found in the code. It may be used through another table, or by another app.</p>';
  return placeList('Changed in', uses.filter(u => u.writes).map(row)) + placeList('Read in', uses.filter(u => !u.writes).map(row));
}

/**
 * Describe a query.
 *
 * Parameters
 * ----------
 * q : Object
 *     An entry of `DBQ`.
 *
 * Returns
 * -------
 * string
 *     HTML.
 */
function queryCard(q) {
  const f = q.issue && F.find(x => x.id === q.issue),
    times = [['p95', q.p95], ['on average', q.mean], ['at most', q.slowest]].filter(([, ms]) => ms !== undefined),
    facts = [q.calls, ...times.map(([word, ms]) => (word === 'p95' ? `p95 ${formatMs(ms)}` : `${formatMs(ms)} ${word}`)), q.plan].filter(Boolean);
  return `<div class="qbox${f && isOpen(f) ? ' bad' : ''}"><pre class="sql">${esc(q.sql)}</pre><p class="meta">${facts.map(esc).join(' · ')}</p>${q.logic ? `<p class="note" style="margin:4px 0">${esc(q.logic)}</p>` : ''}${q.go ? `<button class="cite" data-go="${esc(q.go)}">Show in the code</button> ` : ''}${f ? `<button class="cite" data-f="${f.id}">${esc(f.rule)} ${esc(f.title)}</button> ` : ''}${q.sm ? `<button class="cite" data-sm="${q.sm[0]}|${q.sm[1]}">◆ ${esc(G[q.sm[0]].title)} → ${esc(q.sm[1])}</button>` : ''}</div>`;
}

/**
 * Say which query a box makes, with a way to the data map.
 *
 * Parameters
 * ----------
 * gid : string
 *     Id of the picture.
 * n : Object
 *     The box.
 *
 * Returns
 * -------
 * string
 *     HTML. Nothing for a box that makes none.
 */
function queryLink(gid, n) {
  const q = QCHIP[`${gid}#${n.id}`];
  if (!q) return '';
  return `<div class="qbox${q[1] === 'crit' ? ' bad' : ''}"><b>⛁ ${esc(q[0])}</b> <button class="cite" ${q[2] ? `data-go="${esc(q[2])}"` : 'data-mode="data"'}>open the data map</button></div>`;
}

/**
 * Say what production has measured for a box.
 *
 * Parameters
 * ----------
 * gid : string
 *     Id of the picture.
 * n : Object
 *     The box.
 *
 * Returns
 * -------
 * string
 *     HTML. Nothing for a box with no data.
 */
function runtimeCard(gid, n) {
  const k = `${gid}#${n.id}`,
    r = RT[k];
  if (!r) return '';
  const over = r.budget && r.p95 > r.budget,
    slowest = TRACES.find(t => (r.trace ? t.flow === r.trace : t.spans.some(s => s[4] === k))),
    play = SAMPLE ? PLAYFOR(gid) : PLAY[slowest?.flow] && slowest.flow;
  return `<div class="rtcard"><div class="lab"><b>Runtime</b><span class="pill base">${esc(MEASURED)}</span></div>
  <div class="stats"><div class="${over ? 'bad' : ''}"><b>${formatMs(r.p95)}</b>p95${r.budget ? ` · budget ${formatMs(r.budget)}` : ''}</div><div><b>${formatRate(r.rps) || '–'}</b>calls</div><div class="${r.err > 2 ? 'bad' : ''}"><b>${r.err}%</b>errors</div></div>${SAMPLE ? spark(n.id.length * 7 + ((r.p95 | 0) % 13), over) : ''}
  ${r.over ? `<p class="note" style="margin:4px 0">Over budget: <button class="cite" data-go="${esc(r.over.flow)}:entry">${esc(G[r.over.flow].title)}</button>, p95 ${formatMs(r.over.p95)} · budget ${formatMs(r.over.budget)}</p>` : ''}
  ${r.note ? `<p class="note" style="margin:4px 0">${esc(r.note)}</p>` : ''}${(LOGS[k] || []).length ? `<p style="margin:8px 0 2px;font-weight:600;font-size:13.5px">Top log patterns</p><ul class="logs">${LOGS[k].map(l => `<li><span class="lv ${l[0]}">${l[0]}</span> <code>${esc(l[2])}</code> <span class="meta">×${l[1].toLocaleString('en-US')}</span></li>`).join('')}</ul>` : ''}
  ${slowest ? `<details class="wfd2"><summary>Slowest trace through this box</summary>${waterfall(slowest, k)}</details>` : ''}
  <div class="acts">${play ? `<button class="go2" data-play="${esc(play)}">▶ Play through</button>` : ''}${SAMPLE ? '<button class="go2" data-copy="ddq">Copy Datadog query</button>' : ''}</div></div>`;
}
