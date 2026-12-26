"""The Data view shows the tables, how they refer to each other, and which code reads or changes each."""

import pytest

from whorl_core.__main__ import main
from whorl_core.data.draw import MOST_FUNCTIONS
from whorl_core.data.keys import read_keys
from whorl_core.data.tables import Table, read_tables
from whorl_core.mapfile.load import load

SCHEMA = """
model User {
  id     String  @id @default(cuid())
  email  String  @unique @map("email_address") // what they sign in with
  name   String?
  tags   String[]
  orders Order[]
  @@map("users")
}
model Order {
  id     String @id
  userId String
  total  Decimal
  user   User   @relation(fields: [userId], references: [id], onDelete: Cascade)
  @@unique([userId, total(sort: Desc)])
  @@index(fields: [total])
}
enum Role { ADMIN }
model Audit { 
  at DateTime
  @@id([at])
}
"""


@pytest.fixture
def data(git, write):
    """
    Export some code and read the Data view.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    collections.abc.Callable
        Takes what each file holds. Gives graph.json.
    """

    def run(files):
        """
        Export a repo.

        Parameters
        ----------
        files : dict of str to str
            What each file holds, by path.

        Returns
        -------
        dict
            What graph.json holds.
        """
        write(files)
        assert main(["export", str(git.root)]) == 0
        graph, _, checked = load(git.root / ".whorl")
        assert [problems for _, problems in checked] == [[], []]
        return graph

    return run


def tables_of(graph):
    """
    Read what the first picture says about each table.

    Parameters
    ----------
    graph : dict
        What graph.json holds.

    Returns
    -------
    dict of str to dict
        The boxes, by label.
    """
    return {box["label"]: box for box in graph["nodes"] if box["id"].startswith("db-map#")}


def uses_of(graph):
    """
    List what the code does with each table.

    Parameters
    ----------
    graph : dict
        What graph.json holds.

    Returns
    -------
    dict of str to list of tuple of (str, bool)
        By table: what is done, and whether that changes it.
    """
    return {name: [(use["does"], use["writes"]) for use in box["table"]["uses"]] for name, box in tables_of(graph).items()}


def test_a_schema_gives_columns_indexes_and_what_a_table_refers_to():
    tables = read_tables({"prisma/schema.prisma": SCHEMA, "package.json": "model No {\n}"})
    assert list(tables) == ["User", "Order", "Audit"]
    assert tables["User"] == Table(
        "User", "users", ("id String", "email_address String", "name String or null", "tags String[]"),
        ("primary key (id)", "unique (email_address)"),
    )  # fmt: skip
    assert tables["Order"].indexes == ("primary key (id)", "unique (userId, total)", "index (total)")
    assert tables["Order"].refers == ("User",)
    assert tables["Audit"].indexes == ("primary key (at)",)


def test_prisma_calls_are_joined_to_their_table(data):
    code = """
import { PrismaClient } from "@prisma/client"
const prisma = new PrismaClient()
export async function signUp(email: string) {
  if (await prisma.user.findUnique({ where: { email } })) return null
  return prisma.user.create({ data: { email } })
}
export async function total() { return prisma.order.aggregate({ _sum: { total: true } }) }
export async function other(list: any) { return list.user.map((one: any) => one.id) }
"""
    graph = data({"prisma/schema.prisma": SCHEMA, "src/users.ts": code, "src/users.test.ts": "prisma.user.deleteMany()\n"})
    assert uses_of(graph) == {"User": [("findUnique", False), ("create", True)], "Order": [("aggregate", False)], "Audit": []}
    boxes = tables_of(graph)
    assert boxes["User"]["table"]["stored"] == "users"
    assert boxes["User"]["table"]["uses"][1]["node"].endswith("#prisma.user.create")
    assert "opens" not in boxes["Audit"]
    assert boxes["Audit"]["sub"] == "1 column · no query found"
    refers = [(wire["from"], wire["to"]) for wire in graph["edges"] if wire["kind"] == "refers"]
    assert refers == [("db-map#Order", "db-map#User")]
    [wire] = [wire for wire in graph["edges"] if wire["from"].startswith("tb-User#")]
    assert (wire["kind"], wire["label"], wire["count"]) == ("writes", "create, findUnique", 2)


