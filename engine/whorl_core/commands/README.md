# commands: what a person can run

| File | Command |
| --- | --- |
| [`open.py`](open.py) | `whorl open [target]`: write the page and open it in the browser |
| [`map.py`](map.py) | `whorl map [folder]`: connect a repo's code into a map, or bring the map up to date |
| [`entries.py`](entries.py) | `whorl entries [folder]`: list where work enters the app, such as its web routes and queue workers |
| [`platform.py`](platform.py) | `whorl platform [folder]`: list what the app is deployed on, from its Terraform, Kubernetes, Cloud Run and Docker Compose files, which app each part runs, and who uses what there. `--runs` says it where Whorl can't tell |
| [`history.py`](history.py) | `whorl history [folder]`: map the commits before the newest one. `--commits` says how many |
| [`draw.py`](draw.py) | `whorl draw [target] --compare <ref>`: draw what a change does to a function, a loop, a path, the whole system or its platform. Without a target it lists what changed |
| [`ingest.py`](ingest.py) | `whorl ingest otel <file>`: read how fast and how often the app does things, from a file of traces |
| [`check.py`](check.py) | `whorl check [folder]`: bring the map up to date and say which problems there are on it. `--all` shows the dismissed ones too |
| [`dismiss.py`](dismiss.py) | `whorl dismiss <id> --reason …`: say that a finding is wrong or meant. `whorl restore <id>` takes it back |
| [`rules.py`](rules.py) | `whorl rules [folder]`: list the rules and how the repo sets them. `--off WH004` and `--on WH004` change one. It counts the false positives of each |
| [`scan.py`](scan.py) | `whorl scan [folder]`: read a repo's code and count what is in it |
| [`facts.py`](facts.py) | `whorl facts <file>`: print what is read in one file |
| [`export.py`](export.py) | `whorl export`: write the map and its findings to `graph.json` and `findings.json` |
| [`watch.py`](watch.py) | `whorl watch [folder]`: update the open page after each commit. `--once` looks once, for the hook |
| [`hook.py`](hook.py) | `whorl hook <moment>`: answer one of Claude Code's hooks. The scripts in `hooks/` run it |
| [`serve.py`](serve.py) | `whorl serve`: answer Claude's questions about the map. Claude Code starts it, as `.mcp.json` says |
| [`validate.py`](validate.py) | `whorl validate <folder>`: check a map before anything draws it |
| [`report.py`](report.py) | Not a command: the wording that several share |

To add one, write a module with an `add_command(commands)` that declares its options and sets `run`, then add it to `COMMANDS` in
[`../__main__.py`](../__main__.py). `run(args)` returns the exit code.
