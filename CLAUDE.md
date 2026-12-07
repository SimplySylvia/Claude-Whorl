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
