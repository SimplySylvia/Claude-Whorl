### Added

- **Ask your PostgreSQL about the tables on the map.** `whorl ingest postgres` adds to each table in the Data view about how many rows it has, how often each index was used, and its slowest queries: how often they ran, how long they took, and whether they go through the whole table. It only reads statistics, in a read-only transaction, and keeps no value.
