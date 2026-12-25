# Evals

What Claude does with Whorl's skills and its agent, tried on a small app with a real model. `evals/run.sh` runs them on your own Claude account, so CI doesn't.

| Folder | What it tries |
| --- | --- |
| [`audit-explains-a-finding/`](audit-explains-a-finding/) | A real problem is explained and not called a false alarm |
| [`audit-flags-a-false-alarm/`](audit-flags-a-false-alarm/) | A list of at most three items is recognised as harmless |
| [`audit-asked-for-a-fix/`](audit-asked-for-a-fix/) | Asked for a fix, Whorl explains and hands over, and changes nothing |
| [`_fixture/`](_fixture/) | The small app they run on, mapped |

A case is a `case.yaml`, a `prompt.md`, a `scaffold.sh` that makes the app, and one file for each thing that is graded.
