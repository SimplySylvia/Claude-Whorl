# commands: what a person can run

| File | Command |
| --- | --- |
| [`open.py`](open.py) | `whorl open [target]`: write the page and open it in the browser |
| [`validate.py`](validate.py) | `whorl validate <folder>`: check a map before anything draws it |
| [`report.py`](report.py) | Not a command: what both print about a map |

To add one, write a module with an `add_command(commands)` that declares its options and sets `run`, then add it to `COMMANDS` in
[`../__main__.py`](../__main__.py). `run(args)` returns the exit code.
