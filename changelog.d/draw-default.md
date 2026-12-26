### Changed

- **`whorl draw` compares with the repo's main branch by itself.** `--compare` is only needed for another one.

### Fixed

- **A call inside `await Promise.all([…])` counts as waited for.** Claude was told that nothing waits for it, and a loop
  with only such calls looked like one that doesn't wait.
