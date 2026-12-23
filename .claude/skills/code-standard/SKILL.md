---
name: code-standard
description: How code in this repo is organised and documented. Use before you add, move, rename, split or change any Python or JavaScript here, and before you review a change to it. Covers which folder a file goes in, the README each code folder keeps, and doc comments in NumPy's docstring layout.
---

# How code in this repo is organised and documented

`CONTRIBUTING.md`, "How code is written", is the standard. These are the steps that keep a change to it.

## Before you write

1. Read the README of the folder you are about to change. It says what each file holds and how they work together.
2. Choose the folder by the job the code does, not by what calls it. `viewer/src/README.md` and
   `engine/whorl_core/README.md` list the jobs.
3. Look for a file that already does this job, and add to it. Start a new file for a new job, and a new folder only when
   several files share a job that no folder has.
4. Keep the direction of imports:
   - `viewer/src/core/` and `data/` import from no other folder.
   - `model/` and `layout/` import only from those two and each other. They never touch the page.
   - In the engine, only `commands/` prints. `mapfile/` and `page/` return a value or raise an error.

## While you write

- **One job for each function.** When one needs comments to mark its parts, or passes about 60 lines, split it into functions
  named for those parts. Data tables may be longer.
- **Every file opens with a comment that says what it holds.** Every function, class and top-level constant has a doc comment.
- **Python** uses a docstring, **JavaScript** a `/** */` comment, and both use NumPy's layout. Don't use `@param` or
  `@returns`.

```js
/**
 * Find a box on a picture.
 *
 * Parameters
 * ----------
 * gid : string
 *     The picture's id.
 *
 * Returns
 * -------
 * Object|null
 *     The box, or null when the picture has none.
 */
```

- Leave out a section that has nothing in it. One line is enough for a function that takes and returns nothing:
  `/** Draw the current picture into the page. */`
- Say what a caller can't see from the name: units, what null means, what is changed in place. Put why it works this way
  under `Notes`.
- When you change what a function takes or returns, change its doc comment in the same edit.
- A test function needs only a name that says what it checks. A helper in a test file is documented like any other function.

## Before you finish

1. **READMEs.** If you added, moved, renamed or removed a file, or changed its job, update its folder's README. A new folder
   gets a `README.md` with a table of its files and how they work together, and a row in the README of the folder above it.
2. **The other maps of the repo.** A new or moved folder also goes in the tree in `PRD.md`, "Repository layout". A new field in
   the viewer's tables goes in the glossary in `viewer/src/data/README.md`, and a new field of `S` in the comment above it in
   `viewer/src/core/state.js`.
3. **Run the checks**, and fix what they name:

   ```bash
   python3 -m numpydoc lint $(git ls-files -co --exclude-standard "*.py")   # pip install numpydoc
   node --test tests/viewer/docs.test.mjs                                   # npm --prefix tests/viewer ci, once
   ```

   They compare names and files, not meaning. Read each doc comment you touched once more and check that it is still true.
4. After a change in `viewer/src/`, run `npm --prefix viewer run build` and commit `viewer/dist/index.html` with it.
