"""Which apps and services are on the first picture of the map, and where its boxes lead."""

import json

import pytest

DB = "import { PrismaClient } from '@prisma/client'\nexport const prisma = new PrismaClient()\n"
"""A client that a shared package makes."""

SCHEMA = 'datasource db {\n  provider = "postgresql"\n  url = env("DATABASE_URL")\n}\n'
"""A Prisma schema."""


def package(name, needs=(), **scripts):
    """
    Write a ``package.json``.

    Parameters
    ----------
    name : str
        The package's name.
    needs : iterable of str, optional
        The packages it names.
    **scripts : str
        Its commands.

    Returns
    -------
    str
        The file.
    """
    return json.dumps({"name": name, "scripts": scripts, "dependencies": dict.fromkeys(needs, "^5.1.0")})


SHOP = {
    "package.json": json.dumps({"name": "@shop/root", "workspaces": ["apps/*", "packages/*"], "scripts": {"dev": "turbo run dev"}}),
    "apps/web/package.json": package("web", ["next", "@shop/db"], dev="next dev"),
    "apps/web/app/api/items/route.ts": "import { prisma } from '@shop/db'\nexport async function GET() { return Response.json(await prisma.item.findMany()) }\n",
    "apps/worker/package.json": package("worker", ["bullmq", "stripe", "@shop/db"]),
    "apps/worker/Dockerfile": "FROM node:22\n",
    "apps/worker/src/main.ts": "import { Worker } from 'bullmq'\nimport Stripe from 'stripe'\nimport { prisma } from '@shop/db'\nconst stripe = new Stripe('')\n"
    "async function pay(job) { await stripe.charges.create(job.data); await prisma.order.update({}) }\nnew Worker('orders', pay)\n",
    "packages/db/package.json": json.dumps({"name": "@shop/db", "main": "index.ts", "scripts": {"dev": "node build.js"}}),
    "packages/db/index.ts": DB,
    "packages/db/prisma/schema.prisma": SCHEMA,
}  # fmt: skip
"""Two apps that share a database package."""


@pytest.fixture
def mapped(git, write):
    """
    Map some code.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    collections.abc.Callable
        Takes what each file holds, by path. Gives the whole map, as graph.json holds it.
    """
    from whorl_core.export.graph import build_graph
    from whorl_core.store.update import update

    def run(files):
        """
        Map the code and draw it.

        Parameters
        ----------
        files : dict of str to str
            What each file holds, by path.

        Returns
        -------
        dict
            The map.
        """
        write(files)
        db = update(git.root, print).db
        graph = build_graph(db, git.root)
        db.close()
        return graph

    return run


def boxes(graph, picture="system"):
    """
    List the boxes of a picture.

    Parameters
    ----------
    graph : dict
        The map.
    picture : str, optional
        The picture's id.

    Returns
    -------
    dict of str to dict
        The boxes, by what they say.
    """
    return {box["label"]: box for box in graph["nodes"] if box["id"].startswith(f"{picture}#")}


def wires(graph):
    """
    List the wires of the first picture.

    Parameters
    ----------
    graph : dict
        The map.

    Returns
    -------
    set of tuple of (str, str, str)
        From, the kind, and to.
    """
    ends = [(wire["from"], wire["kind"], wire["to"]) for wire in graph["edges"] if wire["from"].startswith("system#")]
    return {(start.partition("#")[2], kind, end.partition("#")[2]) for start, kind, end in ends}


def test_two_apps_and_what_they_share(mapped):
    graph = mapped(SHOP)
    assert (graph["graphs"][0]["id"], graph["graphs"][0]["title"]) == ("system", "shop")
    found = boxes(graph)
    assert set(found) == {"web", "worker", "PostgreSQL", "orders", "Stripe", "All folders and files"}
    assert wires(graph) == {
        ("web", "reads", "PostgreSQL"), ("worker", "writes", "PostgreSQL"), ("orders", "subscribes", "worker"), ("worker", "http_call", "Stripe"),
    }  # fmt: skip
    assert (found["web"]["sub"], found["worker"]["sub"]) == ("Next.js · 1 route", "Node.js · 1 worker")
    assert found["web"]["tech"] == {"language": "ts", "stack": ["Next.js 5"], "runs_on": "not said in the repo"}
    assert found["worker"]["tech"]["runs_on"] == "A container (Dockerfile)"
    assert found["worker"]["repo"] == {"name": "shop", "path": "apps/worker/", "manifest": "package.json"}


