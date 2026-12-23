import { esc } from '../core/dom.js';
import { formatMs, formatRate } from '../core/format.js';
import { S } from '../core/state.js';
import { DBQ, F, G, LOGS, PLAYFOR, QCHIP, RT, SMFN, SMSYS, SMW, TABLES, TRACE } from '../data/index.js';
import { isOpen } from '../model/findings.js';
import { spark, waterfall } from './runtime.js';

const heading = text => `<p style="margin:10px 0 4px;font-weight:600">${text}</p>`;

export function boxFacts(gid, n) {
  const gr = G[gid];
  return [
    stateNotes(n),
    candidateScore(gr, n),
    flagTable(gr),
    functionMachines(gid),
    boxMachines(gid, n),
    gr.lens === 'state' ? stateWriters(gid, n) : '',
    gr.lens === 'data' ? tableFacts(n) : queryLink(gid, n),
    runtimeCard(gid, n),
  ].join('');
}

const STATE_NOTES = {
  terminal: 'Terminal state (double border): nothing should move an order out of it.',
  dead: 'Dead state (dashed grey): declared but never written (WH035).',
  unknown:
    'Unknown state (red dashed): written by code but not in the declared set (WH034), or an impossible flag combination (WH031).',
  possible: 'Possible machine (score 3 to 4): drawn faint, never reported as a finding on its own.',
};

function stateNotes(n) {
  return Object.keys(STATE_NOTES)
    .filter(flag => n[flag])
    .map(flag => `<p class="note">${STATE_NOTES[flag]}</p>`)
    .join('');
}

function candidateScore(gr, n) {
  const sg = gr.lens === 'state' ? gr : gr.lens === 'index' ? G[n.child] : null;
  if (!sg?.score) return '';
  return `<div class="smbox"><b>◆ Candidate score ${sg.score} · ${sg.score >= 5 ? 'machine' : 'possible'}</b><span class="meta">${esc(sg.scoreWhy || '')}</span><span class="meta">5 or more is a machine; 3 to 4 is drawn faint as possible.</span></div>`;
}

function flagTable(gr) {
  if (!gr.flags || gr.lens !== 'state') return '';
  return `<p style="margin:10px 0 4px;font-weight:600">Flag combinations (${gr.flags.rows.length})</p><table class="fgrid"><tr>${gr.flags.names.map(x => `<th>${esc(x)}</th>`).join('')}<th>state</th></tr>${gr.flags.rows.map(r => `<tr class="${/impossible/.test(r[3]) ? (/WH031/.test(r[3]) ? 'bad' : 'imp') : /unnamed/.test(r[3]) ? 'unn' : ''}">${r.map(c => `<td>${esc(c)}</td>`).join('')}</tr>`).join('')}</table>`;
}

function functionMachines(gid) {
  return (SMFN[gid] ?? [])
    .map(
      c =>
        `<div class="smbox"><b>◆ ${esc(G[c[0]].title)}</b><span class="meta">${esc(c[1])}</span><button class="go2" data-sm="${c[0]}">Open the state machine</button></div>`,
    )
    .join('');
}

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

function stateWriters(gid, n) {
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

function tableFacts(n) {
  const T = TABLES[n.id],
    queries = Object.entries(DBQ).filter(([key]) => key.endsWith(`>${n.id}`) || key.startsWith(`${n.id}>`));
  const link = n.go ? `<div class="acts"><button class="go" data-go="${n.go}">Show in the flow</button></div>` : '';
  const shape = T
    ? `<p style="margin:10px 0 2px;font-weight:600">Columns</p><p class="meta">${T.cols.map(esc).join(' · ')}</p><p style="margin:8px 0 2px;font-weight:600">Indexes</p><p class="meta">${T.idx.map(esc).join(' · ')}</p>${T.note ? `<p class="note">${esc(T.note)}</p>` : ''}${T.sm ? `<button class="go2" data-sm="${T.sm}">◆ Open ${esc(G[T.sm].title)}</button>` : ''}`
    : '';
  return `${link}${shape}<p style="margin:12px 0 4px;font-weight:600">Queries (${queries.length})</p>${queries.map(([, q]) => queryCard(q)).join('')}`;
}

function queryCard(q) {
  const f = q.issue && F.find(x => x.id === q.issue);
  return `<div class="qbox${f && isOpen(f) ? ' bad' : ''}"><pre class="sql">${esc(q.sql)}</pre><p class="meta">${esc(q.calls)} · p95 ${formatMs(q.p95)} · ${esc(q.plan)}</p><p class="note" style="margin:4px 0">${esc(q.logic)}</p>${f ? `<button class="cite" data-f="${f.id}">${esc(f.rule)} ${esc(f.title)}</button> ` : ''}${q.sm ? `<button class="cite" data-sm="${q.sm[0]}|${q.sm[1]}">◆ ${esc(G[q.sm[0]].title)} → ${esc(q.sm[1])}</button>` : ''}</div>`;
}

function queryLink(gid, n) {
  const q = QCHIP[`${gid}#${n.id}`];
  if (!q) return '';
  return `<div class="qbox${q[1] === 'crit' ? ' bad' : ''}"><b>⛁ ${esc(q[0])}</b> <button class="cite" data-mode="data">open the data map</button></div>`;
}

function runtimeCard(gid, n) {
  const k = `${gid}#${n.id}`,
    r = RT[k];
  if (!r) return '';
  const over = r.budget && r.p95 > r.budget;
  return `<div class="rtcard"><div class="lab"><b>Runtime</b><span class="pill base">datadog · env:prod · 24 h</span></div>
  <div class="stats"><div class="${over ? 'bad' : ''}"><b>${formatMs(r.p95)}</b>p95${r.budget ? ` · budget ${formatMs(r.budget)}` : ''}</div><div><b>${formatRate(r.rps) || '–'}</b>calls</div><div class="${r.err > 2 ? 'bad' : ''}"><b>${r.err}%</b>errors</div></div>${spark(n.id.length * 7 + ((r.p95 | 0) % 13), over)}
  ${r.note ? `<p class="note" style="margin:4px 0">${esc(r.note)}</p>` : ''}${(LOGS[k] || []).length ? `<p style="margin:8px 0 2px;font-weight:600;font-size:13.5px">Top log patterns</p><ul class="logs">${LOGS[k].map(l => `<li><span class="lv ${l[0]}">${l[0]}</span> <code>${esc(l[2])}</code> <span class="meta">×${l[1].toLocaleString('en-US')}</span></li>`).join('')}</ul>` : ''}
  ${TRACE?.spans.some(s => s[4] === k) ? `<details ${S.wf ? 'open' : ''} class="wfd2"><summary>Slowest trace through this box</summary>${waterfall()}</details>` : ''}
  <div class="acts"><button class="go2" data-play="${PLAYFOR(gid)}">▶ Play through</button><button class="go2" data-copy="ddq">Copy Datadog query</button></div></div>`;
}
