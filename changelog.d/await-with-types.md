### Fixed

- **`await load<Row>(id)` is on the map.** The TypeScript grammar reads the types in the wrong place, so Whorl took such a call for one
  with no name that nobody waits for.
- **`const stop = bus.on("open", () => stop())` isn't a function that calls itself.** What `on`, `subscribe`, `setInterval` and alike give
  back stops them. Whorl took it for the function they were handed.
