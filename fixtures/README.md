# Sample data

`shopfront/` is a map of a made-up online shop, taken from the locked demo. `/whorl:open` shows it when a repo has no map yet, and
every test of the viewer uses it.

| File | What it is |
| --- | --- |
| `shopfront/graph.json` | The map: pictures, boxes, wires, state machines and production data |
| `shopfront/findings.json` | Its findings, and the rules that made them |
| `shopfront/from-demo.mjs` | Writes both from the demo. Change this, not the JSON, then run `node fixtures/shopfront/from-demo.mjs` |
