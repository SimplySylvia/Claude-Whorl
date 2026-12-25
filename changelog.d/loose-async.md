### Fixed

- **One file that can't be parsed no longer stops the whole map.** An `async` left loose in such a file, for example one with a NUL character in a text, ended `whorl check` and `whorl export` with an error.
