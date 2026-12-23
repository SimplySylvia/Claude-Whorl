// What only the demo has: a fix preview and its before and after, and the invented sessions in the console. None of it is in
// graph.json. It is here so the ported viewer can be compared with v4.28 screen by screen; the new look drops it.

/** Findings the demo's fix preview clears. */
export const FIXED = new Set(['wh-7f3a', 'wh-91c2', 'wh-a40e']);

/* graphs after the Fixer's patch is accepted (fix receipts) */
export const AFTER = {
  'lp-charge': {
    title: 'for attempt 1..3 · charge.ts:88',
    nodes: [
      { id: 'in', label: 'enter', sub: 'from L87', kind: 'exit', x: 0, y: 0, lines: [87] },
      { id: 'head', label: 'for attempt 1..3', sub: 'L88', kind: 'loop', x: 1, y: 0, lines: [88] },
      {
        id: 'try',
        label: 'stripe.charges.create',
        sub: 'timeout 10 s · L90–92',
        x: 1,
        y: 1,
        lines: [90, 91, 92],
        io: 1,
      },
      { id: 'ret', label: 'return charge', sub: 'L90', kind: 'exit', x: 2, y: 1, lines: [90] },
      { id: 'cat', label: 'catch: retryable?', sub: 'L93–95', x: 1, y: 2, lines: [93, 94, 95] },
      { id: 'thr', label: 'throw err', sub: 'not retryable or attempt 3', kind: 'exit', x: 2, y: 2, lines: [94] },
      { id: 'slp', label: 'sleep(backoff(attempt))', sub: 'full jitter · L96', kind: 'wait', x: 0, y: 2, lines: [96] },
    ],
    edges: [
      { f: 'in', t: 'head' },
      { f: 'head', t: 'try' },
      { f: 'try', t: 'ret', l: 'ok' },
      { f: 'try', t: 'cat', l: 'throws' },
      { f: 'cat', t: 'thr', l: 'give up' },
      { f: 'cat', t: 'slp' },
      { f: 'slp', t: 'head', l: 'attempt < 3', k: 'back', max: 3 },
    ],
  },
  code: [
    'export async function chargeCard(order: Order) {',
    '  const key = `charge-${order.id}`;',
    '  const opts = { idempotencyKey: key, timeout: 10_000, maxNetworkRetries: 0 };',
    '  const MAX_ATTEMPTS = 3; // client retries checkout ×3: keeps total ≤ 9',
    '  for (let attempt = 1; ; attempt++) {',
    '    try {',
    '      return await stripe.charges.create(',
    '        { amount: order.total, source: order.token }, opts);',
    '',
    '    } catch (err) {',
    '      if (!isRetryable(err) || attempt >= MAX_ATTEMPTS) throw err;',
    '      log.warn("charge failed", { attempt, err });',
    '      await sleep(backoff(attempt)); // 250 ms · 2^n, full jitter',
    '    }',
    '  }',
    '}',
  ],
};

