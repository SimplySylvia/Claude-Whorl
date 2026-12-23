/**
 * Writes `graph.json` and `findings.json` from the sample data inside the locked v4.28 demo.
 *
 * Notes
 * -----
 * `node fixtures/shopfront/from-demo.mjs` writes both files here. With `--check` it fails if they are out of date.
 *
 * The demo keeps its data as short-keyed objects (`f`, `t`, `l`, `k`). This is the one place that knows those keys on
 * the way out, and `viewer/src/data/load.js` the one that knows them on the way in. The two undo each other, and a
 * test says so.
 */

import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { fileURLToPath, pathToFileURL } from 'node:url';

/** This folder. */
const here = path.dirname(fileURLToPath(import.meta.url));
/** The demo. */
const DEMO = path.join(here, '../../prototype/whorl-demo-v4.html');
/** The version of the sample map. Both files carry it. */
const REV = 'shopfront-1';

/**
 * Read the demo's sample data.
 *
 * Returns
 * -------
 * Object
 *     Its tables, as its own code leaves them once its set-up statements have run.
 */
export function readDemo() {
  const lines = fs.readFileSync(DEMO, 'utf8').split('\n');
  const from = lines.findIndex(l => l.startsWith('const LAYERS='));
  const to = lines.findIndex(l => l.includes('STATE AND DERIVED DATA'));
  const later = ['TECH', 'REPO', 'SYSLOGO', 'SYSICO'].map(name => lines.find(l => l.startsWith(`const ${name}=`)));
  const names = ['G', 'RULES', 'F', 'BLAST', 'CODE', 'MARKS', 'SMW', 'SMSYS', 'SMFN', 'SMFNS', 'SMLOOP', 'INTEG', 'RT', 'RTE',
    'LOGS', 'TRACE', 'DBQ', 'QCHIP', 'TABLES', 'RTEV', 'PLAY', 'TECH', 'REPO', 'SYSLOGO', 'SYSICO'];
  const source = `${lines.slice(from, to).join('\n')}\n${later.join('\n')}\n({${names.join(',')}})`;
  // Out of the vm's realm and into this one, so tests can compare the objects.
  return JSON.parse(JSON.stringify(vm.runInNewContext(source, {}, { filename: DEMO })));
}

/**
 * Rename the demo's rule and finding ids, number for number: LM (loopmap) became WH.
 *
 * Parameters
 * ----------
 * value : Object
 *     The demo's tables.
 *
 * Returns
 * -------
 * Object
 *     A copy with the new ids.
 */
export const renameIds = value => JSON.parse(
  JSON.stringify(value).replace(/\bLM(?=\d{3})/g, 'WH').replace(/\blm-(?=[0-9a-z]{4}\b)/g, 'wh-'));

/**
 * Name a box on the whole map.
 *
 * Parameters
 * ----------
 * gid : string
 *     Id of its picture.
 * nid : string
 *     Its id there.
 *
 * Returns
 * -------
 * string
 *     `gid#nid`.
 */
const at = (gid, nid) => `${gid}#${nid}`;

/**
 * Split the demo's key for a wire.
 *
 * Parameters
 * ----------
 * key : string
 *     `from>to`.
 *
 * Returns
 * -------
 * Array<string>
 *     The two ends.
 */
const pair = key => key.split('>');

/**
 * Drop the keys with no value, so that an absent field is absent and not null.
 *
 * Parameters
 * ----------
 * o : Object
 *     An object.
 *
 * Returns
 * -------
 * Object
 *     A copy without them.
 */
const tidy = o => Object.fromEntries(Object.entries(o).filter(([, v]) => v !== undefined));

/**
 * Keep a flag only when it is set.
 *
 * Parameters
 * ----------
 * v : *
 *     The demo's value.
 *
 * Returns
 * -------
 * boolean|undefined
 *     True, or nothing.
 */
const yes = v => (v ? true : undefined);

/**
 * Name what a picture shows.
 *
 * Parameters
 * ----------
 * id : string
 *     Its id. Not used.
 * g : Object
 *     The demo's picture.
 *
 * Returns
 * -------
 * string
 *     The `kind` of the map format.
 */
const GRAPH_KIND = (id, g) =>
  g.lens === 'state' ? 'states' : g.lens === 'index' ? 'states-index' : g.lens === 'data' ? 'data' : ['system', 'flow', 'function', 'loop'][g.layer];
