-- What the traces say, added up. No address and no value is ever kept here, and of a trace only what took how long.

CREATE TABLE IF NOT EXISTS rt_reads (
  name TEXT PRIMARY KEY,           -- the file the numbers came from
  source TEXT NOT NULL,            -- otel
  first_hour INTEGER NOT NULL,     -- the oldest hour there are numbers for, counted since 1970
  first_ms INTEGER NOT NULL,       -- when the oldest span that counts began, in milliseconds since 1970
  last_ms INTEGER NOT NULL         -- when the newest one did
) WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS rt_things (
  id TEXT PRIMARY KEY,             -- made of all the rest, by things.py
  service TEXT NOT NULL,
  env TEXT NOT NULL,
  kind TEXT NOT NULL,              -- request, job, send, call, query or code
  how TEXT NOT NULL,               -- GET, postgresql, bullmq
  name TEXT NOT NULL,              -- a route, a queue, a host, a query in two words, or a function
  detail TEXT NOT NULL,            -- the query with ? for each value, or the job's name
  file TEXT NOT NULL,
  line INTEGER NOT NULL
) WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS rt_numbers (
  read TEXT NOT NULL,              -- the name in rt_reads
  thing TEXT NOT NULL,
  hour INTEGER NOT NULL,
  count INTEGER NOT NULL,
  failed INTEGER NOT NULL,
  total_ms REAL NOT NULL,
  slowest_ms REAL NOT NULL,
  spread TEXT NOT NULL,            -- JSON: how many took how long, in the groups of spread.py
  PRIMARY KEY (read, thing, hour)
) WITHOUT ROWID;

-- What did something for what, and how often.
CREATE TABLE IF NOT EXISTS rt_links (
  read TEXT NOT NULL,
  from_thing TEXT NOT NULL,
  to_thing TEXT NOT NULL,
  hour INTEGER NOT NULL,
  count INTEGER NOT NULL,
  PRIMARY KEY (read, from_thing, to_thing, hour)
) WITHOUT ROWID;

-- What each request and job did when it took the longest.
CREATE TABLE IF NOT EXISTS rt_slowest (
  read TEXT NOT NULL,
  thing TEXT NOT NULL,
  hour INTEGER NOT NULL,
  trace TEXT NOT NULL,             -- its id where the traces come from, made at random there
  start_ms INTEGER NOT NULL,       -- when it began, in milliseconds since 1970
  ms REAL NOT NULL,
  rows TEXT NOT NULL,              -- JSON: a list for each thing it did, as a Row of slowest.py, with the id of the thing
  PRIMARY KEY (read, thing, hour)
) WITHOUT ROWID;
