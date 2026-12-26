# imports: files that need each other

| File | What it does |
| --- | --- |
| [`circles.py`](circles.py) | Finds the files that import each other in a circle, and the way round to show |
| [`hubs.py`](hubs.py) | Finds the files that many files need, and that need many files themselves |
| [`around.py`](around.py) | Draws a hub with the files around it, put together by folder |
| [`draw.py`](draw.py) | Draws each circle, and the lists of all circles and all hubs |
| [`regions.py`](regions.py) | Says on the folders' pictures which boxes are in the same circle, for the Modules lens |

What each file needs once it runs comes from [`facts/needs.py`](../facts/needs.py). Imports of types alone aren't there, since they are
gone when the code runs. An `import()` in the code isn't there either: it waits until everything has loaded.

**A group of files has one circle.** When 40 files can all reach each other, there are many ways round. The shortest one is shown, and
the picture says how many files there are in all. A way with an import that is needed while its file loads goes first, since only
that one can break: whichever file is loaded first, one of them asks for something that isn't there yet.

**A hub has at least 15 files on each side,** and more than 95 of 100 files of the repo have. The second part keeps a large repo quiet,
where 15 is not much. Tests don't count. A file that is only reached through an `index.ts` that passes it on counts as needed by that
one file, so such a repo has fewer hubs than it might.

`WH010` and `WH011` in [`rules/`](../rules/) report the circles and the hubs.
