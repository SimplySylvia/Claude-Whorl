# join: what the files say together

| File | What it does |
| --- | --- |
| [`calls.py`](calls.py) | Follows each call to the function it runs |
| [`modules.py`](modules.py) | Finds the file an import leads to |
| [`settings.py`](settings.py) | Reads `tsconfig.json` and `package.json`, which say where imports lead |
| [`loops.py`](loops.py) | Says what each loop is for |
| [`recursion.py`](recursion.py) | Finds functions that lead back to themselves |

**A call is followed by names only.** It starts in the function it is in, goes outwards, then through imports to the file that
declares the name. Each call ends as one of these:

| Kind | It leads to |
| --- | --- |
| `function` | That function |
| `value` | Something declared in the repo that isn't a function by itself, such as a database client. Which code runs isn't known. |
| `package` | Code from outside the repo |
| `builtin` | The language or the browser |
| `unresolved` | Not known, with the reason |

Nothing is guessed. When two functions could be meant, neither is chosen. `found` says how a function was found: `syntax`, or `annotation`
when it took the type a class states for its field, as in `constructor(private orders: Orders)`.

`Calls.follow` also gives back every path it looked at, even the ones that don't exist. `store/` keeps them, so that a change wakes only the
files whose answers rest on it.

**The kind of a loop** comes from its blocks and a few words in it. `loops.py` has the order in which they are tried.

Raise `VERSION` in `__init__.py` when the same facts are connected differently.
