# The engine

The Python that owns every fact on the map. It needs Python 3.11 or newer and nothing else: no package is installed to run it.

| Path | What it is |
| --- | --- |
| [`whorl`](whorl) | The command. Skills call it by path, and it finds Python and runs the package below. |
| [`whorl_core/`](whorl_core/) | The package |
| [`schema/`](schema/) | The format of `graph.json` and `findings.json` |
| [`tests/`](tests/) | Its tests |

```bash
engine/whorl validate fixtures/shopfront   # check a map
engine/whorl open --sample                 # open the sample map in the browser
pytest engine/
```

The same commit must always give the same files, byte for byte, so nothing here writes a date, a random id or a full path
into a map.
