# Tests

| Folder | What it tests | Run |
| --- | --- | --- |
| [`viewer/`](viewer/) | The page, in Node and in a browser | see its README |
| `repo/` | The plugin's files are where Claude Code looks for them | `bats -r tests/` |
| `hooks/` | That each hook acts only when it should, and never gets in the way | `bats -r tests/` |
| `assets/` | The scripts in `assets/src/`: the strict plugin check, making a release from the changelog fragments, and reading and checking its notes | `bats -r tests/` |

The engine's tests sit beside it, in [`engine/tests/`](../engine/tests/).
