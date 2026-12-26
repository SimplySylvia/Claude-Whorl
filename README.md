<div align="center">

<img src=".claude-plugin/icon.png" alt="Whorl icon" width="96">

# Whorl

**Whorl draws your codebase as a map, so you can see how it works, from the whole system down to a line of code.**

Keep it open while you or Claude code. The map updates as the work lands, so you see what changed, what broke and where
the code could be better. Follow a request from start to finish, go back to any commit, or see what's slow in
production.

<p>
  <a href="https://code.claude.com/docs/en/plugins-reference"><img src="https://img.shields.io/badge/Claude_Code-plugin-D97757?logo=claude&logoColor=white" alt="Claude Code plugin"></a>
  <a href="#status"><img src="https://img.shields.io/badge/status-in_development-f0883e" alt="Status: in development"></a>
  <a href=".claude-plugin/plugin.json"><img src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2FSimplySylvia%2FClaude-Whorl%2Fmain%2F.claude-plugin%2Fplugin.json&query=%24.version&label=version&color=ff6a55" alt="Version"></a>
  <a href="https://github.com/SimplySylvia/Claude-Whorl/actions/workflows/ci.yml"><img src="https://github.com/SimplySylvia/Claude-Whorl/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue" alt="License: MIT"></a>
</p>

