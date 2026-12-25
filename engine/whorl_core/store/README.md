# store: the map, kept up to date

| File | What it does |
| --- | --- |
| [`update.py`](update.py) | Finds what changed since the last time, and works out only that |
| [`write.py`](write.py) | Puts what one file adds in the tables, and takes it out |
| [`tables.sql`](tables.sql) | The tables, with what each column means |
| [`drawings.py`](drawings.py) | Keeps the pictures of functions that are still right |
| [`words.py`](words.py) | Keeps what Claude says about findings and boxes |
| [`words.sql`](words.sql) | The tables for that |
| [`ids.py`](ids.py) | Makes the ids of functions and loops |

The store is `.whorl/graph.db` in the person's repo. It isn't for committing.

**An update gives the same map as starting from nothing**, row for row. `tests/store/test_update.py` checks that after a series of edits.
Three things make it so: every table is ordered by its key, a file's rows are all taken out before new ones go in, and recursions are
always worked out again.

`graph_rev` in the `meta` table names the map. It is a hash of every file the map is made from and of Whorl's own versions, so the
same code gives the same name on any machine.

**Ids** don't hold line numbers. A function's is made of its file and name, a loop's also of what it goes round on.

A store made by another version of Whorl is thrown away and made again, which takes seconds because the facts are kept elsewhere. What Claude said moves to the new one.
