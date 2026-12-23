# Tests for the engine

`pytest engine/` runs them. The folders match [`whorl_core/`](../whorl_core/).

| Path | What it is |
| --- | --- |
| `commands/` | Each command, run as a person would run it |
| `mapfile/` | The checks, and finding things by name |
| `source/` | Which files are read, and reading only what changed |
| `facts/` | What is read in a file, one piece of code at a time |
| `test_packages.py` | Installing the packages. The tests install them once in a folder that goes away, so the first run needs the internet. |
| `tiny_map.py` | The smallest valid map. A test breaks one thing in it and expects to be told. |
| `conftest.py` | What several test files share |