/** The map format's kind for each of the demo's kinds of box. */
const NODE_KIND = { ext: 'external', queue: 'queue', db: 'db', table: 'table', state: 'state', loop: 'loop-head', fn: 'function' };
/** The kind of a box that the demo gives none, by the kind of its picture. */
const PLAIN_KIND = { system: 'service', flow: 'step', function: 'step', loop: 'block', states: 'state', 'states-index': 'state', data: 'step' };
/** The demo's kinds of box that are tags in the map format. */
const TAG_KINDS = ['entry', 'exit', 'emit', 'timer', 'wait'];
/** The map format's kind for the demo's kinds of wire that have another name. */
const EDGE_KIND = { call: 'call', http: 'http_call', async: 'async_call' };

/** The loops. The demo draws them but keeps no list of them. */
const LOOPS = [
  { id: 'lp-charge', kind: 'retry', async: 'async', implemented_by: 'fn-chargeCard' },
  { id: 'lp-pull', kind: 'main', async: 'async', implemented_by: 'fn-pullLoop' },
  { id: 'lp-receipt', kind: 'iteration', async: 'async', implemented_by: 'fn-buildReceipt' },
  { id: 'lp-sync', kind: 'pagination', async: 'async', implemented_by: 'fn-syncCatalog' },
];

/**
 * Where the cause is, for the six findings whose files the demo doesn't quote: file, line, step and note. Every
 * finding needs a cause mark (PRD.md, "Findings").
 */
const CAUSES = {
  'wh-d201': ['cart/validate.ts', 9, 1, 'filters on session_id, which has no index'],
  'wh-d202': ['order-worker/handle.ts', 31, 2, 'UPDATE with no state in its WHERE'],
  'wh-s301': ['web/api.ts', 15, 2, 'loggedOut is set while isRefreshing is still true'],
  'wh-s302': ['admin/cancel.ts', 22, 2, "writes 'CANCELED', which the type doesn't declare"],
  'wh-s303': ['orders/model.ts', 3, 1, 'declared here, written nowhere'],
  'wh-s304': ['web/CartPage.tsx', 41, 1, 'the view branches on null, not on a status'],
};

/**
 * The wording that replaces the demo's where it tells the reader what to write instead.
 *
 * Notes
 * -----
 * Whorl says what is wrong and what is absent, and stops there (PRD.md, "Whorl surfaces, it does not fix"). An entry
 * can replace a finding's `reading`, its `missing` mark, one line of `why` it was matched, or an `answer`.
 */
const SURFACED = {
  'wh-7f3a': {
    missing: 'nothing limits the attempts, or tells a decline from an outage',
    answer: ['What does the caller do with an error?', 'POST /checkout maps a thrown error to 402 (checkout.ts:40), so it could show "Card declined". It never gets one: chargeCard does not throw while it is retrying.'],
  },
  'wh-91c2': { missing: 'nothing varies the delay between attempts' },
  'wh-a40e': { reading: 'The three retry layers multiply. One click on Pay can start three server-side loops that never end, each making up to 3 network calls per pass. No layer knows that the others retry.' },
  'wh-2b77': {
    missing: 'nothing counts how often a job has gone round',
    reading: "A declined card is republished as a fresh order.created event, captured again, declined again, forever. The queue's maxDeliveries limit does not apply because each publish is a new message, and nothing in the payload says it has been round before.",
  },
  'wh-0d19': {
    missing: 'nothing at the head of the loop checks for a shutdown',
    reading: 'On a deploy, the worker keeps pulling new jobs until it is killed, so the job in hand can be cut off half done.',
  },
  'wh-55d0': {
    missing: 'nothing waits when the queue is empty',
    reading: 'An empty queue makes this spin at full CPU and hammer the broker, because pull returns at once and the loop goes straight back to it.',
  },
  'wh-c3e8': {
    missing: 'nothing fetches the products together',
    reading: 'A 20-item order makes 41 round trips: one for the order, then a product query and a tax lookup for each item. The time grows with the size of the order.',
  },
  'wh-e612': { reading: "applyDiscounts returns a new array every time, so the effect re-runs on every render: an endless render loop that pins the tab's CPU." },
  'wh-7a01': { missing: 'nothing clears this interval when the page closes' },
  'wh-3f90': {
    missing: 'nothing notices a repeated cursor or a long run of pages',
    reading: 'If the supplier ever returns the same cursor, the nightly job loops until the next deploy.',
  },
  'wh-d201': { reading: 'Every cart check reads the whole carts table. It is most of the time spent in Validate cart, and it makes the Cart service the second slowest box on the checkout path.' },
  'wh-d202': { reading: 'A second delivery of the same event moves an order that has already shipped back to PAID. The order.created feedback loop (WH019) makes second deliveries common.' },
  'wh-s301': { reading: 'If someone logs out while the token is being refreshed, the refresh still finishes and stores a new token, so they are signed in again with loggedOut set.' },
  'wh-s302': { reading: "cancel.ts takes status as a plain string, so the compiler doesn't notice the spelling. The 212 orders written this way are skipped by every switch over status, and by any query for CANCELLED." },
  'wh-s303': {
    why: [1, 'WH034 writes a state one letter away from it, CANCELED.'],
    reading: 'Every reader of CANCELLED waits for a state that no code here writes. Another service could be setting it; nothing in this repo shows that.',
  },
  'wh-s304': { reading: 'When prices arrive after an error, both are set and the page shows the error over a cart that loaded.' },
};