[Why](#why) · [Try the demo](#try-the-demo) · [Map your code](#map-your-own-code) · [How it works](#how-it-works) · [Coming next](#coming-next) ·
[Guardrails](#guardrails) · [Status](#status) · [Docs](#docs)

</div>

> [!NOTE]
> Whorl is being built. Today it draws the folders, files, functions and loops of a TypeScript or Python repo and marks the problems it finds, from the
> command line ([try it](#map-your-own-code)). In Claude Code, `/whorl:map` does the same. The rest of this page describes the first release, then what comes after it. The pictures are
> design mockups of the sample shop, with every planned phase finished.

<p align="center">
  <img src="assets/map-system.png" alt="Design mockup of the whole-system view: the sample shop's web app, services, queue, databases and outside services as boxes joined by wires. Boxes with a problem in or beneath them are outlined in red or amber, and a panel on the right lists the 16 open findings." width="880">
</p>

## Why

Code now gets written faster than anyone can read it, and it's hard to see how it fits together:

- **The whole picture is in nobody's head.** You know the parts you wrote. Whorl shows the rest, with a plain name and a
  short line on what each part does.
- **Diagrams go out of date.** Whorl draws the map from the code itself, and redraws it with each commit.
- **Diagrams stop at the boxes.** On this map you can open a box and keep going until you reach the code.
- **Following one request means opening ten files.** Whorl lays the steps out in order, from the request to the reply.
- **Some problems only show from above.** When two services keep calling each other, each file looks fine. Whorl marks
  the problem on the map, with the lines behind it.

## Try the demo

The prototype shows how the map will behave, on the sample shop. It's one HTML file with nothing to install:

```bash
git clone https://github.com/SimplySylvia/Claude-Whorl
open Claude-Whorl/prototype/whorl-demo-v4.html   # xdg-open on Linux, start on Windows
```

Double-click a box to go in and press Esc to come back out. `T` turns on the heat map, `F` shows only findings, and
`1` to `4` switch views. The finished map keeps this behaviour and takes the look of the pictures on this page.

## Map your own code

This part works today, on TypeScript and Python repos. It needs Python 3.11 or later, `bash` and `git`. The first run downloads the three packages that read your code.

```bash
cd path/to/repo
path/to/Claude-Whorl/engine/whorl export
path/to/Claude-Whorl/engine/whorl open
```

The first command connects the code into a map, runs [its rules](docs/what-whorl-looks-for.md) on it and saves both in `.whorl/`, which git ignores. The second opens
the map in your browser. It starts with your apps and what they use, such as databases, queues and outside services.
A wire means that one calls the other. Double-click a box to go in, down to a function, a loop and its code.

Keep the page open while you work, with this running in another terminal:

```bash
path/to/Claude-Whorl/engine/whorl watch
```

Each time you commit, the page shows the new map by itself, lights what is new or changed, and leaves the other boxes where they were. Its
Changes tab lists the functions and findings. As a plugin, Whorl does this without `watch` for the commits Claude makes.

To look back, press `L` on the page for the timeline. Whorl maps the last 300 commits in the background once you open the map, so they appear there one
by one. `engine/whorl history` does it at once, and `commits = 0` under `[history]` in `.whorl/config.toml` turns it off.

Pick a commit and the whole map is as it was then, with every box that still exists where it is today. `,` and `.` step from
commit to commit, and "Back to now" returns to today's map. "What changed since then" lights everything that is different today, and Shift-click
on a mark compares any two commits.

`engine/whorl check path/to/repo` lists the problems in the terminal instead:

```
Medium  One query or request per item in a loop  src/orders.ts:5  (WH015, wh-b2e4659a6bfe)
  1. for order of orders: goes through a list
  2. prisma.user.findUnique: waits for one answer per item
  Might be wrong: The list may never have more than a few items.
  Might be wrong: What it asks may have no way to ask for many at once, or a limit on how many requests it takes.
```

| You want to | Run |
|---|---|
| List the rules, or turn one off or on | `engine/whorl rules path/to/repo [--off WH004]` |
| Say that a finding is wrong or meant to be that way | `engine/whorl dismiss <id> --reason intended` |
| Count what's in the code, without the rules | `engine/whorl map path/to/repo` |
| List the web routes, queue workers and timed jobs, with the file and line of each | `engine/whorl entries path/to/repo` |
| List what the app is deployed on, from Terraform (AWS and Google Cloud), Kubernetes, Cloud Run or Docker Compose files, which app each part runs, and who uses what there | `engine/whorl platform path/to/repo` |
| Draw what your branch changes in a loop or function, on a path such as `'POST /orders'`, in what a status can change to (`Order.status`), in who talks to whom (`system`) or in where it runs (`platform`), as a PNG for a pull request. Without a name it lists what changed, and what is worth a picture. `--mermaid` gives it as Mermaid. It compares with the main branch unless `--compare` names another. It says first which databases, buckets and queues would be deleted or replaced | `engine/whorl draw pay.ts:42 --png` |
| Say which app a part of the platform runs, when Whorl can't tell | `engine/whorl platform --runs <part> <app's folder>` |

Whorl keeps its map in a `.whorl` folder in that repo and changes nothing else there.

## Commands in the first release

You'll need [Claude Code](https://code.claude.com/docs) with plugin support, plus Python 3.11 or later, `bash`, `git`
and `jq`. This repo is both the plugin and its marketplace:

```
/plugin marketplace add SimplySylvia/Claude-Whorl
/plugin install whorl@whorl
```

It installs today. `/whorl:map` and `/whorl:open` work, and the other commands only reply that they aren't built yet. In a repo with no map,
`/whorl:open` shows the sample shop.

Once a repo has a map, Claude can ask it questions: what calls a function, what a change can reach, and which problems are near. It is told to do so
before an edit, and the answer is always about the files as they are now.
When you ask, it can also write down what a finding means. The page shows that beside the finding, marked as Claude's, and Whorl only keeps
it when every box it cites and every line it quotes is really there.

| You want to | Run |
|---|---|
| Map this repo and open the map | `/whorl:map` |
| Open the map, at a box, a finding or an earlier commit | `/whorl:open [node or finding] [--at commit]` |
| Have Claude give the map's apps, flows and functions friendly names | `/whorl:label-clusters [how many functions]` |
| Have Claude explain the findings and flag likely false alarms | `/whorl:audit [filter]` |
| Lay production numbers over the map | `/whorl:ingest [file of OpenTelemetry traces, or postgres]` |
| Ask how something works | Just ask, such as "what happens when someone checks out?" |

## How it works

Scripts own the facts and Claude owns the words. A local engine reads the code, builds the map and runs the rules,
with no model involved. Claude names things and explains them, and its words are always marked as Claude's.

### Zoom from the system to the code

Every box opens. Start with the services, open one to see what a request does inside it, open a step to see the
function, and end at the code.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/layers-dark.svg">
    <img src="assets/layers-light.svg" alt="Following a checkout down the map. System: the API gateway is opened. Flow: the Charge card step is opened. Function: chargeCard() is opened, beside the calls it makes. Code: the lines of chargeCard." width="880">
  </picture>
</p>

### Follow a request

Each route, job and queue consumer is a flow you can read from left to right. Only the steps that matter are drawn, such
as calls to other services, database writes and decisions.

<p align="center">
  <img src="assets/map-flow.png" alt="Design mockup of a flow: a checkout request drawn as steps from left to right, validate cart, price cart, charge card, emit order.created and reply. Charge card is selected, and a panel shows what calls it, what it calls, what it writes, and three findings." width="880">
</p>

### See problems where they are

Whorl checks the code with fixed rules and marks what they find on the map. A mark on a service leads down to the lines
that cause it. Each finding shows what happens, how sure Whorl is, and why it might be wrong.

The rules look for problems that are easy to miss in a single file, such as a retry with no limit, two services that
depend on each other, a query run once per item, or a status that any code can overwrite.
**[What Whorl looks for](docs/what-whorl-looks-for.md)** lists every rule that works today, each with an example.

Your team picks the rules. Turn one off, change how serious it is, or keep it out of some folders, in a settings file you commit
with the code. When a finding is wrong, or the code is meant to be that way, dismiss it with a reason. It stays away until that code
changes.

### Keep it open while you code

Put the map beside your editor or Claude Code and leave it running. You see the shape of the work as it happens, not at
review time.

- **After each edit Claude makes,** Whorl checks the file again. If the edit adds a serious problem, it says so in the
  chat, with the file and line. Otherwise it stays quiet.
- **After each commit,** the open map updates in about 2 seconds, or a few more in a repo of thousands of files. New and
  changed boxes light up, and everything else stays where it was.
- **Before you commit,** your edits show as one extra stop on the timeline, "Now, not committed".
- **When Claude finishes a turn,** you get a short count of the problems that appeared and the ones that are gone.

That shows you where to improve while the change is still fresh: a request that now takes a longer path, a service that
has taken on too much, or a retry that lost its limit. You decide what to do about it, and when the code changes, Whorl
marks the problem fixed by itself.

<p align="center">
  <img src="assets/map-live.png" alt="Design mockup of the live map 2 seconds after a commit called Keep receipts in S3: the new S3 box and the wire to it are lit in teal, the order worker is marked changed, and every other box is where it was. A panel lists what changed and the earlier commits that day." width="880">
</p>

### Go back to any commit

The commit history is a timeline under the map. Pick a commit and the whole map is as it was then, or compare two and
see what changed between them.

<p align="center">
  <img src="assets/map-timeline.png" alt="Design mockup of the timeline: a bar of commits under the map with one from 21 November picked. A banner says the map is showing that day, boxes added since are faint and marked later, and a panel compares 13 boxes and 9 findings then with 17 and 16 now." width="880">
</p>

### Heat, when you have production data

Connect Datadog, OpenTelemetry or a read-only Postgres role, and the slow and failing parts glow. Production data
can confirm a finding or move it up the list, but it never creates one. With nothing connected, the map still works
in full, and heat uses the findings alone and says so.

<p align="center">
  <img src="assets/map-heat.png" alt="Design mockup of the heat map: each service has a health score from 0 to 100, and the worst ones glow red and amber. A panel on the right lists them worst first with the reason for each score." width="880">
</p>

## Coming next

These two follow the first release. The first one is partly here.

### See where it all runs

Some problems live between the code and the servers it runs on, so neither file looks wrong by itself. The Platform
layer sits above System and places every service on what it's deployed to: its load balancer, network, database, queue
and storage. Zoom into a resource to reach the service on it, and from there the code.

<p align="center">
  <img src="assets/map-platform.png" alt="Design mockup of the Platform layer: the sample shop's services placed inside its AWS network, with a load balancer, private subnets, Postgres, Redis and S3. Redis is selected, and a panel shows what runs on it, who uses it, and three findings with the Terraform lines they come from." width="880">
</p>

The layer is on the map now, one step above System. The picture above is its design, with the rules that come next.

Fixed rules then compare what the code needs with what the platform gives it, and point at the line on each
side, or at the cloud provider's default when no file sets it:

| The code | The platform | What happens |
|---|---|---|
| Keeps retrying a payment | The load balancer hangs up after 60 seconds | The shopper sees an error while the charge goes on |
| Keeps its job queue in Redis | That Redis removes keys when it's full | Jobs lose their lock and start over |
| Reads a setting | Nothing sets it | The service runs without it |

It starts with AWS and Google Cloud, and reads Terraform, OpenTofu, Docker Compose, Kubernetes and Cloud Run files from
your repo. It never signs in to your cloud account, and never opens Terraform state or files that hold secrets. If it
can't tell where something runs, the map says so.

### Pictures in your pull requests

When Claude writes a pull request description and the change is hard to follow in words, Whorl adds a picture. You don't
have to ask, and a small change such as a rename gets none. You can also run `/whorl:pr-diagram` yourself.

<p align="center">
  <img src="assets/pr-picture.png" alt="Design mockup of a pull request picture titled An order's products and taxes now load once, not once per line. The before half shows each line of an order waiting twice, 82 waits for 41 lines; the after half shows two waits in all. Below are three separate columns: measured in production, checked on this branch, and expected once it ships." width="800">
</p>

- **It shows what changed:** before and after, a new path, or services that now talk to each other.
- **It's drawn from the map.** A script draws both versions from the code, so no box or wire is made up.
- **It keeps proof apart from guesses.** What production shows, what was checked on the branch and what Claude expects
  each get their own column. On a public repo, production numbers are left out.
- **It works for everyone.** The picture has alt text that says the same thing, and a change to the branch redraws it.

## Guardrails

- **It never touches your code.** Whorl shows what happens, where and what it leads to. It doesn't edit code, run a
  fix or suggest one. "Copy for Quorum" hands the evidence to [Quorum](https://github.com/SimplySylvia/Claude-Quorum),
  or to whoever does the fixing.
- **No finding comes from a model alone.** Every one starts from a rule and carries a path and the lines that cause it.
- **The same commit gives the same map.** The map and its findings come out byte for byte the same on every machine.
- **It doesn't guess.** A call it can't follow is counted and shown as unresolved.
- **It runs on your machine.** Whorl has no account, server or telemetry, and the map is a file on disk. It
  goes online to a data source you connect, and once to download the three packages that read your code. Drawing a PNG downloads one more, the first time.
- **It keeps totals, not data.** No raw log lines, request bodies or user data are stored, and `.env` files are never
  read.
- **It doesn't hold you up.** Its hooks report a new problem and never block your turn.

## Status

Phases 0 to 2 are built: the map works on your own TypeScript or Python repo, from the whole system down to a line of code. Phase 3 is built for OpenTelemetry and PostgreSQL, and Datadog comes next. Phase 4 is built too. The first release is phases 0 to 3, for TypeScript and JavaScript.

**So far:**

- [x] Read a TypeScript or Python repo and connect its functions, calls and loops into a map
- [x] Work out how each function and loop is drawn
- [x] Find problems with loops, requests, retries and React effects ([40 rules](docs/what-whorl-looks-for.md))
- [x] Turn rules on or off for a team, and dismiss a finding with a reason
- [x] Rules about statuses and flags
- [x] Each status as a picture: its states, and which code moves it from one to the next
- [x] Your own code on the map, with its findings
- [x] Claude can ask the map questions, and Whorl checks each edit Claude makes
- [x] The open map follows each commit
- [x] `/whorl:map`
- [x] `/whorl:audit`
- [x] `/whorl:label-clusters`
- [x] Each web route, queue worker and timed job as a flow, from the request to the reply
- [x] The whole system first: your apps, and the databases, queues and services they use
- [x] Your database tables, and the code that reads or changes each
- [x] Production numbers on the map and beside each finding, from OpenTelemetry traces and PostgreSQL
- [x] Play a request through the map, from its slowest trace or from the code alone
- [x] Where each app runs, from your Terraform, Kubernetes, Cloud Run or Docker Compose files
- [x] A picture in the pull request when the change is hard to follow (`/whorl:pr-diagram`)

| Phase | What works at the end |
|---|---|
| **0. Skeleton and viewer** | The plugin opens the map on the sample shop |
| **1. Functions and code** | `/whorl:map` draws a real TypeScript repo's functions and marks problems, and the open page follows each commit |
| **2. Flows and system** | The whole system, every request as a flow, and the timeline of earlier commits |
| **3. Heat and production data** | Production numbers on the map. **This completes the first release** |
| 4. Platform | [Where everything runs](#see-where-it-all-runs), and whether the code fits it |
| 5. Pictures for pull requests | [A picture in the description](#pictures-in-your-pull-requests) when words aren't enough |
| 6. States and Python | How a status moves, such as paid to refunded, and Python repos |

Each phase ends in a gate that has to pass before the next one starts. The steps and gates are in the
[build plan](PRD.md#build-plan).

## Docs

| Document | What's in it |
|---|---|
| [Product requirements](PRD.md) | What Whorl does, how it's built, and the phased build plan |
| [What Whorl looks for](docs/what-whorl-looks-for.md) | Every rule that works today, with an example and what it leaves alone |
| [The engine](engine/README.md) | The command line, and how the code that reads yours is organised |
| [Rules catalog](PRD.md#rules-catalog) | Every rule, the layer it works on, how it detects, and the phase it ships in |
| [Changelog](CHANGELOG.md) | Release notes |

## Contributing

Checks, rules and changelog fragments are in [CONTRIBUTING.md](CONTRIBUTING.md). Work follows the build plan, one step
per pull request.

## License

[MIT](LICENSE).
