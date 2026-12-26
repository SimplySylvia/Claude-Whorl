# mapfile: a map on disk

A map is a folder with `graph.json` and `findings.json`.

| File | What it does |
| --- | --- |
| [`load.py`](load.py) | Reads a map from a folder, checked |
| [`check.py`](check.py) | Runs every check and gathers what they find |
| [`schema.py`](schema.py) | Checks a value against a JSON Schema, with the standard library only |
| [`fits.py`](fits.py) | Tells quickly whether a value fits a JSON Schema at all, so that only a bad map takes the slow way |
| [`repeats.py`](repeats.py) | Finds ids that are used twice |
| [`graph_links.py`](graph_links.py) | Checks that every id in `graph.json` leads somewhere |
| [`finding_links.py`](finding_links.py) | Checks that each finding rests on boxes that exist and names a cause |
| [`find.py`](find.py) | Turns a name a person typed into ids on the map |

The schema is checked first. The links are only followed when it passes, because they count on the shape it promises.
