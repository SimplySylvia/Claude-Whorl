# system: the apps of a repo and what they use

| File | What it does |
| --- | --- |
| [`apps.py`](apps.py) | Finds the apps: the parts of a repo that are started or deployed by themselves |
| [`python.py`](python.py) | Reads the lists of Python packages: what an app is built on, and the database it speaks to |
| [`known.py`](known.py) | The table of packages and the databases, queues and outside services they lead to |
| [`uses.py`](uses.py) | Follows the calls of each app to those services |
| [`asks.py`](asks.py) | Finds which apps ask each other for something, and draws the circles they make |
| [`draw.py`](draw.py) | Draws them as the first picture of the map |
| [`places.py`](places.py) | Gives the boxes their places, and keeps them in `.whorl/layout.json` |

**An app** is a folder with a `package.json` and either a file that deploys it (`Dockerfile`, `wrangler.toml`, `vercel.json`, `fly.toml`, …) or
a script that starts it (`next start`, `node server.js`, …), or a folder that Nx calls an application. A package that others in the repo
need is a part of those, and so are tests, examples and templates. The repo itself is an app when its own script starts one and doesn't pass
the command on to a workspace. A library has no app: its map starts with the folders.

**A Python app** is a folder with a `pyproject.toml`, a `requirements.txt` or a `Pipfile` that is deployed by a file in it, or that needs a framework such as Django,
FastAPI, Flask or Celery. One that another part of the repo needs isn't. The database is told by its driver, such as `psycopg`.

**What an app uses** is read from calls, not from the list of dependencies. They are followed from the app's own code into the packages it
shares with others, and end at a package in the table. A client that another file makes counts with the calls on it, as in
`prisma.user.create`. The database behind an ORM is the one that the Prisma schema names.

**The wires:** `writes` when an app changes what a database keeps, and `reads` when it only looks; `emits` into a queue, and `subscribes`
from it to an app that has workers; `http_call` to a service of somebody else, or to another app whose route it asks for.

**Apps that ask each other in a circle** have a picture of their own, which each of them opens. `WH014` in [`rules/`](../rules/) reports it.

**Queues** have a box each when there are at most six and the code names them. It opens the flows of the workers. Otherwise a box stands
for all queues of a library.

**The picture:** apps on the left, queues and databases beside them, outside services on the right, and what nothing touches below. With
more than six outside services, those of one sort share a box. An app opens the lists of its routes, workers and timed jobs, and its folder. A flow in a
package that several apps share is in the list of each that reaches it.

**No box moves later.** `whorl export` keeps the places in `.whorl/layout.json`, one line for each box, for the team to commit. A new
box takes the nearest free spot to its neighbours and its sort. The place of one that has gone is kept until a new box needs it. The
updates after a commit only read the file, so nothing meant for committing changes by itself. Flows aren't in it: they are read
in the order of the code, and a fixed place would break that.

**To add a service,** put its packages in `SERVICES` in `known.py`.

**What is left out:** a package that isn't in the table; a service that is called by its address alone, with `fetch`; calls from one app to
another whose address the code doesn't have; which queue is which, when an app uses two libraries for queues.
