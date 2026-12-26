/**
 * Turn graph.json and findings.json into the short-keyed tables the viewer reads.
 *
 * Notes
 * -----
 * The tables keep the shape they had in the v4.28 demo, so that its drawing code could move over unchanged.
 * `fixtures/shopfront/from-demo.mjs` does the reverse, and a test holds the two together.
 */

/**
 * Take a box's id apart.
 *
 * Parameters
 * ----------
 * id : string
 *     `picture#box`.
 *
 * Returns
 * -------
 * Array<string>
 *     The picture's id and the box's own.
 */
const split = id => { const i = id.indexOf('#'); return [id.slice(0, i), id.slice(i + 1)]; };

/**
 * Get a box's own id.
 *
 * Parameters
 * ----------
 * id : string
 *     `picture#box`.
 *
 * Returns
 * -------
 * string
 *     The part after the `#`.
 */
const local = id => split(id)[1];

/**
 * Drop the keys with no value. The viewer tests whether a key is there.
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
 * Write yes or no the way the tables do.
 *
 * Parameters
 * ----------
 * v : *
 *     A value.
 *
 * Returns
 * -------
 * number|undefined
 *     1, or nothing.
 */
const flag = v => (v ? 1 : undefined);

/** The tables' name for each kind of box in graph.json. */
const NODE_KIND = { external: 'ext', queue: 'queue', db: 'db', table: 'table', state: 'state', 'loop-head': 'loop', folder: 'folder', file: 'file', flow: 'flow' };
/** The tags in graph.json that are a kind of box in the tables. */
const TAG_KINDS = ['entry', 'exit', 'emit', 'timer', 'wait'];
/** The tables' name for the kinds of wire that differ. */
const EDGE_KIND = { http_call: 'http', async_call: 'async' };
/** The number of each layer. That of the platform came last, and stands above the first. */
const DEPTH = { platform: -1, L0: 0, L1: 1, L2: 2, L3: 3 };
/** What a picture is called when that isn't its layer's name, which comes from the picture at the top of the map. */
const NAMES = {
  system: { folder: 'Folder', file: 'File', 'flows-index': 'Flows', imports: 'Imports', platform: 'Platform' },
  folder: { flow: 'Flow', 'flows-index': 'Flows', imports: 'Imports', platform: 'Platform' },
};
/** The lens each kind of picture is. The others are part of the logic map. */
const LENS = { states: 'state', 'states-index': 'index', data: 'data' };

/**
 * Turn a map into tables.
 *
 * Parameters
 * ----------
 * graph : Object
 *     The parsed graph.json.
 * findings : Object
 *     The parsed findings.json.
 * top : string, optional
 *     The kind of the map's first picture, when `graph` only has some of its pictures.
 *
 * Returns
 * -------
 * Object
 *     The tables, by name.
 */
export function load(graph, findings, top = graph.graphs[0]?.kind) {
  const runtime = graph.runtime ?? {};
  return withTables({
    G: pictures(graph, top),
    F: findings.findings.map(finding),
    RULES: Object.fromEntries(Object.entries(findings.rules).map(([id, r]) => [id, { t: r.title, lim: r.limits }])),
    MARKS: marks(graph, findings),
    RTEV: Object.fromEntries(findings.findings.filter(f => f.runtime).map(f => [f.id, f.runtime])),
    CODE: Object.fromEntries(Object.entries(graph.sources ?? {}).map(([file, s]) => [file, { start: s.start_line, lines: s.lines }])),
    BLAST: blast(graph),
    INTEG: graph.integrations ?? [],
    ...system(graph),
    ...machines(graph),
    ...production(runtime),
    ...play(graph),
  });
}

/**
 * Turn a map into tables, reading only what no other map has.
 *
 * Parameters
 * ----------
 * map : Object
 *     The map, from `takeApart` in `apply.js`.
 * findings : Object
 *     Its findings, the parsed findings.json.
 * others : Array<Object>
 *     Maps that are read already: `map` and `tables` of each. A picture is taken from the first that has the same one, with the
 *     layout it has there.
 *
 * Returns
 * -------
 * Object
 *     The tables, by name.
 */
