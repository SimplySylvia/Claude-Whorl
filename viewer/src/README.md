# The viewer's source

The page that shows a map. `viewer/build.mjs` turns it into one file, `viewer/dist/index.html`.

| File | What it holds |
| --- | --- |
| [`main.js`](main.js) | Start the viewer: once the fonts are here, run every step below in order. |
| [`boot.js`](boot.js) | What happens once the page is wired up: open the first picture, offer the tour, and let the tests in. |
| [`index.html`](index.html) | The page's fixed parts, with a place for the styles, the map and the script. |

| Folder | What is in it |
| --- | --- |
| [`core/`](core/) | The page's state, and small helpers every part uses |
| [`data/`](data/) | Reading the map's files into tables, and what each table holds |
| [`model/`](model/) | Questions about the map: findings, health, state machines |
| [`layout/`](layout/) | Where boxes, wires and labels go |
| [`map/`](map/) | Drawing the picture, and moving around it |
| [`views/`](views/) | The Runtime, Data and State views, and the play-through |
| [`panels/`](panels/) | What the panels say |
| [`shell/`](shell/) | The frame, bars, menus and dialogs around the map |
| [`input/`](input/) | Mouse, keyboard, wheel and touch |
| [`design/`](design/) | The design system's tokens and fonts |
| [`styles/`](styles/) | The style sheets |

## How it fits together

1. `data/` reads `window.WHORL`, which holds both files of the map.
2. `main.js` waits for the fonts, because text is measured to place it, then runs each part's `init` in order.
3. `boot.js` opens the first picture, or the one in the page's address.
4. From then on a person does something, `input/` changes the state, `S`, and the page draws itself from it again
   (see [`core/`](core/)).

`core/` and `data/` import nothing from other folders. `model/` and `layout/` build on those two and each other. `map/`, `views/`,
`panels/`, `shell/` and `input/` are the page itself and call one another, so they do next to nothing while they load: whatever has to happen
first is in an `init` function that `main.js` runs.

## Where to look

| To change | Start in |
| --- | --- |
| what a box shows | `map/boxes.js`, `map/strips.js` |
| how wires run | `layout/cost.js` for which path wins, `layout/candidates.js` for which are tried |
| a shortcut | `input/keyboard.js`, and `shell/shortcuts.js`, which lists it |
| what a finding says | `panels/detail.js` |
| a button | `input/clicks.js` for what it does |
| a new field in `graph.json` | `data/load.js`, and the schema in `engine/schema/` |
