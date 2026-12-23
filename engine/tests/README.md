# Tests for the engine

`pytest engine/` runs them. The folders match [`whorl_core/`](../whorl_core/).

| Path | What it is |
| --- | --- |
| `commands/` | Each command, run as a person would run it |
| `mapfile/` | The checks, and finding things by name |
| `tiny_map.py` | The smallest valid map. A test breaks one thing in it and expects to be told. |
| `conftest.py` | What several test files share |
