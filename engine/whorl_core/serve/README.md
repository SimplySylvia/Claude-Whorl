# serve: the map as tools for Claude

| File | What it does |
| --- | --- |
| [`protocol.py`](protocol.py) | Speaks MCP over stdin and stdout, one JSON message a line |
| [`tool.py`](tool.py) | What a tool is, the map it is handed, and how it says that it can't answer |
| [`tools.py`](tools.py) | Lists the tools |
| [`functions.py`](functions.py) | Finds the function a question is about, and says where one is |
| [`context.py`](context.py) | `whorl_context`: what to know before editing a file or a function |
| [`callers.py`](callers.py) | `callers`: what calls a function, line by line |
| [`impact.py`](impact.py) | `impact`: everything that leads to a function, near and far |
| [`path.py`](path.py) | `path`: the shortest way from one function to another |
| [`findings.py`](findings.py) | `findings`: the problems on the map, and all about one |
| [`excerpt.py`](excerpt.py) | `excerpt`: lines of code exactly as they are on disk |
| [`query.py`](query.py) | `query`: any question the others don't answer, in SQL |

Claude Code starts `whorl serve` with every session, as `.mcp.json` says. **It only reads.** Before each answer the map is brought up to
date with the files on disk, so an answer after an edit is about the edited code. In a repo that has no map yet, a tool says so and makes nothing.

**Ids.** `fn-…` is a function's picture and `lp-…` a loop's, the same ids that `graph.json` has. A box is `fn-…#name`.

**What isn't known is said.** Calls are followed by names, so some can't be. An answer counts the calls that may lead to a function but
couldn't be followed. A missing caller doesn't mean that there is none.

**Why no MCP package.** The official one needs about 30 others, with a web server among them, which would all be installed the first time
Whorl runs. These tools need three messages of the protocol. It speaks the versions from 2024-11-05 to 2025-11-25, which
start with `initialize`, and 2026-07-28, which doesn't.

**To add a tool,** write a module with a `TOOL` and add it to `tools.py`.