def test_every_box_leads_somewhere(mapped):
    graph = mapped(SHOP)
    pictures = {picture["id"]: picture for picture in graph["graphs"]}
    opened = {box["label"]: [pictures[to]["title"] for to in box.get("opens", ())] for box in boxes(graph).values()}
    assert opened["web"][0] == "Web routes · web"
    assert opened["worker"][0] == "Queue workers · worker"
    assert len(opened["web"]) == len(opened["worker"]) == 2
    assert opened["All folders and files"] == ["shop"]
    # The lists are in one place: the front page of the folders has none.
    assert not any(box["kind"] == "flow" for box in boxes(graph, boxes(graph)["All folders and files"]["opens"][0]).values())


def test_no_two_boxes_share_a_place(mapped):
    places = [(box["pos"]["x"], box["pos"]["y"]) for box in boxes(mapped(SHOP)).values()]
    assert len(places) == len(set(places))


def test_one_app_is_the_whole_repo(mapped):
    graph = mapped({
        "package.json": package("shop", ["express", "ioredis"], start="node dist/server.js"),
        "src/server.ts": "import express from 'express'\nimport Redis from 'ioredis'\nconst app = express()\nconst redis = new Redis()\n"
        "app.get('/a', async (req, res) => { res.json(await redis.get('a')) })\n",
    })  # fmt: skip
    found = boxes(graph)
    assert set(found) == {"shop", "Redis"}
    assert (found["shop"]["sub"], found["shop"]["logo"], len(found["shop"]["opens"])) == ("Express · 1 route", "express", 2)
    assert wires(graph) == {("shop", "reads", "Redis")}


@pytest.mark.parametrize(
    "said",
    [
        pytest.param({"package.json": package("lib", build="tsc")}, id="nothing starts it"),
        pytest.param({"package.json": package("lib", dev="vite build --watch")}, id="only built again and again"),
        pytest.param({"package.json": package("lib"), "examples/a/package.json": package("a", dev="next dev"), "examples/a/i.ts": "a()"}, id="example"),
        pytest.param({"apps/ops/package.json": package("ops", start="node x.js")}, id="no code that Whorl reads"),
        pytest.param({"package.json": "{ broken"}, id="broken"),
        pytest.param({"package.json": '{"name": "x", "scripts": ["next dev"], "dependencies": 3}'}, id="nonsense"),
        pytest.param({}, id="no package.json"),
    ],
)
def test_no_app_no_picture(mapped, said):
    graph = mapped({"src/a.ts": "export function a() { return 1 }\n", **said})
    assert graph["graphs"][0]["kind"] == "folder"


def test_an_nx_repo_says_which_are_apps(mapped):
    node = json.dumps({"projectType": "application", "targets": {"build": {"options": {"target": "node"}}}})
    graph = mapped({
        "package.json": package("money", ["@nestjs/core", "@angular/core"], start="node main.js"),
        "apps/api/project.json": node, "apps/api/src/main.ts": "export function run() { return 1 }\n",
        "apps/client/project.json": node.replace('"node"', '"@angular/build"'), "apps/client/src/main.ts": "export function draw() { return 1 }\n",
        "apps/client-e2e/project.json": node, "apps/client-e2e/src/a.ts": "export function b() { return 1 }\n",
        "libs/ui/project.json": '{"projectType": "library"}', "libs/ui/src/a.ts": "export function a() { return 1 }\n",
    })  # fmt: skip
    found = boxes(graph)
    assert {name: box["sub"] for name, box in found.items() if box["kind"] == "service"} == {"api": "NestJS", "client": "Angular"}


