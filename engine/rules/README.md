# rules: code that each rule must and must not fire on

| Path | What it holds |
| --- | --- |
| `fixtures/WH###/fire.ts` | Code the rule must fire on. A comment `// WH###` ends each line a finding is at. |
| `fixtures/WH###/nofire.ts` | Code that looks alike and that the rule must leave alone |
| `fixtures/WH###/fire.py`, `nofire.py` | The same in Python, for a rule that has its own look at Python code. The comment is `# WH###`. |

An example that needs several files has them all in one. A line `// file: cart.ts` starts another file, which the test puts at
`fire/cart.ts`. A line `// file: page1.ts to page16.ts` starts 16 files that hold the same.

`pytest engine/tests/rules` runs every rule on its own files. It fails when a rule has none, or fires on a line that isn't
marked. The rules themselves are in [`whorl_core/rules/`](../whorl_core/rules/).
