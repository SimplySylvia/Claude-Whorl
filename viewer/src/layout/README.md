# layout: where everything goes

Gives every box a position and every wire a path. It returns numbers and draws nothing, and the same picture in the same
window always gets the same layout.

| File | What it holds |
| --- | --- |
| [`index.js`](index.js) | Lay out a picture: place its boxes, then route its wires. This is the way in to the folder. |
| [`sizes.js`](sizes.js) | How big things are, in map units. One unit is one pixel at 100% zoom. |
| [`reserve.js`](reserve.js) | Work out the space around a box before anything is placed, so that chips and labels have room of their own. |
| [`grid.js`](grid.js) | Place the boxes. The map gives each box a column and a row; this turns those into positions with enough space between them. |
| [`keep.js`](keep.js) | Keep the boxes of a picture where they are when the picture changes, so that nobody has to learn it again. |
| [`geometry.js`](geometry.js) | Arithmetic on boxes, lines and paths. A path is a list of corners, `{ x, y }`, joined by level and upright lines. |
| [`hulls.js`](hulls.js) | The outlines drawn around the boxes of a loop. |
| [`router.js`](router.js) | Route the wires: try every sensible path for each and keep the one that costs least. |
| [`candidates.js`](candidates.js) | List the paths a wire could take. None of them is judged here; `cost.js` does that. |
| [`cost.js`](cost.js) | Score a path. Lower is better, and a path through a box costs so much that it only wins when there is no other. |
| [`labels.js`](labels.js) | Place each wire's label on the wire, clear of boxes, chips, outlines and other labels. |

## How a picture is laid out

1. `reserve.js` works out the room each box needs around it for chips and labels.
2. `grid.js` turns the columns and rows of the map into positions, with that room between them.
3. `hulls.js` outlines the boxes of a loop.
4. `router.js` routes the wires. `candidates.js` lists the paths a wire could take and `cost.js` scores each.
5. `labels.js` puts each wire's label on it, clear of everything else.

`index.js` runs these in order. The result is kept until the picture's shape changes.
