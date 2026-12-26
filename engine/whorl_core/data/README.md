# data: the tables, and the code that asks them

| File | What it does |
| --- | --- |
| [`tables.py`](tables.py) | Reads the tables, columns, indexes and links between tables from the repo's Prisma schemas |
| [`keys.py`](keys.py) | Reads which columns an index can find a row by, for the rule WH025 |
| [`queries.py`](queries.py) | Finds every call that asks a table for something or changes it |
| [`draw.py`](draw.py) | Draws all tables as one picture, and each table with the functions that use it, for the page's Data view |

It needs no database: everything comes from the files in the repo, so the same commit gives the same pictures.

**A query is found in two ways.** A call such as `prisma.order.findMany` names a model of the schema. A call such as `pool.query("SELECT …")`
holds SQL, and the words after `FROM`, `JOIN`, `INTO` and `UPDATE` name the tables. A table that only SQL names is drawn too, without columns.

**What isn't seen:** SQL that is put together from parts in other files, a second table that Prisma changes inside a call (`include`,
`connect`, `create` in `data`), and other libraries such as Drizzle, TypeORM and Knex. Tests aren't looked at.
