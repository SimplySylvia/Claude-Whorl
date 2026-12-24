# facts: what one file says

| File | What it does |
| --- | --- |
| [`extract.py`](extract.py) | Walks a file's syntax tree once and gathers the facts |
| [`blocks.py`](blocks.py) | Breaks a loop into blocks and the ways between them |
| [`conditions.py`](conditions.py) | Tells whether anything can change what a loop's condition reads |
| [`changes.py`](changes.py) | Finds where a loop changes the list it goes over |
| [`classes.py`](classes.py) | What a class extends, and the types of its fields |
| [`modules.py`](modules.py) | Imports, exports, and the names a declaration makes |
| [`names.py`](names.py) | The name each function gets |
| [`notes.py`](notes.py) | Reads the notes a person leaves for Whorl, `// whorl-ignore` |
| [`syntax.py`](syntax.py) | Small questions about the tree |
| [`variables.py`](variables.py) | Which variable a name stands for, and what the file does to it |

Nothing here knows about other files. What `load` in one file means in another is worked out later, from the imports and exports.
`whorl facts <file>` prints what comes out:

| Field | What it holds |
| --- | --- |
| `functions` | By full name, in the order they are written. `<file>` is the code outside every function. |
| `classes` | By full name: `extends`, and `fields`, the type each field states |
| `imports` | `from`, and `names`: what the module calls each thing, by its name here. `later` marks an `import()` inside the code. Type imports are left out. |
| `exports` | The name here of each thing, by the name others use |
| `passed_on` | What the file exports straight from another module |
| `notes` | The `// whorl-ignore` comments: `rules`, the ids each names, and `reason`. Their lines are apart, in `note_lines`. |
| `broken` | Whether some of the code couldn't be read. The rest still counts. |
| `lines` | Where each function, call, loop and block is, in the same order as above |

Each function has:

| Field | What it holds |
| --- | --- |
| `hash` | Changes when its code does, not when it moves or is laid out again |
| `async`, `generator`, `arrow` | How it runs. An arrow function has the `this` of the code around it. |
| `named` | Whether it can call itself by a name that nothing outside knows |
| `names` | The names it makes itself, so a call to one of them isn't taken for an import |
| `calls` | `to`, such as `stripe.charges.create`; `how`: `call`, `new` or `jsx`; `loop`, the number of the loop it is in; `await` |
| `loops` | `kind`; `hash`, which changes when the loop's code does; `in`, the number of the loop around it; `await`, for `for await`; `blocks`; `fixed`, the variables its condition reads when nothing can change them while it runs, else empty; `changes`, the numbers of the calls that change the list it goes over, and whether that is `sure`; `dead`, the code in it that can never run, and why |

A block has a `kind` (`head`, `step`, `if`, `switch`, `try`, or `loop` for a loop inside), the `text` it decides on, and `next`: each place it can go
and how. A place is the number of a block, or `out`, `return` or `throw`. Block 0 is the head, so a way to 0 is another turn.

**Line numbers are apart** so that a line added at the top of a file changes no fact below it.

**Names** follow where a function is: `Cart.add`, `outer/inner`, `Page/<onClick>`. Angle brackets mean that other code can't call it by that
name: it is handed to something, as in `<map>`, or is a key of an object with no name, as in `<onSuccess>`. A second one with the same name is `<map>~2`.

Raise `VERSION` in `extract.py` when the same code gives different facts, or old ones are used.

A few things aren't understood by the TypeScript grammar, such as a bare `&` in JSX text. The file is marked `broken`.
