# export: the map as files

| File | What it does |
| --- | --- |
| [`make.py`](make.py) | Makes the whole map: updates the store, draws, runs the rules and writes both files |
| [`graph.py`](graph.py) | Draws every folder, file, flow, function and loop, and puts them in the form `graph.json` has, with the code they are drawn from |
| [`words.py`](words.py) | Adds what Claude said, where it can still be checked |
| [`write.py`](write.py) | Writes `graph.json` and `findings.json` in the repo's `.whorl` folder |

`build_graph(db, root)` reads `.whorl/graph.db` and the code. `whorl validate` checks what comes out.

**The same code gives the same files,** byte for byte, however the store was brought up to date. What Claude said about the map is added on top, and only that can differ. So nothing here writes a date, a branch
or a full path. The commit is the only thing taken from the history: its hash, and whether the files on disk differ from it. The app's name comes from `package.json`, because a folder can have another name in each copy of the repo.

**Every link leads somewhere.** A function that is only handed to a call, such as the one in `rows.map(…)`, is drawn inside the function
around it. It has a picture of its own only when something links to it.
