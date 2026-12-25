### Added

- **The map shows what happens on each request.** Every web route, queue worker and timed job is a flow, read from left to right: the calls to databases, queues and other services, the loops around them, and the reply. Where a flow can end sooner, that end hangs below with its condition. Three boxes at the top of the front page lead to them.

### Changed

- **A function that hundreds of flows use names the first six of them** in the line above its picture, and says how many more there are.

### Fixed

- **The names of the pictures above the current one no longer slide under the search box** when a page is opened deep in the map.
