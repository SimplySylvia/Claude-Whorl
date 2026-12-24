# rules: code that each rule must and must not fire on

| Path | What it holds |
| --- | --- |
| `fixtures/WH###/fire.ts` | Code the rule must fire on. A comment `// WH###` ends each line a finding is at. |
| `fixtures/WH###/nofire.ts` | Code that looks alike and that the rule must leave alone |

`pytest engine/tests/rules` runs every rule on its own two files. It fails when a rule has no files, or fires on a line that isn't
marked. The rules themselves are in [`whorl_core/rules/`](../whorl_core/rules/).