/**
 * Put the demo's data in Whorl's words.
 *
 * Parameters
 * ----------
 * demo : Object
 *     The demo's tables, which it changes.
 *
 * Returns
 * -------
 * Object
 *     The same tables. Only the wording in `SURFACED` differs, and the key of the fix preview is gone.
 *
 * Raises
 * ------
 * Error
 *     When a mark for something missing has no wording.
 */
export function surface(demo) {
  for (const f of demo.F) {
    delete f.fix;
    const words = SURFACED[f.id] ?? {};
    if (words.reading) f.claude.text = words.reading;
    if (words.why) f.why[words.why[0]] = words.why[1];
    if (words.answer) f.qa[2].splice(0, 2, ...words.answer);
    for (const m of demo.MARKS[f.id] ?? []) {
      if (m.k !== 'missing') continue;
      if (!words.missing) throw new Error(`${f.id}: no wording for what is missing at ${m.f}:${m.l}`);
      m.note = words.missing;
    }
  }
  return demo;
}

/** The severities, from low to high. */
const SEVERITIES = ['low', 'med', 'high'];

/**
 * Turn the demo's data into the two map files.
 *
 * Parameters
 * ----------
 * demo : Object
 *     From `readDemo`.
 *
 * Returns
 * -------
 * Object
 *     `graph` and `findings`, as the files hold them.
 */
export function toWhorl(demo) {
  const d = surface(renameIds(demo));
  const graphs = [], nodes = [], edges = [], machines = [];

  for (const [id, g] of Object.entries(d.G)) {
    const kind = GRAPH_KIND(id, g);
    graphs.push(tidy({
      id, title: g.title, layer: `L${g.layer}`, kind, seed: g.seed, file: g.file, start_line: g.start, code_of: g.codeOf,
      regions: g.comments?.map(c => ({ id: c.id, title: c.title, nodes: c.ids.map(n => at(id, n)), tint: c.c, source: c.src })),
    }));
    for (const n of g.nodes) {
      const system = id === 'system';
      const tech = system ? d.TECH[n.id] : undefined, repo = system ? d.REPO[n.id] : undefined;
      const tags = [TAG_KINDS.includes(n.kind) && n.kind, n.io && 'io', n.possible && 'possible'].filter(Boolean);
      nodes.push(tidy({
        id: at(id, n.id), kind: NODE_KIND[n.kind] ?? PLAIN_KIND[kind], label: n.label, sub: n.sub, pos: { x: n.x, y: n.y },
        opens: n.flows ?? (n.child ? [n.child] : undefined), lines: n.lines, tags: tags.length ? tags : undefined,
        source: n.traceOnly ? 'trace' : undefined, module: n.mod,
        repo: repo && { name: repo[0], path: repo[1], manifest: repo[2] },
        tech: tech && { language: tech.l, stack: tech.s, runs_on: tech.rt },
        icon: system ? d.SYSICO[n.id] : undefined, logo: system ? d.SYSLOGO[n.id] : undefined,
        same_as: n.go?.replace(':', '#'),
      }));
    }
    for (const e of g.edges) {
      edges.push(tidy({
        from: at(id, e.f), to: at(id, e.t), kind: kind === 'states' ? 'transition' : EDGE_KIND[e.k] ?? e.k ?? 'next',
        source: e.trace ? 'trace' : 'static', label: e.l, returns: kind === 'states' ? yes(e.k === 'back') : undefined, max: e.max,
      }));
    }
    if (kind === 'states') machines.push(machine(d, id, g));
  }

  const graph = tidy({
    schema_version: 1, graph_rev: REV,
    app: { name: 'Shopfront', commit: 'a1b2c3d', branch: 'feature/retry-payments', base: 'main' },
    graphs, nodes, edges,
    loops: LOOPS.map(loop => ({
      ...loop,
      witnesses: { L3: d.G[loop.id].nodes.filter(n => n.kind !== 'exit').map(n => at(loop.id, n.id)) },
      exits: d.G[loop.id].nodes.filter(n => n.kind === 'exit' && n.label !== 'enter').map(n => at(loop.id, n.id)),
    })),
    machines,
    sources: Object.fromEntries(Object.entries(d.CODE).map(([file, c]) => [file, { start_line: c.start, lines: c.lines }])),
    changed: Object.entries(d.BLAST).flatMap(([gid, ids]) => ids.map(n => at(gid, n))),
    runtime: runtime(d),
    integrations: d.INTEG,
    playthroughs: Object.entries(d.PLAY).map(([id, p]) => tidy({
      id, title: p.title, source: p.src, machine: p.sm, starts_for: STARTS_FOR[id],
      steps: p.steps.map(s => tidy({
        node: at(s.g, s.n), from: s.from && at(s.g, s.from), at_ms: s.t, text: s.txt, state: s.st, slow: yes(s.slow), error: yes(s.err),
      })),
    })),
  });

  return { graph, findings: { schema_version: 1, graph_rev: REV, rules: rules(d), findings: d.F.map(f => finding(d, f)) } };
}

