# Changelog

All notable changes to this plugin. Versions match `version` in `.claude-plugin/plugin.json`. To update an
installed copy, run `claude plugin marketplace update exocortex`, then `claude plugin update whorl@exocortex`, and
restart Claude Code. If you installed from this repo's own marketplace, both names are `whorl`.

## 0.2.0 (2026-12-26)

Whorl maps your own TypeScript or Python repo: the whole system, each request, every loop and status, down to a line
of code. It follows your commits, points out problems and draws pictures for pull requests. No action needed.

### Added

- **`/whorl:map` maps your repo and opens the map in the browser.** It names the five worst findings and counts the
  others. The first run downloads three pinned packages, checked by hash. See [Map your own code](https://github.com/SimplySylvia/Claude-Whorl/blob/v0.2.0/README.md#map-your-own-code).
- **The map starts with the whole system.** The first picture shows each app in the repo and the databases, queues and
  outside services its code calls. A double-click goes in, to an app's routes, folders, files and functions.
- **Every request is a flow.** Each web route, queue worker and timed job reads from left to right, with its calls to
  databases, queues and services, and its replies. It leads on to the worker that picks a job up, and to the route that
  answers a request. See [Follow a request](https://github.com/SimplySylvia/Claude-Whorl/blob/v0.2.0/README.md#follow-a-request).
- **Python works too.** Whorl reads FastAPI, Flask, Django, Celery and Dramatiq apps, and eight rules check their code.
- **Forty rules look for problems.** They cover loops, recursion, retries, queries sent one by one, React effects,
  statuses, circles of imports, and settings of the platform. Each finding has a path, the lines that cause it, and why it
  might be wrong. See [What Whorl looks for](https://github.com/SimplySylvia/Claude-Whorl/blob/v0.2.0/docs/what-whorl-looks-for.md).
- **Your team picks the rules.** `.whorl/config.toml` turns a rule off, changes how serious it is, or keeps it out of some
  folders. `engine/whorl dismiss <id>` or a `// whorl-ignore` comment keeps a wrong finding away, with a reason.
- **The open map follows your commits.** The page shows the new map within seconds, lights what is new or changed, and
  leaves the other boxes where they were. A Changes tab lists what is different. See
  [Keep it open while you code](https://github.com/SimplySylvia/Claude-Whorl/blob/v0.2.0/README.md#keep-it-open-while-you-code).
- **You can go back to any commit.** Press `L` for the timeline: step through the last 300 commits, or compare any two. It
  fills in by itself in the background. See [Go back to any commit](https://github.com/SimplySylvia/Claude-Whorl/blob/v0.2.0/README.md#go-back-to-any-commit).
- **States shows how a status moves.** Each status in your code or database has a picture of its states and the function
  that makes each move. Stripe's payment and subscription are there as Stripe keeps them.
- **The Data view shows your tables with no database connected.** Press `3` for every table of your Prisma schema or SQL,
  and the code that reads or changes it.
- **Production numbers lie over the map.** `/whorl:ingest` takes a file of OpenTelemetry traces or asks your PostgreSQL. You
  see what is slow or failing, play the slowest trace, and find what production says on each finding. Only totals are kept.
  See [Heat, when you have production data](https://github.com/SimplySylvia/Claude-Whorl/blob/v0.2.0/README.md#heat-when-you-have-production-data).
- **Platform shows where everything runs.** Whorl reads Terraform, Kubernetes, Cloud Run and Docker Compose files, on AWS and
  Google Cloud, and never signs in anywhere. See [See where it all runs](https://github.com/SimplySylvia/Claude-Whorl/blob/v0.2.0/README.md#see-where-it-all-runs).
- **`/whorl:pr-diagram` gives a pull request the picture that explains it.** Claude starts it by itself when a change is hard
  to follow, and a rename gets none. `whorl draw` does the same from the terminal, and says first which databases, buckets or queues the change would delete. See
  [Pictures in your pull requests](https://github.com/SimplySylvia/Claude-Whorl/blob/v0.2.0/README.md#pictures-in-your-pull-requests).
- **Claude uses the map while it works.** It asks what calls a function or what a change can reach before it edits, and
  hears at once when an edit brings a new serious problem. Whorl never blocks a turn. See
  [Use it in Claude Code](https://github.com/SimplySylvia/Claude-Whorl/blob/v0.2.0/README.md#use-it-in-claude-code).
- **`/whorl:audit` has Claude explain the findings.** The page shows each explanation beside its finding, marked as Claude's,
  with the likely false alarms flagged. Whorl refuses one that cites a box or a line that isn't there.
- **`/whorl:label-clusters` gives the map friendly names.** A small model names the apps, flows and most used functions, and says
  in a sentence what each does.
- **The Modules lens shows how folders depend on each other.** Import circles get one color, and files in the middle of
  everything are marked.

### Changed

- **The Stack tab works on real repos.** It shows what each app is built with, its versions, and where it runs. There are
  logos for 34 more frameworks, databases and services.

### Fixed

- **The tool bar no longer covers the right panel on a narrower window.** It gives up its words first, then the tools that
  have a key as well.
- **The arrow keys, Home and End work as soon as the player opens.** You no longer have to click beside it first.

## 0.1.0 (2026-12-24)

The first numbered version. The map opens on a sample shop, so you can see how it will work, and the engine starts to
read TypeScript. It can't map your own code yet. No action needed.

### Added

- **`/whorl:open` shows the map in your browser.** Give it a box, a layer or a finding to start there. It works from
  disk with no server, and in a repo with no map yet it opens the sample shop and says so. See
  [Status](https://github.com/SimplySylvia/Claude-Whorl/blob/v0.1.0/README.md#status).
- **You can go from the whole system down to a line of code.** Double-click a box to go in and press Esc to come back
  out. See [Zoom from the system to the code](https://github.com/SimplySylvia/Claude-Whorl/blob/v0.1.0/README.md#zoom-from-the-system-to-the-code).
- **Problems show where they are.** A box's edge shows the worst finding in it or beneath it, and a finding says what
  is wrong and where. "Copy for Quorum" hands it on. See
  [See problems where they are](https://github.com/SimplySylvia/Claude-Whorl/blob/v0.1.0/README.md#see-problems-where-they-are).
- **The map has light, dark and system themes.** Pick one in the menu under the Whorl name. It starts dark.
- **The map works from the keyboard and with a screen reader.** The search box, the panels and the code all have names,
  and a finding's severity is a shape as well as a colour.
- **Whorl reads TypeScript.** `engine/whorl scan` counts a repo's files, functions, calls and loops, and
  `engine/whorl facts <file>` prints what it read in one file. The first run downloads two pinned packages, checked by
  hash, into the plugin's own folder.
- **`engine/whorl validate` checks a map before anything draws it.** It refuses a finding with no path or no cause in
  the code.

### Removed

- **`/whorl:fix`, the Fixer agent and the `fixer_model` setting are gone.** Whorl shows problems and never edits code or
  suggests a change. See [Guardrails](https://github.com/SimplySylvia/Claude-Whorl/blob/v0.1.0/README.md#guardrails).
