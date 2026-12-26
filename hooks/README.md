# Hooks

What Whorl does by itself while Claude works. [`hooks.json`](hooks.json) says when each one runs.

| File | When | What it does |
| --- | --- | --- |
| [`session-start.sh`](session-start.sh) | a session starts | Tells Claude in one line that there is a map. In the background, remembers which findings there are |
| [`post-edit.sh`](post-edit.sh) | after Claude writes or edits a TypeScript or Python file | Tells Claude about a new High or Medium finding in that file. Else it says nothing |
| [`post-commit.sh`](post-commit.sh) | after Claude runs a command | Updates the map's page when the repo is at another commit than the one it shows. The commits before it are then mapped in the background, for the timeline |
| [`stop-delta.sh`](stop-delta.sh) | a turn ends | Tells the person which findings are new or gone since the session started, when that changed |
| [`subagent-cite.sh`](subagent-cite.sh) | the Auditor is done | Sends it back once when its report names something that isn't on the map |
| [`mapped-repo.sh`](mapped-repo.sh) | the four that speak start with it | Reads their input, and ends them in a repo without a map |

What they say is made by [`engine/whorl_core/session/`](../engine/whorl_core/session/README.md). On a repo so large that the rules take over 2 seconds, an edit isn't checked, so Claude doesn't wait. The end of the turn still is.

The plugin option `auto_refresh` turns all of them off but the Auditor's. A hook here never holds up your turn and never asks it to change code. They run in bash 3.2, which macOS ships, and in Git Bash on Windows.
