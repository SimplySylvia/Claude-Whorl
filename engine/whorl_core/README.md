# whorl_core

| Path | What it does |
| --- | --- |
| `__main__.py` | Reads the command line and runs the command it names |
| [`commands/`](commands/) | One module for each command |
| `packages.py` | Installs what [`requirements.txt`](../requirements.txt) lists, once, and lets Python import it |
| [`source/`](source/) | Lists the repo's code files and reads each one once |
| [`facts/`](facts/) | Says what one file holds: its functions, calls, loops, imports and exports |
| [`mapfile/`](mapfile/) | Reads a map, checks it, and finds things in it |
| [`page/`](page/) | Writes the page a person looks at, and opens it |

A command only reads its options, calls the other folders and prints. Those never print and never exit, so anything can use
them. They raise an error, and the command says it in words.
