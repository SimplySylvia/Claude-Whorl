# map: drawing the picture and moving around it

| File | What it holds |
| --- | --- |
| [`render.js`](render.js) | Draw the current picture. Everything on the map is drawn again from `S` each time. |
| [`scene.js`](scene.js) | Read the page's state once per drawing, into everything the drawing parts need to know. |
| [`regions.js`](regions.js) | What lies behind the boxes: the edge of the picture, groups, modules and the outlines of loops. |
| [`wires.js`](wires.js) | Draw the wires between boxes, their labels and the notes that show when you point at one. |
| [`boxes.js`](boxes.js) | Draw the boxes. |
| [`box-title.js`](box-title.js) | Fit a box's name and the line below it into the box, near and far. |
| [`strips.js`](strips.js) | The row of chips at the bottom of a box. Near, they are small and say what the box does. Far, they are large and only say what matters. |
| [`text.js`](text.js) | Measure and break text, so that it never runs past its box. |
| [`severity.js`](severity.js) | How severe a finding is, as a shape as well as a colour. |
| [`icons.js`](icons.js) | The pictograms and logos drawn on boxes and in panels. |
| [`logos.js`](logos.js) | The brand logos the map can show. |
| [`overlay.js`](overlay.js) | The chips around the boxes: state machines, queries and production data. |
| [`heat.js`](heat.js) | The heat map: a soft field of colour under the boxes, and the ring that shows a score. |
| [`effects.js`](effects.js) | Passing effects over the map: the ring that fills while you zoom into a box, the hint that you are about to go up, and the token of a play-through. |
| [`surface.js`](surface.js) | The three SVG elements the map is drawn in. |
| [`camera.js`](camera.js) | The camera: which part of the map is on screen, and how large. A view is `{ k, x, y }`: a zoom, and where the map's origin is on screen. |
| [`navigate.js`](navigate.js) | Going from one picture to another, and the zooming that takes you there. |
| [`transitions.js`](transitions.js) | How the map changes from one drawing to the next: a crossfade, or a lens that comes and goes. `render` draws everything afresh, so each change compares now with last time. |

## How a picture is drawn

`render()` draws the whole map again from `S` each time. `scene.js` first reads the state once, into one object that every drawing
part takes. The parts then draw from back to front: `regions.js`, `heat.js`, `wires.js`, `boxes.js`, `overlay.js`. Each returns SVG as
a string.

Panning and zooming don't redraw. `camera.js` moves the drawing, and `render()` runs again only when a zoom crosses the
point where boxes change between small details and large chips.
