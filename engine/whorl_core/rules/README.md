# rules: problems on the map

| File | What it does |
| --- | --- |
| [`run.py`](run.py) | Runs every rule and writes down what they find, in the form `findings.json` has |
| [`rule.py`](rule.py) | What a rule is, and what it says when it fires |
| [`severity.py`](severity.py) | How serious a finding is |
| [`boxes.py`](boxes.py) | Finds the box that a line is drawn in |
| [`turns.py`](turns.py) | What the rules about loops that never end have in common |
| [`wh001.py`](wh001.py) | A loop that nothing can leave |
| [`wh002.py`](wh002.py) | A loop whose condition nothing can change |
| [`wh003.py`](wh003.py) | A loop that changes the list it goes over |
| [`wh004.py`](wh004.py) | Code in a loop that can never run |

**A rule says what it saw, never what to write instead.** Every finding has a path of boxes to follow and at least one line marked as
the cause. It also carries the reasons it might be wrong.

**Severity** starts at the rule's own level. It is one lower in a test, and one lower when the rule isn't sure.

**A finding keeps its id** (`wh-` and 12 digits) while its loop stays the same, also when the code moves. The id is made of the rule,
the loop and the loop's code.

To add a rule, write `wh###.py` with a `RULE`, add it to `RULES` in `run.py`, and put `fire.ts` and `nofire.ts` in
[`../../rules/fixtures/WH###/`](../../rules/).
