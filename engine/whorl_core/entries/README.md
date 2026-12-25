# entries: where work enters an app

| File | What it does |
| --- | --- |
| [`look.py`](look.py) | Notes, while a file is read, what may let work in |
| [`exports.py`](exports.py) | Next.js: the exports it looks for, and the web path a file's own path stands for |
| [`routers.py`](routers.py) | Express and Hono: the routers, the routes on them, and which router is put on which |
| [`nest.py`](nest.py) | NestJS: the methods of its controllers, and the settings that change every path |
| [`paths.py`](paths.py) | Reads the web paths in code and puts them together |
| [`jobs.py`](jobs.py) | The code that a queue or a clock starts, for each library that does so |
| [`workers.py`](workers.py) | Which queue that code is for, also when the worker is started by a function in another file |
| [`runs.py`](runs.py) | Which functions a value runs, such as the handler in `withAuth(async () => …)` |
| [`mounts.py`](mounts.py) | Which router is put on which, and so the full path of a route |
| [`find.py`](find.py) | Puts what all files say together into a list of entries |

`whorl entries` prints the list. Each entry is the start of a flow on the map, which [`flows/`](../flows/) draws.

**A file is read without its path,** because what is read is kept by content. So `look.py` notes every export called `GET` and every
default export, and `find.py` keeps those in a file that Next.js serves: `app/…/route.ts` and `pages/api/…` in a folder with a
`package.json`.

**A route's full path** is put together from the routers above it: `app.use("/api", users)` and `users.get("/:id", …)` in another
file make `/api/:id`. That works through imports, a function that makes and returns a router, and one with a router as a typed
parameter. A router put in two places gives two entries.

**NestJS** says a route's path above the class and the method: `@Controller("users")` and `@Get(":id")` make `/users/:id`. An app can set
a prefix or a version for all paths, mostly in its `main.ts`. A controller goes by the settings in the nearest folder above it.

**Queue workers and timed jobs** are read from Bull, BullMQ, NestJS, Inngest and Trigger.dev, and from `cron` and `node-cron`. An app often
has its own function that starts a worker with the code it is handed, such as `register(queue, handler)`. Then there is an entry for each
place that calls it. A constant of the same file is told by its value. One from another file is told by its name.

**What is left out:** routes in tests; functions that start a worker with code from two or more functions above; messages over
sockets; jobs that a host such as Vercel starts, which are web routes here; NestJS's `RouterModule`, GraphQL and controllers that inherit their routes; pages and server actions; paths made while the code runs, which show as they are written
(`${base}/users`); tRPC; the `basePath` in Next.js settings; and a Hono app that a Next.js route hands everything to, whose own routes
are listed apart.
