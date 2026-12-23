# Tests

| Folder | What it tests | Run |
| --- | --- | --- |
| [`viewer/`](viewer/) | The page, in Node and in a browser | see its README |
| `repo/` | The plugin's files are where Claude Code looks for them | `bats -r tests/` |
| `assets/` | The strict plugin check, `assets/src/validate-strict.sh` | `bats -r tests/` |

The engine's tests sit beside it, in [`engine/tests/`](../engine/tests/).
