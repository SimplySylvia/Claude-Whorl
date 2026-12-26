# rules/python: what the rules look for in a Python file

A rule that needs to look at the code itself has one look for TypeScript, in its own file, and may have another for Python, here. Both
note the same things, so the rest of the rule works for both. A rule names it as its `look_python`.

| File | What it does |
| --- | --- |
| [`changes.py`](changes.py) | Finds loops that change the list, set or dict they go over, for WH003 |
| [`quiet.py`](quiet.py) | Finds an `except` that keeps a failure to itself, for WH007 |
| [`asks.py`](asks.py) | Finds loops that send one query or request for each item, for WH015 |
| [`tree.py`](tree.py) | Small questions about a Python loop that these share |
