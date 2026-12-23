import { esc } from '../core/dom.js';
import { formatMs, formatRate } from '../core/format.js';
import { S } from '../core/state.js';
import { DBQ, F, G, LOGS, PLAYFOR, QCHIP, RT, SMFN, SMSYS, SMW, TABLES, TRACE } from '../data/index.js';
import { isOpen } from '../model/findings.js';
import { spark, waterfall } from './runtime.js';

export function boxFacts(gid, n) {
  const k = gid + '#' + n.id,
    gr = G[gid];
  let h = '';
  const NOTE = {
    terminal: 'Terminal state (double border): nothing should move an order out of it.',
    dead: 'Dead state (dashed grey): declared but never written (WH035).',
    unknown:
      'Unknown state (red dashed): written by code but not in the declared set (WH034), or an impossible flag combination (WH031).',
    possible: 'Possible machine (score 3 to 4): drawn faint, never reported as a finding on its own.',
  };
  Object.keys(NOTE).forEach(x => {
    if (n[x]) h += `<p class="note">${NOTE[x]}</p>`;
  });
  const sg = gr.lens === 'state' ? gr : gr.lens === 'index' && n.child ? G[n.child] : null;
  if (sg && sg.score)
    h += `<div class="smbox"><b>◆ Candidate score ${sg.score} · ${sg.score >= 5 ? 'machine' : 'possible'}</b><span class="meta">${esc(sg.scoreWhy || '')}</span><span class="meta">5 or more is a machine; 3 to 4 is drawn faint as possible.</span></div>`;
  if (gr.flags && gr.lens === 'state')
    h += `<p style="margin:10px 0 4px;font-weight:600">Flag combinations (${gr.flags.rows.length})</p><table class="fgrid"><tr>${gr.flags.names.map(x => `<th>${esc(x)}</th>`).join('')}<th>state</th></tr>${gr.flags.rows.map(r => `<tr class="${/impossible/.test(r[3]) ? (/WH031/.test(r[3]) ? 'bad' : 'imp') : /unnamed/.test(r[3]) ? 'unn' : ''}">${r.map(c => `<td>${esc(c)}</td>`).join('')}</tr>`).join('')}</table>`;
  if (SMFN[gid])
    h += SMFN[gid]
      .map(
        c =>
          `<div class="smbox"><b>◆ ${esc(G[c[0]].title)}</b><span class="meta">${esc(c[1])}</span><button class="go2" data-sm="${c[0]}">Open the state machine</button></div>`,
      )
      .join('');
  const w = SMW[k];
  if (w)
    h += `<div class="smbox"><b>◆ Writes ${esc(G[w[0]].title)} → ${esc(w[1])}</b><span class="meta">${esc(w[2])}</span><button class="go2" data-sm="${w[0]}|${w[1]}">Open the state machine</button></div>`;
  if (gid === 'system' && SMSYS[n.id])
    h += `<div class="smbox"><b>◆ Owns ${SMSYS[n.id].map(m => esc(G[m].title)).join(', ')}</b>${SMSYS[n.id].map(m => `<button class="go2" data-sm="${m}">${esc(G[m].title)}</button>`).join('')}</div>`;
  if (gr.lens === 'state') {
    const by = Object.entries(SMW).filter(([, v]) => v[0] === gid && v[1] === n.id);
    h += `<p style="margin:10px 0 4px;font-weight:600">Written by</p>${n.writer ? `<ul class="why"><li><code>${esc(n.writer)}</code></li></ul>` : by.length ? `<ul class="why">${by.map(([kk, v]) => `<li><button class="cite" data-go="${kk.replace('#', ':')}">${esc(G[kk.split('#')[0]].nodes.find(m => m.id === kk.split('#')[1]).label)}</button> <span class="meta">${esc(v[2])}</span></li>`).join('')}</ul>` : '<p class="note">No code writes this state directly. It may be set by SQL or another service.</p>'}`;
  }
  if (gr.lens === 'data') {
    const qs = Object.entries(DBQ).filter(([kk]) => kk.endsWith('>' + n.id) || kk.startsWith(n.id + '>'));
    if (n.go) h += `<div class="acts"><button class="go" data-go="${n.go}">Show in the flow</button></div>`;
    const T = TABLES[n.id];
    if (T)
      h += `<p style="margin:10px 0 2px;font-weight:600">Columns</p><p class="meta">${T.cols.map(esc).join(' · ')}</p><p style="margin:8px 0 2px;font-weight:600">Indexes</p><p class="meta">${T.idx.map(esc).join(' · ')}</p>${T.note ? `<p class="note">${esc(T.note)}</p>` : ''}${T.sm ? `<button class="go2" data-sm="${T.sm}">◆ Open ${esc(G[T.sm].title)}</button>` : ''}`;
    h +=
      `<p style="margin:12px 0 4px;font-weight:600">Queries (${qs.length})</p>` +
      qs
        .map(([kk, q]) => {
          const f = q.issue && F.find(x => x.id === q.issue);
          return `<div class="qbox${f && isOpen(f) ? ' bad' : ''}"><pre class="sql">${esc(q.sql)}</pre><p class="meta">${esc(q.calls)} · p95 ${formatMs(q.p95)} · ${esc(q.plan)}</p><p class="note" style="margin:4px 0">${esc(q.logic)}</p>${f ? `<button class="cite" data-f="${f.id}">${esc(f.rule)} ${esc(f.title)}</button> ` : ''}${q.sm ? `<button class="cite" data-sm="${q.sm[0]}|${q.sm[1]}">◆ ${esc(G[q.sm[0]].title)} → ${esc(q.sm[1])}</button>` : ''}</div>`;
        })
        .join('');
  }
  const q = QCHIP[k];
  if (q && gr.lens !== 'data')
    h += `<div class="qbox${q[1] === 'crit' ? ' bad' : ''}"><b>⛁ ${esc(q[0])}</b> <button class="cite" data-mode="data">open the data map</button></div>`;
  const r = RT[k];
  if (r) {
    const over = r.budget && r.p95 > r.budget;
    h += `<div class="rtcard"><div class="lab"><b>Runtime</b><span class="pill base">datadog · env:prod · 24 h</span></div>
  <div class="stats"><div class="${over ? 'bad' : ''}"><b>${formatMs(r.p95)}</b>p95${r.budget ? ` · budget ${formatMs(r.budget)}` : ''}</div><div><b>${formatRate(r.rps) || '–'}</b>calls</div><div class="${r.err > 2 ? 'bad' : ''}"><b>${r.err}%</b>errors</div></div>${spark(n.id.length * 7 + ((r.p95 | 0) % 13), over)}
  ${r.note ? `<p class="note" style="margin:4px 0">${esc(r.note)}</p>` : ''}${(LOGS[k] || []).length ? `<p style="margin:8px 0 2px;font-weight:600;font-size:13.5px">Top log patterns</p><ul class="logs">${LOGS[k].map(l => `<li><span class="lv ${l[0]}">${l[0]}</span> <code>${esc(l[2])}</code> <span class="meta">×${l[1].toLocaleString('en-US')}</span></li>`).join('')}</ul>` : ''}
  ${TRACE?.spans.some(s => s[4] === k) ? `<details ${S.wf ? 'open' : ''} class="wfd2"><summary>Slowest trace through this box</summary>${waterfall()}</details>` : ''}
  <div class="acts"><button class="go2" data-play="${PLAYFOR(gid)}">▶ Play through</button><button class="go2" data-copy="ddq">Copy Datadog query</button></div></div>`;
  }
  return h;
}
