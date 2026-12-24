# Changelog

All notable changes to this plugin. Versions match `version` in `.claude-plugin/plugin.json`. To update an
installed copy, run `claude plugin marketplace update exocortex`, then `claude plugin update whorl@exocortex`, and
restart Claude Code. If you installed from this repo's own marketplace, both names are `whorl`.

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
