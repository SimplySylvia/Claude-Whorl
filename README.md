<div align="center">

<img src=".claude-plugin/icon.png" alt="Whorl icon" width="96">

# Whorl

**Whorl draws your codebase as a map you can zoom, from the whole system down to one loop, and marks the loops that
go wrong.**

Fixed rules find the problems and point at the lines. Claude explains them in plain words. The map redraws with each
commit, and the same commit always gives the same map. Use it to learn a codebase, or to find the retry that never
stops.

<p>
  <a href="https://code.claude.com/docs/en/plugins-reference"><img src="https://img.shields.io/badge/Claude_Code-plugin-D97757?logo=claude&logoColor=white" alt="Claude Code plugin"></a>
  <a href="#status"><img src="https://img.shields.io/badge/status-in_development-f0883e" alt="Status: in development"></a>
  <a href=".claude-plugin/plugin.json"><img src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2FSimplySylvia%2FClaude-Whorl%2Fmain%2F.claude-plugin%2Fplugin.json&query=%24.version&label=version&color=ff6a55" alt="Version"></a>
  <a href="https://github.com/SimplySylvia/Claude-Whorl/actions/workflows/ci.yml"><img src="https://github.com/SimplySylvia/Claude-Whorl/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue" alt="License: MIT"></a>
</p>

[Why](#why) · [Try the demo](#try-the-demo) · [How it works](#how-it-works) · [Guardrails](#guardrails) ·
[Status](#status) · [Docs](#docs)

</div>

> [!NOTE]
> Whorl is being built and can't map your code yet. This page describes the first release. Its pictures are design
> mockups of a sample shop, with every planned phase finished.

<p align="center">
  <img src="assets/map-system.png" alt="Design mockup of the System layer: the sample shop's services, queue and databases as boxes joined by wires. Boxes with a finding in or beneath them are outlined in red or amber, a red wire shows the order worker putting jobs back on the queue it reads, and a panel on the right lists 16 open findings, worst first." width="880">
</p>

## Why

The bugs that hurt most in production are often loops, and they're hard to see because they span files and services.
A linter reads one file. An architecture diagram shows the boxes but not what they do. Whorl looks for loops like
these:

- **A retry with no limit.** One declined card becomes a request that never ends.
- **Retries on top of retries.** Three layers that each try three times make 27 calls.
- **A queue that feeds itself.** A worker handles a message, then publishes the same one again.
- **A poll that overlaps itself.** The next check starts before the last one has finished.
- **A status anyone can overwrite.** A cancelled order is marked paid, because nothing checked first.

Most of the time you just want to know how the code works. The same map answers that: what each service does, and
what a request touches on its way through.

## Try the demo

The prototype shows how the map will behave, on the sample shop. It's one HTML file with nothing to install:

```bash
git clone https://github.com/SimplySylvia/Claude-Whorl
open Claude-Whorl/prototype/whorl-demo-v4.html   # xdg-open on Linux, start on Windows
```

Double-click a box to go in and press Esc to come back out. `T` turns on the heat map, `F` shows only findings, and
`1` to `4` switch views. The finished map keeps this behaviour and takes the look of the pictures on this page.

### Commands in the first release

You'll need [Claude Code](https://code.claude.com/docs) with plugin support, plus Python 3.11 or later, `bash`, `git`
and `jq`. This repo is both the plugin and its marketplace:

```
/plugin marketplace add SimplySylvia/Claude-Whorl
/plugin install whorl@whorl
```

It installs today, but the commands only reply that they aren't built yet.

| You want to | Run |
|---|---|
| Map this repo and see its worst loops | `/whorl:map` |
| Open the map, at a box, a finding or an earlier commit | `/whorl:open [node or finding] [--at commit]` |
| Have Claude explain the findings and flag likely false alarms | `/whorl:audit [filter]` |
| Lay production numbers over the map | `/whorl:ingest [datadog, otel or postgres]` |
| Ask how something works | Just ask, such as "why does checkout retry forever?" |

## How it works

Scripts own the facts and Claude owns the words. A local engine reads the code, builds the map and runs the rules,
with no model involved. Claude names things and explains them, and its words are always marked as Claude's.

### Four layers, one map

Zoom into a box to see what's inside it. A finding is one loop seen from four distances, so a red edge on a service
leads all the way down to the lines that cause it.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/layers-dark.svg">
    <img src="assets/layers-light.svg" alt="One retry loop at four zoom layers. System: the Payment service box is marked. Flow: the Charge card step is marked. Function: the while (true) loop is marked. Loop: while (true), stripe.charges.create and the catch with its sleep are all marked, and a wire runs from the last back to the first, labelled again, forever." width="880">
  </picture>
</p>

At the bottom, the loop sits beside its code. Every finding shows the path it follows, the lines that cause it, how
sure Whorl is, and why it might be wrong.

<p align="center">
  <img src="assets/map-loop.png" alt="Design mockup of the Loop layer: a while (true) loop around a Stripe charge drawn as boxes with red wires labelled throws and again, forever. Beside it, the code of payments/charge.ts with the cause lines in red and their effects in blue, and a note that nothing here stops it." width="880">
</p>

### It moves with your commits

Leave the page open while you or Claude build. After each commit, what changed lights up and every other box stays
where it was. The commit history is a timeline: pick a commit and the whole map is as it was then.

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

## Guardrails

- **It never touches your code.** Whorl shows what happens, where and what it leads to. It doesn't edit code, run a
  fix or suggest one. "Copy for Quorum" hands the evidence to [Quorum](https://github.com/SimplySylvia/Claude-Quorum),
  or to whoever does the fixing.
- **No finding comes from a model alone.** Every one starts from a rule and carries a path and the lines that cause it.
- **The same commit gives the same map.** The map and its findings come out byte for byte the same on every machine.
- **It doesn't guess.** A call it can't follow is counted and shown as unresolved.
- **It runs on your machine.** Whorl has no account, server or telemetry, and the map is a file on disk. The only
  network calls it makes are to a data source you connect.
- **It keeps totals, not data.** No raw log lines, request bodies or user data are stored, and `.env` files are never
  read.
- **It doesn't hold you up.** Its hooks report a new problem and never block your turn.

## Status

Whorl is in Phase 0. The plugin's skeleton is in place, and the map is next. The first release is phases 0 to 3, for
TypeScript and JavaScript.

| Phase | What works at the end |
|---|---|
| **0. Skeleton and viewer** | The plugin opens the map on the sample shop |
| **1. Loops you can see** | `/whorl:map` finds bad loops in a real TypeScript repo, and the open page follows each commit |
| **2. Flows and system** | The System and Flow layers, and the timeline of earlier commits |
| **3. Heat and production data** | Production numbers on the map. **This completes the first release** |
| 4. Platform | A layer above System that shows where everything runs, read from Terraform and similar files |
| 5. Pictures for pull requests | Claude adds a picture to a description when words aren't enough |
| 6. States and Python | How a status moves, such as paid to refunded, and Python repos |

Each phase ends in a gate that has to pass before the next one starts. The steps and gates are in the
[build plan](PRD.md#build-plan).

## Docs

| Document | What's in it |
|---|---|
| [Product requirements](PRD.md) | What Whorl does, how it's built, and the phased build plan |
| [Rules catalog](PRD.md#rules-catalog) | Every rule, the layer it works on, how it detects, and the phase it ships in |
| [Changelog](CHANGELOG.md) | Release notes |

## Contributing

Checks, rules and changelog fragments are in [CONTRIBUTING.md](CONTRIBUTING.md). Work follows the build plan, one step
per pull request.

## License

[MIT](LICENSE).
