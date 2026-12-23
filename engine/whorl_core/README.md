# whorl_core

| Path | What it does |
| --- | --- |
| `__main__.py` | Reads the command line and runs the command it names |
| [`commands/`](commands/) | One module for each command |
| [`mapfile/`](mapfile/) | Reads a map, checks it, and finds things in it |
| [`page/`](page/) | Writes the page a person looks at, and opens it |

A command only reads its options, calls the other two folders and prints. `mapfile/` and `page/` never print and never exit, so
anything can use them. They raise an error, and the command says it in words.