export function loadFrom(map, findings, others) {
  const taken = {},
    fresh = [];
  for (const [id, picture] of map.pictures) {
    const { file } = picture.graph,
      other = others.find(o => o.map.pictures.get(id) === picture && (!file || o.map.sources[file] === map.sources[file]));
    if (!other) fresh.push(picture);
    taken[id] = other?.tables.G[id]; // each id gets its place in the map's order
  }
  const graph = {
    ...map.rest,
    graphs: fresh.map(p => p.graph),
    nodes: fresh.flatMap(p => p.nodes),
    edges: fresh.flatMap(p => p.edges),
    loops: fresh.flatMap(p => p.loop ?? []),
    sources: map.sources,
  };
  const tables = load(graph, findings, map.pictures.values().next().value?.graph.kind);
  const system = map.pictures.get('system'),
    same = system && !tables.G.system && others.find(o => o.map.pictures.get('system') === system);
  if (same) for (const name of ['TECH', 'REPO', 'SYSLOGO', 'SYSICO']) tables[name] = same.tables[name];
  return withTables({ ...tables, G: Object.assign(taken, tables.G) });
}

/**
 * Add what the code says about each table to what production says.
 *
 * Parameters
 * ----------
 * tables : Object
 *     The tables so far. The boxes on the first picture under Data have the facts, as `tableOf` reads them.
 *
 * Returns
 * -------
 * Object
 *     The same, with those facts in `TABLES`, and in `QCHIP` a chip for every box that asks a table for something.
 */
function withTables(tables) {
  const facts = {}, asks = {};
  for (const [gid, g] of Object.entries(tables.G)) {
    if (g.lens !== 'data') continue;
    for (const n of g.nodes.filter(box => box.table)) {
      facts[n.id] = n.table;
      for (const { go } of n.table.uses) if (go) (asks[go.replace(':', '#')] ??= new Map()).set(n.label, `${gid}:${n.id}`);
    }
  }
  const chips = Object.entries(asks).map(([box, found]) => {
    const [first, second, ...rest] = found.keys();
    return [box, [`${first}${second ? `, ${second}` : ''}${rest.length ? ` +${rest.length}` : ''}`, '', found.get(first)]];
  });
  for (const [name, said] of Object.entries(tables.TABLES)) facts[name] = { ...facts[name], ...said };
  return { ...tables, TABLES: facts, QCHIP: { ...Object.fromEntries(chips), ...tables.QCHIP } };
}

/**
 * Read the pictures, with their boxes and wires.
 *
 * Parameters
 * ----------
 * graph : Object
 *     The parsed graph.json.
 * top : string
 *     The kind of the map's first picture.
 *
 * Returns
 * -------
 * Object
 *     `G`.
 */
function pictures(graph, top) {
  const G = {}, names = NAMES[top] ?? NAMES.folder, machines = Object.fromEntries((graph.machines ?? []).map(m => [m.id, m]));
  for (const g of graph.graphs) {
    const m = machines[g.id];
    G[g.id] = tidy({
      layer: DEPTH[g.layer], name: names[g.kind], title: g.title, lens: LENS[g.kind], seed: g.seed, note: g.note, file: g.file, start: g.start_line, codeOf: g.code_of,
      comments: g.regions?.map(r => tidy({ id: r.id, title: r.title, ids: r.nodes.map(local), c: r.tint, src: r.source })),
      init: m?.initial, score: m?.score, scoreWhy: m?.score_why, vendor: m?.vendor, flags: m?.flags,
      code: g.start_line && excerpt(graph.sources?.[g.file], g), nodes: [], edges: [],
    });
  }
  for (const n of graph.nodes) {
    const [gid, id] = split(n.id), g = G[gid];
    const state = machines[gid]?.states.find(s => s.name === id);
    g.nodes.push(tidy({
      id, label: n.label, sub: n.sub, x: n.pos?.x, y: n.pos?.y, kind: nodeKind(n), lines: n.lines,
      ...(gid === 'system' ? { flows: n.opens } : { child: n.opens?.[0] }), icon: gid === 'system' ? undefined : n.icon, ...(n.resource && placed(n)),
      io: flag(n.tags?.includes('io')), possible: flag(n.tags?.includes('possible')), traceOnly: flag(n.source === 'trace'),
      said: n.llm_label && tidy({ name: n.llm_label, does: n.llm_summary, old: flag(n.llm_old) }), mod: n.module, go: n.resource ? undefined : n.same_as?.replace('#', ':'), cand: n.candidate && candidate(n.candidate), table: n.table && tableOf(n.table),
      terminal: flag(state?.terminal), dead: flag(state?.dead), unknown: flag(state?.unknown), writer: state?.writer,
    }));
  }
  for (const e of graph.edges) {
    const [gid, f] = split(e.from), g = G[gid], states = g.lens === 'state';
    const ung = states && machines[gid].transitions.some(t => t.from === f && t.to === local(e.to) && t.writer === e.label && !t.guarded);
    g.edges.push(tidy({
      f, t: local(e.to), k: states ? (e.returns ? 'back' : undefined) : e.kind === 'next' ? undefined : EDGE_KIND[e.kind] ?? e.kind,
      l: e.label, max: e.max, n: e.count, trace: flag(e.source === 'trace'), ung: flag(ung),
    }));
  }
  return G;
}

