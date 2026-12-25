# Session

What changed on the map since a Claude Code session started. The hooks in [`hooks/`](../../../hooks/README.md) ask, through `whorl hook`.

| File | What it does |
| --- | --- |
| [`compare.py`](compare.py) | Tells new findings from known ones, also when their code moved or changed a little |
| [`memory.py`](memory.py) | Remembers what was found when the session started, and what was said since |
| [`moments.py`](moments.py) | What happens when a session starts, a file is edited, a turn ends and the Auditor is done |
| [`cites.py`](cites.py) | Checks that everything the Auditor reports is on the map |
| [`words.py`](words.py) | The sentences for Claude and for the person |

Only High and Medium findings are told. The words say what was found and never what to do about it. What is remembered is in the plugin's own data folder, not in the repo.
