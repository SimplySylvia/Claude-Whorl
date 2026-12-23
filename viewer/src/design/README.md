# The design folder

Every colour, font, corner and shadow in the viewer comes from here. Outside this folder the viewer names them only as
`var(--…)`, and a test (`tests/viewer/look.test.mjs`) says so.

| File | What it is |
| --- | --- |
| `tokens.json` | A copy of the [Exocortex design system](https://claude.ai/artifact/Ft8DyczDQaPvmu9kB6TkTa)'s tokens, version `1798016342-b1f3`. Copy it again when the design system changes; don't edit it here. |
| `fonts/` | Urbanist and Atkinson Hyperlegible Mono (Latin), from the same place. SIL Open Font License 1.1: see `fonts/LICENSE.md`. |
| `viewer.css` | What the viewer builds from the tokens: the panel surface, the colour of each kind of box, module colours, the heat scale and the canvas choices. |
| `whorl-mark.svg` | Whorl's mark. |

`viewer/build.mjs` turns `tokens.json` into the page's CSS variables, dark first and light under `data-theme="light"`, and puts the
fonts in the page, so it still opens from disk with nothing to fetch.
