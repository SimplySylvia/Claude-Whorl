# The engine

The Python that owns every fact on the map. It needs Python 3.11 or newer. Reading code also needs the two
packages in `requirements.txt`, which it installs in a folder of its own the first time. Checking and opening a map needs neither.

| Path | What it is |
| --- | --- |
| [`whorl`](whorl) | The command. Skills call it by path, and it finds Python and runs the package below. |
| [`whorl_core/`](whorl_core/) | The package |
| [`requirements.txt`](requirements.txt) | The packages, with the hash of every file that may be installed |
| [`requirements-draw.txt`](requirements-draw.txt) | The package that turns a drawing into a PNG. It is installed the first time `whorl draw` writes one |
| [`schema/`](schema/) | The format of `graph.json` and `findings.json` |
| [`rules/`](rules/) | Code that each rule must and must not fire on. [What Whorl looks for](../docs/what-whorl-looks-for.md) describes each rule. |
| [`tests/`](tests/) | Its tests |

```bash
engine/whorl scan path/to/repo              # read a repo's code and count what is in it
engine/whorl map path/to/repo               # connect it into a map, or bring the map up to date
engine/whorl entries path/to/repo           # list where work enters the app, such as its web routes and queue workers
engine/whorl platform path/to/repo          # list what its Terraform, Kubernetes, Cloud Run and Docker Compose files deploy it on, and who uses what there
engine/whorl check path/to/repo             # say which problems there are on the map
engine/whorl rules path/to/repo             # list the rules, or turn one off with --off WH004
engine/whorl dismiss wh-290b6d918640 --reason intended   # say that a finding is wrong or meant
engine/whorl export path/to/repo            # write the map to graph.json and findings.json
engine/whorl draw pay.ts:42 --png   # draw a loop before and after this branch. `--compare` names another branch than main. Also a function, 'POST /orders', system or platform
engine/whorl validate fixtures/shopfront   # check a map
engine/whorl open --sample                 # open the sample map in the browser
pytest engine/
```

The same commit must always give the same files, byte for byte, so nothing here writes a date, a random id or a full path
into a map.
