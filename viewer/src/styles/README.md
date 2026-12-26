# styles: how the page looks

`viewer/build.mjs` joins these in the order below, after [`design/`](../design/). **A later file overrides an earlier one**, so the order
matters. The first five came from the demo and mostly say where things sit. `drawing.css` and `controls.css` give them
Whorl's look.

| File | What it holds |
| --- | --- |
| [`base.css`](base.css) | The parts of the page: plain elements, the header, lists, code, dialogs and the other pieces inside panels. |
| [`shell.css`](shell.css) | Where the bars, panels and tabs around the map sit, and how the corners of nested shapes line up. |
| [`views.css`](views.css) | What the four views add: the view buttons, notes about state, runtime tables, queries and the player. |
| [`phone.css`](phone.css) | What changes on a phone. `.m` is set from the page's own width, so the phone preview uses the same rules. |
| [`map.css`](map.css) | The map as the demo drew it. `drawing.css` comes later and gives it its look. |
| [`drawing.css`](drawing.css) | The map: boxes, wires, groups, chips and what each view lays over them. Boxes are tinted by kind and outlined by finding; wires are grey, dotted for events, and red or amber only where they close a suspect loop. |
| [`controls.css`](controls.css) | How bars, panels, tabs, buttons, cards and dialogs look. Where they sit and how they move is in the other files. |
| [`timeline.css`](timeline.css) | The timeline above the tools, its marks, and how the page looks while it shows the past. |
| [`motion.css`](motion.css) | How things move: one set of speeds and curves, and how every floating surface comes and goes. |

No file here may hold a colour, font, corner or shadow of its own: each is a `var(--…)` from the design folder, and
`tests/viewer/look.test.mjs` checks it.
