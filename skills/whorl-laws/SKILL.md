---
name: whorl-laws
description: What Whorl is, what it never does, and which of its commands comes next. Use when the user asks what Whorl can do, what to run, or what a finding or an explanation on its map means, and when they ask to dismiss or restore a finding.
user-invocable: false
---

# What Whorl is

Whorl draws a map of a codebase, from folders down to single loops, and marks problems in the logic on it. It helps people
understand code they didn't write.

## What always holds

1. **Scripts own the facts.** Every box, wire and finding comes from a script that read the code. The same commit gives the same
   map.
2. **Claude owns the words.** Explanations and everyday names are Claude's, and marked so. A script refuses one that cites
   something that isn't on the map.
3. **Whorl shows problems and doesn't fix them.** No command or agent of Whorl's changes code or suggests a change. "Copy for
   Quorum" on the page hands a finding with its evidence to whoever fixes it. If the user asks you for a fix outside a Whorl
   command, that is ordinary work for you and not Whorl's.
4. **Only a person dismisses a finding.** Do it when they name the finding and the reason, as the page's "Dismiss" button has
   them do, and never of your own accord. From the repo, run one of these, and pass on what it prints:

   ```bash
   "${CLAUDE_PLUGIN_ROOT}/engine/whorl" dismiss <id> --reason <reason> --note "<note>"
   "${CLAUDE_PLUGIN_ROOT}/engine/whorl" restore <id>
   ```

   The reasons are `false-positive`, `intended`, `test-only`, `wont-fix` and `other`, which needs a note.
5. **It never holds up a turn.** Its hooks tell and never block.

## What comes next

| When | Tell the user to run |
|---|---|
| The repo has no map (no `.whorl/graph.db`) | `/whorl:map` |
| They want to see the map, or one finding, function or file on it | `/whorl:open [id or name]` |
| They want the map in everyday words, with a name for each app, flow and function | `/whorl:label-clusters` |
| They want to know what the findings mean, or which are false alarms | `/whorl:audit [file, rule, severity or finding]` |
| They want to know what a function does or what a change breaks | Nothing: ask the map yourself, as the `explore` skill says |
| A rule doesn't suit their team | `"${CLAUDE_PLUGIN_ROOT}/engine/whorl" rules` lists the rules, and turns one `--off` or `--on` |
| A finding is wrong or meant | "Dismiss" on the page, or tell you which one and why |

The commands are started by the user. Name the one that fits, and don't start it yourself.

## What it can't do yet

It reads TypeScript and Python; most rules look only at TypeScript. `/whorl:pr-diagram` isn't built. The Data view knows Prisma and SQL in the code, not Drizzle, TypeORM or Knex. The Runtime view has numbers only after `/whorl:ingest`. Findings can be
wrong: each says how. `docs/what-whorl-looks-for.md` in the plugin's folder describes every rule with an example.