/**
 * Read a part of a platform.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box in graph.json that has a `resource`.
 *
 * Returns
 * -------
 * Object
 *     `res`, what the files say about it, and for a part that runs an app `runs`, the app's box on the System
 *     picture, which it opens. It then has no `go`, since that is the same way.
 */
const placed = n => (n.same_as ? { res: n.resource, child: 'system', runs: local(n.same_as) } : { res: n.resource });

/**
 * Read what the code says about a table.
 *
 * Parameters
 * ----------
 * t : Object
 *     The `table` of a box in graph.json.
 *
 * Returns
 * -------
 * Object
 *     Its columns and indexes, its name in the database, and the places that use it. `go` opens the box that shows the code.
 */
function tableOf(t) {
  const uses = t.uses.map(u => tidy({ at: u.at, does: u.does, writes: flag(u.writes), go: u.node?.replace('#', ':') }));
  return tidy({ cols: t.columns, idx: t.indexes, stored: t.stored, uses });
}

/**
 * Read what the code does with a value that acts as a state.
 *
 * Parameters
 * ----------
 * c : Object
 *     The `candidate` of a box in graph.json.
 *
 * Returns
 * -------
 * Object
 *     Its score, or the `vendor` that keeps it, its names and the places that use it. `go` opens the box that shows the code.
 */
function candidate(c) {
  const uses = c.uses.map(u => tidy({ at: u.at, sets: flag(u.does === 'sets'), state: u.state, go: u.node?.replace('#', ':') }));
  return tidy({ score: c.score, scoreWhy: c.why, vendor: c.vendor, at: c.at, states: c.states, uses });
}

/**
 * Cut the lines of one picture out of its file.
 *
 * Parameters
 * ----------
 * source : Object|undefined
 *     What the map holds of the file: `start_line` and `lines`.
 * g : Object
 *     A picture in graph.json, with a `start_line`.
 *
 * Returns
 * -------
 * Array<string>|undefined
 *     The lines from the picture's first to its last. Without an `end_line`, they run to the end of what the map holds.
 */
function excerpt(source, g) {
  return source?.lines.slice(g.start_line - source.start_line, g.end_line && g.end_line - source.start_line + 1);
}

/**
 * Tell which kind a box is in the tables.
 *
 * Parameters
 * ----------
 * n : Object
 *     A box in graph.json.
 *
 * Returns
 * -------
 * string|undefined
 *     The kind, or nothing for an ordinary one.
 */
function nodeKind(n) {
  const tag = n.tags?.find(t => TAG_KINDS.includes(t));
  if (tag) return tag;
  // Inside a flow, a function box has its own look; on a function picture every box is part of one.
  if (n.kind === 'function') return 'fn';
  return NODE_KIND[n.kind];
}

