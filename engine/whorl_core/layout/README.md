# layout: functions and loops as pictures

| File | What it does |
| --- | --- |
| [`contents.py`](contents.py) | Lists what is in a function, in code order: its calls, its loops, and the functions made in it |
| [`function.py`](function.py) | Draws a function from that list |
| [`loop.py`](loop.py) | Draws a loop, or functions that call each other in a circle |
| [`words.py`](words.py) | Writes the labels, and makes each box's id from its label |

`draw_function(db, node)` and `draw_loop(db, loop)` read `.whorl/graph.db` and return a picture in the form `graph.json` has.
A box has a column and a row. The viewer turns those into positions and routes the wires, because that depends on the screen.

**A function** runs from left to right. What it calls is in the next column, from top to bottom in code order, and what runs
inside a loop or a callback is one column further.

**A loop** runs from top to bottom. The way in is on the left. The way on that goes furthest runs straight down, and checks that
leave the loop or start the next turn go to the right.

**What is left out** is always counted. Calls to what the language itself offers get no box, and the function's box says how many
there were. A picture stays under 40 boxes and 20 rows: what matters least is put together as "7 more calls", and a box at the
edge says "3 more inside". A loop is never left out.
