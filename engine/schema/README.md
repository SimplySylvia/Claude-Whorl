# The format of a map

| File | What it describes |
| --- | --- |
| [`graph.schema.json`](graph.schema.json) | The map: pictures, boxes, wires, loops, state machines, source lines and production data |
| [`findings.schema.json`](findings.schema.json) | The findings, their steps and marks, and the rules that made them |

A field whose name doesn't say it all has a `description`. A schema can't check that one id leads to another, so
[`mapfile/graph_links.py`](../whorl_core/mapfile/graph_links.py) and
[`mapfile/finding_links.py`](../whorl_core/mapfile/finding_links.py) do. `whorl validate` runs all of it.