def test_many_outside_services_share_boxes(mapped):
    used = ["openai", "@anthropic-ai/sdk", "resend", "postmark", "stripe", "@sentry/node", "posthog-node"]
    code = "".join(f"import x{at} from '{name}'\nx{at}.go()\n" for at, name in enumerate(used))
    found = boxes(mapped({"package.json": package("busy", used, start="node a.js"), "a.ts": code}))
    assert set(found) == {"busy", "AI models", "Email", "Errors and usage", "Stripe"}
    assert (found["AI models"]["sub"], found["AI models"]["tech"]["stack"]) == ("Anthropic, OpenAI", ["Anthropic", "OpenAI"])


def test_a_package_that_is_only_listed_is_not_used(mapped):
    found = boxes(mapped({"package.json": package("quiet", ["stripe"], start="node a.js"), "a.ts": "export function a() { return 1 }\n"}))
    assert set(found) == {"quiet"}


def test_what_only_tests_use_is_not_used(mapped):
    files = {"package.json": package("shop", start="node a.js"), "a.ts": "export const a = () => 1\n"}
    assert set(boxes(mapped({**files, "a.test.ts": "import Stripe from 'stripe'\nnew Stripe('')\n"}))) == {"shop"}


def test_a_new_dockerfile_changes_the_picture(git, write):
    from whorl_core.export.graph import build_graph
    from whorl_core.store.update import update

    write({**SHOP, "apps/web/Dockerfile": "FROM node\n"})
    first = update(git.root, print)
    assert boxes(build_graph(first.db, git.root))["web"]["tech"]["runs_on"] == "A container (Dockerfile)"
    first.db.close()
    (git.root / "apps/web/Dockerfile").unlink()
    second = update(git.root, print)
    assert boxes(build_graph(second.db, git.root))["web"]["tech"]["runs_on"] == "not said in the repo"
    assert second.joined == 0  # no import leads anywhere else because of it
    second.db.close()


def test_each_named_queue_has_a_box_between_the_apps(mapped):
    ask = "import { Queue } from 'bullmq'\nconst orders = new Queue('orders')\n"
    route = ask + "export async function POST() { await orders.add('pay', {}); return Response.json(1) }\n"
    graph = mapped({**SHOP, "apps/web/app/api/items/route.ts": route})
    [box] = [node for node in graph["nodes"] if node["id"] == "system#orders"]
    assert (box["kind"], box["sub"], box["tech"]["stack"]) == ("queue", "BullMQ queue", ["bullmq"])
    [flow] = [one["id"] for one in graph["graphs"] if one["title"] == "orders"]
    assert box["opens"] == [flow]
    wires = [edge for edge in graph["edges"] if "system#orders" in (edge["from"], edge["to"])]
    assert [(edge["from"], edge["kind"], edge["to"], edge["topic"]) for edge in wires] == [
        ("system#web", "emits", "system#orders", "orders"),
        ("system#orders", "subscribes", "system#worker", "orders"),
    ]


def test_queues_without_a_name_or_too_many_share_a_box(mapped):
    unnamed = "import { Worker } from 'bullmq'\nexport function start(name) { new Worker(name, () => {}) }\n"
    graph = mapped({**SHOP, "apps/worker/src/main.ts": unnamed})
    assert [node["label"] for node in graph["nodes"] if node["kind"] == "queue"] == ["BullMQ"]
    workers = "import { Worker } from 'bullmq'\n" + "".join(f"new Worker('q{number}', () => {{}})\n" for number in range(7))
    graph = mapped({**SHOP, "apps/worker/src/main.ts": workers})
    assert [node["label"] for node in graph["nodes"] if node["kind"] == "queue"] == ["BullMQ"]


def test_an_app_that_asks_another_has_a_wire_to_it(mapped):
    graph = mapped({**SHOP, "apps/worker/src/sync.ts": "export const sync = () => fetch(`${process.env.WEB_URL}/api/items`)\n"})
    assert ("worker", "http_call", "web") in wires(graph)