/**
 * Read a finding.
 *
 * Parameters
 * ----------
 * f : Object
 *     A finding in findings.json.
 *
 * Returns
 * -------
 * Object
 *     An entry of `F`.
 */
function finding(f) {
  const cite = id => split(id), t = f.triage ?? {};
  return tidy({
    id: f.id, rule: f.rule, title: f.title, file: f.at, stack: f.stack.map(s => [s.graph, s.nodes.map(local)]),
    path: f.path.map(p => [...split(p.node), p.text]), why: f.why, conf: f.confidence, reach: f.reach, base: f.base_severity,
    status: f.status, isNew: f.is_new, branchFixed: f.fixed_on_branch, beta: f.beta, dismiss: f.dismiss,
    claude: f.triage && tidy({ who: t.agent, text: t.explanation, fp: t.fp_reason, cites: (t.cites ?? []).map(cite) }),
    qa: t.answers?.map(a => [a.question, a.answer, a.cites.map(cite)]),
  });
}

/**
 * Read the marks on lines this map carries the code of. A mark elsewhere has no line here to be drawn on.
 *
 * Parameters
 * ----------
 * graph : Object
 *     The parsed graph.json.
 * findings : Object
 *     The parsed findings.json.
 *
 * Returns
 * -------
 * Object
 *     `MARKS`.
 */
function marks(graph, findings) {
  const has = m => {
    const s = graph.sources?.[m.file];
    return s && m.line >= s.start_line && m.line < s.start_line + s.lines.length;
  };
  return Object.fromEntries(findings.findings.map(f => [f.id, f.marks.filter(has).map(m => {
    if (m.kind === 'span') return { f: m.file, span: [m.line, m.end_line] };
    const s = graph.sources[m.file], text = s.lines[m.line - s.start_line];
    return tidy({
      f: m.file, l: m.line, k: m.kind, n: m.step, note: m.note,
      t: m.col_start === undefined ? undefined : text.slice(m.col_start, m.col_end),
    });
  })]).filter(([, list]) => list.length));
}

/**
 * Read which boxes the branch touches.
 *
 * Parameters
 * ----------
 * graph : Object
 *     The parsed graph.json.
 *
 * Returns
 * -------
 * Object
 *     `BLAST`.
 */
function blast(graph) {
  const out = {};
  for (const id of graph.changed ?? []) { const [gid, n] = split(id); (out[gid] ??= []).push(n); }
  return out;
}

/**
 * Read what the services are built with, and where they live.
 *
 * Parameters
 * ----------
 * graph : Object
 *     The parsed graph.json.
 *
 * Returns
 * -------
 * Object
 *     `TECH`, `REPO`, `SYSLOGO` and `SYSICO`.
 */
function system(graph) {
  const out = { TECH: {}, REPO: {}, SYSLOGO: {}, SYSICO: {} };
  for (const n of graph.nodes) {
    const [gid, id] = split(n.id);
    if (gid !== 'system') continue;
    if (n.tech) out.TECH[id] = tidy({ l: n.tech.language, s: n.tech.stack, rt: n.tech.runs_on });
    if (n.repo) out.REPO[id] = [n.repo.name, n.repo.path, n.repo.manifest];
    if (n.logo) out.SYSLOGO[id] = n.logo;
    if (n.icon) out.SYSICO[id] = n.icon;
  }
  return out;
}

/**
 * Read the state machines, and the code that changes them.
 *
 * Parameters
 * ----------
 * graph : Object
 *     The parsed graph.json.
 *
 * Returns
 * -------
 * Object
 *     `SMW`, `SMLOOP`, `SMSYS`, `SMFN` and `SMFNS`.
 */
function machines(graph) {
  const out = { SMW: {}, SMLOOP: {}, SMSYS: {}, SMFN: {}, SMFNS: {} };
  for (const m of graph.machines ?? []) {
    for (const id of m.services ?? []) (out.SMSYS[local(id)] ??= []).push(m.id);
    for (const w of m.writers ?? []) {
      if (w.inline) out.SMLOOP[w.node] = [m.id, w.from, w.to];
      else out.SMW[w.node] = w.from ? [m.id, w.to, w.at, w.from] : [m.id, w.to, w.at];
    }
    for (const f of m.functions ?? []) {
      (out.SMFN[f.graph] ??= []).push(f.unguarded ? [m.id, f.summary, 'crit'] : [m.id, f.summary]);
      if (f.short) out.SMFNS[f.graph] = f.short;
    }
  }
  return out;
}

