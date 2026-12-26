# Tests for the engine

`pytest engine/` runs them. The folders match [`whorl_core/`](../whorl_core/).

| Path | What it is |
| --- | --- |
| `commands/` | Each command, run as a person would run it |
| `mapfile/` | The checks, and finding things by name |
| `source/` | Which files are read, reading only what changed, and what git says of a commit |
| `facts/` | What is read in a file, one piece of code at a time |
| `join/` | Where a call leads, which file an import means, and the kind of each loop |
| `store/` | That an update gives the same map as starting from nothing |
| `layout/` | What is on each picture, from the front page to a loop, and where |
| `entries/` | Each way to set up a web route, and its full path; what queues and clocks start |
| `flows/` | Which steps a flow has, where it ends and when, and that every flow can be reached from the front page |
| `system/` | Which parts of a repo are apps, which services they use, where their boxes lead, and which ask each other in a circle |
| `platform/` | What the files that deploy an app come to once they are worked out, which parts that makes, and who uses whom |
| `history/` | That each past map made from what is kept is the one its own files give, and that the repo is left alone. |
| `runtime/` | What is read in a trace, what is taken out of it, and what it adds up to, where that is on the map, and what is over budget |
| `draw/` | Which box before a change is which one after it, where boxes and wires go in a picture for a pull request, and that no name is cut off |
| `postgres/` | What a PostgreSQL server is asked, what is kept of it, and where it is shown. One test asks a real one, when `WHORL_TEST_POSTGRES` has its address |
| `imports/` | Which files count as needing each other, which way round is shown, and which files are in the middle of many |
| `data/` | Which tables and queries are found, and how the Data view draws them |
| `machines/` | What the States view lists, why, and what it leaves out |
| `serve/` | What each of Claude's tools answers, what they refuse to keep, and the messages of MCP |
| `session/` | Which findings count as new, and what the hooks say about them |
| `export/` | That the files hold the whole map, pass the checks, and are the same on every machine |
| `page/` | That an open page is given what changed, and nothing else |
| `rules/` | That each rule fires on its own bad code, and stays quiet on code that looks alike. Also that the page on what Whorl looks for has every rule, and that its examples work |
| `test_only_shows.py` | That nothing in the plugin can change code, and that no finding says what to write |
| `test_packages.py` | Installing the packages. The tests install them in a folder that goes away, so they need the internet. |
| `tiny_map.py` | The smallest valid map. A test breaks one thing in it and expects to be told. |
| `parts.py` | Cuts an example that needs several files into those files |
| `rebuild.py` | Makes the map of a past commit from what is kept, as the page will |
| `tracing.py` | Writes traces as OpenTelemetry writes them |
| `looking.py` | Asks one rule what it sees in a piece of code |
| `serving.py` | The small repo that the tests of `serve/` ask about |
| `conftest.py` | What several test files share |
