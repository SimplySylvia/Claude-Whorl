### Added

- **A web request in Python code leads to the route that answers it.** This works with `requests`, `httpx` and clients of the app's own, and between two apps of a repo, so the System picture shows which app calls which. An address with a host that has no dot, such as `http://api:8000`, now counts as a part of the same repo, in TypeScript too.

### Fixed

- **A Python app that only looks things up in a database is shown as reading.** It said that it writes.
