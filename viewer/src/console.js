import { $, esc } from './env.js';
import { backSet, reduce, setGraph } from './map.js';
import { SCEN } from './demo/sample.js';
import { S, codeOf, cycles, defaultTrail, g, isOpen, parentsOf, sevOf, witness } from './state.js';
import { F, G, QCHIP, RT, SMW, SAMPLE } from './data/index.js';
import { LN } from './views.js';

/* ================= SESSION CONSOLE (drawer) ================= */
// Only the sample has sessions to replay.
const DT = [
  ['term', 'Terminal'],
  ['agents', 'Agents'],
  ['ctx', 'What Claude sees'],
  ['ci', 'CI and PR'],
  ['plugin', 'Plugin files'],
].filter(([k]) => SAMPLE || k === 'ctx');
let TERM = { k: 'map', n: 99 },
  termT = null;
export function runScen(k) {
  clearTimeout(termT);
  TERM = { k, n: 0 };
  const step = () => {
    TERM.n++;
    drawer();
    if (TERM.n < SCEN[k][1].length) termT = setTimeout(step, reduce ? 0 : 420);
    else if (k === 'edit') {
      setGraph('fn-syncCatalog', { node: 'list' });
    }
  };
  if (reduce) {
    TERM.n = SCEN[k][1].length;
    drawer();
    if (k === 'edit') setGraph('fn-syncCatalog', { node: 'list' });
    return;
  }
  step();
}
function seg(s) {
  if (Array.isArray(s)) return `<span class="${s[0]}">${esc(s[1])}</span>`;
  if (s.go) return `<button data-go="${s.go}">${esc(s.t)}</button>`;
  return `<button data-act="${s.act}">${esc(s.t)}</button>`;
}
function ctxJSON() {
  let gid = S.cur,
    nid = S.selNode;
  const f = F.find(x => x.id === S.sel);
  if (!nid && f) {
    const w = witness(f, S.cur);
    nid = w ? [...w][0] : null;
    if (!nid) {
      gid = f.stack[f.stack.length - 1][0];
      nid = f.stack[f.stack.length - 1][1][0];
    }
  }
  if (!nid) {
    nid = g(gid).nodes[0].id;
  }
  const gr = g(gid),
    n = gr.nodes.find(m => m.id === nid),
    c = codeOf(gid);
  const callers = gr.edges
    .filter(e => e.t === nid)
    .map(e => gr.nodes.find(m => m.id === e.f).label)
    .slice(0, 5);
  const callees = gr.edges
    .filter(e => e.f === nid)
    .map(e => gr.nodes.find(m => m.id === e.t).label)
    .slice(0, 5);
  const loops = cycles(gr)
    .filter(cy => cy.includes(nid))
    .map(cy => ({
      members: cy.length,
      exits: gr.edges.filter(e => cy.includes(e.f) && !cy.includes(e.t)).length,
      bounded: gr.edges.some(e => cy.includes(e.f) && cy.includes(e.t) && e.max),
    }));
  const fs = F.filter(x => isOpen(x) && witness(x, gid)?.has(nid)).map(x => ({
    id: x.id,
    rule: x.rule,
    severity: sevOf(x).s,
    confidence: x.conf,
  }));
  const imp = defaultTrail(gid)
    .slice(0, -1)
    .map(t => G[t].title);
  const res = {
    node: `${gid}#${nid}`,
    label: n.label,
    layer: LN(gr),
    file: c ? c.file : gr.seed || null,
    lines: n.lines || null,
    callers,
    callees,
    loops,
    open_findings: fs,
    impact: { inside: imp, shared_by: (parentsOf[gid] || []).length },
    state_writes: SMW[gid + '#' + nid]
      ? { machine: G[SMW[gid + '#' + nid][0]].title, to: SMW[gid + '#' + nid][1] }
      : undefined,
    runtime: RT[gid + '#' + nid] ? { source: 'datadog · env:prod · 24h', ...RT[gid + '#' + nid] } : undefined,
    queries: QCHIP[gid + '#' + nid] ? [QCHIP[gid + '#' + nid][0]] : undefined,
  };
  const call = {
    tool: 'mcp__plugin_mcp__whorl__context',
    args: { file: c ? c.file : gid, symbol: n.label },
    result: res,
  };
  const s = JSON.stringify(call, null, 2);
  return { s, tok: Math.round(s.length / 4), label: n.label };
}
export const MER = () => {
  const gr = g(S.cur),
    id = s => s.replace(/[^A-Za-z0-9_]/g, '_');
  let m = `flowchart LR\n`;
  gr.nodes.forEach(n => (m += `  ${id(n.id)}["${n.label.replace(/"/g, "'")}"]\n`));
  const back = backSet(gr);
  gr.edges.forEach(e => {
    const a = back.has(e) || ['async', 'emits', 'subscribes', 'effect'].includes(e.k) ? '-.->' : '-->';
    m += `  ${id(e.f)} ${a}${e.l ? `|${e.l.replace(/[|"]/g, ' ')}|` : ''} ${id(e.t)}\n`;
  });
  const bad = new Set();
  F.filter(isOpen).forEach(f => witness(f, S.cur)?.forEach(n => bad.add(n)));
  if (bad.size) m += `  classDef bad stroke:#d81f14,stroke-width:3px\n  class ${[...bad].map(id).join(',')} bad\n`;
  return m;
};
export function drawer() {
  $('dtabs').innerHTML =
    DT.map(([k, l]) => `<button role="tab" aria-selected="${S.dtab === k}" data-dt="${k}">${l}</button>`).join('') +
    `<button class="tog hb sm" data-dt="toggle" aria-label="Close console" title="Close ( \` )">×</button>`;
  if (!DT.some(([k]) => k === S.dtab)) S.dtab = DT[0][0];
  let h = '';
  if (S.dtab === 'term') {
    const sc = SCEN[TERM.k];
    h = `<div class="scen"><span class="note">Simulated Claude Code session:</span>${Object.entries(SCEN)
      .map(([k, v]) => `<button class="chip" data-scen="${k}" aria-pressed="${TERM.k === k}">${v[0]}</button>`)
      .join('')}</div><div class="term" aria-live="polite">${sc[1]
      .slice(0, TERM.n)
      .map(l => `<div class="l">${l.map(seg).join('')}</div>`)
      .join('')}</div>`;
  } else if (S.dtab === 'agents') {
    const rows = [
      ['10:02:11', 'script lm', 'rules run (graph_rev 41)', '13 hits written to rule_hits', 'ok'],
      ['10:02:12', 'main session', 'claim_task triage ×13 → Auditor', 'queued', 'ok'],
      [
        '10:02:12',
        'label-clusters · haiku · forked skill',
        'post_label ×7 (flow names)',
        'verified: ids exist in rev 41',
        'ok',
      ],
      ['10:02:15', 'Auditor · opus', 'excerpt lp-charge (L84–99)', '312 tokens', 'ok'],
      ['10:02:19', 'Auditor · opus', 'post_triage wh-7f3a', 'verified: 3 citations resolve', 'ok'],
      ['10:02:24', 'Auditor · opus', 'post_triage wh-0d19 (likely FP note)', 'verified', 'ok'],
      ['10:02:31', 'Auditor · opus', 'post_triage wh-3f90', 'rejected: quoted code does not match excerpt L7', 'bad'],
      ['10:02:33', 'Auditor · opus', 'post_triage wh-3f90 (retry)', 'verified', 'ok'],
      ['10:02:40', 'SubagentStop hook', 'whorl verify --agent auditor', 'pass: 0 uncited claims', 'ok'],
      ['10:05:02', 'Fixer · opus · worktree', 'post_fix wh-7f3a attempt 1', 'whorl verify: WH020 still fires', 'bad'],
      ['10:05:40', 'Fixer · opus · worktree', 'post_fix wh-7f3a attempt 2', 'receipt written', 'ok'],
    ];
    h = `<div class="two"><div class="box"><h3>Who did what</h3><p class="note">Agents never call each other. They read and write the blackboard (.whorl/graph.db) through whorl serve. Script tables are read-only to them; every write is checked against the graph.</p><div class="scroll"><table><thead><tr><th>Time</th><th>Actor</th><th>MCP call</th><th>Result</th></tr></thead><tbody>${rows.map(r => `<tr><td>${r[0]}</td><td>${esc(r[1])}</td><td><code>${esc(r[2])}</code></td><td class="${r[4]}">${esc(r[3])}</td></tr>`).join('')}</tbody></table></div></div>
  <div class="box"><h3>Lanes</h3><table><tbody><tr><td><b>Scripts</b> (lm)</td><td>scan, parse, graph, rules, verify</td><td>0 tokens</td></tr><tr><td><b>Auditor</b> agent · opus, effort high</td><td>13 triaged, 1 write rejected then fixed</td><td>~19k tokens</td></tr><tr><td><b>Fixer</b> agent · opus, worktree</td><td>2 attempts, 1 receipt</td><td>~11k tokens</td></tr><tr><td><b>label-clusters</b> skill · haiku, forked</td><td>7 flow names</td><td>~2k tokens</td></tr><tr><td><b>Main session</b></td><td>front door, explore skill</td><td>your model</td></tr></tbody></table><p class="note">Token counts are illustrative.</p></div></div>`;
  } else if (S.dtab === 'ctx') {
    const c = ctxJSON();
    h = `<div class="two"><div class="box"><h3>whorl_context for “${esc(c.label)}”</h3><p class="note">The one MCP call Claude makes before editing this code. About ${c.tok} tokens. It follows your selection on the map.</p><pre>${esc(c.s)}</pre></div><div class="box"><h3>Other tools on whorl serve</h3><table><tbody><tr><td><code>query</code>, <code>path</code></td><td>slices of the graph, path from System to a line</td></tr><tr><td><code>callers</code>, <code>impact</code></td><td>who reaches this node; flows and systems above it</td></tr><tr><td><code>findings</code>, <code>excerpt</code></td><td>open hits; exact source lines for a node</td></tr><tr><td><code>post_label</code>, <code>post_triage</code>, <code>post_fix</code>, <code>claim_task</code></td><td>agent writes, rejected unless schema-valid and every cited id exists</td></tr></tbody></table></div></div>`;
  } else if (S.dtab === 'ci') {
    const mer = `flowchart LR\n  web[Web app] -->|retry ×3| entry[POST /checkout]\n  entry --> charge[chargeCard]\n  charge -->|throws| err{Stripe error?}\n  err -.->|retry, no cap| charge\n  charge -->|SDK ×3| stripe[(Stripe)]\n  class charge,err bad`;
    h = `<div class="two"><div class="box"><h3>whorl ci (no model calls)</h3><pre class="term" style="min-height:0">$ whorl ci --base main --fail-on high
whorl ci · main...feature/retry-payments
  new     3  (2 high, 1 medium)
  fixed   1  WH007 charge.ts:93
  same    8  · baselined 1 · dismissed 1
  NEW HIGH WH012a payments/charge.ts:88  retry, no cap
  NEW HIGH WH020  web/api.ts:5 → charge.ts:88  3 × ∞ × 3
  NEW MED  WH016  payments/charge.ts:96  no jitter, no timeout
wrote whorl.sarif (13 results, 3 new)
<span class="r">exit 1</span>  (new findings at or above high)</pre>
  <h3 style="margin-top:10px">.github/workflows/whorl.yml</h3><pre>jobs:
  facts:                      # deterministic gate, no API key
    permissions: { security-events: write }
    steps:
      - run: python lm.py ci --base origin/main --fail-on high --sarif whorl.sarif
      - uses: github/codeql-action/upload-sarif@v4
        with: { sarif_file: whorl.sarif, category: whorl }
  explain:                    # optional: Auditor explains only new findings
    needs: facts
    steps:
      - uses: anthropics/claude-code-action@v1
        with:
          plugins: whorl@acme-tools
          prompt: /whorl:review-pr</pre><p class="note">Workflow shape from the research; versions and input names to confirm before building.</p></div>
  <div class="box"><h3>Sticky PR comment</h3><p><b>whorl</b> · main…feature/retry-payments</p><table><tbody><tr><td><span class="pill new">3 new</span></td><td>WH012a retry, no cap · WH020 stacked retries · WH016 no jitter</td></tr><tr><td><span class="pill fixed">1 fixed</span></td><td>WH007 swallowed error</td></tr><tr><td>8 unchanged</td><td>1 baselined, 1 dismissed</td></tr></tbody></table><p class="note">Blast radius: POST /checkout · API gateway · Payment service · Web app</p><pre>${esc('```mermaid\n' + mer + '\n```')}</pre><div class="acts"><button class="go2" data-copy="pr">Copy Mermaid</button></div><p class="note">GitHub renders the mermaid block as a diagram. The full map is attached as a single HTML file.</p></div></div>`;
    S._pr = mer;
  } else {
    h = `<div class="two"><div class="box"><h3>Plugin layout</h3><pre>whorl/
├── .claude-plugin/plugin.json   name, version, userConfig
├── .mcp.json                    whorl serve (graph over MCP)
├── agents/
│   ├── auditor.md               opus · effort high · whorl tools + Read
│   └── fixer.md                 opus · isolation: worktree
├── skills/
│   ├── map/ audit/ fix/ open/ baseline/ review-pr/   you run these
│   ├── ingest/                  you run: Datadog / OTel / Postgres → runtime tables
│   ├── explore/                 Claude runs: how to query the graph
│   └── label-clusters/          context: fork · haiku
├── hooks/hooks.json
├── scripts/lm.py + lm/          scan parse graph rules verify ci sarif serve ingest
│   ├── ingest/datadog.py otlp.py pg.py   map spans and queries to boxes
│   ├── rules/WH0xx.yml + fixtures/   ast-grep, must-fire + must-not-fire
│   └── schema/*.schema.json
├── viewer/index.html            this page
└── evals/</pre></div>
  <div class="box"><h3>hooks/hooks.json</h3><pre>{"hooks":{
 "SessionStart":[{"hooks":[{"type":"command",
   "command":"\\"\${CLAUDE_PLUGIN_ROOT}\\"/scripts/whorl status --brief"}]}],
 "PostToolUse":[{"matcher":"Write|Edit","hooks":[{"type":"command",
   "command":"… whorl check --delta --hook"}]}],
 "Stop":[{"hooks":[{"type":"command","command":"… whorl delta --session"}]}],
 "SubagentStop":[{"hooks":[{"type":"command","command":"… whorl verify --agent"}]}]}}</pre>
  <h3 style="margin-top:10px">Settings</h3><table><thead><tr><th>You (userConfig)</th><th>Repo (.whorl/config.toml, committed)</th></tr></thead><tbody><tr><td>open viewer: ask</td><td>fail_on = "high"</td></tr><tr><td>auto refresh: on</td><td>rules.WH011.percentile = 95</td></tr><tr><td>agent depth: full</td><td>entrypoints = ["routes/**", "workers/*"]</td></tr></tbody></table>
  <p class="note">Commit: config.toml, overrides.json, baseline.json. Ignore: graph.db, graph.json, findings.json, view/. Parse caches live in \${CLAUDE_PLUGIN_DATA}.</p></div></div>`;
  }
  $('dbody').innerHTML = h;
}
