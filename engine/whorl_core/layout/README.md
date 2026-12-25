# layout: folders, files, functions and loops as pictures

| File | What it does |
| --- | --- |
| [`contents.py`](contents.py) | Lists what is in a function, in code order: its calls, its loops, and the functions made in it |
| [`function.py`](function.py) | Draws a function from that list |
| [`loop.py`](loop.py) | Draws a loop, or functions that call each other in a circle |
| [`places.py`](places.py) | Draws the way in: counts the calls between functions, then draws each file with its functions |
| [`folders.py`](folders.py) | Draws the front page and the folders, down to the files |
| [`sheets.py`](sheets.py) | Draws a list of folders, files or functions, on more than one picture when it is long |
| [`arrange.py`](arrange.py) | Gives those boxes their places, so that calls run from left to right |
| [`words.py`](words.py) | Writes the labels, and makes each box's id from its label |

`draw_function(db, node)` and `draw_loop(db, loop)` read `.whorl/graph.db` and return a picture in the form `graph.json` has.
A box has a column and a row. The viewer turns those into positions and routes the wires, because that depends on the screen.

**A function** runs from left to right. What it calls is in the next column, from top to bottom in code order, and what runs
inside a loop or a callback is one column further.

**A loop** runs from top to bottom. The way in is on the left. The way on that goes furthest runs straight down, and checks that
leave the loop or start the next turn go to the right.

**A folder or a file** has a box for each thing in it, and a wire where one calls another. The wires carry how many calls that is.
A folder with one thing in it is skipped. On the front page, a folder that holds only folders, such as `packages/`, is opened up, and the boxes that lead to the flows come first.
A picture shows its strongest wires, three for every two boxes. Its `note` says how many are left out, and how many files have no functions.
Boxes past the fortieth are behind one that says "22 more".

**What is left out** is always counted. Calls to what the language itself offers get no box, and the function's box says how many
there were. A picture stays under 40 boxes and 20 rows: what matters least is put together as "7 more calls", and a box at the
edge says "3 more inside". A loop is never left out.
