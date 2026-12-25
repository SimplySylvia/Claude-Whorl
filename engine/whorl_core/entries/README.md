# entries: where work enters an app

| File | What it does |
| --- | --- |
| [`look.py`](look.py) | Notes, while a file is read, what may let work in |
| [`exports.py`](exports.py) | Next.js: the exports it looks for, and the web path a file's own path stands for |
| [`routers.py`](routers.py) | Express and Hono: the routers, the routes on them, and which router is put on which |
| [`nest.py`](nest.py) | NestJS: the methods of its controllers, and the settings that change every path |
| [`paths.py`](paths.py) | Reads the web paths in code and puts them together |
| [`runs.py`](runs.py) | Which functions a value runs, such as the handler in `withAuth(async () => …)` |
| [`mounts.py`](mounts.py) | Which router is put on which, and so the full path of a route |
| [`find.py`](find.py) | Puts what all files say together into a list of entries |

`whorl entries` prints the list. Each entry is the start of a flow on the map.

**A file is read without its path,** because what is read is kept by content. So `look.py` notes every export called `GET` and every
default export, and `find.py` keeps those in a file that Next.js serves: `app/…/route.ts` and `pages/api/…` in a folder with a
`package.json`.

**A route's full path** is put together from the routers above it: `app.use("/api", users)` and `users.get("/:id", …)` in another
file make `/api/:id`. That works through imports, a function that makes and returns a router, and one with a router as a typed
parameter. A router put in two places gives two entries.

**NestJS** says a route's path above the class and the method: `@Controller("users")` and `@Get(":id")` make `/users/:id`. An app can set
a prefix or a version for all paths, mostly in its `main.ts`. A controller goes by the settings in the nearest folder above it.

**What is left out:** routes in tests; NestJS's `RouterModule`, GraphQL and controllers that inherit their routes; pages and server actions; paths made while the code runs, which show as they are written
(`${base}/users`); tRPC; the `basePath` in Next.js settings; and a Hono app that a Next.js route hands everything to, whose own routes
are listed apart.