export const DIFF = [
  [' ', '  const key = `charge-${order.id}`;'],
  ['-', '  // retry until Stripe accepts the charge'],
  ['-', '  let attempt = 0;'],
  ['-', '  while (true) {'],
  ['+', '  const opts = { idempotencyKey: key, timeout: 10_000, maxNetworkRetries: 0 };'],
  ['+', '  const MAX_ATTEMPTS = 3; // client retries checkout ×3: keeps total ≤ 9'],
  ['+', '  for (let attempt = 1; ; attempt++) {'],
  [' ', '    try {'],
  [' ', '      return await stripe.charges.create('],
  ['-', '        { amount: order.total, source: order.token },'],
  ['-', '        { idempotencyKey: key });'],
  ['+', '        { amount: order.total, source: order.token }, opts);'],
  [' ', '    } catch (err) {'],
  ['-', '      attempt++;'],
  ['+', '      if (!isRetryable(err) || attempt >= MAX_ATTEMPTS) throw err;'],
  [' ', '      log.warn("charge failed", { attempt, err });'],
  ['-', '      await sleep(500);'],
  ['+', '      await sleep(backoff(attempt)); // 250 ms · 2^n, full jitter'],
  [' ', '    }'],
];
const C = 'payments/charge.ts';
/* green marks on the patched code, shown after the fix */
export const FIXMARKS = [
  { f: C, l: 88, t: 'for (let attempt = 1; ; attempt++)', k: 'guard', note: 'bounded: exits at MAX_ATTEMPTS' },
  { f: C, l: 86, t: 'timeout: 10_000', k: 'guard', note: 'timeout added' },
  { f: C, l: 86, t: 'maxNetworkRetries: 0', k: 'guard', note: 'one retry layer' },
  {
    f: C,
    l: 94,
    t: 'if (!isRetryable(err) || attempt >= MAX_ATTEMPTS) throw err;',
    k: 'guard',
    note: 'exit for declines and the cap',
  },
  { f: C, l: 96, t: 'backoff(attempt)', k: 'guard', note: 'jittered backoff' },
];
const L = (...segs) => segs;
export const SCEN = {
  map: [
    'First run',
    [
      L(['p', '> /whorl:map']),
      L(['m', '  whorl 0.2.0 · shopfront @ a1b2c3d · TypeScript (412 files, 48k LOC)']),
      L(['', '  [1/5] scan ........ 412 files, 9 ignored (.gitignore)          0.8s']),
      L(['', '  [2/5] parse ....... 412 parsed, 0 cached                        6.1s']),
      L(['', '  [3/5] graph ....... 6 systems · 7 flows · 2,340 fns · 611 loops  4.9s']),
      L(['', '  [4/5] rules ....... 24 rules · 13 hits · 598 loops clean        2.7s']),
      L(['m', '  ── first findings (15 s) ──────────────────────────────']),
      L(
        ['r', '  HIGH '],
        ['', 'WH012a retry, no cap         '],
        { go: 'lp-charge:head', t: 'POST /checkout › chargeCard' },
        ['m', '  payments/charge.ts:88'],
      ),
      L(['r', '  HIGH '], ['', 'WH019  event feedback loop   '], { go: 'f-order:rq', t: 'order.created consumer' }, [
        'm',
        '  consumer.ts:19',
      ]),
      L(['r', '  HIGH '], ['', 'WH018  effect sets its dep   '], { go: 'fn-cartEffect:eff', t: 'CartPage' }, [
        'm',
        '  CartPage.tsx:21',
      ]),
      L(['m', '  … 10 more  (/whorl:audit)']),
      L(['', '  [5/5] label-clusters (haiku, background) … 7 flows named']),
      L(['', '  Map: .whorl/view/index.html   ('], ['c', '/whorl:open'], ['', ')']),
      L(['m', '  Wrote .whorl/.gitignore · tip: /whorl:baseline accepts existing hits']),
    ],
  ],
  ask: [
    'Ask a question',
    [
      L(['p', '> why does checkout retry forever?']),
      L(['c', '● whorl_context(payments/charge.ts, chargeCard)  ⎿ 284 tokens']),
      L(['c', '● findings(node: lp-charge)  ⎿ 3 open']),
      L(
        ['', 'chargeCard retries every Stripe error with no attempt limit (WH012a, '],
        { go: 'lp-charge:cat', t: 'charge.ts:88' },
        [
          '',
          '). A declined card is retried forever, so POST /checkout never replies. Two more layers multiply it: the web client retries ×3 and stripe-node retries ×3 (WH020, ',
        ],
        { go: 'f-token:to', t: 'api.ts:5' },
        ['', ').'],
      ),
      L([
        'm',
        '```mermaid\nflowchart LR\n  entry[POST /checkout] --> charge[chargeCard]\n  charge -->|throws| err{Stripe error?}\n  err -.->|retry, no cap| charge\n  class charge bad\n```',
      ]),
      L(['', 'Open in the map: '], { go: 'lp-charge:head', t: 'view/index.html#lp-charge' }),
    ],
  ],
  edit: [
    'Claude edits code',
    [
      L(['p', '> add retries to the supplier fetch in the catalog sync']),
      L(['c', '● Edit(catalog/sync.ts)  +6 −1']),
      L(['m', '  ⎿ PostToolUse hook · whorl check --delta --files catalog/sync.ts  (0.4 s)']),
      L(['y', '  ⚠ whorl: this edit added WH012a at '], { go: 'fn-syncCatalog:list', t: 'sync.ts:7' }, [
        'y',
        ' (retry has no cap) · new High · id wh-c901',
      ]),
      L(['', 'Claude: That retry loop I just wrote has no limit. Capping it at 5 attempts with jittered backoff.']),
      L(['c', '● Edit(catalog/sync.ts)  +3 −2']),
      L(['m', '  ⎿ PostToolUse hook · no new findings (silent)']),
      L(['m', '  ⎿ Stop hook · session delta: +0 new · 0 resolved']),
    ],
  ],
  fix: [
    'Fix a finding',
    [
      L(['p', '> /whorl:fix wh-7f3a']),
      L(['c', '● Fixer (opus) · worktree whorl-fix-wh-7f3a · branched from HEAD a1b2c3d']),
      L(['c', '● whorl_context(payments/charge.ts, chargeCard)  ⎿ 284 tokens']),
      L(['', '  Attempt 1: cap at 4, jittered backoff, 10 s timeout']),
      L(
        ['m', '  ⎿ whorl verify wh-7f3a: WH012a cleared · WH016 cleared · '],
        ['r', 'WH020 still fires: 3 × 4 × 3 = 36 calls per click'],
      ),
      L(['', '  Attempt 2: cap at 3, SDK retries off inside the loop (one retry layer)']),
      L(
        ['m', '  ⎿ whorl verify wh-7f3a: '],
        ['g', 'target cleared'],
        ['m', ' · side effects: WH016, WH020 cleared · introduced: none'],
      ),
      L(['m', '  ⎿ npm test -- payments: '], ['g', '42 passed']),
      L(['', '  Receipt: .whorl/receipts/wh-7f3a.json']),
      L(['', '  Review: '], { act: 'preview', t: 'open the fix preview in the viewer' }, [
        'm',
        ' · or /whorl:fix --accept wh-7f3a',
      ]),
    ],
  ],
};