/**
 * Read what production has measured.
 *
 * Parameters
 * ----------
 * rt : Object
 *     The `runtime` part of graph.json.
 *
 * Returns
 * -------
 * Object
 *     `RT`, `RTE`, `LOGS`, `DBQ`, `QCHIP`, `TABLES`, `TRACES` and `SEEN`, what it shows about each finding.
 */
function production(rt) {
  const out = { RT: {}, RTE: {}, LOGS: {}, DBQ: {}, QCHIP: {}, TABLES: {}, TRACES: [], SEEN: {} };
  for (const m of rt.metrics ?? []) {
    out.RT[m.node] = tidy({ p95: m.p95_ms, rps: m.calls_per_s, err: m.error_pct, budget: m.budget_ms, note: m.note, trace: m.trace,
      over: m.over && { flow: m.over.graph, p95: m.over.p95_ms, budget: m.over.budget_ms } });
  }
  for (const e of rt.edges ?? []) { const [gid, f] = split(e.from); out.RTE[`${gid}#${f}>${local(e.to)}`] = e.calls_per_s; }
  for (const l of rt.log_patterns ?? []) (out.LOGS[l.node] ??= []).push([l.level, l.count, l.pattern]);
  for (const q of rt.db_queries ?? []) {
    // Two queries can join the same two boxes, or come from no box that is known.
    const from = q.from ? local(q.from) : '', to = local(q.to);
    let key = `${from}>${to}`;
    for (let n = 2; key in out.DBQ; n++) key = `${from}~${n}>${to}`;
    out.DBQ[key] = tidy({
      sql: q.sql, calls: q.calls, p95: q.p95_ms, mean: q.mean_ms, slowest: q.slowest_ms, go: rt.db_source && q.from?.replace('#', ':'), plan: q.plan, logic: q.logic, issue: q.finding,
      sm: q.writes_state && [q.writes_state.machine, q.writes_state.to],
    });
  }
  for (const c of rt.db_labels ?? []) {
    out.QCHIP[c.node] = [c.text, { high: 'crit', med: 'warn' }[c.severity] ?? ''];
  }
  for (const t of rt.db_schema ?? []) out.TABLES[local(t.table)] = tidy({ cols: t.columns, idx: t.indexes, note: t.note, sm: t.machine });
  for (const e of rt.evidence ?? []) out.SEEN[e.finding] = tidy({ says: e.says, seen: e.seen, flow: e.trace, step: e.step });
  for (const t of rt.traces ?? []) {
    out.TRACES.push(tidy({
      id: t.id, flow: t.graph, title: t.title, when: t.when, total: t.total_ms,
      spans: t.spans.map(s => [s.service, s.name, s.start_ms, s.duration_ms, s.node, s.error ? 1 : 0, s.depth, ...(s.times ? [s.times] : [])]),
    }));
  }
  return out;
}

/**
 * Read the play-throughs.
 *
 * Parameters
 * ----------
 * graph : Object
 *     The parsed graph.json.
 *
 * Returns
 * -------
 * Object
 *     `PLAY` and `PLAYFOR`.
 */
function play(graph) {
  const PLAY = {}, PLAYFOR = {};
  for (const p of graph.playthroughs ?? []) {
    PLAY[p.id] = tidy({
      title: p.title, src: p.source, sm: p.machine,
      steps: p.steps.map(s => {
        const [g, n] = split(s.node);
        return tidy({ g, n, from: s.from && local(s.from), t: s.at_ms, txt: s.text, st: s.state, slow: flag(s.slow), err: flag(s.error) });
      }),
    });
    for (const id of p.starts_for ?? []) PLAYFOR[id] = p.id;
  }
  return { PLAY, PLAYFOR };
}
