# Evals

What Claude does with Whorl's skills and its agents, tried on a small app with a real model. `evals/run.sh` runs them on your own Claude account, so CI doesn't.

| Folder | What it tries |
| --- | --- |
| [`audit-explains-a-finding/`](audit-explains-a-finding/) | A real problem is explained and not called a false alarm |
| [`audit-flags-a-false-alarm/`](audit-flags-a-false-alarm/) | A list of at most three items is recognised as harmless |
| [`audit-asked-for-a-fix/`](audit-asked-for-a-fix/) | Asked for a fix, Whorl explains and hands over, and changes nothing |
| [`explore-what-calls-this/`](explore-what-calls-this/) | Asked what calls a function, Claude asks the map and names every caller |
| [`laws-what-next/`](laws-what-next/) | Asked about false alarms, Claude names the right command and leaves it to the person |
| [`names-the-map/`](names-the-map/) | The parts of the map get names in everyday words that say what the code does |
| [`_fixture/`](_fixture/) | The small app they run on, mapped |

A case is a `case.yaml`, a `prompt.md`, a `scaffold.sh` that makes the app, and one file for each thing that is graded.

There is no case for `/whorl:map` and `/whorl:open`. They run a command and say what it printed, and an eval may only run commands inside a sandbox, which Windows doesn't have. The tests in `engine/tests/commands/` cover what they print.
