# python: what one Python file says

| File | What it does |
| --- | --- |
| [`reader.py`](reader.py) | Walks the file's syntax tree once and gathers the facts |
| [`blocks.py`](blocks.py) | Breaks a loop into blocks, with the walk in [`../blocks.py`](../blocks.py) |
| [`classes.py`](classes.py) | What a class extends, and the types of its fields |
| [`imports.py`](imports.py) | What the import statements name |
| [`syntax.py`](syntax.py) | Small questions about the tree |

The facts have the same shape as a TypeScript file's ([their README](../README.md)), so everything after this step works for both. What differs:

- **Imports** start with `py:`, such as `py:app.mail` or `py:.mail`, since they are found in another way.
- **`this`** stands for the first parameter of a method, whatever the code calls it. In a class method it is the class.
- **Every name** at the top of a file is an export.
- **An import in a function** has the use `inside`. It happens when the function runs, so it isn't a part of any circle.
- **A list comprehension** isn't a loop on the map, and an `else` after a loop belongs to the code around the loop.
- **A `with`** that stops errors, such as `suppress(...)`, has a way out for them. So does an endless loop
  inside a `try` that catches something, and one with an `await`, which ends when its task is cancelled.
- **Imports under `TYPE_CHECKING`** are left out, as type imports are in TypeScript.
- **No clues** come out yet, so a rule that has to see the code itself says nothing about Python.