/** The places that offer each play-through. */
const STARTS_FOR = {
  replay: ['f-order', 'lp-pull', 'fn-pullLoop'],
  cart: ['f-cart', 'fn-cartEffect', 'st-cart'],
  approved: ['lp-receipt', 'fn-buildReceipt'],
};

/**
 * Write a state machine's record.
 *
 * Parameters
 * ----------
 * d : Object
 *     The demo's tables.
 * id : string
 *     Id of the machine's picture.
 * g : Object
 *     The picture.
 *
 * Returns
 * -------
 * Object
 *     The record.
 */
function machine(d, id, g) {
  const named = Object.entries(d.SMFN).flatMap(([graph, list]) => list.map(f => [graph, f])).filter(([, f]) => f[0] === id);
  const services = Object.entries(d.SMSYS).filter(([, ids]) => ids.includes(id)).map(([n]) => at('system', n));
  const some = list => (list.length ? list : undefined);
  return tidy({
    id, carrier: g.title, score: g.score, score_why: g.scoreWhy, initial: g.init,
    services: some(services),
    states: g.nodes.map(n => tidy({
      name: n.id, terminal: yes(n.terminal), dead: yes(n.dead), unknown: yes(n.unknown), writer: n.writer,
    })),
    transitions: g.edges.map(e => tidy({
      from: e.f, to: e.t, writer: e.l, guarded: !e.ung, seen_in: e.trace ? 'trace' : 'static',
    })),
    writers: some([
      ...Object.entries(d.SMW).filter(([, w]) => w[0] === id).map(([node, w]) => tidy({ node, from: w[3], to: w[1], at: w[2] })),
      ...Object.entries(d.SMLOOP).filter(([, w]) => w[0] === id).map(([node, w]) =>
        ({ node, from: w[1], to: w[2], at: 'order-worker/handle.ts:31', inline: true })),
    ]),
    functions: some(named.map(([graph, f]) => tidy({ graph, summary: f[1], short: d.SMFNS[graph], unguarded: yes(f[2] === 'crit') }))),
    flags: g.flags,
  });
}

/**
 * Gather what production shows.
 *
 * Parameters
 * ----------
 * d : Object
 *     The demo's tables.
 *
 * Returns
 * -------
 * Object
 *     The map's `runtime`: numbers, log patterns, the slow trace, queries and tables.
 */
function runtime(d) {
  const t = d.TRACE;
  return {
    source: 'Datadog · env:prod', window: '24 h',
    metrics: Object.entries(d.RT).map(([node, r]) => tidy({
      node, p95_ms: r.p95, calls_per_s: r.rps, error_pct: r.err, budget_ms: r.budget, note: r.note,
    })),
    edges: Object.entries(d.RTE).map(([key, rate]) => {
      const [gid, wire] = key.split('#'), [from, to] = pair(wire);
      return { from: at(gid, from), to: at(gid, to), calls_per_s: rate };
    }),
    log_patterns: Object.entries(d.LOGS).flatMap(([node, list]) => list.map(([level, count, pattern]) => ({ node, level, count, pattern }))),
    traces: [{
      id: t.id, title: t.title, when: t.when, total_ms: t.total,
      spans: t.spans.map(([service, name, start_ms, duration_ms, node, error, depth]) =>
        ({ service, name, start_ms, duration_ms, node, error: !!error, depth })),
    }],
    db_queries: Object.entries(d.DBQ).map(([key, q]) => {
      const [from, to] = pair(key);
      return tidy({
        from: at('db-map', from), to: at('db-map', to), sql: q.sql, calls: q.calls, p95_ms: q.p95, plan: q.plan, logic: q.logic,
        finding: q.issue, writes_state: q.sm && { machine: q.sm[0], to: q.sm[1] },
      });
    }),
    db_labels: Object.entries(d.QCHIP).map(([node, [text, cls]]) => tidy({ node, text, severity: { crit: 'high', warn: 'med' }[cls] })),
    db_schema: Object.entries(d.TABLES).map(([id, t2]) => tidy({
      table: at('db-map', id), columns: t2.cols, indexes: t2.idx, note: t2.note, machine: t2.sm,
    })),
  };
}

