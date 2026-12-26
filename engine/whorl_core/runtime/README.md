# runtime: what the app did while it ran

| File | What it does |
| --- | --- |
| [`read.py`](read.py) | Reads a file of traces into the store, with all that follows |
| [`otlp.py`](otlp.py) | Reads the spans in a file that OpenTelemetry wrote |
| [`things.py`](things.py) | Says what a span is about: a request, a job, a query, a call, or a piece of code |
| [`places.py`](places.py) | Finds the route and the file in the repo that a span is about |
| [`clean.py`](clean.py) | Takes the values out of a query and a name |
| [`total.py`](total.py) | Adds the spans up by the hour, and what was done for what |
| [`spread.py`](spread.py) | Keeps how long something took each time in little room, for the percentiles |
| [`kept.py`](kept.py) | Keeps the sums and reads them back |
| [`tables.sql`](tables.sql) | The tables, with what each column means |

A trace is what one request made an app do. It is made of spans, each with a name, a start, a length and attributes. `whorl ingest`
reads the spans in a file and keeps only sums: `GET /api/orders/:id` was answered 25 times in this hour, 95 of 100 within 4 ms.

**Nothing that a person sent is kept.** `things.py` reads the attributes it names and no others. An address becomes the route it
fits, and one that fits none is only counted. A query keeps its words and gets a `?` for each value. What Redis is sent isn't kept at all,
apart from the command. A name that an app made up itself goes through `clean_name`, which takes out numbers, ids, paths, mail addresses
and what is in quotes. It can't know that a plain word is somebody's name, so an app that puts one in a span's name will find it here.

**The store is `.whorl/runtime/numbers.db`,** apart from `graph.db`. That one is made again whenever Whorl changes, and nothing in the
code could bring these numbers back. For the same reason they never go in `graph.json`, which depends on the commit alone.

**Reading a file again** replaces what it gave for the same hours, so nothing counts twice. The hours before those stay. A file that
grows can be read each day.

**What a library does for itself,** such as Express's middleware or opening a connection, isn't kept. What was done for what passes over
it: a query leads back to the handler that asked, and not to the connection.

**What is left out:** traces in protobuf and those of other tools, metrics and logs. What the traces sampled away isn't guessed: a
count is what the file holds.
