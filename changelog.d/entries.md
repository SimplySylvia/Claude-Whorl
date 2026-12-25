### Added

- **`engine/whorl entries` lists your app's web routes,** with the file and line of each: Next.js route files, Express, Hono and NestJS. A path is put together from every router above it, also when those are in other files. Flows will start from this list.

### Fixed

- **A function wrapped in a class field or an object now has its name on the map,** as in `static show = handled(async (req) => …)`. Calls to it lead there.
