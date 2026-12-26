# Whorl: product requirements and build plan

Version 1.3 · 23 December 2026 · Living copy: https://claude.ai/artifact/Lg7RWpDNKb8LMvzvtQQKX7

## Overview

Whorl is a Claude Code plugin that maps an app's logic as an interactive, zoomable map, from the whole system down to a single loop, and flags bad logic in those loops with evidence. Deterministic scripts build the map and find the problems; an agent and a set of skills explain and triage them. Whorl surfaces issues and makes the code easier to understand; it does not fix anything or suggest fixes. This document is the build contract: the product requirements, then a phased plan that Claude Code can implement phase by phase.

**Design sources of truth.** Two references, each for its own half of the UI:

- **How it looks:** the [Exocortex design system](https://claude.ai/artifact/Ft8DyczDQaPvmu9kB6TkTa) and the [Whorl mockup boards](https://claude.ai/artifact/6hqkkk8BBnS47zmnPdhQZ3) drawn with it. They set colour, type, borders, shadows, icons, severity marks and node style.
- **How it behaves:** [Whorl demo v4.28](https://claude.ai/artifact/6Fdq9NJXdb5kMBTTnipmSW), in this repo at `prototype/whorl-demo-v4.html`. It sets layout, navigation, shortcuts, gestures, zoom rules, wire routing and motion timing. It stays locked: read it, never edit it.

Where the demo and the boards disagree on look, the boards win. Where they disagree on interaction, the demo wins, unless this PRD says otherwise. On data, rules and phases, this PRD wins. Earlier decisions come from [Spec v0.2](https://claude.ai/artifact/4cpFCVwrJ342tePQGgqRfq), the [implicit state machine criteria](https://claude.ai/artifact/TnqvF6H5AjM5fcVYnk4XNH) and the [similar-tools research](https://claude.ai/artifact/FZoLkT7SZ4L1sTL3Cf3vDs). Plugin structure follows [Claude-Quorum](https://github.com/SimplySylvia/Claude-Quorum).

### The problem

The bugs that hurt most in production are loops: a retry with no cap, a queue that feeds itself, a poll that overlaps, a status field that can be written from any state. They are hard to see because they span files, services and layers. Linters see one file; architecture diagrams see boxes but not behaviour. The [research](https://claude.ai/artifact/FZoLkT7SZ4L1sTL3Cf3vDs) found no tool that combines multi-level zoom with loop-focused findings.

### Goals

- Show any repo's logic at four zoom layers (System, Flow, Function, Loop), with one identity per loop across layers, and a fifth layer above them (Platform) for where it all runs.
- Find bad logic with deterministic rules that cite file, line and an evidence path. No finding comes from a model alone.
- Make the codebase easier to understand: plain names, what each part does, and what a request touches on its way.
- Let Claude explain and triage findings. Whorl surfaces an issue and stops there; see "Whorl surfaces, it does not fix".
- Give the same map for the same commit, every time and on every machine, with no model involved.
- Redraw the map as each commit lands, and use the commit history as a timeline to go back through.
- Put a picture in a pull request's description when the change is hard to follow in words.
- Lay production data (Datadog or OpenTelemetry) over the map as heat when it is available, to confirm and rank findings, never to invent them.

### Non-goals (v1)

- A general architecture-diagram or documentation tool.
- Hosted service, accounts or telemetry. Everything runs locally; the viewer is a static file.
- Languages beyond TypeScript/JavaScript (Phase 1) and Python (Phase 6).
- Reviewing pull requests or failing builds. That work is set aside; see "Set aside for later".
- Fixing code, or suggesting how to. That is Quorum's job, or the person's.

### Whorl surfaces, it does not fix

Decided on 23 December 2026. Whorl shows how the code works and where it goes wrong. It never edits code, never runs a fix and never suggests one.

- **A finding says** what happens, where, what was checked, what it leads to and why it might be wrong. It may name what is absent ("nothing limits this retry"), because that is a fact about the code. It never says what to write instead.
- **No Whorl agent can edit.** No agent, skill or MCP tool it ships has write access to the repo's code, and there is no fix command.
- **Hooks report and never steer.** They state the finding. They don't ask Claude to change anything and they never block a turn.
- **Handing over is the person's move.** "Copy for Quorum" copies the finding with its evidence, to paste into Quorum or anywhere else. Whorl works fully without Quorum.
- **Closing is automatic.** When the code changes and the rule no longer matches, the finding is marked fixed, whoever fixed it.
- **Later:** Whorl can open an Impulse ticket when an issue appears. Not in this plan.

### The MVP

The first release is Phases 0 to 3: the full visual page, where a person can navigate a codebase from System to a line of code and understand how it works, watch the map change with each commit, go back through earlier commits, with production data laid over it as heat when a source is connected. Platform, pull request pictures, the full States view and Python come after it.

## Users and core stories

The primary user is a developer working in Claude Code on a codebase they did not fully write. The secondary user is a reviewer or tech lead who sees Whorl's pictures in a pull request.

| Who | Story | Done when |
| --- | --- | --- |
| Developer, first run | I run `/whorl:map` and see the worst loops in my repo within about a minute | First findings print in the terminal under 60 s on about 50k lines; the viewer opens on the System layer |
| Developer, exploring | I zoom from a red badge on a service down to the line of code that causes it | One trail from System to Loop, each step a click or a zoom; the inspector's Code tab shows the marked lines |
| Developer, asking | I ask "why does checkout retry forever?" in plain words | Claude answers from the graph, citing node ids, with a small Mermaid slice and a viewer link |
| Developer, new to the code | I want to know what this service does and what happens when someone checks out | Every box has a plain name and a short line on what it does, marked as Claude's words; a flow can be followed from entry to reply |
| Developer, acting on a finding | I want to hand an issue to whoever fixes it, with the evidence | "Copy for Quorum" copies the path, the lines and what was checked; after the code changes, the next map marks the finding fixed |
| Developer, building | I keep the page open and see the map change with each commit | A normal commit shows on the open page within about 2 seconds; what changed is lit, and nothing else moves |
| Developer, looking back | I want to see how the code got this way | A timeline of commits; pick one and the whole map is as it was then, and picking the newest brings back exactly today's map |
| Developer, editing | While Claude edits code, I want to hear only when it makes a loop worse | The PostToolUse hook stays silent unless a new High or Medium finding appears |
| Developer, opening a PR | Claude adds a picture to the description when my change is hard to follow in a diff | `pr-diagram` starts by itself, draws the changed part from the graph as a PNG, and places it after the words it explains; a small change gets no picture |
| Reviewer | I can see what changed in a loop, a path or a deployment without holding both versions in my head | Before and after are two clearly separate halves, no name is cut off, and measured numbers are never mixed with estimates |
| Developer or on-call engineer | I want to see where each service runs and whether the code fits it | The Platform layer places every service on its Terraform or similar resource, and names both lines when code and platform disagree |
| On-call engineer | I want to see which loops are slow or failing in production | `/whorl:ingest` fills the Runtime view, heat map and "seen in production" blocks from Datadog or OTel |

## Product scope

Whorl has five zoom layers, four views and four lenses. Platform arrives in Phase 4; until then the map has four layers and the layer stepper says so. Layers nest (every node has a parent above it); views change what the map measures; lenses are overlays you toggle on any layer.

### Zoom layers

| Layer | A node is | An edge is | Loops you see |
| --- | --- | --- | --- |
| Platform | A deployed resource (service, worker, load balancer, database, queue, bucket), grouped by network and account | Traffic or access that both the code and the network rules allow | None of its own; findings from the layers below roll up to it |
| L0 System | Deployable unit or external system (web app, worker, queue, database, Stripe) | calls, http, publishes/subscribes, reads/writes | Event loops through a queue, service ping-pong |
| L1 Flow | One flow per entry point (route, job, consumer, CLI), named from the route string. Only notable steps: I/O, emits, branches on status, loop headers | Hand-offs, including async and event edges | Retry and poll loops, state cycles, effect loops |
| L2 Function | A function or handler, each loop inside drawn as a ring | Calls (static, plus labelled unresolved dynamic calls) | Recursion, call cycles, loop rings |
| L3 Loop | Basic blocks of one loop; everything else collapsed to enter and exit | Branch, back-edge, early exit, throw | for, while, retry and pagination loops |

**Folders and files are a second way in.** The map starts with System, and each app there opens its lists of flows (web routes by their path, queue workers, timed jobs) and its folder. One more box leads to all folders at L0 and their files at L1, so every function is reached. A wire between two of them counts the calls. A repo with no app in it, such as a library, starts with its folders. Flows that no app reaches have their lists there.

**Platform sits above L0.** It is stored as `platform`, so L0 to L3 keep their numbers in the schema and the rules. The map still opens on System, and Platform is one step up from there (Esc, the layer stepper, or zooming out). With several platforms, such as Terraform beside Docker Compose, the first picture has a box for each. A resource that runs an app opens System with that app selected. The findings of an app show on what runs it. All secrets share one box, with their names only. A service without TypeScript, such as one in Java, isn't on the map, so the resource that runs it names its folder and says so. A resource that nothing can be matched to says that too. For an app with no resource, `whorl platform` asks "where does this run?" and its box says "not said in the repo".

**Zoom contract.** A node may have several parents (a helper shared by three flows); the breadcrumb follows the path taken and a "shared by 3 flows" chip switches. Edges roll up into weighted edges; findings roll up as the worst computed severity beneath a node. Async edges match only on constant topic or key strings; unresolved topics are labelled, never guessed, and a loop that closes only through an async edge is an event loop, drawn dashed. Box positions follow the rules under "Same commit, same map".

**Loop identity.** Each loop is one record with a `kind` (retry, poll, event, recursion, iteration, pagination, state-cycle, effect), one witness cycle per layer, and `implemented_by` (down) and `realizes` (up) links. A finding is one loop seen at several depths, never one finding per layer. The viewer shows this as the loop stack strip.

### Views (tabs above the map, keys 1 to 4)

- **Logic**: the zoom layers.
- **Runtime**: the same map with p95, calls per second and error rate per box, traffic bands sized by call rate, an over-budget glow, and services and arrows seen only in traces, which say so in words.
- **Data**: code that queries on the left, tables on the right; each arrow is a query signature with SQL, rate, p95 and plan. Database boxes are cylinders.
- **States**: an index of detected state machines, each opening as its own map of states and transitions.

### Lenses (toggles on any layer)

- **Heat map** (T): health score 0 to 100 per box from runtime p95 against budget, errors, lag and rolled-up findings; blended field, hot wires, score rings and a heat key. Production data joins the score only when a source is connected. Without one, the score uses findings only, says so, and offers to connect a source.
- **Modules**: tinted regions around nodes of the same package or folder (repos at the System layer), with name tabs and a module key. Import cycle and god module rules show here: on a folder's picture, the regions are the boxes in the same import circle. A picture has at most eight modules; with more, folders are put together under the one they share.
- **Findings only** (F): dims everything without a finding.
- **Wires** (W): per-kind wire toggles with a How-to-read key.

### Findings

Every finding carries an evidence path (ordered nodes and edges with file:line), the facts that matched, its assumptions, a confidence (high, medium, low), and a stable fingerprint (rule + node id + normalized code hash, never line numbers). Severity is computed: `base impact × reach × confidence`. A high-impact, low-confidence hit shows as "Medium (unconfirmed)". Each finding also carries code marks written by the rule (`cause`, `effect`, `missing`, `guard`, `span`) that the Code tab draws as overlays. Status is one of open, dismissed (with reason) or fixed (the rule no longer matches); `baselined` is reserved.

### The map over time

**Live.** The page can stay open while a person or Claude builds. After each commit Whorl updates the map and the page picks it up by itself, with no server: it re-reads one small file on disk that names the newest map. New and changed boxes light up, removed ones fade, and everything else stays where it was. Edits that aren't committed yet show as one extra stop, "Now, not committed".

**How it hears of a commit.** A hook sees the commits Claude makes. For commits made anywhere else, `whorl watch` looks at the repo's current commit while the page is in use, or the person can let Whorl add a git hook. It never adds one without asking. If neither runs, the next session catches up on every commit it missed.

**Timeline.** A bar under the map with one mark per commit on the current branch, newest on the right. Marks show size of change and where a finding appeared or went away. Pick one, step with , and . or play them in order. A merge is one stop. Every layer, finding and link works at an old commit, and the page says clearly that it is showing the past. "Compare" lights what changed between any two stops.

**What each stop is made of.** Facts are stored by file content, so going back only reads files Whorl hasn't seen in that form. An old commit is always checked with today's rules, so two stops can be compared. Heat on an old stop uses only numbers recorded for that time; if there are none it says "no data from then".

**Limits.** The first run draws the newest commit first and then fills in the last 300 behind it, in the background and at the lowest priority. A shallow clone says where its history starts. Commits lost to a rebase or an amend drop off the timeline.

### State machines

Candidates (a variable, field or column) are scored from the signals in the [criteria doc](https://claude.ai/artifact/TnqvF6H5AjM5fcVYnk4XNH): for example a literal union type +3, two or more literals written +2, two or more literal comparisons +2. A score of 5 or more is a machine; 3 to 4 is a possible machine, drawn faint and never a finding on its own. Machines are found from literal assignments to a status field, React useState plus effects, and SQL that sets a status column. Clusters of booleans read together are scored as one candidate (flag soup). Until the lens is there (Phase 6), a value on the list opens the code that sets it or compares it. Vendor machines such as Stripe's PaymentIntent show as linked boxes from documented states.

### Platform

The Platform layer is read from files in the repo, never from a live account.

- **First (Phase 4):** Terraform and OpenTofu `.tf` files, Docker Compose, plain Kubernetes YAML and Cloud Run `service.yaml`. AWS and Google Cloud are both supported from the start.
- **Next:** Helm and Kustomize output, CloudFormation and AWS CDK output, Pulumi, Azure.
- **Never opened:** Terraform state, `.tfvars` and `.env` files. Whorl never signs in to a cloud account and never runs `terraform apply`. It runs `terraform plan` only after asking.
- **Matching:** a service is joined to its resource by image name, folder or port, and the match says which one it used.
- **Checks:** fixed rules compare what the code needs with what the platform gives it (ports, health checks, settings, timeouts, eviction policy, CPU between requests). Every hit names a line on both sides. If the cause is a provider default that no file states, it names the default and links its documentation. A side that can't be read is "unknown", not "passed".

### Pictures for pull requests

The `pr-diagram` skill starts by itself while Claude writes a pull request description, and only when words would do the job badly: a loop's way out changed, a path or a status moved, services were newly joined, or a bug fix needs its cause shown. A person can also run it.

- `whorl draw` makes the picture from the graph at the base and at the branch. No model draws or places anything.
- Four kinds: before and after, a new path, a state change, and who talks to whom. Up to about 12 boxes; a bigger change is cut to the part that moved, with one step either side.
- Before and after are two divided halves with their own headings. Boxes keep their places across the two. A file or function name is never cut off.
- A bug-fix picture can carry three columns that never mix: measured in production, checked on this branch, and expected (marked as an estimate). A column with no data says so.
- It has a solid background so it reads on light and dark pages, and alt text that says the same thing in words.
- It is attached to the description and not committed. If the upload isn't possible, a Mermaid drawing of the same boxes goes in instead, and Claude says so in the chat.
- On a public repo, production numbers are left out.

### Set aside for later

Decided on 23 December 2026: these are designed but not in the build plan. Don't build them until they are given a phase.

- `/whorl:review-pr` and the sticky PR comment with new and fixed findings.
- `whorl ci`, its fail-on setting, SARIF output and the example GitHub Actions workflow.
- `/whorl:baseline` and `.whorl/baseline.json`.

Their skill stubs stay in the repo and say they are set aside. Fingerprints stay in Phase 1, because the hooks and the branch diff need them too.

### Runtime data

Runtime data comes from the official Datadog MCP server (core, APM and DBM toolsets), with OpenTelemetry (OTLP file or collector) and a read-only Postgres role as fallbacks. It confirms, ranks and adds evidence to findings; it never creates a finding by itself. Whorl stores aggregates and parameterized query text only, never raw log lines or request data.

## Rules catalog

The Platform rules have ids from WH042 up. Rule ids use the prefix **WH** and keep the numbers from the earlier LM catalog (LM012a is now WH012a), so every older doc maps one to one. WH026, WH028 and WH029 are unused and stay reserved. Every rule so far is Python, with a must-fire and a must-not-fire fixture; ast-grep YAML stays open for a rule that syntax alone can settle. Any edge inferred from a dynamic string caps confidence at Low. Each rule ships a fixed "why this might be wrong" list that the viewer shows.

| ID | Rule | Layer | Base | Detection | Phase |
| --- | --- | --- | --- | --- | --- |
| WH001 | Loop with no reachable exit | L3 | High | No exit statement; condition uses only local un-aliased vars; looser matches report Low | 1 |
| WH002 | Loop condition never changes | L3 | High | Same conservative conditions as WH001 | 1 |
| WH003 | Collection mutated while iterating | L3 | Med | Python, not ast-grep: it has to know that two names stand for the same list, and that no `break` or `return` follows | 1 |
| WH004 | Dead branch | L3 | Low | Constant condition, or code after return/throw | 1 |
| WH005 | Loop-invariant expensive call | L3 | Med | A query, request or file read, also through the repo's own functions; nothing in it changes between turns, and nothing in the loop changes the answer | 1 |
| WH006 | Nested loop over the same collection | L3 | Low | Python: the same list by name and scope, gone through from the start inside its own loop. Quiet when each pair is compared once | 1 |
| WH007 | Swallowed error in a retry loop | L3 | High | A loop that tries again, a catch that leaves no trace, and nothing after the loop that throws, decides, calls or gives something back | 1 |
| WH008 | Recursion with no base case | L2 | High | Python, on the syntax tree: every way through each function of the recursion reaches the call of the next one | 1 |
| WH009 | Unreachable function | L2 | Low | A function that isn't exported, or a private method, whose name is nowhere else in its file. Exported functions are left alone, since a framework may call them | 1 |
| WH010 | Import cycle | Modules lens | Med | SCC in the graph of imports that are still there when the code runs. Low when each is only needed inside functions | 2 |
| WH011 | God module | Modules lens | Low | Fan-in and fan-out above p95, and at least 15 each | 2 |
| WH012a | Retry with no limit | L1 | High | A loop with a `try` whose `catch` leads back to the start, where nothing that ends it reads a counter, the clock or a flag from outside | 1 |
| WH012b | Retry with no wait | L1 | Med | The same with nothing in it that lets time pass. One that tries something else each time, or goes on after one kind of error only, is left alone | 1 |
| WH013 | State with no path to a terminal state | States | Med | Reachable state with no path to terminal (tried, not built: see Phase 6) | 6 |
| WH014 | Service cycle | L0 | Med | SCC across L0 units, by the requests between them; an answer through a queue does not count | 2 |
| WH015 | N+1 I/O in a loop | L3 | Med | Awaited query or request that asks about the item, also through the repo's own functions. Quiet for batches, for a search that stops at the first match, and when a turn needs the last answer | 1 |
| WH016 | Retry without jitter or timeout | L1 | Med | A retry whose request has no time limit (Med), or whose wait has nothing random in it, also in the functions it calls (Low) | 1 |
| WH017 | Timer or listener with no cleanup | L3 | Med | A React effect that calls `setInterval`, `addEventListener` on the page or `.on(…)`, and gives back nothing that stops it. Outside an effect they are left alone, since they often last as long as the program | 1 |
| WH018 | React effect sets its own dependency | L2 | High | A React effect that always sets a state it waits on (or has no list at all) to something new each time: worked out from the last value, a new list or object, or an answer from outside | 1 |
| WH019 | Event or queue feedback loop | L0/L1 | High | subscribes → calls\* → emits to the same literal topic; no hop counter or dedupe | 2 |
| WH020 | Retries stacked across layers | L0/L1 | High | Product of retry caps on a call path above 10; a retry with no cap is WH012a | 2 |
| WH021 | Pagination with no progress guard | L3 | Low | A loop whose next request comes from the last answer (`cursor = page.nextCursor`), where nothing compares it with the one before, counts the pages or looks at the clock | 1 |
| WH022a | Unawaited promise in a loop | L3 | High | A `forEach(async …)`, or a call in a loop that gives a promise, by its name or because the function it leads to is async, where nothing awaits, keeps or catches it | 1 |
| WH022b | Sequential awaits that could be parallel | L3 | Info | Lines next to each other that each wait for a question to a database or a server, where none uses the answer of one before it. Off by default | 1 |
| WH022c | Unbounded `Promise.all` fan-out | L3 | Med | `Promise.all(items.map(…))` where each item sends a request (Med) or asks a database (Low), with no limiter, and the list is neither written out nor cut into parts | 1 |
| WH023 | Polling with no overlap guard or stop | L3 | Med | A `setInterval` under 30 seconds whose function waits for an answer and never looks whether the last turn is done; or a loop that waits between turns, where nothing counts, looks at the clock or can be set from outside | 1 |
| WH024 | Answer that every request works out again at once | L2 | Med, off by default | In one function that a route leads to: an awaited `get` of a shared cache, then a call that asks a database or a service, then a `set` with the same key. Quiet with a lock or a stale answer, and for addresses under `/cron` and such | 6 |
| WH025 | Query by a column without an index | Data | Low | A Prisma query filters by plain columns, and no index in the schema starts with one of them. How often it runs and how the server does it come from PostgreSQL, beside the finding, since findings.json depends on the commit alone | 3 |
| WH027 | State write without a state check | Data/States | Med | A web route or tRPC mutation reaches an UPDATE of a status column to a fixed value, with no current state in WHERE and no mention of the status in the functions on the way or in what they call before it; the repo sets 2+ values | 3 |
| WH030 | Boolean flag soup | States | Med | 3+ booleans read together in branches, or 2 reset together at 2+ sites | 1 |
| WH031 | Impossible flag combination reachable | States | High | Members written together at one site; another site sets one alone | 1 |
| WH032 | Scattered writers | States | Med | Carrier written from 3+ functions in 2+ modules with no owner (not built: see Phase 6) | 6 |
| WH033 | Unguarded transition | States | Med | Write `F = v` with `from = *` and v not initial (not built: see Phase 6) | 6 |
| WH034 | Unknown or misspelled state written | States | High | Literal not in the declared set, or within edit distance 2 of one | 1 |
| WH035 | Status that is asked for and never set | States | Low | A comparison, a `case` or a Prisma `where` asks for a name of a Prisma enum, and no write and no `@default` gives it to any column with that enum. Quiet when a write to one of those tables can hold a status that isn't read (a spread, a variable). A state that is only declared isn't reported: on real repos those were mostly names kept for later | 6 |
| WH036 | Non-exhaustive branch over states | States | Med | switch/if chain misses known states with no useful default | 1 |
| WH037 | Status typed as plain string | States | Low | Every write is a literal but the type is string/number or TEXT without CHECK | 1 |
| WH038 | State inferred from which data is present | States | Med | Ordered null-check chain over 2+ fields; a path sets one without clearing another (not built: see Phase 6) | 6 |
| WH039 | Status that is set without its time | States | Low | One write of a database status sets the time of the same name too (`SIGNED` and `signedAt`), and another sets only the status and names the time nowhere. Quiet when fields come from elsewhere, or the schema fills the time in | 6 |
| WH040 | Job that overwrites what a request has set | States | High | Only requests set a status to a name that is neither its first nor one that jobs set, and a job (queue, event or timer) sets the same column to another name without the status, a version or a time of change in its query. Quiet in a transaction, and when the job's function rules that name out before | 6 |
| WH041 | Side effect fired from a state watcher | States | Med | I/O side effect runs from a watcher on the carrier instead of at the transition (tried, not built: see Phase 6) | 6 |
| WH042 | Job queue on a store that removes keys when full | Platform | Med | An app with Bull or BullMQ runs on a part that is told about a Redis whose `maxmemory-policy` isn't `noeviction`, written or by the cloud's default. Quiet when the policy isn't known, or the app has another Redis that keeps its keys | 4 |
| WH043 | Worker that stands still between requests | Platform | High | An app that starts a queue's worker or a timer only runs on Lambda, or on Cloud Run without a CPU between requests, written or by default | 4 |
| WH044 | Platform that gives up before the code does | Platform | Med | A time limit in the code (`AbortSignal.timeout`, a timer that aborts, or the `timeout` of a known client) is longer than that of the part it runs on or of the way in before it, written or by default. On a service, only for code that a route waits for | 4 |
| WH045 | Setting that the code reads and nothing sets | Platform | Med | The code counts on a `process.env` name, or its platform has one that is nearly the same, and neither the part that runs the app nor a Dockerfile gives it. Quiet when the code has a fallback, when part of the settings come from an `.env` file or another place that isn't read, or when over half of them are missing | 4 |

A team turns a rule off, sets its severity or keeps it out of some folders in `.whorl/config.toml`. `whorl rules` lists every rule and how it is set, and `whorl rules --off WH004` changes one. A rule is one file in `rules/`, found by its name. When it needs something the map doesn't hold, the same file says what to look for in the code.

Inline suppressions need a reason: `// whorl-ignore WH005: reason="cached upstream"`. A suppression with no reason does nothing, and `whorl check` says so. `whorl dismiss <id> --reason …` keeps a dismissal in `.whorl/dismissed.json` instead, with who said it. Both come under Dismissed on the map. A dismissed finding comes back when the code it is about changes. A comment stays as long as it is there.

## Architecture

### Same commit, same map

The map is worked out from the commit alone: its files, Whorl's version and the settings committed in the repo. Never from the order things were read, the time, the machine, or what was drawn before.

1. **Read.** Each file becomes a small set of facts, stored under the file's content hash. Line numbers are kept apart, so moving code down a page changes no facts.
2. **Join.** Facts become boxes and wires. Each answer records what it depended on, including files it looked for and didn't find, so a change wakes only what relied on it.
3. **Check.** Rules run on the joined map.
4. **Place.** System boxes keep a fixed place, saved in `.whorl/layout.json` by `whorl export` and committed. A new box takes a free spot beside its neighbours; no other box moves. A flow is laid out in the order of its code, so that it can be read from left to right. On the timeline, a box that still exists is drawn where it is today, and one that is gone where it last was. Function and Loop pictures are small and are laid out fresh in code order too.
5. **Name.** Claude's names and summaries are the only part a model writes. They are saved against the code they describe, marked as Claude's words, and never decide what is drawn or where.

- **Ids** are made of kind, file and name. When a box disappears and identical code appears elsewhere, the two are linked, and the position and dismissals carry over. If two match equally well, neither is linked.
- **Every wire says how it was found:** syntax, types, a framework pattern, or seen in production. Anything unresolved is counted and shown, never guessed.
- **The proof is a replay test:** walk real commits forwards, backwards and at random. Every map must equal, byte for byte, one built from nothing at that commit.

A trial on 300 commits of a public TypeScript repo (344,000 lines) passed this with no differences. A typical step took 0.002 s once files were read, and the changes for all 299 steps came to 0.6 MB beside a 1.1 MB map. It covered functions, calls and loops, not rules, Flow, System or positions. See [the research](https://claude.ai/artifact/KYhvpoLQmzecLxJj6Vo8ov).

### How the parts fit

Scripts own the facts, agents own the words. A deterministic engine (`whorl`) scans, parses, builds the graph, runs the rules and writes a SQLite store; an MCP server exposes that store to Claude; a static viewer draws it. Two agents and a handful of skills read the store and explain it, and can only write to agent-owned tables through validated MCP tools.

```mermaid
flowchart TD
  repo[Your repo<br/>TypeScript first, Python later<br/>Terraform and similar files] --> engine
  hooks[Hooks<br/>re-check each edited file] -- "whorl hook" --> engine
  rt[Runtime sources<br/>Datadog MCP, OTel, Postgres] --> ingest
  engine[whorl engine<br/>scan, parse, graph, layout, rules, state machines] --> db
  ingest[whorl ingest<br/>aggregates only] --> db
  db[(graph.db SQLite<br/>script-owned: nodes, edges, loops, rule hits, runtime<br/>agent-owned: labels, triage)]
  db --> mcp[whorl serve MCP<br/>schema, id and quote checks]
  db --> viewer[Viewer<br/>v4.28 behaviour, design system look<br/>graph.json + findings.json]
  db --> draw[whorl draw<br/>PNG for a PR description]
  mcp -- reads --> claude[Skills, Auditor<br/>read and explain, never edit code]
  claude -- validated writes --> mcp
```

The engine and ingest fill one SQLite store; the MCP server, viewer and `whorl draw` only read it, and Claude writes back only into agent-owned tables.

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
│   └── namer.md
├── skills/
│   ├── map/  audit/  open/  ingest/   # user-run: SKILL.md + steps.md
│   ├── baseline/  review-pr/   # set aside: stubs only
│   ├── pr-diagram/            # Claude-run or user-run: a picture for a PR description
│   ├── explore/               # Claude-run: how to query the graph
│   ├── whorl-laws/            # Claude-run: what Whorl is, which command comes next
│   └── label-clusters/        # starts the namer, a small model
├── hooks/
│   ├── hooks.json
│   ├── session-start.sh  post-edit.sh  post-commit.sh  stop-delta.sh  subagent-cite.sh
│   └── band/                  # optional hooks module (TS): status band "map: 12 files stale"
├── engine/
│   ├── whorl                  # launcher (sh): runs the Python package with its pinned deps
│   ├── whorl_core/            # the package, one folder per job:
│   │   ├── commands/          #   one module per command: scan, facts, map, check, export, validate, open, watch, serve, history, hook, ingest; later draw
│   │   ├── source/            #   listing the repo's files and commits with git, and keeping their facts
│   │   ├── facts/             #   reading one file with tree-sitter
│   │   │   └── python/        #     the same facts from a Python file
│   │   ├── join/              #   following calls and imports between files, and the kind of each loop
│   │   ├── store/             #   .whorl/graph.db, brought up to date by what changed
│   │   ├── layout/            #   folder, file, function and loop pictures: the boxes, their columns and rows, and the wires
│   │   ├── rules/             #   what each rule looks for, how serious a finding is, and the id it keeps
│   │   │   └── python/        #     what the rules look for in a Python file
│   │   ├── export/            #   making the whole map, as graph.json and findings.json
│   │   ├── mapfile/           #   reading, checking and searching graph.json and findings.json
│   │   ├── session/           #   what changed since a Claude Code session started, for the hooks
│   │   ├── runtime/           #   what the app did while it ran, added up from traces
│   │   ├── platform/          #   what the app is deployed on, from Terraform, Kubernetes, Cloud Run and Compose files
│   │   ├── draw/              #   what a change does to a function, a loop, a path, the system or the platform, as a PNG for a pull request
│   │   ├── history/           #   the maps of past commits, as what each one changed
│   │   ├── page/              #   writing .whorl/view/, what each commit changes in it, and opening it
│   │   └── …                  #   state joins them later
│   ├── requirements.txt       # the pinned packages, with their hashes
│   ├── rules/WH0xx.yml        # ast-grep rules, from the first rule that needs one
│   ├── rules/fixtures/WH0xx/  # fire.* and nofire.* per rule
│   └── schema/*.schema.json   # graph, findings, MCP write payloads
├── viewer/
│   ├── src/                   # ported from the v4.28 prototype, one folder per job:
│   │   ├── core/  data/       #   the page's state; the map's files as tables
│   │   ├── model/  layout/    #   questions about the map; where boxes and wires go
│   │   ├── map/  views/       #   drawing the map; Runtime, Data, State and Play
│   │   ├── panels/  shell/    #   what the panels say; the frame, bars and menus around the map
│   │   ├── input/             #   mouse, keyboard, wheel and touch
│   │   └── design/  styles/   #   the design system's tokens and fonts; the style sheets
│   ├── build.mjs              # bundles one self-contained index.html
│   └── dist/index.html        # committed build output, copied into .whorl/view/
├── fixtures/shopfront/        # the demo's sample map as graph.json and findings.json, and the script that writes them; the
│                              #   TypeScript app that reproduces its findings joins it in Phase 1
├── fixtures/orders/           # a small shop in Python, two apps that the tests map from nothing
├── tests/                     # pytest (engine), bats (hooks), Playwright (viewer)
├── docs/what-whorl-looks-for.md   # every rule that works, for the people who use Whorl
├── evals/                     # case.yaml + prompt.md + graders/ + scaffold.sh, run.sh
├── guides/  assets/           # docs; diagrams in light and dark SVG
├── .github/workflows/ci.yml
└── CLAUDE.md  PRD.md  README.md  CHANGELOG.md  CONTRIBUTING.md  LICENSE
```

Every folder of code has a README that says what each of its files holds. CONTRIBUTING.md, "How code is written", has the
standard for doc comments.

### Components

| Component | What it does | Built with |
| --- | --- | --- |
| `whorl` CLI | `map`, `check`, `hook`, `watch`, `history`, `serve`, `draw`, `ingest`, `excerpt`, `export --mermaid`, `open` | Python 3.11+, tree-sitter, ast-grep, stdlib sqlite3 |
| Graph store | `.whorl/graph.db`, re-indexed by file hash; exports `graph.json` and `findings.json` for the viewer | SQLite |
| MCP server | `whorl serve` over stdio, declared in `.mcp.json` | stdlib only: the MCP SDK needs about 30 packages (`engine/whorl_core/serve/README.md`) |
| Viewer | Static single-file HTML, no server needed. It reads the map from `data.js` beside it, which carries `graph.json` and `findings.json`, because a page opened from disk may not fetch files | Vanilla JS + SVG, ported from the prototype, styled with the design system's tokens and component CSS |
| Hooks | Keep the map fresh, report deltas, check agent citations | bash + jq, like Quorum |
| Agent | Auditor (triage, explain) | Claude Code subagent |
| Skills | User commands and Claude-run guidance | `SKILL.md` + `steps.md` |

### Commands

| Command | Does |
| --- | --- |
| `/whorl:map` | Index the repo, run rules, print the first findings, open the viewer |
| `/whorl:audit [filter]` | Run the Auditor on open findings: false-positive triage and one-paragraph explanations |
| `/whorl:open [node or finding] [--at commit]` | Open the viewer at a node, finding or layer, now or at an earlier commit |
| `/whorl:pr-diagram [PR]` | Draw the changed part of a branch or an open PR and put it in the description; Claude also starts it by itself |
| `/whorl:ingest [datadog or otel or postgres]` | Pull runtime aggregates into the store for Runtime, Data, heat and play-through |

### Agent

| Agent | Model | Tools | Rules |
| --- | --- | --- | --- |
| `namer` | the `label_model` setting, haiku by default | `unnamed`, `excerpt`, `post_label` | Names apps, flows and functions from the facts a script lists; reads nothing else, judges nothing |
| `auditor` | opus, effort high | whorl MCP read tools, `post_triage`, `post_label`, Read, Grep | Marks likely false positives with a reason; cannot delete hits; every claim cites a node or hit id; describes the problem and never a remedy |

**Who owns what.** Script-owned tables (`nodes`, `edges`, `loops`, `rule_hits`, `rt_*`, `db_*`) are read-only to agents. Agent-owned tables (`labels`, `triage`) record `agent` and `graph_rev`. The MCP write tools reject a payload that fails its JSON Schema, cites an id not in the current `graph_rev`, quotes code that does not byte-match `whorl excerpt`, or tries to delete a hit. That is how "agents never invent facts" is enforced by scripts, not prompts.

**MCP tools.** Read: `whorl_context(file, symbol)` (about 300 tokens of callers, loops, open findings and impact; call before editing), `query`, `path`, `callers`, `impact`, `findings`, `excerpt`, `draw` (what a branch changes, as a list or a picture for its pull request), `unnamed` (what has no friendly name yet, with the facts to make one from). Write: `post_label`, `post_triage`.

### Hooks

| Event | Script | Behaviour |
| --- | --- | --- |
| SessionStart | `session-start.sh` | One line of context: there is a map, and how many High and Medium findings its last look had. It recalls this and doesn't look again, because the first message waits for it. A second run in the background remembers which findings the session starts with |
| PostToolUse `Write\|Edit` | `post-edit.sh` | Brings the map up to date and runs all the rules; silent unless the edited file has a new High or Medium, then states it to Claude with file, line and why it might be wrong. Skipped on a repo where the rules take over 2 s |
| PostToolUse `Bash` | `post-commit.sh` | When the repo's current commit has changed, updates the map in the background; says nothing |
| Stop | `stop-delta.sh` | What is new and what is gone since the session started, shown to the person when that changed; never blocks |
| SubagentStop `^whorl:auditor$` | `subagent-cite.sh` | Sends the Auditor back once when a line of its report names no finding, or one that isn't on the map or has no explanation yet |

### Data model

`engine/schema/graph.schema.json` and `findings.schema.json` are the exact form; `whorl validate` checks both files, and that every id in them leads somewhere. This is the outline:

- **Graph**: one picture. `id`, `title`, `layer`, `kind` (platform, system, flow, flows-index, folder, file, function, loop, states, states-index, data), `seed?`, `file?`, `note?` (what isn't drawn), `start_line?`, `end_line?`, `code_of?`, `regions[]`. A box's id is `<graph id>#<id in that graph>`.
- **Node**: `id` (its last part is a stable hash of kind + qualified name), `kind` (folder, file, resource, service, external, queue, db, table, flow, step, function, block, loop-head, state), `label`, `llm_label?`, `llm_summary?`, `file`, `lines`, `opens[]` (the graphs one layer down; a graph's parents are the boxes that open it), `pos {x,y}`, `tags` (entry, exit, emit, effect, io, timer, wait, possible), `module`, `repo`, `tech[]`, `table? {stored?, columns[], indexes[], uses[] {at, does, writes, node?}}` (on the Data view), `resource? {sort, about, name?, address?, at?, says[] {about, says, at}, programs[]?, copies?, made?, why?, unmatched?, read_by[]?, all[]?}` (on Platform).
- **Edge**: `from`, `to`, `kind` (next, call, async\_call, http\_call, emits, subscribes, reads, writes, throws, retry, continue, back, effect, transition, refers), `source` (static or trace), `topic?`, `max?`, `backoff?`, `jitter?`, `timeout?`, `count`.
- **Loop**: `id`, `kind`, `witnesses {L0..L3}`, `exits[]`, `async` (sync, async, mixed), `implemented_by`, `realizes`.
- **Finding**: `id` (fingerprint), `rule`, `loop`, `path[]`, `why[]`, `assumptions[]`, `confidence`, `base_severity`, `severity`, `status`, `dismiss {reason, note, by}`, `triage {fp_reason?, explanation, agent, graph_rev}`, `marks[] {file, line, col_start, col_end, kind, step?, note}`, `runtime?`.
- **Machine**: `id`, `carrier`, `score`, `initial?`, `states[] {name, terminal, dead, unknown}`, `transitions[] {from, to, writer, guarded, seen_in}`, `flags?`.
- **Runtime**: `rt_metrics`, `rt_edges`, `traces`, `log_patterns`, `db_queries`, `db_plans`, `db_schema`, each with source and time window.

### Files Whorl writes in a repo

| Path | Committed |
| --- | --- |
| `.whorl/config.toml` (which rules are on, their severities, the files they skip, how many past commits to map, thresholds, entry-point hints, languages, latency budgets) | Yes |
| `.whorl/dismissed.json` (findings a person dismissed, why, and who) | Yes |
| `.whorl/overrides.json` (which app a part of the platform runs, where Whorl can't tell; later flow renames) | Yes |
| `.whorl/layout.json` (where System boxes sit) | Yes |
| `.whorl/graph.db`, `graph.json`, `findings.json`, `view/`, `history/`, `runtime/`, `diagrams/`, `ingest.log` | No (Whorl writes `.whorl/.gitignore`) |

Personal settings live in `userConfig`: `open_viewer` (never, ask, always), `auto_refresh`, `agent_depth` (scripts only or full), `auditor_model`, `label_model`. Parse caches go in `${CLAUDE_PLUGIN_DATA}`.

## Viewer requirements

The viewer is the v4.28 prototype's behaviour in the design system's look, running on real data. Build it by porting the prototype's code, not by rewriting it: split `prototype/whorl-demo-v4.html` along its section banners (state and derived data, map drawing, chrome, outline, findings panel, console, app shell, actions), replace the inline sample graph (`const G=`) with a loader for `graph.json` and `findings.json`, keep every behaviour below, and replace the prototype's styles with the design system's. Sample "Shopfront" data moves to `fixtures/shopfront/` and becomes the viewer's test data.

### Look

Copy `tokens.json` and the component CSS from the [design system](https://claude.ai/artifact/Ft8DyczDQaPvmu9kB6TkTa) into `viewer/src/design/`, and record the version copied. The viewer names no colour, font, radius or shadow of its own; every one is a token with a dark and a light value. These replace what the demo does:

| What | In the v4.28 demo | In Whorl |
| --- | --- | --- |
| Severity marks | Octagon, triangle, circle | Square, diamond, ring |
| Dashed edges | External and trace-only boxes, dead states | Only what a model claimed; the others say it in words |
| Violet | State chips, trace-only boxes, some flows | Only what a model claimed |
| Wire colour | One colour per kind of wire | Grey, dotted for events, red only in a suspect loop |
| Selection and buttons | Black, and blue | Teal |
| Box header | A coloured title bar | A soft tint and an icon |
| Healthy boxes in Heat | Green | No glow |
| Type | System fonts | Urbanist and Atkinson Hyperlegible Mono |
| Default theme | Follows the system | Dark, with a setting for light or the system's |
| Mark | Spiral icon | Whorl's mark from the design system |

Floating panels have a solid background and an edge you can see in both themes. Code is always syntax highlighted.

### Shell and navigation

- Canvas app: the map fills the window, the page never scrolls, all chrome floats (Figma UI3 / tldraw pattern).
- Top left: app menu (Whorl ▾) and breadcrumb; the root crumb on the System layer is one large system-switcher button, deeper layers get a separate chevron. The switcher lists the overview, each service with flow count and worst finding, state machines, data map, integrations and trace-only services.
- Top right: search (⌘K or Ctrl+K by OS, or /), branch-diff chip, inspector toggle. Keycaps hidden on touch-only devices.
- Left: Layers panel (O) with the layer switch and outline tree (ARIA tree). Right: resizable inspector (I) with a drag handle, full-screen button and Esc, width remembered.
- Inspector tabs: Findings (list, then detail with "‹ All findings"), Code (synced hover with the map, code marks drawn), Health, Stack (tech stack and version drift across repos).
- Bottom: tool bar (Select, Hand, Findings only, Modules, Heat, Wires, State, Console, Copy Mermaid, ▶ Play), zoom % menu with chevron, canvas background menu, and the layer stepper (▲ n/4 ▼).
- Minimap on by default on desktop (M toggles, remembered): whole layer, viewport window, click to glide, drag to pan, wheel to zoom, arrow keys pan; fit reserves its height.
- Scroll wheel zooms by default (setting to turn off); trackpad and Shift+scroll pan; Space+drag and H pan; V selects.
- Crossing a layer: double-click, Enter, or keep zooming into a box (fill ring). Zoom out past fit goes up. Esc closes, then deselects, then goes up. Entering a layer pushes history, so Back goes up.
- Selected box: glass selection bar (Open, findings, Code, What Claude sees, ⋯), right-click menu, hover cards on every badge and chip (`data-tip`).
- Timeline (L) above the tool bar: one mark per commit, `,` and `.` to step, play, compare, and "Back to now". While it shows an old commit, the frame and a banner say so.
- Ctrl+\ hides all panels.

### Map drawing

- Nodes: 200 × 108 boxes with a soft kind tint, kind icon, logo or generic pictogram, sub line, chip row and drill button; database boxes are cylinders.
- Exec pins (triangles) and data pins (dots); right-out, left-in routing on an orthogonal gutter router with label-aware gaps, 16 px lanes, rip-up and reroute, reroute knots on 3+ bend wires, labels lifted above wires.
- Wires are grey, dotted for events and queues; the How-to-read key and labels say the kind. Red and amber are reserved for findings. Severity shows as a solid outline plus glow and a mark; a dashed edge always means a model's claim.
- Comment boxes from `#region`, module folders and label-clusters; tap header to collapse; auto-collapse below 25% zoom.
- Semantic zoom with hysteresis (far below about 72%, very far below about 25%); far cards stay rich (tint, icon badge, footer, score ring).
- Concentric border radius tokens: inner radius = outer − padding − border, floor R/2. New nested rounded UI must use these tokens.
- Brand marks from Simple Icons (CC0) on a light tile; generic pictogram when no open mark exists.
- Canvas background: dots, grid or plain, on the theme's own ground.

### Views, lenses and play-through

- Views Logic, Runtime, Data, States on keys 1 to 4, as in Product scope.
- Lenses Heat (T), Modules, Findings only (F), Wires (W) each with its entrance and its reverse exit animation (v4.27 and v4.28).
- State notation: rounded state boxes, initial dot, double-border terminal, dead states quiet and labelled, unknown or impossible states red and labelled, "any state" arrows labelled, writer-labelled transitions, flag-combination grid, "Machine → STATE" chips on writers.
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
| The check after one edited file (PostToolUse) | Under 1.5 s with all rules, or it waits for the end of the turn |
| A normal commit, from commit to the open page | Under 2 s |
| Step to another commit on the timeline | Under 0.3 s once history is filled in |
| Re-index after a 10-file change | Under 5 s, by file hash |
| `whorl_context` reply | About 300 tokens, under 200 ms |
| Viewer first paint with 2,000 functions | Under 1 s; about 40 nodes per level before grouping |
| Viewer interaction | 60 fps pan and zoom on a 2020 laptop; one redraw per layer change |

### Correctness

- Same commit, same output: node ids, fingerprints, positions and code marks are deterministic. CI replays the fixture's commits and compares every map with one built from nothing.
- Every rule has must-fire and must-not-fire fixtures. A rule ships only when its false-positive rate on three real open-source repos is under 20% after Auditor triage (measured by hand-labelling a sample of 20 hits).
- No finding without a `path[]` and at least one `cause` mark.

### Privacy and safety

- Everything runs locally. The only network calls are the user-connected integrations in `/whorl:ingest`, and one download of the engine's pinned packages from PyPI the first time it reads code.
- Runtime ingest stores aggregates and parameterized query text only, never raw logs, request bodies or user data; Postgres access is read-only.
- Agents cannot change script-owned data, and nothing Whorl ships can edit the repo's code.
- Whorl never reads `.env` or credential files.

### Compatibility

- macOS, Linux, and Windows under Git Bash (as in Quorum). Python 3.11+. Every text file is LF (`.gitattributes`).
- Passes `claude plugin validate --strict`. Works in Claude Code CLI, desktop and claude.ai/Cowork (hence no `bin/`).

### Success measures (first 90 days after release)

- Time to first finding on a new repo: median under 60 s.
- Findings marked false positive by the Auditor or a person: under 20%.
- A person new to a repo can answer "what does this service do?" and "what happens on this route?" from the page alone: tried with a few people, by hand.
- Pull request pictures kept in the description by the person who opened it: tracked by hand; no telemetry.

## Build plan

Seven phases, each ending in a gate that must pass before the next starts. Each numbered step is sized for one pull request. The MVP is Phases 0 to 3. Phase 0 makes the prototype run from data files, so every later phase shows up in a viewer that already looks finished.

```mermaid
flowchart LR
  P0[0 Skeleton and viewer<br/>gate: v4.28 behaviour, approved look] --> P1[1 Loops you can see<br/>gate: findings under 60 s]
  P1 --> P2[2 Flows and system<br/>gate: every route and queue is a flow]
  P2 --> P3[3 Heat map and production data<br/>gate: 90% of spans matched]
  P3 --> M([MVP: the full map, with heat])
  M --> P4[4 Platform<br/>gate: every service finds where it runs]
  P4 --> P5[5 Pictures for pull requests<br/>gate: right picture, or none]
  P5 --> P6[6 States and Python<br/>gate: same bars as TypeScript]
```

Read left to right: each box names the gate that must pass before the next phase starts.

### Phase 0: Skeleton and viewer port

Goal: an installable plugin that opens the viewer on the Shopfront fixture, loaded from `graph.json`, with v4.28's behaviour and the design system's look.

1. Scaffold the repo per the layout above: `plugin.json`, `marketplace.json`, empty agents and skills with frontmatter, `hooks/hooks.json`, `.gitattributes`, `CLAUDE.md`, `PRD.md`, CI running `claude plugin validate --strict`, pytest, bats and shellcheck on Linux, bats again under bash 3.2, and macOS before a release.
2. Write `engine/schema/graph.schema.json` and `findings.schema.json` from the Data model section; add a validator command `whorl validate`.
3. Extract the prototype's sample data into `fixtures/shopfront/graph.json` and `findings.json` (rename LM ids to WH), and make them pass the schemas.
4. Port the viewer into `viewer/src/` along the prototype's section banners; add `build.mjs` (esbuild) to emit one self-contained `dist/index.html`; replace `const G=` with a loader. Keep the prototype's styles for this step, so a screenshot diff against v4.28 proves the port changed nothing.
5. Port the prototype's inspection checks to Playwright (`tests/viewer/`) and the per-render blink detector, plus a behaviour test for every shortcut, gesture and navigation rule under Viewer requirements.
6. Replace the styles with the design system's (see Look), one area per commit: tokens, map drawing, floating bars, inspector, dialogs, phone. The behaviour tests from step 5 must still pass.
7. `/whorl:open` copies `dist/index.html` into `.whorl/view/`, writes the map beside it as `data.js`, and opens it.

Gate:

- [x] `claude plugin validate --strict .` passes in CI
- [x] After step 4, the viewer on the fixture matches the v4.28 prototype (screenshot diff per layer and view under 1% of pixels)
- [x] After step 6, every behaviour test still passes, no style outside `viewer/src/design/` names a raw colour, and Sylvia has approved the screenshots against the boards. The approved screenshots become the baseline, and later PRs stay under 1% of pixels unless they say what changes
- [x] Playwright inspection reports zero issues; axe-core AA passes

### Phase 1: Loops you can see (TypeScript)

Goal: `/whorl:map` on a real TypeScript repo shows the Function and Loop layers with Phase 1 findings, kept fresh by hooks.

1. `scan` (gitignore-aware, git's own file hashes) and `facts` (tree-sitter TypeScript/TSX, one small record per file content, cached in `${CLAUDE_PLUGIN_DATA}`, line numbers apart).
2. `join`, with recorded dependencies: functions, calls (static, plus labelled unresolved dynamic), loops with basic blocks; loop identity records; SQLite store with `graph_rev`.
3. `layout`: Function and Loop pictures laid out in code order. The engine gives each box a column and a row. The viewer routes the wires when a picture is first shown, because the paths depend on the screen, the text sizes and the lens.
4. Rules engine: ast-grep runner, fixtures harness, severity formula, fingerprints, code marks. Rules WH001–WH009, WH012a/b, WH015–WH018, WH021–WH023, one rule per PR with its fixtures. Rules are found by their files, and a team sets them in `.whorl/config.toml`. `docs/what-whorl-looks-for.md` describes each one for the people who use Whorl. (Steps 1 to 4 are built.)
5. State rules that need only the syntax tree: WH030, WH031, WH034, WH036, WH037, plus candidate scoring for the States index (read-only, no lens yet). (All built. The list is in `engine/whorl_core/machines/`, and its README says what is left out.)
6. `export` to `graph.json` and `findings.json`, with a front page of folders and files; viewer shows real Function and Loop layers, Findings and Code tabs with marks. The prototype's "Fix with Claude" button becomes "Copy for Quorum".
7. `whorl serve` MCP with the read tools and `post_triage`, `post_label`; JSON Schema and id checks on writes. (Built. `post_label` takes functions and loops until there are flows, and the page draws its names from Phase 2 on.)
8. Hooks: SessionStart, PostToolUse delta check, Stop delta, SubagentStop citation check. (Built. No hook saves the Auditor's report, since each explanation is kept on the map as it is written.)
9. Inline suppressions with reasons, and dismissals with a reason. (Built during step 4.)
10. Live page: the viewer re-reads the newest map from disk; `post-commit.sh` and `whorl watch`; what changed is lit. (Built, for commits. Boxes of a folder or a file keep their places for as long as the page is open; `layout.json` comes with the System picture. A normal commit in a repo of 1,000 to 1,500 files shows after about 1.7 s. A merge that changes hundreds of files takes 4 to 6 s.)
11. Auditor agent, skills `map`, `audit`, `open`, `explore`, `whorl-laws`; evals for each (built. `evals/` has the cases for `audit`, `explore` and `whorl-laws`; its README says why `map` and `open` have none), including one that asks for a fix and expects the issue explained and handed over instead.

Gate:

- [x] First findings under 60 s on a 50k-line open-source TypeScript repo (4.9 s on Ghostfolio, 127,000 lines, with nothing read before)
- [x] Every Phase 1 rule has passing must-fire and must-not-fire fixtures and under 20% false positives on 3 real repos (tried on 13; a few rules, WH007 among them, found next to nothing there, so their share says little)
- [x] Replay test on 2 real repos: at least 200 commits forwards, backwards and at random, every `graph.json` and `findings.json` byte-identical to one built from nothing, on macOS and Linux (Ghostfolio and Umami, 200 commits each: none of 1,200 updates differs on either system)
- [x] With the page open, a normal commit shows within 2 s and no unchanged box moves (16 updates on Ghostfolio and Umami: 1.7 s in the middle, 2.1 s at most, on Linux)
- [x] An Auditor write that cites an unknown id or misquotes code is rejected (test)

### Phase 2: Flows and system

Goal: the System and Flow layers on real repos, with async edges and the Modules lens.

1. Entry-point detectors. First the ones that 13 open-source repos use most: web routes of Next.js, Express, Hono and NestJS; queue workers of Bull, BullMQ, NestJS, Inngest and Trigger.dev; timed jobs. Built, in `engine/whorl_core/entries/`; `whorl entries` lists them.
2. Flow builder: one flow per entry point, notable steps only, roll-ups, multi-parent breadcrumbs. Built, in `engine/whorl_core/flows/`. At most eight steps, five to a row. The steps there is no room for are counted. Calls that stay inside the app aren't, and neither is what runs only when something fails.
3. `layout.json` for System: fixed places, free spot beside neighbours for a new box. Built, in `engine/whorl_core/system/places.py`. Flows aren't in it, since they are read in the order of the code.
4. System builder: deployable units from package and deploy manifests, externals from SDK calls, repos as System-layer modules, tech stack from `package.json`. Built, in `engine/whorl_core/system/`. With more than six outside services, those of one sort share a box. Exact versions from lockfiles are still to come.
5. Async edges on constant topics and keys. Built for queues, tasks and events (Bull, BullMQ, NestJS, Trigger.dev, Inngest): from a step in a flow to the worker, and from app to queue to app on System. Built for HTTP too: a call for an address leads to the route in the repo that answers it, also from a web page, and to the other app on System. Event loops are found by WH019, in step 6.
6. Rules WH010, WH011, WH014, WH019, WH020; Modules lens on real data. Built: all five rules and the lens. Files that import each other in a circle have a picture of their own, since most `index.ts` files have no functions and so no box on their folder's picture.
7. `whorl history`: fill in the last 300 commits behind the newest, stored as changes; follow moved and renamed code. Built, in `engine/whorl_core/history/`. `.whorl/history/` has one script per commit, which turns the map of the commit after it into its own. Old commits are checked with today's rules and settings. `whorl open` and each commit on an open page start it in the background, for up to 10 minutes at a time.
8. Timeline bar in the viewer: step, play, compare any two stops, back to now. Branch diff (`--base`) uses the same compare. Built: `viewer/src/shell/timeline.js` draws the bar, and `viewer/src/views/past.js` goes from map to map and compares two of them. `--base` isn't there yet. It isn't on a phone yet.
9. `label-clusters` skill (forked, small model) for friendly flow and system names and a one-line summary of what each service, flow and function does, stored in `labels` and drawn as a model's claim. (Built with an agent, `namer`, in place of a fork, since a forked skill can't take its model from a setting. A name keeps a key of the code it was made from and leaves the box when that changes.)

Gate:

- [x] On 3 real repos, every HTTP route and queue consumer appears as a flow (Langfuse 204 routes and 44 workers, Ghostfolio 154 and 7, Umami 217 routes. A separate text search of each file found none that Whorl misses, and every flow can be reached from the first picture)
- [x] On 2 real repos, going back 200 commits and returning gives exactly today's map, and a box that never changed never moves (Ghostfolio and Umami, the first picture, folders and a list of routes: no box moved, and the drawing was the same after it. A step takes 0.07 to 0.2 s, the slowest 2.4 s)
- [x] Zoom trail from a System badge to the loop's line of code works on real data (clicked from badge to badge on Umami and Langfuse down to a loop, and on Ghostfolio to a function, with its code beside it)

### Phase 3: Heat map and production data

Goal: Runtime and Data views, the heat map and play-through on real production data, when a source is connected. This phase completes the MVP.

1. `ingest` skill and `whorl ingest` backed by the official Datadog MCP server (spans, traces, logs, DBM), writing `rt_*` and `db_*` tables with a 24 h default window.
2. OpenTelemetry fallback (OTLP file or collector; reading a file is built, in `engine/whorl_core/runtime/`, before Datadog, since it can be tried without an account) and read-only Postgres (schema, `pg_stat_statements`, EXPLAIN; built, in `engine/whorl_core/postgres/`).
3. Span-to-box matching by route, span name and code location; unmatched resources to `ingest.log`. Built for OpenTelemetry, in `engine/whorl_core/runtime/match.py`. The page gets the numbers beside `graph.json` and not in it, since that file depends on the commit alone.
4. Rules WH025 and WH027 (both are built, from the code alone); "seen in production" blocks and trace waterfalls on findings (built, in `engine/whorl_core/runtime/evidence.py`; it goes to the page beside findings.json, not in it).
5. Runtime view, Data view, heat map health scores and play-through scenarios from traces, on real data. Play-throughs come from the slowest trace of each request and job, in `engine/whorl_core/runtime/play.py`. Without a trace, a flow is walked as the code has it (`viewer/src/model/walk-code.js`). With no source connected, the map works in full; Heat scores findings only, says so, and offers to connect one. A box with no production data says so. The Data view is built from the code alone, in `engine/whorl_core/data/`: tables from the Prisma schema and from SQL, with the code that uses each. What a PostgreSQL server says about them is added to it.

Gate:

- [x] On a demo app with OTel, at least 90% of spans match a box (94% on 2026-12-26: an Express, PostgreSQL and BullMQ app; the rest is BullMQ's own scripts in Redis, and requests for addresses that no route has)
- [x] No raw log line or request value is stored (test over the database, the page and what is printed, with values in every part of a span that has some: `engine/tests/runtime/test_nothing_kept.py`. A plain word that an app puts in a span's name can't be told from a name, so it stays)
- [x] Runtime never creates a finding by itself (test: the findings file stays the same, byte for byte, and the page has the same findings)
- [x] With no source connected, every layer still works and nothing on the map looks measured (test: every picture of the sample, without its numbers, in `tests/viewer/no-source.spec.mjs`)

MVP gate, on top of the phase gates:

- [ ] On one real repo that Sylvia picks, Sylvia can go from the whole system to a line of code using only the page, and can say what each service does and what a request touches on its way
- [ ] The same repo with a production source connected shows where it is slow or failing
- [x] Nothing in the plugin changes code or proposes a change (test over tool lists, commands and finding text: `engine/tests/test_only_shows.py`)

### Phase 4: Platform

Goal: a layer above System that shows where everything runs, on AWS or Google Cloud, read from files in the repo.

1. Readers for Terraform and OpenTofu, Docker Compose, Kubernetes YAML and Cloud Run `service.yaml`, one per PR, each giving the same `platform` nodes and edges. A module kept outside the repo shows as one closed box. All built, in `engine/whorl_core/platform/`; `whorl platform` lists what they deploy. The files are read and never run, so what is given only at run time isn't known. The same platform in several environments counts once, as production.
2. Resource maps for AWS and Google Cloud: which resource types are services, workers, stores, queues, schedules, secrets (names only) and ways in and out. Built, in `aws.py`, `google.py` and `registry.py` there. A module from a registry is told by its address.
3. Join each System-layer service to its resource by image name, folder or port; let a person point out a missing match once, in `.whorl/overrides.json`. Built, in `engine/whorl_core/platform/match.py`; `whorl platform --runs <part> <app>` writes the file. An app's box on System says where it runs.
4. Platform layer in the viewer: network frames, the fifth step in the layer stepper, zoom from a resource to its service. Built, in `draw.py` and `arrange.py` of `engine/whorl_core/platform/`. There is no frame around an account, since the files seldom name one.
5. Platform rules from WH042 up, one per PR, with `fire` and `nofire` fixtures on both clouds. The first four are built (WH042 to WH045): a job queue on a store that evicts keys, a worker with no CPU between requests, a platform timeout shorter than the code's wait, and a setting the code reads that nothing sets.

Gate:

- [x] On 2 real repos, one on AWS and one on Google Cloud, every deployed service is matched to its resource or says "where does this run?", and no match is wrong (2026-12-26: `aws-containers/retail-store-sample-app`, 20 of 20 on ECS, App Runner, EKS and Compose; `GoogleCloudPlatform/gcc-creative-studio`, 5 of 5, and 3 more services that run no code of the repo ask what they run)
- [x] State, `.tfvars` and `.env` files are never opened (test: `engine/tests/commands/test_platform_command.py`)
- [x] Every platform rule names a line or a documented default on both sides (test: `engine/tests/rules/test_both_sides.py`)

### Phase 5: Pictures for pull requests

Goal: a pull request description gets a picture when the change is hard to follow in words.

1. `whorl draw <node> --compare <ref> --png`, which draws one loop or function before and after. Built, in `engine/whorl_core/draw/`. It compares the last commit with the one where the branch parted from `<ref>`, so uncommitted work isn't in it. Without `<node>` it lists what changed. `resvg-py` makes the PNG, with the design system's fonts and none of the computer's, so the same commits give the same file. It is downloaded the first time a PNG is drawn. What is new altogether has one half.
2. `whorl draw` for a new path (`whorl draw 'POST /orders'`), for who talks to whom (`whorl draw system`), and for a platform change (`whorl draw platform`). They have one half, unless something goes away or changes. All built. Which settings make Terraform replace a store is a table in `engine/whorl_core/platform/lost.py`, taken from the source of both providers. The list says which changes are worth a picture, and `--mermaid` gives the same boxes where a PNG can't be uploaded. If a store, bucket or queue would be deleted or replaced, the description says so first.
3. `pr-diagram` skill: decide whether a picture helps, draw it, attach it, and redraw it when the branch changes. Its evals include changes that should get no picture. Built: `whorl draw` decides, Claude writes the title, and `gh` 2.99 uploads the file (`--attach`). Where it can't, the description gets the same picture as Mermaid.
4. The three columns of proof: measured in production, checked on this branch, expected. Built. The first comes from Whorl's own numbers alone, about the request in which the code took the longest. It is left out unless the repo is known to be private.

Gate:

- [ ] On a test repo, a PR that changes a retry loop gets one before-and-after PNG in its description, a rename gets none, and drawing the same two commits twice gives a byte-identical PNG
- [ ] A PR that sends a request somewhere new gets a picture of the new path in its description

What the scripts do of both is tested, on the branches that the evals use too: which change is listed first, that a rename lists nothing, and that two runs give the same bytes. The three evals of `pr-diagram` passed on 26 December 2026. The boxes stay open until one PNG was uploaded to a real pull request, with the first change that is worth a picture.

### Phase 6: State machines and breadth

Goal: the full States view and state lens, the remaining rules, and Python.

1. Machine extraction from React useState plus effects and SQL status updates; transitions labelled by writer; vendor machines (Stripe PaymentIntent). Built for typed fields, enums, React state, flags, and statuses that Prisma or SQL sets, in `engine/whorl_core/machines/`. A move starts where the function's own conditions or the query say, and else from "any state". Of vendors, Stripe's payment and subscription are built: `stripe.py` has their states and moves from the documentation, and the picture says which ones the code asks for. Still open: other vendors, Stripe in Python, and the effects that watch a React state.
2. State lens and the States view on real data; rules WH013, WH032, WH033, WH035, WH038–WH041. Built: WH035, WH039 and WH040. The others were weighed against real repos first, and are left out until there is a case for them:
   - WH013: no status of work in progress that nothing leaves, on 12 repos.
   - WH033: WH027 finds the same thing, and only where a request leads to it. Without that it reported ordinary code.
   - WH041: a save or a send in an effect that waits for one value of a React state was looked for on 6 repos, and the one hit was wrong.
   - WH032: true by definition for most shared statuses, and nothing is broken when it fires. The state's own picture shows who sets it.
   - WH038: an error that is kept in a React state and that nothing clears was looked for on 12 repos. Of 277 such states, 14 are never cleared, and only 2 of those look like a real problem: an effect that runs again and leaves the old error on the screen. Too rare for a rule.
3. WH024 cache stampede (opt-in). Built.
4. `whorl draw` for a state change, such as `whorl draw Order.status`. Built: it shows which state follows which before and after, and `pr-diagram` offers it when a status changes in another way.
5. Python support: tree-sitter Python, FastAPI, Django and Celery entry points, the L3 rules that apply. Python files are read: their functions, calls, loops and imports are on the map, and WH001, WH002, WH003, WH004, WH007, WH010, WH011 and WH015 check them. Routes of FastAPI, Flask and Django, tasks of Celery and Dramatiq and what runs at set times are entries, and each has its flow with the replies and the calls to a database. A Python app has its box on System, with the services its code calls. A request from Python code leads to the route that answers, also in another app of the repo.
   - A list comprehension isn't a loop on the map yet, and a rule that looks at the code itself says nothing about Python until it has its own look at it.
   - A circle of imports that goes through a package's own `__init__.py` from a file in its folder isn't one for WH010: the package has always started to load by then. Nor is one with an import inside a function, which doesn't happen while files load.
6. Optional: Cytoscape renderer for very large views.

Gate:

- [x] Candidate scoring finds every machine in the criteria doc's examples and no possible machine is raised as a finding (four of the six shapes are found, test: `engine/tests/machines/test_criteria.py`. The other two have no value that names the state: which data is there, and which times are set. The doc gives those to WH038 (tried, and not built) and WH039, and not to the score, so Sylvia took four of six as enough on 26 December 2026. No rule goes by the score, so being a possible machine is never a finding. A rule with its own proof can still report the same flags: WH030 does so once in Langfuse.)
- [x] Python fixture repo passes the same determinism and false-positive bars as TypeScript (`fixtures/orders`, test: `engine/tests/export/test_orders.py`)

On real repos the bars were tried on 26 December 2026. Of 200 commits each of FastAPI's full-stack template and Flask, forwards, backwards and at random, none of 1,200 updates differs from a map built from nothing, on Linux. Of 20 findings of WH015 picked at random from NetBox, Saleor, Polar and Superset, 19 were right, and the wrong one, a loop over `range(3)`, isn't reported any more. Sylvia took that as enough. WH003 and WH007 find nothing on 8 repos, so their share isn't known.

## Decisions, guesses and risks

### Decided by Sylvia

- The name is Whorl; commands are `/whorl:*`.
- Whorl surfaces issues and makes the code easier to understand; it never fixes or suggests fixes. Quorum handles fixes, and Impulse tickets may come later (23 December 2026; this drops the Fixer, `/whorl:fix` and verify receipts).
- The map updates with each commit while building, commit history works as a timeline to go back through, and the map is as deterministic as it can be (23 December 2026).
- The MVP is the full visual page for navigating a codebase, with heat-map data over it when that data is available (23 December 2026).
- One agent (Auditor) plus skills; Guide, Cartographer and Summarizer are skills.
- The design system sets the look and the v4.28 prototype sets the behaviour (23 December 2026; before that, the prototype set both). The prototype file stays locked.
- Review features (PR comment, `whorl ci`, SARIF, baseline) are set aside; `pr-diagram` starts by itself when a PR description needs a picture.
- The Platform layer reads Terraform and similar files, and supports AWS and Google Cloud from the start.
- Syntax-only state rules (WH030, WH031, WH034, WH036, WH037) ship in Phase 1.
- Use Claude-Quorum's plugin patterns.

### Chosen in this PRD (change any of these before Phase 0)

- Rule prefix `WH` with the old numbers; CLI and MCP server named `whorl`; repo folder `.whorl/`.
- Engine in Python 3.11+ with tree-sitter and ast-grep; hooks in bash + jq like Quorum; viewer stays vanilla JS from the prototype.
- Runtime and data become their own phase (3) and complete the MVP. Platform (4), pull request pictures (5), and the rest of the state family with Python (6) follow it.

### Still guesses

- 60 s first-findings target, about 40 nodes per level, severity weights, heat-map weights and buckets.
- The order after the MVP, and the MVP gate.
- One-line summaries on boxes, and the wording "Copy for Quorum".
- Committing box positions (`layout.json`), which the timeline depends on.
- 300 commits filled in at first, the timeline's keys, and checking old commits with today's rules.
- Hooks that report and never block.
- Platform as a layer above System, and which deployment tools come first.
- The details under Pictures for pull requests: the name `pr-diagram`, when it starts, the four kinds, about 12 boxes, the three columns, and leaving production numbers out on public repos.
- The Platform gate, and matching services to resources by image name, folder or port: not yet tried on a real repo.
- Express, Next.js and BullMQ as the first entry-point detectors.
- Haiku for flow labels; Datadog first, ahead of OTel.
- State candidate threshold 5; the 24 h runtime window; latency budgets per route in `config.toml` (built: `[budgets]`; without one, nothing is called slow).
- How Python dependencies install on a user's machine: on first use, pinned and checked by hash, with pip or else `uv`, into `${CLAUDE_PLUGIN_DATA}`. Built in Phase 1, step 1; tried on Windows with Git Bash and Python 3.14 on 26 December 2026.

### Open questions

- Which real repo is the first test subject after the Shopfront fixture?
- Is the plugin public on a marketplace from day one, or private until Phase 2?
- From the [map-building research](https://claude.ai/artifact/KYhvpoLQmzecLxJj6Vo8ov): when does the slower type-checker pass run, and which frameworks come first for the Flow layer?

### Risks

| Risk | Mitigation |
| --- | --- |
| False positives erode trust | Conservative rules, confidence caps for dynamic edges, Auditor triage, 20% bar per rule before shipping |
| Python install friction for a plugin | Single launcher script with pinned deps and a clear first-run message; test on clean macOS, Linux and Windows |
| Prototype code is hard to port (436 KB, one file) | Phase 0 ports it unchanged behind a data loader, guarded by screenshot diffs and inspection tests, and restyles it in a separate step |
| Large repos overwhelm the map | Roll-ups, about 40 nodes per level, comment boxes, Cytoscape fallback in Phase 6 |
| Refreshing a page opened from disk is limited in some browsers | Tried in Chromium only; test Safari and Firefox in Phase 1, step 10, and fall back to a small local server |
| Runtime matching is wrong | Unmatched spans go to `ingest.log`; runtime can only confirm or rank |

## Handoff to Claude Code

Put this document in the new repo as `PRD.md`, and start `CLAUDE.md` with the lines below. Then work one phase at a time, one numbered step per pull request, and do not start a phase until the previous gate passes.

```markdown
# Whorl
Claude Code plugin: zoomable map of an app's logic loops with deterministic bad-logic findings.
Read PRD.md before any change. The look comes from the Exocortex design system and the Whorl boards; the behaviour comes from prototype/whorl-demo-v4.html (v4.28). Never edit prototype/.

## Rules
- Scripts own facts, agents own words. No finding without path[] and a cause mark.
- Deterministic output: same commit -> byte-identical graph.json and findings.json.
- No top-level bin/. CLI lives in engine/; skills call it by path.
- Every rule ships with fire and nofire fixtures. Rule ids are WH###.
- Follow Claude-Quorum conventions for manifests, hooks, skills (SKILL.md + steps.md) and evals.
- Whorl surfaces issues. It never edits code, runs a fix or suggests one.
- Work one PRD build-plan step per PR. Do not start a phase before its gate passes.

## Checks
claude plugin validate --strict .
pytest engine/ && bats -r tests/ && node --test tests/viewer/*.test.mjs && shellcheck hooks/*.sh engine/whorl
npm --prefix viewer run build && npm --prefix tests/viewer test
```

The `prototype/` folder (the v4.28 HTML and `notes/`) ships beside this PRD and goes into the repo unchanged, so Claude Code can read the reference.
