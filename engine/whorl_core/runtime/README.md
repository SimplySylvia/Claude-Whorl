# runtime: what the app did while it ran

| File | What it does |
| --- | --- |
| [`read.py`](read.py) | Reads a file of traces into the store, with all that follows |
| [`otlp.py`](otlp.py) | Reads the spans in a file that OpenTelemetry wrote |
| [`things.py`](things.py) | Says what a span is about: a request, a job, a query, a call, or a piece of code |
| [`places.py`](places.py) | Finds the route and the file in the repo that a span is about |
| [`clean.py`](clean.py) | Takes the values out of a query and a name |
| [`total.py`](total.py) | Adds the spans up by the hour, and what was done for what |
| [`slowest.py`](slowest.py) | Keeps the outline of the slowest time that each request and job was done |
| [`steps.py`](steps.py) | Tells the page about those, each step with its box |
| [`spread.py`](spread.py) | Keeps how long something took each time in little room, for the percentiles |
| [`kept.py`](kept.py) | Keeps the sums and reads them back |
| [`measure.py`](measure.py) | Puts the numbers on the map, and keeps that for the page |
| [`by_box.py`](by_box.py) | Adds up the numbers of each box and each wire, and says which are over budget |
| [`play.py`](play.py) | Turns the slowest traces into play-throughs, a step for each box |
| [`evidence.py`](evidence.py) | Says what production shows about each finding |
| [`budgets.py`](budgets.py) | Reads how long a team lets each request and job take |
| [`match.py`](match.py) | Finds the boxes that each thing is |
| [`boxes.py`](boxes.py) | Knows every box that stands for a flow, a function, a call or a service |
| [`calls.py`](calls.py) | Finds the call in the code that a query, a request or a piece of work came from |
| [`tables.sql`](tables.sql) | The tables, with what each column means |

A trace is what one request made an app do. It is made of spans, each with a name, a start, a length and attributes. `whorl ingest`
reads the spans in a file and keeps only sums: `GET /api/orders/:id` was answered 25 times in this hour, 95 of 100 within 4 ms.

**Nothing that a person sent is kept.** `things.py` reads the attributes it names and no others. An address becomes the route it
fits, and one that fits none is only counted. A query keeps its words and gets a `?` for each value. What Redis is sent isn't kept at all,
apart from the command. A name that an app made up itself goes through `clean_name`, which takes out numbers, ids, paths, mail addresses
and what is in quotes. It can't know that a plain word is somebody's name, so an app that puts one in a span's name will find it here.

**The store is `.whorl/runtime/numbers.db`,** apart from `graph.db`. That one is made again whenever Whorl changes, and nothing in the
code could bring these numbers back. For the same reason they never go in `graph.json`, which depends on the commit alone.

**Matching** goes from what is certain to what follows from it. A request has the route it was for, and a job its queue, so each has its
flow. A piece of code is the function of that name, or the one that gives a span that name; where several are called so, the one that the
request leads to. A query, a call and a send are looked for below the function they were done for, by their SQL, their table, their
address or their queue. **Where two places fit equally well, neither gets the number.** What has no box is named in
`.whorl/ingest.log`.

**The page gets `measured.json`,** made again with each map, since a commit can move everything. It names the map it was made for, and
the page shows it with no other: a commit from last month on the timeline has no numbers. It counts the newest 24 hours, and only one
environment: the one called production, or else the busiest. What a PostgreSQL server said, from [`postgres/`](../postgres/), is in it too.

**A team says what is too slow** in `.whorl/config.toml`, which it commits. Without that, Whorl shows how long things take and calls none
of them slow.

```toml
[budgets]
requests = "1 s"                     # every request, unless a line below fits it
jobs = "5 min"
"/api/reports/**" = "3 s"            # * is any text in one part of the route, ** also the parts below
"GET /api/orders/:id" = "200 ms"
"queue mails" = "30 s"
```

The closest one counts: a named route before a pattern, and that before `requests`. It is held against the time that 95 in 100 stay within. A
box that leads to several requests has no budget of its own. It names the one below that is furthest over.

**Numbers never make a finding,** and change none.

**Reading a file again** replaces what it gave for the same hours, so nothing counts twice. The hours before those stay. A file that
grows can be read each day.

**Of the traces themselves only one outline stays,** for each request and job in each hour: the slowest. It has the same names as the
sums, when each thing began and how long it was until it ended. What was done several times for the same thing is one row, so twenty
queries in a loop show as `20×`. The id of the trace is kept, to look it up where the traces come from.

**What a library does for itself,** such as Express's middleware or opening a connection, isn't kept. What was done for what passes over
it: a query leads back to the handler that asked, and not to the connection.

**What is left out:** traces in protobuf and those of other tools, metrics and logs. What the traces sampled away isn't guessed: a
count is what the file holds.
