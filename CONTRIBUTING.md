# Contributing to Whorl

Read [PRD.md](PRD.md) and [CLAUDE.md](CLAUDE.md) first. Work one build-plan step per pull request, on a
`feat/<slug>` or `fix/<slug>` branch, and don't start a phase before the previous phase's gate passes.

You need `bash`, `git`, `jq`, [`bats-core`](https://github.com/bats-core/bats-core), `shellcheck`, Python 3.11+ with
`pytest`, `jsonschema` and `numpydoc`, Node 22, and Claude Code.

## Checks

```bash
assets/src/validate-strict.sh .     # claude plugin validate --strict; fails on any warning but the root CLAUDE.md one
shellcheck hooks/*.sh engine/whorl assets/src/*.sh
python3 -m numpydoc lint $(git ls-files "*.py")   # docstrings
pytest engine/
bats -r tests/
node --test tests/viewer/*.test.mjs # sample data, look, doc comments and READMEs
npm --prefix viewer run check       # viewer/dist/index.html is what viewer/src/ builds
npm --prefix tests/viewer test      # Playwright, on the built viewer
```

The last three need `npm --prefix viewer ci && npm --prefix tests/viewer ci` once. After a change under `viewer/src/`, run
`npm --prefix viewer run build` and commit `viewer/dist/index.html` with it. To look at the viewer on the sample map:

```bash
node viewer/build.mjs --with fixtures/shopfront /tmp/whorl.html
```

CI runs them on Linux, on every pull request and every push to `main`, and runs bats a second time under bash 3.2, the
version macOS ships. macOS itself is checked before a release, when `CHANGELOG.md` changes, because GitHub's macOS
runners are slow to start. For a change that leans on `sed`, `date` or another tool that differs there, run it by hand:
`gh workflow run macos.yml --ref <branch>`.

`.claude/hooks/verify-completion.sh` runs the same fast checks before Claude may call a task done.

`.gitattributes` keeps every text file LF on every platform, because `shellcheck` and `claude plugin validate` reject
CRLF.

## Commits and pull requests

You are the author of everything you send: no `Co-Authored-By` for a tool, no "Generated with" line, and no link to a Claude
chat, session or project. A pull request follows [the template](.github/pull_request_template.md), in about 250 words that
show. Claude Code picks both rules up from the `pull-request` skill in
[`.claude/skills/`](.claude/skills/pull-request/SKILL.md), and `.claude/settings.json` turns its credit lines off. Change
the skill when you change this section.

## How code is written

Claude Code picks up these rules by itself, as steps to follow, from the `code-standard` skill in
[`.claude/skills/`](.claude/skills/code-standard/SKILL.md). Change the skill when you change this section.

**Folders.** Code is grouped by the job it does, and every folder of code has a `README.md` that names each file and says how they
work together. Add a file to its README in the same commit. [`viewer/src/`](viewer/src/) and
[`engine/whorl_core/`](engine/whorl_core/) are the places to start.

**Doc comments.** Every module, function, class and table has one, in the layout of
[NumPy's docstrings](https://numpydoc.readthedocs.io/en/latest/format.html): a one-line summary, then `Parameters`, `Returns` or
`Yields`, `Raises` and `Notes` where they apply. JavaScript uses the same layout in a `/** */` comment, so both halves of the repo
read alike:

```js
/**
 * Find a box on a picture.
 *
 * Parameters
 * ----------
 * gid : string
 *     The picture's id.
 *
 * Returns
 * -------
 * Object|null
 *     The box, or null when the picture has none.
 */
```

A summary is a full sentence that says what a caller gets, and doesn't repeat the name. `numpydoc lint` checks the Python and
`tests/viewer/docs.test.mjs` the JavaScript: the parameters match the function, what it returns is described, and every file is in
its README. A test's name says what it checks, so a test needs no more than that.

## Rules

- **Every rule ships with fixtures.** A rule `WH###` comes with `fire` and `nofire` files under
  `engine/rules/fixtures/WH###/`.
- **The Shopfront data is generated.** `fixtures/shopfront/from-demo.mjs` writes both files from the demo's sample data.
  Change the script, not the JSON.
- **Deterministic output.** The same commit gives byte-identical `graph.json` and `findings.json`.
- **No top-level `bin/`.** The CLI lives in `engine/`, and skills call it by path.
- **`prototype/` is locked.** It is the v4.28 reference for how the viewer behaves: port from it, never edit it. The look comes
  from the design system (PRD.md, "Look").

## Releasing

**A change to a skill, an agent, a hook, or the engine gets a changelog fragment,** `changelog.d/<slug>.md`, where
`<slug>` is the task's slug. Its format, as in Claude-Quorum:

```markdown
### Added

- **A short bold summary.** One or two sentences on what changed for the user.

### Changed

### Fixed
```

Leave out a heading you have no note for. Only `### Added`, `### Changed` and `### Fixed`; no text above the first
heading; each heading once, with at least one note under it.

**A task never edits `CHANGELOG.md` or `version` in `.claude-plugin/plugin.json`.** Two unmerged tasks that both did
would conflict on the same lines. A release gathers the fragments into a new `## <version> (<date>)` section of
`CHANGELOG.md`, sets the version, and deletes the fragments, keeping `changelog.d/README.md`. Open it as a pull request
and merge it once the macOS check passes.