/**
 * List the rules that ran.
 *
 * Parameters
 * ----------
 * d : Object
 *     The demo's tables.
 *
 * Returns
 * -------
 * Object
 *     The title and limits of each, by its id.
 */
const rules = d => Object.fromEntries(Object.entries(d.RULES).map(([id, r]) => [id, { title: r.t, limits: r.lim }]));

/**
 * Write a finding's record.
 *
 * Parameters
 * ----------
 * d : Object
 *     The demo's tables.
 * f : Object
 *     The demo's finding.
 *
 * Returns
 * -------
 * Object
 *     The record.
 */
function finding(d, f) {
  const cite = ([g, n]) => at(g, n), c = f.claude;
  const loop = f.stack.map(([g]) => g).find(g => LOOPS.some(l => l.id === g));
  return tidy({
    id: f.id, rule: f.rule, title: f.title, at: f.file, loop,
    stack: f.stack.map(([graph, ids]) => ({ graph, nodes: ids.map(n => at(graph, n)) })),
    path: f.path.map(([g, n, text]) => ({ node: at(g, n), text })),
    why: f.why, confidence: f.conf, reach: f.reach, base_severity: f.base, severity: severity(f), status: f.status, is_new: f.isNew,
    fixed_on_branch: yes(f.branchFixed), beta: yes(f.beta), dismiss: f.dismiss,
    marks: marks(d, f.id), runtime: d.RTEV[f.id],
    triage: tidy({
      agent: c.who, explanation: c.text, fp_reason: c.fp, cites: c.cites.map(cite),
      answers: f.qa?.map(([question, answer, cites]) => ({ question, answer, cites: cites.map(cite) })),
    }),
  });
}

/**
 * Work out a finding's severity from its base, reach and confidence, as the demo does.
 *
 * Parameters
 * ----------
 * f : Object
 *     The demo's finding.
 *
 * Returns
 * -------
 * string
 *     `low`, `med` or `high`.
 */
function severity(f) {
  const i = SEVERITIES.indexOf(f.base) - (f.reach === 'test') - (f.conf === 'low');
  return SEVERITIES[Math.max(0, i)];
}

/**
 * Write the marks a finding puts on the code.
 *
 * Parameters
 * ----------
 * d : Object
 *     The demo's tables.
 * id : string
 *     The finding's id.
 *
 * Returns
 * -------
 * Array<Object>
 *     The marks.
 *
 * Raises
 * ------
 * Error
 *     When a line doesn't hold the words that are marked.
 */
function marks(d, id) {
  if (CAUSES[id]) {
    const [file, line, step, note] = CAUSES[id];
    return [{ file, line, kind: 'cause', step, note }];
  }
  return d.MARKS[id].map(m => {
    if (m.span) return { file: m.f, line: m.span[0], end_line: m.span[1], kind: 'span' };
    const col = m.t ? d.CODE[m.f].lines[m.l - d.CODE[m.f].start].indexOf(m.t) : undefined;
    if (col === -1) throw new Error(`${id}: ${m.f}:${m.l} doesn't contain ${m.t}`);
    return tidy({ file: m.f, line: m.l, col_start: col, col_end: m.t && col + m.t.length, kind: m.k, step: m.n, note: m.note });
  });
}

/**
 * Write a file's content.
 *
 * Parameters
 * ----------
 * value : Object
 *     What it holds.
 *
 * Returns
 * -------
 * string
 *     JSON, with one space for each level and a line break at the end.
 */
const text = value => JSON.stringify(value, null, 1) + '\n';

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const made = toWhorl(readDemo());
  let stale = 0;
  for (const [name, value] of Object.entries(made)) {
    const file = path.join(here, `${name}.json`);
    if (!process.argv.includes('--check')) fs.writeFileSync(file, text(value));
    else if (!fs.existsSync(file) || fs.readFileSync(file, 'utf8') !== text(value)) {
      console.error(`${name}.json is out of date: run node fixtures/shopfront/from-demo.mjs`);
      stale = 1;
    }
  }
  process.exitCode = stale;
}
