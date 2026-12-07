# Whorl
Claude Code plugin: zoomable map of an app's logic loops with deterministic bad-logic findings.
Read PRD.md before any change. The UI reference for the final build is prototype/whorl-demo-v4.html (locked demo v4.28, DEMO_VER 'v4.28'): port, don't redesign. Never edit files in prototype/.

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

## Verification Commands
<!-- Managed by /quorum:init-pipeline. Keep in sync with .claude/hooks/verify-completion.sh, which runs the fast checks. -->
- **Setup:** `[ ! -f viewer/package-lock.json ] || npm --prefix viewer ci`
- **Build:** `npm --prefix viewer run build`
- **Typecheck:** `claude plugin validate --strict .`
- **Lint:** `{ ! ls hooks/*.sh >/dev/null 2>&1 || shellcheck hooks/*.sh; } && { [ ! -f engine/whorl ] || shellcheck engine/whorl; }`
- **Test:** `{ [ ! -d engine ] || pytest engine/; } && bats -r tests/`
- **Dev / start:** none
- **Final proof only (not in Stop hook):** `npx playwright test tests/viewer`

Shellcheck and pytest are guarded: each runs once its files exist (`hooks/*.sh`, `engine/`), so the hook enforces them as code lands. Typecheck is the strict plugin validation, as in Claude-Quorum.

## Code Review & Verification Standards
All code reviews, subagent audits, and `/quorum:review-loop` passes MUST strictly follow the domain failure modes, severity tags, and learned rules defined in @REVIEW.md.
