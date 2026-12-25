### Added

- **`engine/whorl entries` lists where work enters your app,** with the file and line of each: the web routes of Next.js, Express, Hono and NestJS, the queue workers of Bull, BullMQ, NestJS, Inngest and Trigger.dev, and timed jobs. A route's path is put together from every router above it, also when those are in other files. Flows will start from this list.

### Fixed

- **A function wrapped in a class field or an object now has its name on the map,** as in `static show = handled(async (req) => …)`. Calls to it lead there.
