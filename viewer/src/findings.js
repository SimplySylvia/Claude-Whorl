import { $, esc } from './env.js';
import {
  S,
  SEVS,
  SN,
  U,
  direct,
  g,
  isOpen,
  kids,
  nodeRoll,
  parentsOf,
  sevOf,
  status,
  visible,
  witness,
} from './state.js';
import { F, G, LOOPS, MARKS, RULES, SAMPLE } from './data/index.js';
import { LANG, LANGLOGO, logoOf, logoTag, sevIcon, techOf } from './map.js';
import { excerptFor, hlLine } from './source.js';
import { LN, nodeExtra, rtEv } from './views.js';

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
export function shown() {
  const inv = S.fs.inview ? U(S.cur) : null;
  return F.filter(
    f =>
      inTab(f, S.tab) &&
      (!S.fs.sev || sevOf(f).s === S.fs.sev) &&
      (!S.fs.conf || f.conf === S.fs.conf) &&
      (!inv || f.stack.some(s => inv.has(s[0]))),
  ).sort((a, b) => SEVS.indexOf(sevOf(b).s) - SEVS.indexOf(sevOf(a).s) || b.isNew - a.isNew);
}
export function panel() {
  $('guess').hidden = !SAMPLE;
  const open = F.filter(isOpen),
    hi = open.filter(f => sevOf(f).s === 'high').length,
    md = open.filter(f => sevOf(f).s === 'med').length,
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
  const L = shown();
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
            const sv = sevOf(f),
              st = status(f);
            return `<li><button class="find ${st === 'fixed' ? 'fixed' : ''}" data-f="${f.id}" aria-pressed="${f.id === S.sel}">${sevIcon(sv.s)}<span>${esc(f.title)}<span class="sr">, ${SN[sv.s]}</span></span>${S.diff && f.isNew && st === 'open' ? '<span class="pill new">new</span>' : st === 'baselined' ? '<span class="pill base">baselined</span>' : st === 'dismissed' ? '<span class="pill dis">dismissed</span>' : st === 'fixed' ? '<span class="pill fixed">fixed</span>' : '<span></span>'}<small>${esc(f.file)} · ${f.rule}${sv.unc ? ' · unconfirmed' : ''}</small></button></li>`;
          })
          .join('') +
        '</ul>';
    }
  }
  $('list').innerHTML = html;
  detail();
}
function citeBtn(c) {
  const gr = G[c[0]],
    n = gr.nodes.find(m => m.id === c[1]);
  return `<button class="cite" data-go="${c[0]}:${c[1]}">${esc(c[0])}#${esc(c[1])}</button><span class="sr"> (${esc(n ? n.label : '')})</span>`;
}
export function detail() {
  const f = F.find(x => x.id === S.sel);
  if (f && visible(f) && S.drill) {
    const sv = sevOf(f),
      st = status(f),
      R = RULES[f.rule],
      gr = g(S.cur);
    let h = `<button class="back" data-act="back">‹ All findings</button><div class="dh">${sevIcon(sv.s)}<div style="flex:1"><h2>${esc(f.title)}</h2><p class="meta">${f.rule} · ${esc(f.file)} · id ${f.id}</p></div></div>`;
    h += `<p style="display:flex;flex-wrap:wrap;gap:5px">${S.diff && f.isNew && st === 'open' ? '<span class="pill new">new on this branch</span>' : ''}${st !== 'open' ? `<span class="pill ${st === 'fixed' ? 'fixed' : 'base'}">${st}</span>` : ''}${f.beta ? '<span class="pill base">beta lens</span>' : ''}<span class="pill base" title="${esc(sv.expl)}">${SN[sv.s]}${sv.unc ? ' (unconfirmed)' : ''}</span></p>`;
    h += `<p class="note">Severity: ${esc(sv.expl)}.</p>`;
    h += `<div class="stack" aria-label="This loop at each layer">${f.stack.map(([gid, ns], i) => `${i ? '<span aria-hidden="true">›</span>' : ''}<button data-stack="${gid}" aria-current="${gid === S.cur}"><small>${LN(G[gid])}</small>${esc(G[gid].title)}</button>`).join('')}</div>`;
    if (st === 'dismissed' && f.dismiss)
      h += `<div class="fact"><div class="lab"><b>Dismissed</b> · ${esc(f.dismiss.by)}</div>${esc(f.dismiss.reason)}: ${esc(f.dismiss.note)}</div>`;
    h += `<div class="fact"><div class="lab"><b>Fact</b><span class="pill base">script · deterministic</span><span>whorl rules run · ${f.rule}</span></div>
   <p style="margin:4px 0;font-weight:600;font-size:14px">Why this fired</p><ol class="steps">${f.path.map((p, i) => `<li><button data-step="${i}" aria-pressed="${S.step === i}">${esc(p[2])}</button> <span class="meta">${esc(G[p[0]].title)}</span></li>`).join('')}</ol>
   ${S.ov && MARKS[f.id] ? `<p style="margin:8px 0 0;font-weight:600;font-size:14px">Where in the code</p>${excerptFor(f)}<p class="note" style="margin:4px 0 0">Numbers match the steps above. Wavy: cause. Dotted: consequence. Dashed box: what is not there. Click a mark to light its step.</p>` : ''}
   <p style="margin:8px 0 2px;font-weight:600;font-size:14px">Facts the rule matched</p><ul class="why">${f.why.map(w => `<li>${esc(w)}</li>`).join('')}</ul>
   <details><summary>Why it might be wrong</summary><ul class="why">${R.lim.map(w => `<li>${esc(w)}</li>`).join('')}</ul></details></div>`;
    h += rtEv(f);
    const c = f.claude;
    h += `<div class="claude"><div class="lab"><b>Claude</b><span>${esc(c.who)}</span><span class="pill" style="color:var(--new)">verified: ${c.cites.length} citation${c.cites.length > 1 ? 's' : ''} resolve</span><span>may be wrong</span></div>${c.fp ? `<p><b>Likely false positive?</b> ${esc(c.fp)}</p>` : ''}<p>${esc(c.text)}</p><p class="note">Cites ${c.cites.map(citeBtn).join(', ')}</p></div>`;
    h += `<div class="acts">`;
    h += `<button class="go" data-act="handoff">Copy for Quorum</button>`;
    h += `<button class="go2" data-act="ask">Ask Claude</button>`;
    if (st === 'open' || st === 'baselined') h += `<button class="go2" data-act="dismiss">Dismiss…</button>`;
    if (st === 'dismissed') h += `<button class="go2" data-act="restore">Restore</button>`;
    h += `<button class="go2" data-act="mer">Copy Mermaid</button></div>`;
    if (S.dis === f.id)
      h += `<form class="pop" id="disf"><p style="margin:0 0 4px;font-weight:600">Why dismiss it?</p>${['False positive', 'Intended', 'Test-only code', "Won't fix"].map((r, i) => `<label><input type="radio" name="dr" value="${r}" ${i === 0 ? 'checked' : ''}> ${r}</label>`).join('')}<label for="dn" class="note">Note (the Auditor reads it on later runs)</label><textarea id="dn" placeholder="e.g. handled by the gateway's 10 s timeout"></textarea><div class="acts"><button class="go" type="submit">Dismiss</button><button class="go2" type="button" data-act="discancel">Cancel</button></div></form>`;
    if (S.ask === f.id) {
      const qa = f.qa || [];
      h += `<div class="pop"><p style="margin:0 0 6px;font-weight:600">Ask Claude about this finding</p><div class="chips">${(qa.length ? qa.map(q => q[0]) : ['Is this finding real?', 'What calls this?', 'What breaks if I change it?']).map((q, i) => `<button class="chip" data-q="${i}" aria-pressed="${S.askA === i}">${esc(q)}</button>`).join('')}</div>`;
      if (S.askA != null) {
        const a = qa[S.askA];
        h += a
          ? `<div class="claude" style="margin:6px 0"><div class="lab"><b>Claude</b><span>main session · answers cite the graph</span></div><p>${esc(a[1])}</p><p class="note">Cites ${a[2].map(citeBtn).join(', ')}</p></div>`
          : `<p class="note">In the plugin this goes to your Claude Code session. Copy the prompt below and paste it there.</p>`;
      }
      h += `<button class="go2" data-act="copyask">Copy prompt for Claude Code</button></div>`;
    }
    $('detail').innerHTML = h;
    return;
  }
  if (S.selNode) {
    const gr = g(S.cur),
      n = gr.nodes.find(m => m.id === S.selNode);
    if (n) {
      const d = direct(S.cur, n.id),
        r = kids(n).length ? nodeRoll(n) : null,
        ps = parentsOf[kids(n)[0]] || [];
      $('detail').innerHTML =
        `<h2>${esc(n.label)}</h2><p class="meta">${esc(S.cur)}#${esc(n.id)}${n.sub ? ' · ' + esc(n.sub) : ''}${n.lines ? ' · lines ' + n.lines.join(', ') : ''}${n.mod ? ' · ' + esc(n.mod) : ''}</p>
   <p>${d.length ? `In ${d.length} finding${d.length > 1 ? 's' : ''} at this layer: ` + d.map(x => `<button class="cite" data-f="${x.id}">${esc(x.title)}</button>`).join(', ') + '.' : 'No finding at this layer.'}${r ? ` Beneath it: ${r.high} high, ${r.med} medium.` : ''}</p>
   ${(() => {
     const t = techOf(S.cur, n);
     if (!t) return '';
     const L = LANG[t.l];
     return `<div class="techs"><h3>Tech stack</h3><p class="meta">${LANGLOGO[t.l] ? logoTag(LANGLOGO[t.l]) : `<span class="ldot" style="background:${L[1]}"></span>`}${esc(L[0])} · ${esc(t.rt)}</p><ul class="tlist">${t.s.map(x => `<li>${logoOf(x) ? logoTag(logoOf(x)) : '<span class="lgt none"></span>'}${esc(x)}</li>`).join('')}</ul><p class="note">From the lockfiles and manifests the indexer reads (package.json, go.mod, pyproject.toml) and, for runtime and hosting, from Datadog service tags. <button class="linkb" data-itab="stack">Whole stack, across repos →</button></p></div>`;
   })()}${ps.length > 1 ? `<p class="note">Its flow is shared by ${ps.length} systems.</p>` : ''}${nodeExtra(S.cur, n)}
   <div class="acts">${kids(n).length ? `<button class="go" data-enter="${esc(n.id)}">Open ${esc(G[kids(n)[0]].title)}</button>` : ''}<button class="go2" data-act="ctx">What Claude sees</button></div>`;
      return;
    }
  }
  const gr = g(S.cur),
    here = F.filter(f => isOpen(f) && witness(f, S.cur)),
    below = F.filter(f => isOpen(f) && !witness(f, S.cur) && f.stack.some(s => U(S.cur).has(s[0])));
  $('detail').innerHTML =
    `<h2>${esc(gr.title)}</h2><p>${here.length ? `${here.length} finding${here.length > 1 ? 's' : ''} at this layer.` : 'No findings at this layer.'} ${below.length ? `${below.length} more beneath it: open a box with a red or amber badge.` : ''}</p><p class="note">Pick a finding to light its loop at every layer, or click a box to inspect it. Double-click or keep scrolling to go down a layer; Esc goes up.</p>`;
}
/** The finding as text, to paste into Quorum or anywhere else: what is wrong, where, and what was checked. */
export function handoff(f) {
  const at = m => `${m.f.replace('@main', '')}:${m.span ? m.span.join('-') : m.l}`;
  const marks = (MARKS[f.id] || []).filter(m => m.note);
  return [
    `# ${f.title}`,
    `${f.rule} · ${SN[sevOf(f).s]} · ${f.conf} confidence · ${f.file} · ${f.id}`,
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
