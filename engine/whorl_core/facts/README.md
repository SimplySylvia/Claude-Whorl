# facts: what one file says

| File | What it does |
| --- | --- |
| [`extract.py`](extract.py) | Walks a file's syntax tree once and gathers the facts |
| [`modules.py`](modules.py) | Imports, exports, and the names a declaration makes |
| [`names.py`](names.py) | The name each function gets |
| [`syntax.py`](syntax.py) | Small questions about the tree |

Nothing here knows about other files. What `load` in one file means in another is worked out later, from the imports and exports.
`whorl facts <file>` prints what comes out:

| Field | What it holds |
| --- | --- |
| `functions` | By full name, in the order they are written. `<file>` is the code outside every function. |
| `imports` | `from`, and `names`: what the module calls each thing, by its name here. `later` marks an `import()` inside the code. Type imports are left out. |
| `exports` | The name here of each thing, by the name others use |
| `passed_on` | What the file exports straight from another module |
| `broken` | Whether some of the code couldn't be read. The rest still counts. |
| `lines` | Where each function, call and loop is, in the same order as above |

Each function has:

| Field | What it holds |
| --- | --- |
| `hash` | Changes when its code does, not when it moves or is laid out again |
| `async`, `generator` | How it runs |
| `names` | The names it makes itself, so a call to one of them isn't taken for an import |
| `calls` | `to`, such as `stripe.charges.create`; `how`: `call`, `new` or `jsx`; `loop`, the number of the loop it is in; `await` |
| `loops` | `kind`; `in`, the number of the loop around it; `await`, for `for await` |

**Line numbers are apart** so that a line added at the top of a file changes no fact below it.

**Names** follow where a function is: `Cart.add`, `outer/inner`, `Page/<onClick>`. One with no name takes that of what it is handed to, as
in `<map>`. A second one with the same name is `<map>~2`.

Raise `VERSION` in `extract.py` when the same code gives different facts, or old ones are used.

A few things aren't understood by the TypeScript grammar, such as a bare `&` in JSX text. The file is marked `broken`.
