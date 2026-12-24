# Code Review Constitution (`REVIEW.md`)

## 1. Core Review Philosophy
- **Evidence Requirement:** Every finding MUST cite an exact `file:line` reference and explain the concrete failure mechanism. Never guess based on variable or function names alone.
- **Confidence:** Every finding's second line is `Confidence: <0-100>`, how sure the reviewer is that it's real. The verifier checks the least confident findings hardest; the nit cap keeps the most confident nits.
- **Security:** a finding that's an exploitable vulnerability carries a `Security: <kind>` line after its `Confidence:` line, where `<kind>` is a short name such as `injection`, `auth bypass` or `secret in log`. The dashboard flags these findings. The security reviewer always writes it. The header format is unchanged.
- **Clean Summary Header:** Start every review output with an exact count of findings by tag (e.g., `Summary: 1 IMPORTANT, 2 NIT, 0 PRE-EXISTING`). If there is nothing substantive to fix, state plainly: `Summary: 0 issues found. Ready to land.`
- **Nitpick Cap:** Maximum of **2 `[NIT]` comments** per review pass. Drop all pure style/formatting preferences covered by linters.
- **`CLAUDE.md` Drift Check:** Flag `[IMPORTANT]` if this code change makes any documented command, path, or architectural statement in `./CLAUDE.md` inaccurate or outdated.

## 2. Severity Tags (Mandatory)
Every finding must be prefixed with exactly one of these tags:
- `[IMPORTANT]` — Bugs, race conditions, data loss risks, broken edge cases, security flaws, or spec violations. **Blocks completion.**
- `[NIT]` — Minor readability or non-blocking improvements (Capped at 2 max). **Does not block completion.**
- `[PRE-EXISTING]` — Bugs or tech debt discovered in touched files that existed *prior* to this diff. **Does not block current task**, logged for separate follow-up.

## 3. What Failure Looks Like in This Repository
<!-- Tailored by /quorum:init-pipeline to this repo: a Claude Code plugin of bash hooks, Markdown skills and agents, a Python engine (engine/whorl), and a vanilla JS viewer with the v4.28 prototype's behaviour and the Exocortex design system's look. Edit freely. -->
- **Engine (`engine/`, Python):**
  - Output that isn't deterministic: unsorted dict/set iteration, timestamps, random ids or absolute paths in `graph.json` or `findings.json`. Same commit must give byte-identical files.
  - A finding with no `path[]` or no cause mark, or a claim an agent wrote into a script-owned table.
  - A rule without both `fire` and `nofire` fixtures under `engine/rules/fixtures/WH###/`, or an id that isn't `WH###`.
  - An MCP write tool that accepts a payload failing its JSON Schema, an id not in the current `graph_rev`, a quote that doesn't byte-match `whorl excerpt`, or a hit deletion.
  - A top-level `bin/` folder: the CLI lives in `engine/` and skills call it by path.
- **Hooks (`hooks/`, bash + jq):**
  - Breaking bash 3.2 (macOS system bash): `declare -A`, `mapfile`, `${var,,}`, `|&`.
  - Unquoted paths, or paths matched with forward slashes only (a hook gets backslash paths on Windows).
  - A hook that misreads its stdin JSON (missing field, no `jq` guard) or exits non-zero by accident, blocking the user's tool call or Stop.
  - A Stop hook that blocks at all (Whorl reports, it never holds a turn), or a SubagentStop hook that can block more
    than once (missing the `stop_hook_active` guard).
  - A PostToolUse hook that does slow graph work on the turn path instead of async.
- **Skills and agents (Markdown):**
  - A skill's `steps.md` and its `SKILL.md` drifting apart.
  - An agent whose tool list allows more than its role in PRD.md (the Auditor never edits).
  - Anything that edits the user's code, proposes a change to it, or tells Claude to make one: an agent or skill with Edit or Write on the repo, a finding that says what to write instead, a hook message that asks for a fix.
- **Viewer (`viewer/`):**
  - A behavior change from `prototype/whorl-demo-v4.html` (layout, shortcuts, gestures, zoom, routing, motion timing) not called for by PRD.md.
  - A look that isn't the design system's: a raw color, font, radius or shadow outside `viewer/src/design/`, or a demo style that PRD.md's "Look" table replaces (from Phase 0, step 6 on; step 4 keeps the demo's styles on purpose).
  - `viewer/dist/index.html` out of date with `viewer/src/`.
  - Broken keyboard navigation, focus, or reduced-motion handling (WCAG 2.2 AA).
- **Docs and release:**
  - A change to a skill, an agent, a hook, or the engine CLI without a changelog fragment, `changelog.d/<slug>.md` (`CONTRIBUTING.md`, "Releasing").
  - A task's diff that edits `CHANGELOG.md` or `version` in `.claude-plugin/plugin.json` (only a release does, made by `assets/src/release.sh`).
  - A change that makes PRD.md, README, or CLAUDE.md describe commands, files, or phases that no longer match.

## 4. Paths to Skip
Do not spend review tokens auditing:
- `viewer/dist/` (committed build output of `viewer/src/`)
- `prototype/` (locked behavior reference; never edited, per CLAUDE.md)
- Snapshot files unless a snapshot deletion removes critical test coverage

## 5. Convergence & Loop Rules
1. **Max 3 Rounds:** If an `[IMPORTANT]` issue survives 2 fix attempts, halt line-patching and escalate for an architectural rethink.
2. **Diff-Only on Round 2+:** In Round 2 and Round 3, inspect ONLY the lines changed since the previous round and their immediate callers. Do not re-scan untouched code to invent new findings.
3. **Class-Level Tagging:** Every `[IMPORTANT]` finding must include a `Pattern Category:` label (e.g., `Pattern Category: Missing Async Error Boundary`) so the Builder sweeps the entire diff for all instances of that pattern at once.

## 6. Learned Rules (Self-Updating Project Memory)
<!-- Append 1-line declarative rules below via /quorum:codify-lesson when repeated bugs or false positives occur in this repo -->
