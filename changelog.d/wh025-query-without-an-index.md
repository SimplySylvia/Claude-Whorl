### Added

- **WH025 finds queries by a column that no index starts with.** It compares the conditions of Prisma queries with the indexes in the Prisma schema, so it needs no database. Each table and set of columns is told once, with the other places. It is Low, since the code can't say how big a table is.
