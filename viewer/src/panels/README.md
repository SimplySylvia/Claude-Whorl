# panels: what the panels say

The content of the panels at the sides, of the drawer at the bottom, and of the same panels in the phone's sheet. How they open,
close and change size is in [`shell/`](../shell/).

| File | What it holds |
| --- | --- |
| [`findings-list.js`](findings-list.js) | The Findings tab: a count, filters, and the list. |
| [`detail.js`](detail.js) | The details below the list: of a finding, of a box, or of the picture. |
| [`box-detail.js`](box-detail.js) | What the Findings tab says about a box, below its name. |
| [`runtime.js`](runtime.js) | Production data in the panels. |
| [`finding-actions.js`](finding-actions.js) | What a person can do with a finding. |
| [`changes.js`](changes.js) | The Changes tab: the commit the map is of, and what each new one changed while the page was open. |
| [`health.js`](health.js) | The Health tab. |
| [`stack.js`](stack.js) | The Stack tab: what this part of the app is built with, and then the whole app across its repos. |
| [`code.js`](code.js) | The Code tab. |
| [`source.js`](source.js) | Code as HTML: coloured, with line numbers and a finding's marks. |
| [`outline.js`](outline.js) | The map as a tree, for the keyboard and for screen readers. |
| [`console.js`](console.js) | The drawer that shows what Claude gets from Whorl. |

A function whose name ends in `HTML` returns HTML as a string. One that begins with `draw` puts it on the page.
