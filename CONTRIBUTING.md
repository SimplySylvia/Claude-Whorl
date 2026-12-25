# Contributing to Whorl

Read [PRD.md](PRD.md) and [CLAUDE.md](CLAUDE.md) first. Work one build-plan step per pull request, on a
`feat/<slug>` or `fix/<slug>` branch, and don't start a phase before the previous phase's gate passes.

You need `bash`, `git`, `jq`, [`bats-core`](https://github.com/bats-core/bats-core), `shellcheck`, Python 3.11+ with
`pytest`, `jsonschema` and `numpydoc`, Node 22, and Claude Code.

## Checks

```bash
assets/src/release-notes.sh check   # this version's release notes ("Writing release notes" below)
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
version macOS ships. macOS itself is checked when a release is due, that is when `plugin.json`'s version has no tag yet,
because GitHub's macOS runners are slow to start. For a change that leans on `sed`, `date` or another tool that differs
there, run it by hand: `gh workflow run ci.yml --ref <branch>`.

Once in a while, and before you release a change to `engine/whorl_core/store/` or `layout/`, map the history of a real repo
too. It walks through 200 commits forwards, backwards and at random, and compares each map with one made from nothing. It takes
about ten minutes, and needs a clone with that many commits:

```bash
assets/src/replay.py <a TypeScript repo>
gh workflow run ci.yml --ref <branch> -f replay=true   # the same for two public repos, on macOS
```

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
  `engine/rules/fixtures/WH###/`. The rule is one file in `engine/whorl_core/rules/`, and is found by its name. Describe it in
  [`docs/what-whorl-looks-for.md`](docs/what-whorl-looks-for.md) too, with an example that the tests run.
- **The Shopfront data is generated.** `fixtures/shopfront/from-demo.mjs` writes both files from the demo's sample data.
  Change the script, not the JSON.
- **Deterministic output.** The same commit gives byte-identical `graph.json` and `findings.json`.
- **No top-level `bin/`.** The CLI lives in `engine/`, and skills call it by path.
- **`prototype/` is locked.** It is the v4.28 reference for how the viewer behaves: port from it, never edit it. The look comes
  from the design system (PRD.md, "Look").

## Releasing

**A change to a skill or an agent is tried with the evals.** `evals/run.sh` runs them with a real model on your own Claude
account, so CI doesn't. [`evals/README.md`](evals/README.md) says what each one tries.

**A change to a skill, an agent, a hook, the engine or the viewer gets a changelog fragment.** It adds
its release notes in a file of its own, `changelog.d/<slug>.md`. `<slug>` is the task's slug; for a change made
outside a task, pick a short name for the change (`clear-labels.md`). The `changelog.d/` folder is always there:
a release keeps it and its `README.md`, which is not a fragment.

**A fragment's format.** Notes under any of three headings, in the wording of
[`CHANGELOG.md`](CHANGELOG.md):

```markdown
### Added

- **A release script.** `assets/src/release.sh <version>` gathers the changelog fragments into `CHANGELOG.md`.

### Changed

- **Changelog notes in a file per change.** A task writes its notes to `changelog.d/<slug>.md`.

### Fixed

- **Labels and wires no longer cross.** A wire's label keeps clear of other wires, their arrows and the boxes around it.
```

Leave out a heading you have no note for. The release script refuses a fragment it can't place, so: only
`### Added`, `### Changed` and `### Fixed`; no text above the first heading; each heading once, with at least one
note under it; and no other line that starts with `#` (indent a code example inside a note).

**A task never edits `CHANGELOG.md` or `version` in `.claude-plugin/plugin.json`.** Two unmerged tasks that both
did would conflict on the same lines. The one exception is a release's own diff.

**Commit the fragments before you release.** The release deletes them, and git can bring back only a file that
was committed.

**To release,** on a branch from `main`, run

```bash
assets/src/release.sh <version>      # for example: assets/src/release.sh 0.2.0
```

- **It writes** a new `## <version> (<today's date>)` section into `CHANGELOG.md`, above the last release: the
  fragments' notes under `### Added`, `### Changed` and `### Fixed`, fragments in the order of their file names.
  It sets the version line of `.claude-plugin/plugin.json` to `<version>` and changes nothing else in that file.
- **It deletes** the fragments and keeps `changelog.d/` and its `README.md`. Its output lists each fragment it
  gathered.
- **It refuses,** and changes nothing, when:
  - there is no fragment;
  - `<version>` is not `X.Y.Z` (no `v` in front), or is not higher than the current version;
  - `CHANGELOG.md` already has a `## <version>` section;
  - a fragment has no heading at all, text above its first heading, a heading other than the three, a heading
    twice, or a heading with no note under it (the message names the file, and the line where there is one);
  - `CHANGELOG.md` or `.claude-plugin/plugin.json` is missing, or `plugin.json` has no single version line, or a
    version there that is not `X.Y.Z`.
- **It does not commit, tag or push.** The section it writes is a draft: add the summary and fit each entry to
  [Writing release notes](#writing-release-notes), run `assets/src/release-notes.sh check`, then commit. Leave the
  tag to the Release workflow (below).

**To undo a release you have not committed yet,** run this in the repo root:

```bash
git checkout HEAD -- CHANGELOG.md .claude-plugin/plugin.json changelog.d
```

If nothing in `changelog.d/` was ever committed, leave `changelog.d` out of that command: git has none to bring
back. The script's output ends with the same command.

`assets/src/release.sh --help` says the same. Users pick a release up with `claude plugin update whorl@exocortex` once
their marketplace refreshes (`whorl@whorl` when they installed from this repo's own marketplace), and that reads the
version on `main`, so a bump that lands on `main` ships.

**Open the release as a pull request.** CI runs on macOS too while the version has no tag, so it's tested there before
it ships. Merging it is what releases it.

You don't tag or publish by hand. When CI passes on a push to `main`, the Release workflow
(`.github/workflows/release.yml`) publishes the GitHub release for that version: titled `Whorl X.Y.Z`, with the
version's CHANGELOG section as its notes, tagged `vX.Y.Z` on the commit CI tested, and marked latest. A version that
already has a release is skipped, so ordinary pushes publish nothing.

CI's `release notes` step runs `assets/src/release-notes.sh check`, so a bump whose section is missing, undated, empty,
or breaks a rule below fails before it ships. To preview the release as it will be published:

```bash
assets/src/release-notes.sh notes "$(assets/src/release-notes.sh version)" --repo SimplySylvia/Claude-Whorl
```

### Writing release notes

A version's CHANGELOG section is its release note, so write it for the person deciding whether to update, not for
whoever built the change. The rules follow [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
[Common Changelog](https://common-changelog.org/), the release-notes part of
[GitHub's docs style guide](https://docs.github.com/en/contributing/style-guide-and-content-model/style-guide), and
[Kubernetes' release-notes guide](https://www.kubernetes.dev/docs/guide/release-notes/).

```markdown
## 0.2.0 (2027-01-15)

One or two sentences on what this release brings. No action needed.

### Action needed
### Added
### Changed
### Deprecated
### Removed
### Fixed
### Security
```

- **Summary first.** One or two sentences, at most 300 characters. End it with "No action needed." unless there's
  an Action needed group.
- **Action needed** holds the steps an update asks of you, such as mapping a repo again. The entry for the
  change behind each step starts `**Breaking:**`, first in its group.
- **Groups** come in the order above, each once. Leave out the empty ones.
- **One entry, one change.** A bold lead-in that states what you now get, then at most two sentences: 800
  characters in all. Link the README for the rest.
- **What the user sees, not how it was built.** Leave out module moves, tests, CI, and pixel values. A fix says
  what no longer happens ("Tab no longer cuts off…"), never "Fixed a bug".
- **Present tense, "you", and backticks** for commands, flags, files, and settings.
- **Point to where it's explained.** End an entry with a link to the README section on the change, when there is one.
  When the change is one you can see, also embed that section's own image under the entry: copy its `<img>` or
  `<picture>` block, alt text and all, and swap each `assets/…` path for its URL at the tag (below).
- **Absolute links, pinned to the tag**: `https://github.com/SimplySylvia/Claude-Whorl/blob/vX.Y.Z/README.md#section`
  for a page, `…/raw/vX.Y.Z/assets/…` for an image. Relative links break on the release page. The workflow adds the
  Full diff link, from the last version that has a tag.

Wrap lines in the CHANGELOG as usual: `notes` joins them for the release, since GitHub shows every newline as a
line break. `check` enforces the summary and its length, the group names and order, no empty group, the bold
lead-ins, entry length (an image block doesn't count), "Fixed a bug", absolute links and image sources, alt text on
every image, and the action signal. A link pinned to the release's own tag must name a file in that commit, and its
`#section` a heading in that file. Whether a change is user-visible or breaking is your call.
