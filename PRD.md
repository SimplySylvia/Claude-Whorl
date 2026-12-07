# Whorl: product requirements and build plan

Version 1.0 · 7 December 2026 · Living copy: https://claude.ai/artifact/Lg7RWpDNKb8LMvzvtQQKX7

## Overview

Whorl is a Claude Code plugin that maps an app's logic as an interactive, zoomable map, from the whole system down to a single loop, and flags bad logic in those loops with evidence. Deterministic scripts build the map and find the problems; two agents and a set of skills explain, triage and fix them. This document is the build contract: the product requirements, then a phased plan that Claude Code can implement phase by phase.

**Design source of truth.** The UI is locked to [Whorl demo v4.28](https://claude.ai/artifact/6Fdq9NJXdb5kMBTTnipmSW) (bundled with this PRD at `prototype/whorl-demo-v4.html`; keep it in the repo as the reference for the final build). Where this PRD and the demo disagree on look or interaction, the demo wins. Where they disagree on data, rules or behaviour, this PRD wins. Earlier decisions come from [Spec v0.2](https://claude.ai/artifact/4cpFCVwrJ342tePQGgqRfq), the [implicit state machine criteria](https://claude.ai/artifact/TnqvF6H5AjM5fcVYnk4XNH) and the [similar-tools research](https://claude.ai/artifact/FZoLkT7SZ4L1sTL3Cf3vDs). Plugin structure follows [Claude-Quorum](https://github.com/SimplySylvia/Claude-Quorum).

### The problem

The bugs that hurt most in production are loops: a retry with no cap, a queue that feeds itself, a poll that overlaps, a status field that can be written from any state. They are hard to see because they span files, services and layers. Linters see one file; architecture diagrams see boxes but not behaviour. The [research](https://claude.ai/artifact/FZoLkT7SZ4L1sTL3Cf3vDs) found no tool that combines multi-level zoom with loop-focused findings.

### Goals

- Show any repo's logic at four zoom layers (System, Flow, Function, Loop), with one identity per loop across layers.
- Find bad logic with deterministic rules that cite file, line and an evidence path. No finding comes from a model alone.
- Let Claude explain, triage and fix findings, with a verify receipt that proves the fix.
- Keep the map fresh while Claude edits code, and run in CI with no model calls.
- Add runtime truth (Datadog or OpenTelemetry) to confirm and rank findings, never to invent them.

### Non-goals (v1)

- A general architecture-diagram or documentation tool.
- Hosted service, accounts or telemetry. Everything runs locally; the viewer is a static file.
- Languages beyond TypeScript/JavaScript (Phase 1) and Python (Phase 4).
- Auto-merging fixes. A person always accepts or rejects.

## Users and core stories

The primary user is a developer working in Claude Code on a codebase they did not fully write. The secondary user is a reviewer or tech lead who sees Whorl's output in a pull request or CI.

| Who | Story | Done when |
| --- | --- | --- |
| Developer, first run | I run `/whorl:map` and see the worst loops in my repo within about a minute | First findings print in the terminal under 60 s on about 50k lines; the viewer opens on the System layer |
| Developer, exploring | I zoom from a red badge on a service down to the line of code that causes it | One trail from System to Loop, each step a click or a zoom; the inspector's Code tab shows the marked lines |
| Developer, asking | I ask "why does checkout retry forever?" in plain words | Claude answers from the graph, citing node ids, with a small Mermaid slice and a viewer link |
| Developer, fixing | I ask Claude to fix one finding and want proof it worked | `/whorl:fix <id>` produces a patch in a worktree plus a verify receipt: the target rule is gone, nothing new appeared, tests pass |
| Developer, editing | While Claude edits code, I want to hear only when it makes a loop worse | The PostToolUse hook stays silent unless a new High or Medium finding appears |
| Reviewer | I see only new loop problems in a PR, with a picture of the changed loop | `whorl ci` fails on new High findings; a sticky PR comment shows new, fixed and baselined counts plus a Mermaid slice |
| On-call engineer | I want to see which loops are slow or failing in production | `/whorl:ingest` fills the Runtime view, heat map and "seen in production" blocks from Datadog or OTel |
| Developer, legacy repo | I only want to see what is new, not 300 old findings | `/whorl:baseline` accepts current findings; later runs show "new since baseline" by default |

## Product scope

Whorl has four zoom layers, four views and four lenses. Layers nest (every node has a parent above it); views change what the map measures; lenses are overlays you toggle on any layer.

### Zoom layers

| Layer | A node is | An edge is | Loops you see |
| --- | --- | --- | --- |
| L0 System | Deployable unit or external system (web app, worker, queue, database, Stripe) | calls, http, publishes/subscribes, reads/writes | Event loops through a queue, service ping-pong |
| L1 Flow | One flow per entry point (route, job, consumer, CLI), named from the route string. Only notable steps: I/O, emits, branches on status, loop headers | Hand-offs, including async and event edges | Retry and poll loops, state cycles, effect loops |
| L2 Function | A function or handler, each loop inside drawn as a ring | Calls (static, plus labelled unresolved dynamic calls) | Recursion, call cycles, loop rings |
| L3 Loop | Basic blocks of one loop; everything else collapsed to enter and exit | Branch, back-edge, early exit, throw | for, while, retry and pagination loops |

**Zoom contract.** A node may have several parents (a helper shared by three flows); the breadcrumb follows the path taken and a "shared by 3 flows" chip switches. Edges roll up into weighted edges; findings roll up as the worst computed severity beneath a node. Async edges match only on constant topic or key strings; unresolved topics are labelled, never guessed, and a loop that closes only through an async edge is an event loop, drawn dashed. Node positions are computed once and kept across rebuilds.

**Loop identity.** Each loop is one record with a `kind` (retry, poll, event, recursion, iteration, pagination, state-cycle, effect), one witness cycle per layer, and `implemented_by` (down) and `realizes` (up) links. A finding is one loop seen at several depths, never one finding per layer. The viewer shows this as the loop stack strip.

### Views (tabs above the map, keys 1 to 4)

- **Logic**: the four layers.
- **Runtime**: the same map with p95, calls per second and error rate per box, traffic bands sized by call rate, an over-budget glow, and violet dashed services and arrows seen only in traces.
- **Data**: code that queries on the left, tables on the right; each arrow is a query signature with SQL, rate, p95 and plan. Database boxes are cylinders.
- **States**: an index of detected state machines, each opening as its own map of states and transitions.

### Lenses (toggles on any layer)

- **Heat map** (T): health score 0 to 100 per box from runtime p95 against budget, errors, lag and rolled-up findings; blended field, hot wires, score rings and a heat key.
- **Modules**: tinted regions around nodes of the same package or folder (repos at the System layer), with name tabs and a module key. Import cycle and god module rules show here.
- **Findings only** (F): dims everything without a finding.
- **Wires** (W): per-kind wire toggles with a How-to-read key.

### Findings

Every finding carries an evidence path (ordered nodes and edges with file:line), the facts that matched, its assumptions, a confidence (high, medium, low), and a stable fingerprint (rule + node id + normalized code hash, never line numbers). Severity is computed: `base impact × reach × confidence`. A high-impact, low-confidence hit shows as "Medium (unconfirmed)". Each finding also carries code marks written by the rule (`cause`, `effect`, `missing`, `guard`, `span`) that the Code tab draws as overlays. Status is one of open, baselined, dismissed (with reason) or fixed.

### State machines

Candidates (a variable, field or column) are scored from the signals in the [criteria doc](https://claude.ai/artifact/TnqvF6H5AjM5fcVYnk4XNH): for example a literal union type +3, two or more literals written +2, two or more literal comparisons +2. A score of 5 or more is a machine; 3 to 4 is a possible machine, drawn faint and never a finding on its own. Machines are found from literal assignments to a status field, React useState plus effects, and SQL that sets a status column. Clusters of booleans read together are scored as one candidate (flag soup). Vendor machines such as Stripe's PaymentIntent show as linked boxes from documented states.

### Runtime data

Runtime data comes from the official Datadog MCP server (core, APM and DBM toolsets), with OpenTelemetry (OTLP file or collector) and a read-only Postgres role as fallbacks. It confirms, ranks and adds evidence to findings; it never creates a finding by itself. Whorl stores aggregates and parameterized query text only, never raw log lines or request data.

## Rules catalog

Rule ids use the prefix **WH** and keep the numbers from the earlier LM catalog (LM012a is now WH012a), so every older doc maps one to one. WH026, WH028 and WH029 are unused and stay reserved. Syntax rules are ast-grep YAML with a must-fire and a must-not-fire fixture each; graph rules (cycles, roll-ups, cross-service, state) are Python. Any edge inferred from a dynamic string caps confidence at Low. Each rule ships a fixed "why this might be wrong" list that the viewer shows.

| ID | Rule | Layer | Base | Detection | Phase |
| --- | --- | --- | --- | --- | --- |
| WH001 | Loop with no reachable exit | L3 | High | No exit statement; condition uses only local un-aliased vars; looser matches report Low | 1 |
| WH002 | Loop condition never changes | L3 | High | Same conservative conditions as WH001 | 1 |
| WH003 | Collection mutated while iterating | L3 | Med | ast-grep | 1 |
| WH004 | Dead branch | L3 | Low | Constant condition, or code after return/throw | 1 |
| WH005 | Loop-invariant expensive call | L3 | Med | Args don't use loop vars; call is I/O or compile | 1 |
| WH006 | Nested loop over the same collection | L3 | Low | ast-grep | 1 |
| WH007 | Swallowed error in a retry loop | L3 | High | catch with no rethrow, log or counter | 1 |
| WH008 | Recursion with no base case | L2 | High | Every path reaches the self-call | 1 |
| WH009 | Unreachable function | L2 | Low | No inbound edge, not an entry or export | 1 |
| WH010 | Import cycle | Modules lens | Med | SCC in the module graph | 2 |
| WH011 | God module | Modules lens | Low | Fan-in and fan-out above p95 | 2 |
| WH012a/b | Retry with no cap / no backoff | L1 | High | Retry edge without `max` / without sleep | 1 |
| WH013 | State with no path to a terminal state | States | Med | Reachable state with no path to terminal | 5 |
| WH014 | Service cycle | L0 | Med | SCC across L0 units | 2 |
| WH015 | N+1 I/O in a loop | L3 | Med | Awaited query or fetch per item | 1 |
| WH016 | Retry without jitter or timeout | L1 | Med | Retry edge missing `jitter` or `timeout` | 1 |
| WH017 | Timer or listener with no cleanup | L3 | Med | setInterval/addEventListener with no matching clear/remove | 1 |
| WH018 | React effect sets its own dependency | L2 | High | useEffect writes state in its deps array, no guard | 1 |
| WH019 | Event or queue feedback loop | L0/L1 | High | subscribes → calls\* → emits to the same literal topic; no hop counter or dedupe | 2 |
| WH020 | Retries stacked across layers | L0/L1 | High | Product of retry caps on a call path above 10, or any uncapped | 2 |
| WH021 | Pagination with no progress guard | L3 | High | Cursor loop with no `prev != next` check and no page cap | 1 |
| WH022a | Unawaited promise in a loop | L3 | High | `forEach(async …)` or a promise not awaited, collected or caught | 1 |
| WH022b | Sequential awaits that could be parallel | L3 | Info | Off by default | 1 |
| WH022c | Unbounded `Promise.all` fan-out | L3 | Med | `Promise.all(items.map(io))` with no limiter | 1 |
| WH023 | Polling with no overlap guard or stop | L3 | Med | setInterval(async) with no in-flight flag; poll with no deadline or abort | 1 |
| WH024 | Cache stampede | L2 | Med | get → miss → expensive call → set, no lock, on a hot path. Opt-in | 5 |
| WH025 | Unindexed filter on a hot query | Data | Med | EXPLAIN plan shows a scan on a hot query signature | 4 |
| WH027 | State write without a state check | Data/States | High | UPDATE of a status column with no current state in WHERE | 4 |
| WH030 | Boolean flag soup | States | Med | 3+ booleans read together in branches, or 2 reset together at 2+ sites | 1 |
| WH031 | Impossible flag combination reachable | States | High | Members written together at one site; another site sets one alone | 1 |
| WH032 | Scattered writers | States | Med | Carrier written from 3+ functions in 2+ modules with no owner | 5 |
| WH033 | Unguarded transition | States | Med | Write `F = v` with `from = *` and v not initial | 5 |
| WH034 | Unknown or misspelled state written | States | High | Literal not in the declared set, or within edit distance 2 of one | 1 |
| WH035 | Dead state | States | Low | Declared state never written, or never compared | 5 |
| WH036 | Non-exhaustive branch over states | States | Med | switch/if chain misses known states with no useful default | 1 |
| WH037 | Status typed as plain string | States | Low | Every write is a literal but the type is string/number or TEXT without CHECK | 1 |
| WH038 | State inferred from which data is present | States | Med | Ordered null-check chain over 2+ fields; a path sets one without clearing another | 5 |
| WH039 | Lifecycle timestamps disagree with status | States | Med | A later `*At` field written where no check requires the earlier one | 5 |
| WH040 | Racing writers with no compare-and-set | States | High | Written from 2+ entry kinds and at least one write is not compare-and-set | 5 |
| WH041 | Side effect fired from a state watcher | States | Med | I/O side effect runs from a watcher on the carrier instead of at the transition | 5 |

Inline suppressions need a reason: `// whorl-ignore WH005: reason="cached upstream"`. A suppression with no reason is itself a finding.

## Architecture

Scripts own the facts, agents own the words. A deterministic engine (`whorl`) scans, parses, builds the graph, runs the rules and writes a SQLite store; an MCP server exposes that store to Claude; a static viewer draws it. Two agents and a handful of skills read the store, explain and fix, and can only write to agent-owned tables through validated MCP tools.

```mermaid
flowchart TD
  repo[Your repo<br/>TypeScript first, Python later] --> engine
  hooks[Hooks<br/>re-check each edited file] -- check --delta --> engine
  rt[Runtime sources<br/>Datadog MCP, OTel, Postgres] --> ingest
  engine[whorl engine<br/>scan, parse, graph, layout, rules, state machines] --> db
  ingest[whorl ingest<br/>aggregates only] --> db
  db[(graph.db SQLite<br/>script-owned: nodes, edges, loops, rule hits, runtime<br/>agent-owned: labels, triage, fixes, tasks)]
  db --> mcp[whorl serve MCP<br/>schema, id and quote checks]
  db --> viewer[Viewer v4.28 port<br/>graph.json + findings.json]
  db --> ci[whorl ci<br/>SARIF, baseline, PR comment]
  mcp -- reads --> claude[Skills, Auditor, Fixer<br/>Fixer works in a worktree]
  claude -- validated writes --> mcp
```

The engine and ingest fill one SQLite store; the MCP server, viewer and CI only read it, and Claude writes back only into agent-owned tables.

### Repository layout

The layout mirrors Claude-Quorum (manifests in `.claude-plugin/`, one folder per agent and skill, `hooks/hooks.json` calling scripts through `${CLAUDE_PLUGIN_ROOT}`, a `SKILL.md` wrapper plus `steps.md` for long skills, bats-tested hooks, an `evals/` suite and a CI that runs `claude plugin validate --strict`). One deliberate difference: Whorl has **no top-level `bin/`**, because claude.ai and Cowork refuse plugins that ship one. The CLI lives in `engine/` and skills call it by path.

```
whorl/
├── .claude-plugin/
│   ├── plugin.json            # name "whorl", version, description, keywords, userConfig
│   └── marketplace.json       # one-plugin marketplace, source "./"
├── .mcp.json                  # server "whorl": engine/whorl serve
├── agents/
│   ├── auditor.md
│   └── fixer.md
├── skills/
│   ├── map/  audit/  fix/  open/  baseline/  review-pr/  ingest/   # user-run: SKILL.md + steps.md
│   ├── explore/               # Claude-run: how to query the graph
│   ├── whorl-laws/            # Claude-run: what Whorl is, which command comes next
│   └── label-clusters/        # context: fork, small model
├── hooks/
│   ├── hooks.json
│   ├── session-start.sh  post-edit.sh  stop-delta.sh  subagent-cite.sh  save-report.sh
│   └── band/                  # optional hooks module (TS): status band "map: 12 files stale"
├── engine/
│   ├── whorl                  # launcher (sh): runs the Python package with its pinned deps
│   ├── whorl/                 # scan, parse, graph, layout, rules, state, verify, ci, sarif, serve, ingest, export
│   ├── rules/WH0xx.yml        # ast-grep rules
│   ├── rules/fixtures/WH0xx/  # fire.* and nofire.* per rule
│   └── schema/*.schema.json   # graph, findings, MCP write payloads
├── viewer/
│   ├── src/                   # ported from the v4.28 prototype, split by its section banners
│   ├── build.mjs              # bundles one self-contained index.html
│   └── dist/index.html        # committed build output, copied into .whorl/view/
├── fixtures/shopfront/        # sample TypeScript app that reproduces the demo's findings
├── tests/                     # pytest (engine), bats (hooks), Playwright (viewer)
├── evals/                     # case.yaml + prompt.md + graders/ + scaffold.sh, run.sh
├── guides/  assets/           # docs; diagrams in light and dark SVG
├── .github/workflows/ci.yml
└── CLAUDE.md  PRD.md  README.md  CHANGELOG.md  CONTRIBUTING.md  LICENSE
```

### Components

| Component | What it does | Built with |
| --- | --- | --- |
| `whorl` CLI | `map`, `check --delta`, `serve`, `verify`, `ci`, `sarif`, `baseline`, `ingest`, `excerpt`, `export --mermaid`, `open` | Python 3.11+, tree-sitter, ast-grep, stdlib sqlite3 |
| Graph store | `.whorl/graph.db`, re-indexed by file hash; exports `graph.json` and `findings.json` for the viewer | SQLite |
| MCP server | `whorl serve` over stdio, declared in `.mcp.json` | MCP Python SDK |
| Viewer | Static single-file HTML that loads `graph.json` and `findings.json`; no server needed | Vanilla JS + SVG, ported from the prototype |
| Hooks | Keep the map fresh, report deltas, check agent citations, save agent reports | bash + jq, like Quorum |
| Agents | Auditor (triage, explain) and Fixer (patch in a worktree) | Claude Code subagents |
| Skills | User commands and Claude-run guidance | `SKILL.md` + `steps.md` |

### Commands

| Command | Does |
| --- | --- |
| `/whorl:map` | Index the repo, run rules, print first findings, write the viewer |
| `/whorl:audit [filter]` | Run the Auditor on open findings: false-positive triage and one-paragraph explanations |
| `/whorl:fix <finding>` | Run the Fixer in a worktree, then `whorl verify`; show diff and receipt; accept or reject |
| `/whorl:open [node or finding]` | Open the viewer at a node, finding or layer |
| `/whorl:baseline` | Accept current findings so later runs show only new ones |
| `/whorl:review-pr [PR]` | Explain only the findings new in a PR (used by the CI action) |
| `/whorl:ingest [datadog or otel or postgres]` | Pull runtime aggregates into the store for Runtime, Data, heat and play-through |

### Agents

| Agent | Model | Tools | Rules |
| --- | --- | --- | --- |
| `auditor` | opus, effort high | whorl MCP read tools, `post_triage`, `post_label`, Read, Grep | Marks likely false positives with a reason; cannot delete hits; every claim cites a node or hit id |
| `fixer` | opus, `isolation: worktree`, `maxTurns` capped | whorl MCP tools, `post_fix`, Read, Edit, `Bash(whorl *)`, the repo's test command | One finding per run; calls `whorl verify`; one retry if the fix trips another rule |

**Blackboard.** Agents never call each other. Script-owned tables (`nodes`, `edges`, `loops`, `rule_hits`, `rt_*`, `db_*`) are read-only to agents. Agent-owned tables (`labels`, `triage`, `fix_proposals`, `tasks`) record `agent` and `graph_rev`. The MCP write tools reject a payload that fails its JSON Schema, cites an id not in the current `graph_rev`, quotes code that does not byte-match `whorl excerpt`, or tries to delete a hit. That is how "agents never invent facts" is enforced by scripts, not prompts.

**MCP tools.** Read: `whorl_context(file, symbol)` (about 300 tokens of callers, loops, open findings and impact; call before editing), `query`, `path`, `callers`, `impact`, `findings`, `excerpt`. Write: `post_label`, `post_triage`, `post_fix`, `claim_task`.

### Hooks

| Event | Script | Behaviour |
| --- | --- | --- |
| SessionStart | `session-start.sh` | One line of context, such as "Whorl: map 12 files stale, 3 High open" |
| PostToolUse `Write\|Edit` | `post-edit.sh` | `whorl check --delta --files <path>`; silent unless a new High or Medium appears; slow graph rules run async |
| Stop | `stop-delta.sh` | Session delta ("Resolved WH012a, introduced none"); blocks once if a new High was introduced, guarded by `stop_hook_active` |
| SubagentStop `^whorl:(auditor\|fixer)$` | `subagent-cite.sh` | Runs `whorl verify --agent`; blocks once if the final text has uncited claims |
| SubagentStop | `save-report.sh` | Saves an agent's report to the `Report file:` path, as in Quorum |

### Data model

- **Node**: `id` (stable hash of kind + qualified name), `layer`, `kind` (service, external, queue, db, flow, step, function, block, loop-head, state), `label`, `llm_label?`, `file`, `lines`, `parents[]`, `pos {x,y}`, `tags` (io, wait, effect, entry), `module`, `repo`, `tech[]`.
- **Edge**: `from`, `to`, `kind` (call, async\_call, http\_call, emits, subscribes, reads, writes, throws, retry, continue, back, transition), `source` (static or trace), `topic?`, `max?`, `backoff?`, `jitter?`, `timeout?`, `count`.
- **Loop**: `id`, `kind`, `witnesses {L0..L3}`, `exits[]`, `async` (sync, async, mixed), `implemented_by`, `realizes`.
- **Finding**: `id` (fingerprint), `rule`, `loop`, `path[]`, `why[]`, `assumptions[]`, `confidence`, `base_severity`, `severity`, `status`, `dismiss {reason, note, by}`, `triage {fp_reason?, explanation, agent, graph_rev}`, `marks[] {file, line, col_start, col_end, kind, step?, note}`, `runtime?`.
- **Machine**: `id`, `carrier`, `score`, `states[] {name, initial, terminal, dead, unknown}`, `transitions[] {from, to, writer, guarded, seen_in}`, `flags?`.
- **Runtime**: `rt_metrics`, `rt_edges`, `traces`, `log_patterns`, `db_queries`, `db_plans`, `db_schema`, each with source and time window.

### Files Whorl writes in a repo

| Path | Committed |
| --- | --- |
| `.whorl/config.toml` (rule severities, thresholds, entry-point hints, languages, fail-on, latency budgets) | Yes |
| `.whorl/overrides.json` (flow renames, layout pins) | Yes |
| `.whorl/baseline.json` (accepted fingerprints) | Yes |
| `.whorl/graph.db`, `graph.json`, `findings.json`, `view/`, `ingest.log` | No (Whorl writes `.whorl/.gitignore`) |

Personal settings live in `userConfig`: `open_viewer` (never, ask, always), `auto_refresh`, `agent_depth` (scripts only or full), `auditor_model`, `fixer_model`, `label_model`. Parse caches go in `${CLAUDE_PLUGIN_DATA}`.

## Viewer requirements

The viewer is the v4.28 prototype running on real data. Build it by porting the prototype's code, not by redesigning it: split `prototype/whorl-demo-v4.html` along its section banners (state and derived data, map drawing, chrome, outline, findings panel, console, app shell, actions), replace the inline sample graph (`const G=`) with a loader for `graph.json` and `findings.json`, and keep every behaviour below. Sample "Shopfront" data moves to `fixtures/shopfront/` and becomes the viewer's test data.

### Shell and navigation

- Canvas app: the map fills the window, the page never scrolls, all chrome floats (Figma UI3 / tldraw pattern).
- Top left: app menu (Whorl ▾) and breadcrumb; the root crumb on the System layer is one large system-switcher button, deeper layers get a separate chevron. The switcher lists the overview, each service with flow count and worst finding, state machines, data map, integrations and trace-only services.
- Top right: search (⌘K or Ctrl+K by OS, or /), branch-diff chip, inspector toggle. Keycaps hidden on touch-only devices.
- Left: Layers panel (O) with the four-layer switch and outline tree (ARIA tree). Right: resizable inspector (I) with a drag handle, full-screen button and Esc, width remembered.
- Inspector tabs: Findings (list, then detail with "‹ All findings"), Code (synced hover with the map, code marks drawn), Health, Stack (tech stack and version drift across repos).
- Bottom: tool bar (Select, Hand, Findings only, Modules, Heat, Wires, State, Console, Copy Mermaid, ▶ Play), zoom % menu with chevron, canvas background menu, and the layer stepper (▲ n/4 ▼).
- Minimap on by default on desktop (M toggles, remembered): whole layer, viewport window, click to glide, drag to pan, wheel to zoom, arrow keys pan; fit reserves its height.
- Scroll wheel zooms by default (setting to turn off); trackpad and Shift+scroll pan; Space+drag and H pan; V selects.
- Crossing a layer: double-click, Enter, or keep zooming into a box (fill ring). Zoom out past fit goes up. Esc closes, then deselects, then goes up. Entering a layer pushes history, so Back goes up.
- Selected box: glass selection bar (Open, findings, Code, What Claude sees, ⋯), right-click menu, hover cards on every badge and chip (`data-tip`).
- Ctrl+\ hides all panels.

### Map drawing

- Blueprint-style nodes: 200 × 108 boxes with a 28 px kind-coloured title bar, kind badge, logo or generic pictogram, sub line, chip row and drill button; database boxes are cylinders.
- Exec pins (triangles) and data pins (dots); right-out, left-in routing on an orthogonal gutter router with label-aware gaps, 16 px lanes, rip-up and reroute, reroute knots on 3+ bend wires, labels lifted above wires.
- Wire colour by edge kind; red and amber are reserved for findings. Severity shows as a solid outline plus glow, never a dashed edge (dashes only for external or trace-only).
- Comment boxes from `#region`, module folders and label-clusters; tap header to collapse; auto-collapse below 25% zoom.
- Semantic zoom with hysteresis (far below about 72%, very far below about 25%); far cards stay rich (tint, icon badge, footer, score ring).
- Concentric border radius tokens: inner radius = outer − padding − border, floor R/2. New nested rounded UI must use these tokens.
- Brand marks from Simple Icons (CC0) on a light tile; generic pictogram when no open mark exists.
- Canvas background: dots, grid or plain, in neutral, paper, slate or blueprint.

### Views, lenses and play-through

- Views Logic, Runtime, Data, States on keys 1 to 4, as in Product scope.
- Lenses Heat (T), Modules, Findings only (F), Wires (W) each with its entrance and its reverse exit animation (v4.27 and v4.28).
- State notation: rounded state boxes, initial dot, double-border terminal, grey dashed dead, red dashed unknown or impossible, red dashed "any state" arrows, writer-labelled transitions, flag-combination grid, violet "◆ Machine → STATE" chips on writers.
- Play-through (P): scenario picker, step controls, scrubber with error and slow ticks, speed 0.5× to 4×, token along arrows across layers, captions, state chip. Scenarios from traces when runtime is connected, else from static paths.
- Integrations dialog with source chips (for example "Datadog · prod"); "seen in production" blocks and trace waterfall in finding detail.

### Phone (760 px or narrower)

- Top bar (‹ up, title opens switcher, search, ⋯), bottom sheet with peek, half and full snap points and tabs (Findings, Code, Layers, Console).
- Gestures: drag pans with momentum, pinch zooms (damped, layer change only on lift with a full ring), double-tap enters, long-press opens the action sheet, two-finger tap goes out.
- Portrait uses top-to-bottom layout; fit floor 0.28; 40 px or larger touch targets; no browser pinch or pull-to-refresh on the canvas; no minimap.

### Motion and accessibility

- One set of motion tokens (Material 3 style curves; 110, 180, 260 and 360 ms). Layer change redraws once; look-only changes crossfade (220 ms); entry animations keep one clock across redraws. Everything is off under `prefers-reduced-motion`.
- WCAG 2.1 AA contrast in light and dark themes, 12 px minimum text, visible focus, every control reachable by keyboard, ARIA tree for the outline.

### Viewer quality gates

The prototype's inspection scripts become Playwright tests that run on the Shopfront fixture across every layer × view × theme × device × zoom step: zero overlap issues (text on text, wire through label, wire through box, shape outside outline, label on border, wires too close), no title below its minimum pixel size, no blink during layer transitions (render count per transition), and an axe-core AA pass.

## Quality bars and success measures

### Performance targets

| Measure | Target |
| --- | --- |
| First findings on about 50k lines of TypeScript | Under 60 s, printed before flow naming finishes |
| `whorl check --delta` for one edited file (PostToolUse) | Under 1.5 s for syntax rules; graph rules async |
| Re-index after a 10-file change | Under 5 s, by file hash |
| `whorl_context` reply | About 300 tokens, under 200 ms |
| Viewer first paint with 2,000 functions | Under 1 s; about 40 nodes per level before grouping |
| Viewer interaction | 60 fps pan and zoom on a 2020 laptop; one redraw per layer change |

### Correctness

- Same commit, same output: node ids, fingerprints, positions and code marks are deterministic. CI checks this by running `whorl map` twice on the fixture and diffing.
- Every rule has must-fire and must-not-fire fixtures. A rule ships only when its false-positive rate on three real open-source repos is under 20% after Auditor triage (measured by hand-labelling a sample of 20 hits).
- No finding without a `path[]` and at least one `cause` mark.

### Privacy and safety

- Everything runs locally. No network calls except the user-connected integrations in `/whorl:ingest`.
- Runtime ingest stores aggregates and parameterized query text only, never raw logs, request bodies or user data; Postgres access is read-only.
- Agents cannot change script-owned data. The Fixer works only in a worktree and never merges.
- Whorl never reads `.env` or credential files.

### Compatibility

- macOS, Linux, and Windows under Git Bash (as in Quorum). Python 3.11+. Every text file is LF (`.gitattributes`).
- Passes `claude plugin validate --strict`. Works in Claude Code CLI, desktop and claude.ai/Cowork (hence no `bin/`).

### Success measures (first 90 days after release)

- Time to first finding on a new repo: median under 60 s.
- Findings marked false positive by the Auditor or a person: under 20%.
- Fixes accepted out of fixes proposed: over 50%, each with a passing receipt.
- Repos that keep Whorl in CI after their first PR comment: tracked by hand from the issues and stars; no telemetry.

## Build plan

Six phases, each ending in a gate that must pass before the next starts. Each numbered step is sized for one pull request. Phase 0 makes the prototype run from data files, so every later phase shows up in a viewer that already looks finished.

```mermaid
flowchart LR
  P0[0 Skeleton and viewer<br/>gate: screenshot diff under 1%] --> P1[1 Loops you can see<br/>gate: findings under 60 s]
  P1 --> P2[2 Flows and system<br/>gate: PR comment works]
  P2 --> P3[3 Fixes with receipts<br/>gate: 7 of 10 fixes verify]
  P3 --> P4[4 Runtime and data<br/>gate: 90% of spans matched]
  P4 --> P5[5 States and Python<br/>gate: same bars as TypeScript]
```

Read left to right, then down and back: each diamond is a gate that must pass before the next phase starts.

### Phase 0: Skeleton and viewer port

Goal: an installable plugin that opens the v4.28 viewer on the Shopfront fixture, loaded from `graph.json`.

1. Scaffold the repo per the layout above: `plugin.json`, `marketplace.json`, empty agents and skills with frontmatter, `hooks/hooks.json`, `.gitattributes`, `CLAUDE.md`, `PRD.md`, CI running `claude plugin validate --strict`, pytest, bats and shellcheck on Linux and macOS.
2. Write `engine/schema/graph.schema.json` and `findings.schema.json` from the Data model section; add a validator command `whorl validate`.
3. Extract the prototype's sample data into `fixtures/shopfront/graph.json` and `findings.json` (rename LM ids to WH), and make them pass the schemas.
4. Port the viewer into `viewer/src/` along the prototype's section banners; add `build.mjs` (esbuild) to emit one self-contained `dist/index.html`; replace `const G=` with a loader.
5. Port the prototype's inspection checks to Playwright (`tests/viewer/`) and the per-render blink detector.
6. `/whorl:open` copies `dist/index.html` and the JSON files into `.whorl/view/` and opens it.

Gate:

- [ ] `claude plugin validate --strict .` passes in CI
- [ ] The built viewer on the fixture is visually identical to the v4.28 prototype (screenshot diff per layer and view under 1% of pixels)
- [ ] Playwright inspection reports zero issues; axe-core AA passes

### Phase 1: Loops you can see (TypeScript)

Goal: `/whorl:map` on a real TypeScript repo shows the Function and Loop layers with Phase 1 findings, kept fresh by hooks, usable in CI.

1. `scan` (gitignore-aware, file hashes) and `parse` (tree-sitter TypeScript/TSX, cached in `${CLAUDE_PLUGIN_DATA}`).
2. `graph`: functions, calls (static, plus labelled unresolved dynamic), loops with basic blocks; loop identity records; SQLite store with `graph_rev`.
3. `layout`: deterministic positions per layer, kept across rebuilds via `overrides.json` pins; port the prototype's router (`4b-route`) to run at build time where possible.
4. Rules engine: ast-grep runner, fixtures harness, severity formula, fingerprints, code marks. Rules WH001–WH009, WH012a/b, WH015–WH018, WH021–WH023, one rule per PR with its fixtures.
5. State rules that need only the syntax tree: WH030, WH031, WH034, WH036, WH037, plus candidate scoring for the States index (read-only, no lens yet).
6. `export` to `graph.json` and `findings.json`; viewer shows real Function and Loop layers, Findings and Code tabs with marks.
7. `whorl serve` MCP with the read tools and `post_triage`, `post_label`; JSON Schema and id checks on writes.
8. Hooks: SessionStart, PostToolUse delta check, Stop delta, SubagentStop citation check, save-report.
9. `whorl ci`, `baseline`, `sarif` (2.1.0 with `partialFingerprints` and `codeFlows`), inline suppressions with reasons.
10. Auditor agent, skills `map`, `audit`, `open`, `baseline`, `explore`, `whorl-laws`; evals for each.

Gate:

- [ ] First findings under 60 s on a 50k-line open-source TypeScript repo
- [ ] Every Phase 1 rule has passing must-fire and must-not-fire fixtures and under 20% false positives on 3 real repos
- [ ] `whorl map` twice on the same commit gives byte-identical `graph.json` and `findings.json`
- [ ] An Auditor write that cites an unknown id or misquotes code is rejected (test)
- [ ] SARIF uploads to GitHub code scanning on a test repo

### Phase 2: Flows and system

Goal: the System and Flow layers on real repos, with async edges, the Modules lens and PR comments.

1. Entry-point detectors for Express, Next.js route handlers and BullMQ workers (Guess: pick by the first test repos).
2. Flow builder: one flow per entry point, notable steps only, roll-ups, multi-parent breadcrumbs.
3. System builder: deployable units from package and deploy manifests, externals from SDK imports, repos as System-layer modules, tech stack from lockfiles.
4. Async edges on constant topics and keys; event-loop detection.
5. Rules WH010, WH011, WH014, WH019, WH020; Modules lens on real data.
6. Branch diff (`--base`), sticky PR comment with a Mermaid slice of about 25 nodes, `review-pr` skill and an example GitHub Actions workflow.
7. `label-clusters` skill (forked, small model) for friendly flow and system names, stored in `labels`.

Gate:

- [ ] On 3 real repos, every HTTP route and queue consumer appears as a flow
- [ ] A PR that adds a retry with no cap gets a sticky comment with the new finding and a slice
- [ ] Zoom trail from a System badge to the loop's line of code works on real data

### Phase 3: Fixes with receipts

Goal: `/whorl:fix <id>` produces a verified patch in a worktree.

1. `whorl verify`: re-run rules and the repo's tests in the worktree; write a receipt (target rule before and after, findings introduced, side-effect fixes, test result).
2. Fixer agent with `isolation: worktree` (set `worktree.baseRef` to head or create the worktree in `whorl`), `post_fix`, one retry when it trips another rule.
3. `fix` skill: show the diff and receipt; Accept merges the branch, Reject asks for a one-line reason and marks the finding `wontfix`.
4. Fix ladder for state findings (name states, exhaustive branches, collapse flags, one transition function, compare-and-set, move side effects, then a library).
5. Viewer: fix preview in finding detail; "Fix with Claude" copies the command.

Gate:

- [ ] On 10 seeded fixture findings, at least 7 fixes pass verify with no new findings
- [ ] The Fixer never edits the main working tree (test)

### Phase 4: Runtime and data

Goal: Runtime and Data views, the heat map and play-through on real production data.

1. `ingest` skill and `whorl ingest` backed by the official Datadog MCP server (spans, traces, logs, DBM), writing `rt_*` and `db_*` tables with a 24 h default window.
2. OpenTelemetry fallback (OTLP file or collector) and read-only Postgres (schema, `pg_stat_statements`, EXPLAIN).
3. Span-to-box matching by route, span name and code location; unmatched resources to `ingest.log`.
4. Rules WH025 and WH027; "seen in production" blocks and trace waterfalls on findings.
5. Runtime view, Data view, heat map health scores and play-through scenarios from traces, on real data.

Gate:

- [ ] On a demo app with OTel, at least 90% of spans match a box
- [ ] No raw log line or request value is stored (test over the database)
- [ ] Runtime never creates a finding by itself (test)

### Phase 5: State machines and breadth

Goal: the full States view and state lens, the remaining rules, and Python.

1. Machine extraction from React useState plus effects and SQL status updates; transitions labelled by writer; vendor machines (Stripe PaymentIntent).
2. State lens and the States view on real data; rules WH013, WH032, WH033, WH035, WH038–WH041.
3. WH024 cache stampede (opt-in).
4. Python support: tree-sitter Python, FastAPI, Django and Celery entry points, the L3 rules that apply.
5. Optional: Cytoscape renderer for very large views; localhost bridge for live refresh.

Gate:

- [ ] Candidate scoring finds every machine in the criteria doc's examples and no possible machine is raised as a finding
- [ ] Python fixture repo passes the same determinism and false-positive bars as TypeScript

## Decisions, guesses and risks

### Decided by Sylvia

- The name is Whorl; commands are `/whorl:*`.
- Two agents (Auditor, Fixer) plus skills; Guide, Cartographer and Summarizer are skills.
- The v4.28 prototype is locked as the UI reference.
- Syntax-only state rules (WH030, WH031, WH034, WH036, WH037) ship in Phase 1.
- Use Claude-Quorum's plugin patterns.

### Chosen in this PRD (change any of these before Phase 0)

- Rule prefix `WH` with the old numbers; CLI and MCP server named `whorl`; repo folder `.whorl/`.
- Engine in Python 3.11+ with tree-sitter and ast-grep; hooks in bash + jq like Quorum; viewer stays vanilla JS from the prototype.
- Runtime and data become their own phase (4), ahead of the rest of the state family and Python (5).

### Still guesses

- 60 s first-findings target, about 40 nodes per level, severity weights, heat-map weights and buckets.
- Express, Next.js and BullMQ as the first entry-point detectors.
- Haiku for flow labels; Datadog first, ahead of OTel.
- State candidate threshold 5; the 24 h runtime window; latency budgets per route in `config.toml`.
- How Python dependencies install on a user's machine (bundled wheel cache in `${CLAUDE_PLUGIN_DATA}` or `uv`).

### Open questions

- Which real repo is the first test subject after the Shopfront fixture?
- Is the plugin public on a marketplace from day one, or private until Phase 2?

### Risks

| Risk | Mitigation |
| --- | --- |
| False positives erode trust | Conservative rules, confidence caps for dynamic edges, Auditor triage, 20% bar per rule before shipping |
| Python install friction for a plugin | Single launcher script with pinned deps and a clear first-run message; test on clean macOS, Linux and Windows |
| Prototype code is hard to port (436 KB, one file) | Phase 0 ports it unchanged behind a data loader, guarded by screenshot diffs and inspection tests |
| Large repos overwhelm the map | Roll-ups, about 40 nodes per level, comment boxes, Cytoscape fallback in Phase 5 |
| Runtime matching is wrong | Unmatched spans go to `ingest.log`; runtime can only confirm or rank |

## Handoff to Claude Code

Put this document in the new repo as `PRD.md`, and start `CLAUDE.md` with the lines below. Then work one phase at a time, one numbered step per pull request, and do not start a phase until the previous gate passes.

```markdown
# Whorl
Claude Code plugin: zoomable map of an app's logic loops with deterministic bad-logic findings.
Read PRD.md before any change. The UI reference is prototype/whorl-demo-v4.html (v4.28): port, don't redesign.

## Rules
- Scripts own facts, agents own words. No finding without path[] and a cause mark.
- Deterministic output: same commit -> byte-identical graph.json and findings.json.
- No top-level bin/. CLI lives in engine/; skills call it by path.
- Every rule ships with fire and nofire fixtures. Rule ids are WH###.
- Follow Claude-Quorum conventions for manifests, hooks, skills (SKILL.md + steps.md) and evals.
- Work one PRD build-plan step per PR. Do not start a phase before its gate passes.

## Checks
claude plugin validate --strict .
pytest engine/ && bats -r tests/ && shellcheck hooks/*.sh engine/whorl
npm --prefix viewer run build && npx playwright test tests/viewer
```

The `prototype/` folder (the v4.28 HTML and `notes/`) ships beside this PRD and goes into the repo unchanged, so Claude Code can read the reference.
