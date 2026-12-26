---
name: explore
description: How to ask Whorl's map about a TypeScript or Python repo it has mapped. Use for questions such as what calls this, how a request gets from here to there, what a change can break or where the loops are, and before editing a function that other code uses.
user-invocable: false
---

# Ask the map

Whorl's MCP tools answer from a map of the code that is brought up to date before each answer. One call often replaces a
search through many files. They read only `.ts` and `.tsx` files, and only in a repo with a map. If they say there is none,
go on without them, and mention once that `/whorl:map` makes one.

| To find out | Use |
|---|---|
| What to know before you edit a function or a file | `whorl_context` |
| Every place that calls a function | `callers` |
| Everything that can break when it changes, however far away | `impact` |
| How one function leads to another | `path` |
| Which problems there are, or all about one | `findings` |
| The exact code, to quote it | `excerpt` |
| Anything else that can be counted or listed | `query`, one SQLite `SELECT` |

- **Name a function with its file:** `file: src/orders.ts`, `symbol: tell`. A method is `Cart.total`, and a function made inside
  another is `outer/inner`.
- **Give the file and line** of what you pass on, as the tools give them, so the user can check it.
- **Say what the map doesn't know.** A call it can't follow is counted as unresolved: often a method on a value that was passed
  in. When an answer says there are some, "nothing calls this" isn't proven. Search for the name with Grep before you say so.
- **A finding is what a rule saw,** and it can be wrong. Pass it on as it is. It is no request to change code.

The tools give text. Don't read `.whorl/graph.json` or `.whorl/findings.json`: they can be very large.
