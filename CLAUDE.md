# Whorl
Claude Code plugin: zoomable map of an app's logic loops with deterministic bad-logic findings.
Read PRD.md before any change. The UI has two references. Look: the Exocortex design system (https://claude.ai/artifact/Ft8DyczDQaPvmu9kB6TkTa) and the Whorl boards (https://claude.ai/artifact/6hqkkk8BBnS47zmnPdhQZ3). Behaviour: prototype/whorl-demo-v4.html (locked demo v4.28, DEMO_VER 'v4.28'); port it, don't reinvent it. Never edit files in prototype/. PRD.md, "Look", lists what changes from the demo.

## Rules
- Scripts own facts, agents own words. No finding without path[] and a cause mark.
- Deterministic output: same commit -> byte-identical graph.json and findings.json.
- No top-level bin/. CLI lives in engine/; skills call it by path.
- Every rule ships with fire and nofire fixtures. Rule ids are WH###.
- Follow Claude-Quorum conventions for manifests, hooks, skills (SKILL.md + steps.md) and evals.
- Whorl surfaces issues. It never edits code, runs a fix or suggests one (PRD.md, "Whorl surfaces, it does not fix").
- Before you add, move or change code, use the `code-standard` skill (`.claude/skills/code-standard/`).
- Doc comments follow NumPy's docstring layout, in Python and JavaScript, and every code folder has a README that names each file (CONTRIBUTING.md, "How code is written").
- Before you commit, or open or edit a pull request, use the `pull-request` skill (`.claude/skills/pull-request/`). The user is the author of everything that goes to GitHub: no Claude author, no credit line, and no link to a Claude session or project.
- Work one PRD build-plan step per PR. Do not start a phase before its gate passes.

## Checks
assets/src/validate-strict.sh .
python3 -m numpydoc lint $(git ls-files "*.py")
pytest engine/ && bats -r tests/ && node --test tests/viewer/*.test.mjs && shellcheck hooks/*.sh engine/whorl assets/src/*.sh
npm --prefix viewer run build && npm --prefix tests/viewer test

## Verification Commands
<!-- Managed by /quorum:init-pipeline. Keep in sync with .claude/hooks/verify-completion.sh, which runs the fast checks. -->
- **Setup:** `npm --prefix viewer ci && npm --prefix tests/viewer ci`
- **Build:** `npm --prefix viewer run build`
- **Typecheck:** `assets/src/validate-strict.sh .`
- **Lint:** `{ ! ls hooks/*.sh >/dev/null 2>&1 || shellcheck hooks/*.sh; } && { [ ! -f engine/whorl ] || shellcheck engine/whorl; } && shellcheck assets/src/*.sh && { ! python3 -c "import numpydoc" 2>/dev/null || python3 -m numpydoc lint $(git ls-files "*.py"); }`
- **Test:** `{ [ ! -d engine ] || pytest engine/; } && bats -r tests/ && node --test tests/viewer/*.test.mjs`
- **Dev / start:** none
- **Final proof only (not in Stop hook):** `npm --prefix tests/viewer test`

Shellcheck and pytest are guarded: each runs once its files exist (`hooks/*.sh`, `engine/`), so the hook enforces them as code lands. The docstring check runs where `numpydoc` is installed, and always in CI. Typecheck is `claude plugin validate --strict .` through `assets/src/validate-strict.sh`, which allows only the root-CLAUDE.md warning, as Claude-Quorum's allows its bin/ one.

## Code Review & Verification Standards
All code reviews, subagent audits, and `/quorum:review-loop` passes MUST strictly follow the domain failure modes, severity tags, and learned rules defined in @REVIEW.md.
