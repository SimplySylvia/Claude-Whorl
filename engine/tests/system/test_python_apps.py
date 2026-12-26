"""Which Python apps are on the first picture of the map, and what they use."""

import pytest

from whorl_core.export.graph import build_graph
from whorl_core.store.update import update
from whorl_core.system.apps import find_apps
from whorl_core.system.python import python_parts


@pytest.mark.parametrize(
    ("name", "text", "needs"),
    [
        (
            "requirements.txt",
            "# web\nDjango==6.1.4\npsycopg[binary]>=3.3\n-r base.txt\nmy_lib",
            {"django": "6", "psycopg": "3", "my-lib": ""},
        ),
        ("pyproject.toml", '[project]\nname = "shop"\ndependencies = ["fastapi[standard]>=0.1,<1", "redis"]', {"fastapi": "", "redis": ""}),
        ("pyproject.toml", '[tool.poetry.dependencies]\nflask = "^3.0"\ncelery = {version = "5"}', {"flask": "3", "celery": ""}),
        ("Pipfile", '[packages]\nflask = "*"', {"flask": ""}),
        ("pyproject.toml", "not [ right", {}),
    ],
)
def test_packages_are_read_from_each_list(name, text, needs):
    assert python_parts({f"api/{name}": text})["api"].needs == needs


@pytest.mark.parametrize(
    ("texts", "found"),
    [
        ({"api/requirements.txt": "fastapi"}, ["api FastAPI"]),
        ({"job/pyproject.toml": '[project]\nname = "job"\n', "job/Dockerfile": "FROM python"}, ["job Python"]),
        ({"lib/pyproject.toml": '[project]\nname = "lib"\ndependencies = ["requests"]'}, []),
        (
            {"api/requirements.txt": "flask\nshop-core", "core/pyproject.toml": '[project]\nname = "shop_core"\ndependencies = ["flask"]'},
            ["api Flask"],
        ),
        ({"tests/app/requirements.txt": "flask"}, []),
        ({"requirements.txt": "django", "package.json": '{"scripts": {"build": "vite build"}}'}, ["shop Django"]),
        ({"requirements.txt": "django", "package.json": '{"scripts": {"dev": "next dev"}}'}, ["shop "]),
    ],
)
def test_what_is_a_python_app(texts, found):
    assert [f"{app.name} {app.framework}" for app in find_apps(texts, "shop")] == found


def test_a_python_app_leads_to_what_it_uses(git, write):
    write({
        "api/requirements.txt": "fastapi==0.110\nsqlalchemy==2.0\nasyncpg",
        "api/main.py": "import stripe\nimport redis.asyncio as redis\n"
        "from django.db import connection\nfrom django.db.models import F\napp = FastAPI()\ncache = redis.Redis()\n@app.post('/pay')\n"
        "async def pay(session):\n  stripe.Charge.create(amount=1)\n  await session.commit()\n  connection.cursor()\n  F(1)",
        "web/package.json": '{"name": "web", "scripts": {"dev": "next dev"}, "dependencies": {"next": "15"}}',
        "web/app/page.tsx": "export default function Page() { return null }",
    })  # fmt: skip
    db = update(git.root, print).db
    graph = build_graph(db, git.root)
    db.close()
    boxes = {box["id"]: box for box in graph["nodes"] if box["id"].startswith("system#")}
    api = next(box for box in boxes.values() if box["label"] == "api")
    assert api["sub"] == "FastAPI · 1 route" and api["tech"]["language"] == "py" and "SQLAlchemy 2" in api["tech"]["stack"]
    assert next(box for box in boxes.values() if box["label"] == "PostgreSQL")["tech"]["stack"] == ["django.db"]
    wires = {(boxes[wire["to"]]["label"], wire["kind"]) for wire in graph["edges"] if wire["from"] == api["id"]}
    assert wires == {("Stripe", "http_call"), ("PostgreSQL", "writes"), ("Redis", "writes")}
