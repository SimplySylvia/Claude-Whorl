# Tests for the viewer

| Kind | Run | Needs |
| --- | --- | --- |
| Node, under a second | `node --test tests/viewer/*.test.mjs` | `npm --prefix tests/viewer ci` |
| Playwright, in a browser | `npm --prefix tests/viewer test`, which also runs the Node tests | the same, and a build that is up to date |

| File | What it holds |
| --- | --- |
| [`data.test.mjs`](data.test.mjs) | The Shopfront sample holds everything the demo's data does, and the viewer's loader gets all of it back. |
| [`look.test.mjs`](look.test.mjs) | Colours, type, corners and shadows come from `viewer/src/design/` and nowhere else (PRD.md, "Look"). |
| [`docs.test.mjs`](docs.test.mjs) | Every file, function and table in the page's code says what it is for, and every code folder has a README. |
| [`pointer.spec.mjs`](pointer.spec.mjs) | Mouse and trackpad: select, pan, zoom, cross a layer, menus, minimap, resize. |
| [`touch.spec.mjs`](touch.spec.mjs) | Phone: the bottom sheet, and every gesture on the map. |
| [`keyboard.spec.mjs`](keyboard.spec.mjs) | Every keyboard shortcut and way to move without a mouse. |
| [`theme.spec.mjs`](theme.spec.mjs) | Dark, light and system themes. |
| [`quality.spec.mjs`](quality.spec.mjs) | Nothing on the map overlaps, a layer change redraws once, and axe finds no AA failure (PRD.md, "Viewer quality gates"). |
| [`flows.spec.mjs`](flows.spec.mjs) | The viewer on a map with flows: the lists that lead to them, and a function that many of them run. |
| [`system.spec.mjs`](system.spec.mjs) | A map that starts with the apps of a repo: where an app leads, and what the Stack tab says. |
| [`platform.spec.mjs`](platform.spec.mjs) | The layer above the apps: the way up to it, the way from a part to its app, and what it says about a part. |
| [`modules.spec.mjs`](modules.spec.mjs) | The Modules lens on a repo's own map: short names, at most eight of them, and circles of imports on a folder. |
| [`names.spec.mjs`](names.spec.mjs) | The names that Claude gave: where they show, how they are told from the code's own, and how to hide them. |
| [`folders.spec.mjs`](folders.spec.mjs) | The viewer on a repo's own map: folders, files, functions, loops and their code. |
| [`changes.test.mjs`](changes.test.mjs) | What a commit changed is found by the code, and adding a change to a map gives the map itself. |
| [`follow.spec.mjs`](follow.spec.mjs) | An open page catches up with new commits, and stays where it was. |
| [`past.test.mjs`](past.test.mjs) | One step back gives the map of the commit before, and what the marks of the timeline say. |
| [`walk-code.test.mjs`](walk-code.test.mjs) | A request walked through its flow from the code alone, and on into the job it hands out. |
| [`cost.test.mjs`](cost.test.mjs) | What a path of a wire costs: crossing, sharing its way, and going through a box. |
| [`timeline.spec.mjs`](timeline.spec.mjs) | Going back to old commits and coming back, with no box out of place. |
| [`no-source.spec.mjs`](no-source.spec.mjs) | The map without production data: every picture opens, and nothing on it looks measured. |
| [`other-map.spec.mjs`](other-map.spec.mjs) | The viewer works on a map that isn't the sample. |
| [`pages.mjs`](pages.mjs) | Opens the built viewer, and the demo it was ported from, on the Shopfront map. |
| [`playwright.config.mjs`](playwright.config.mjs) | How Playwright runs the viewer's tests. |

`WHORL_PAGE=demo` runs the behaviour tests on the demo instead, to tell a bug in the port from one it inherited.