def test_sql_in_the_code_names_its_tables(data):
    code = """
import { Pool } from "pg"
const pool = new Pool()
export async function late(id: string) {
  await pool.query("UPDATE orders SET late = true WHERE id = $1", [id])
  await pool.query(`INSERT INTO "public"."mails" (order_id) SELECT id FROM orders WHERE id = $1`, [id])
  await pool.query(`
    WITH recent AS (SELECT * FROM orders WHERE extract(day FROM made_at) = 1)
    SELECT * FROM recent JOIN customers c ON c.id = recent.customer_id`)
  await pool.query("DELETE FROM mails WHERE order_id IN (SELECT id FROM orders)")
  await pool.query("SELECT relname FROM pg_class, information_schema.tables")
}
export function words(screen: any) { screen.queryByText("Update to the newest version"); screen.query("Select from the list") }
"""
    assert uses_of(data({"src/orders.ts": code})) == {
        "orders": [("UPDATE", True), ("SELECT", False), ("SELECT", False), ("SELECT", False)],
        "mails": [("INSERT", True), ("DELETE", True)],
        "customers": [("SELECT", False)],
    }


def test_sql_and_the_schema_mean_the_same_table(data):
    code = "export const all = (db: any) => db.$queryRaw`SELECT * FROM users`\n"
    assert uses_of(data({"prisma/schema.prisma": SCHEMA, "src/all.ts": code}))["User"] == [("SELECT", False)]


def test_what_changes_a_table_stands_before_it_and_the_rest_is_a_page_away(data):
    readers = "".join(f"export async function read{at}() {{ return prisma.user.count() }}\n" for at in range(MOST_FUNCTIONS + 3))
    code = f"{readers}export async function clear() {{ return prisma.user.deleteMany() }}\n"
    graph = data({"prisma/schema.prisma": SCHEMA, "src/users.ts": code})
    first = {box["label"]: box for box in graph["nodes"] if box["id"].startswith("tb-User#")}
    assert first["clear()"]["pos"]["x"] < first["User"]["pos"]["x"] < first["read0()"]["pos"]["x"]
    assert first["5 more"]["opens"] == ["tb-User~2"]
    assert len([box for box in graph["nodes"] if box["id"].startswith("tb-User~2#")]) == 6
    places = [(box["pos"]["x"], box["pos"]["y"]) for box in first.values()]
    assert len(places) == len(set(places)) == MOST_FUNCTIONS + 1


def test_an_app_without_a_database_has_no_data_view(data):
    graph = data({"src/a.ts": 'export const find = (list: any) => list.query("name")\n'})
    assert not [picture for picture in graph["graphs"] if picture["kind"] == "data"]


def test_the_database_on_the_first_picture_leads_to_its_tables(data):
    package = '{"name": "shop", "scripts": {"start": "node main.js"}, "dependencies": {"express": "5", "pg": "8"}}'
    code = """
import express from "express"
import { Pool } from "pg"
const pool = new Pool()
const app = express()
app.get("/orders", async (req, res) => { res.json(await pool.query("SELECT * FROM orders")) })
"""
    graph = data({"package.json": package, "main.ts": code})
    [database] = [box for box in graph["nodes"] if box["id"].startswith("system#") and box["kind"] == "db"]
    assert database["opens"] == ["db-map"]


@pytest.mark.parametrize(
    "source, first",
    [
        ('provider = "postgresql"', {"id"}),
        ('provider = "mysql"', {"id", "shopId"}),
        ('provider = "mysql"\n  relationMode = "prisma"', {"id"}),
    ],
)
def test_only_mysql_makes_an_index_for_each_link(source, first):
    schema = "\n".join([
        "datasource db {", f"  {source}", "}",
        "model Shop {", "  id String @id", "  orders Order[]", "}",
        "model Order {", "  id String @id", "  shopId String", "  shop Shop @relation(fields: [shopId], references: [id])", "}",
    ])
    order = read_keys({"schema.prisma": schema})["order"]
    assert order.first == first
    assert order.columns == {"id": "String", "shopId": "String"}
