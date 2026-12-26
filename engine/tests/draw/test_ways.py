"""Pictures of a new path, of who talks to whom, and of what runs where."""

import re

import pytest

from whorl_core.draw.changed import changed_pictures
from whorl_core.draw.maps import two_maps
from whorl_core.draw.places import cut_down
from whorl_core.draw.svg import draw
from whorl_core.draw.words import alt_text, losses, subtitle, title_of

SERVER = """import express from 'express'
import { Pool } from 'pg'
const app = express()
const db = new Pool()
app.post('/orders', placeOrder)
async function placeOrder(req, res) {
  const order = await db.query('insert into orders values ($1)', [req.body.id])
  res.json(order)
}
"""
PAID = SERVER.replace("const db", "const stripe = new Stripe('key')\nconst db").replace(
    "  res.json", "  await stripe.charges.create({ amount: order.total })\n  res.json"
)
PAID = "import Stripe from 'stripe'\n" + PAID
PACKAGE = '{"name": "shop", "scripts": {"start": "node dist"}, "dependencies": {"express": "5", "pg": "8", "stripe": "15"}}'


@pytest.fixture
def seen(git, commit):
    """
    Compare two versions of a small server.

    Parameters
    ----------
    git, commit : collections.abc.Callable
        The repo, and what makes commits in it.

    Returns
    -------
    collections.abc.Callable
        Takes the code before and after. Gives what differs in the path of an order and in the whole system, by the kind of picture,
        each with its words.
    """

    def run(before, after):
        """
        Compare them.

        Parameters
        ----------
        before, after : str
            The code.

        Returns
        -------
        dict of str to tuple of (whorl_core.draw.changed.Both, str, str)
            What differs, the text and the SVG.
        """
        commit("one", {"package.json": PACKAGE, "src/server.ts": before})
        commit("two", {"src/server.ts": after})
        maps, found = two_maps(git.root, "HEAD~1"), {}
        for _, both in changed_pictures(maps):
            if both.kind in ("flow", "system"):
                titles = {"title": title_of(both), **{side: subtitle(both, maps, side) for side in ("before", "after")}}
                found[both.kind] = both, alt_text(both, cut_down(both), titles), draw(both, titles, "")
        return found

    return run


def test_a_request_that_goes_somewhere_new(seen):
    found = seen(SERVER, PAID)
    both, said, svg = found["flow"]
    assert said == (
        "POST /orders, in src/server.ts. 1 new step. The steps are POST /orders; db.query; stripe.charges.create (new); Reply."
    )
    assert both.sides == ("after",) and "What is new" in svg and "goes away" not in svg
    both, said, svg = found["system"]
    assert "Who talks to whom in shop. 1 new part." in said and "shop to Stripe (new)" in said and "shop to PostgreSQL;" in said
    assert "All folders and files" not in svg


def test_a_request_that_stops_going_somewhere_has_both_halves(seen):
    found = seen(PAID, SERVER)
    assert found["flow"][0].sides == found["system"][0].sides == ("before", "after")
    assert "shop to Stripe (goes away)" in found["system"][1] and "stripe.charges.create (goes away)" in found["flow"][1]


SERVICE = """resource "aws_ecs_task_definition" "api" {
  family = "api"
  container_definitions = jsonencode([{ name = "api", image = "shop/api:1", environment = [
    { name = "DB", value = aws_db_instance.orders.address }, { name = "FILES", value = aws_s3_bucket.files.bucket }
  ] }])
}
resource "aws_ecs_service" "api" {
  name            = "api"
  task_definition = aws_ecs_task_definition.api.arn
}
resource "aws_db_instance" "orders" {
  identifier = "orders"
}
resource "aws_s3_bucket" "files" {
  bucket = "shop-files"
}
"""


def drawn_platform(git, commit, before, after):
    """
    Compare two versions of the deploy files.

    Parameters
    ----------
    git, commit : collections.abc.Callable
        The repo, and what makes commits in it.
    before, after : str
        What they hold.

    Returns
    -------
    tuple of (list of str, list of str)
        What is lost, and the text of each picture of a platform that changed.
    """
    commit("one", {"package.json": PACKAGE, "main.tf": before})
    commit("two", {"main.tf": after, "note.md": "x"})
    maps, texts = two_maps(git.root, "HEAD~1"), []
    for _, both in changed_pictures(maps):
        if both.kind == "platform":
            titles = {"title": title_of(both), **{side: subtitle(both, maps, side) for side in ("before", "after")}}
            assert draw(both, titles, "")
            texts.append(alt_text(both, cut_down(both), titles))
    return losses(maps.lost), texts


def test_a_bucket_and_a_database_that_would_be_lost(git, commit):
    after = SERVICE.replace("shop-files", "shop-uploads").replace("aws_db_instance.orders.address", '"elsewhere"')
    after = after[: after.index('resource "aws_db')] + after[after.index('resource "aws_s3') :]
    lost, [said] = drawn_platform(git, commit, SERVICE, after)
    assert lost == [
        "This change would delete the database “orders” (RDS) and what is in it: it is no longer in the files (main.tf:11).",
        "This change would replace the bucket “shop-files” (S3) with an empty one:"
        " `bucket` changes from “shop-files” to “shop-uploads” (main.tf:12).",
    ]
    assert "Before: Would be deleted: orders. Would be replaced: shop-files." in said
    assert "shop-uploads (new and empty)" in said and "api to orders (goes away)" in said


def test_a_new_queue_and_a_new_version_of_an_image(git, commit):
    queue = 'resource "aws_sqs_queue" "receipts" {\n  name = "receipts"\n}\n'
    lost, [said] = drawn_platform(git, commit, SERVICE, SERVICE.replace("api:1", "api:2") + queue)
    assert lost == [] and "What" not in said
    assert said.startswith("Where it runs: Terraform. 1 new part.") and "receipts (new)" in said and "api;" in said


def test_a_new_version_of_an_image_alone_is_no_picture(git, commit):
    assert drawn_platform(git, commit, SERVICE, SERVICE.replace("api:1", "api:2")) == ([], [])


def test_a_setting_that_changes_is_told_in_both_halves(git, commit):
    more = SERVICE.replace('name = "FILES"', 'name = "BUCKET"')
    _, [said] = drawn_platform(git, commit, SERVICE, more)
    assert said.count("api (changed)") == 2


def test_a_new_path_is_listed_and_its_name_is_whole(seen):
    path = "/organisations/:organisation/projects/:project/environments"
    more = SERVER + f"app.get('{path}', placeOrder)\n"
    both, said, svg = seen(SERVER, more)["flow"]
    assert said.startswith(f"GET {path}, in src/server.ts. All of it is new.")
    box = "".join(re.findall(r'font-size="14" fill="[^"]+" text-anchor="start">([^<]*)<', svg))
    assert f"GET{path}" in box.replace(" ", "")


def test_a_path_too_long_to_draw_keeps_its_steps_and_drops_refusals(seen):
    checks = "".join(
        f"  if (req.body.n{at}) return res.status({400 + at}).json({{}})\n  await stripe.part{at}.create({{}})\n" for at in range(9)
    )
    long = PAID.replace("  const order", checks + "  const order")
    both, _, svg = seen("export {}\n", long)["flow"]
    kept = cut_down(both)
    assert len(both.steps) > len(kept) == 12
    dropped = [step.after["label"] for name, step in both.steps.items() if name not in kept]
    assert dropped and all(label.startswith("Reply 4") for label in dropped)
    assert f"Not drawn: {len(dropped)} more changes" in svg