SCEN.ingest = [
  'Ingest from Datadog',
  [
    L(['p', '> /whorl:ingest datadog --env prod --since 24h']),
    L(['c', '● search_datadog_entities(service:shopfront-*)  ⎿ 9 services, 1 with no code here: risk-svc']),
    L(['c', '● aggregate_spans(group by service, resource; p95, count, error rate)  ⎿ 31 resources']),
    L(['c', '● get_datadog_trace(a3f9c2e1)  ⎿ 74 spans · slowest POST /checkout today (31.2 s)']),
    L(['c', '● analyze_datadog_logs(service:shopfront-* status:warn|error, patterns)  ⎿ 12 patterns']),
    L(['c', '● get_datadog_database_query_performance + explain_plans + schemas (dbm)  ⎿ 214 signatures, 5 tables']),
    L([
      'm',
      '  whorl ingest: matched 27 of 31 resources to boxes by route and span name · 4 unmatched (listed in .whorl/ingest.log)',
    ]),
    L(['m', '  wrote rt_metrics, rt_edges, log_patterns, db_queries, db_plans to .whorl/graph.db (graph_rev 42)']),
    L(
      ['', '  whorl rules run --runtime: '],
      ['r', '+2 findings'],
      ['', ' (WH025 unindexed filter, WH027 state write without check) · 5 findings now '],
      ['g', 'seen in production'],
    ),
    L(['', '  Open the Runtime view: '], { go: 'system:pay', t: 'Payment service' }, [
      'm',
      '  (press 2 in the viewer)',
    ]),
  ],
];
