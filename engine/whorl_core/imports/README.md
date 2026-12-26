# imports: files that need each other

| File | What it does |
| --- | --- |
| [`circles.py`](circles.py) | Finds the files that import each other in a circle, and the way round to show |
| [`draw.py`](draw.py) | Draws each circle, and the list of all of them |

What each file needs once it runs comes from [`facts/needs.py`](../facts/needs.py). Imports of types alone aren't there, since they are
gone when the code runs. An `import()` in the code isn't there either: it waits until everything has loaded.

**A group of files has one circle.** When 40 files can all reach each other, there are many ways round. The shortest one is shown, and
the picture says how many files there are in all. A way with an import that is needed while its file loads goes first, since only
that one can break: whichever file is loaded first, one of them asks for something that isn't there yet.

`WH010` in [`rules/`](../rules/) reports the circles.
