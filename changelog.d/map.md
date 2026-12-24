### Added

- **Whorl connects a repo's files.** `engine/whorl map` follows each call to the function it runs, through imports, `tsconfig.json` paths and the repo's own packages. A call it can't follow is counted as unresolved, with the reason.
- **Every loop has a record.** It says what the loop is for (a retry, a poll, pages, items or a recursion) and how each turn can go.
- **Updates take in only what changed.** The map is kept in `.whorl/graph.db`, and an update gives exactly the map you'd get by starting again.
