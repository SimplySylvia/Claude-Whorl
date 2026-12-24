# commands: what a person can run

| File | Command |
| --- | --- |
| [`open.py`](open.py) | `whorl open [target]`: write the page and open it in the browser |
| [`map.py`](map.py) | `whorl map [folder]`: connect a repo's code into a map, or bring the map up to date |
| [`check.py`](check.py) | `whorl check [folder]`: bring the map up to date and say which problems there are on it |
| [`rules.py`](rules.py) | `whorl rules [folder]`: list the rules and how the repo sets them. `--off WH004` and `--on WH004` change one |
| [`scan.py`](scan.py) | `whorl scan [folder]`: read a repo's code and count what is in it |
| [`facts.py`](facts.py) | `whorl facts <file>`: print what is read in one file |
| [`validate.py`](validate.py) | `whorl validate <folder>`: check a map before anything draws it |
| [`report.py`](report.py) | Not a command: the wording that several share |

To add one, write a module with an `add_command(commands)` that declares its options and sets `run`, then add it to `COMMANDS` in
[`../__main__.py`](../__main__.py). `run(args)` returns the exit code.
