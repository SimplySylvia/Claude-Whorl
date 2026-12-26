# postgres: what the database says about the tables and queries

| File | What it does |
| --- | --- |
| [`ask.py`](ask.py) | Asks a server through `psql`, with the address where nobody else on the computer can read it |
| [`ask.sql`](ask.sql) | The questions: tables, columns, indexes, the times of queries, and how each would be done |
| [`keep.py`](keep.py) | Takes the values out of the answer and keeps the rest in `.whorl/runtime/postgres.json` |
| [`ways.py`](ways.py) | Says in a few words how the server would do a query |
| [`on_map.py`](on_map.py) | Finds the table and the line of code that each answer is about |

`whorl ingest postgres` runs it, and `runtime/measure.py` puts it beside the map each time that is made.

**Nothing is changed and no row is read.** Everything happens in one transaction that is read-only and rolled back. It reads the server's
catalog and statistics. How a query would be done comes from `EXPLAIN (GENERIC_PLAN)`, which plans it and doesn't run it. That needs
PostgreSQL 16. The rest works from 13 on.

**Nothing that a person sent is kept.** The server already writes `$1` for most values. `clean_query` takes out those it leaves, and
the values in an index such as `(status = 'paid')` go too. The conditions in a plan are never read.

**The address** comes from the environment variable `WHORL_DATABASE_URL`, or from the one named with `--address-in`. Without it, `psql` uses
its own, such as `PGHOST` and `PGSERVICE`. It is written down nowhere, and no message repeats it.

A role for this needs to see the statistics of others, and nothing else. Only the way a query would be done also needs the right to read
the tables:

```sql
CREATE ROLE whorl LOGIN PASSWORD '…';
GRANT pg_read_all_stats TO whorl;
GRANT pg_read_all_data TO whorl;   -- only for how a query would be done
```

The times of queries come from the extension `pg_stat_statements`. Many hosts have it on. Without it, tables and indexes are still shown.

**A query is put on the line that sends it** when its SQL is in the code once. Prisma writes its own SQL, so its queries are only shown
with their table. The numbers count from when the server last started its statistics, and an index that was never used here may be in use on a
replica.
