"""Tests for `whorl_core.platform.draw` and `arrange`: a picture for each platform, with its networks, and nothing secret on it."""

import json

import pytest

from whorl_core.__main__ import main
from whorl_core.mapfile.load import load
from whorl_core.platform.arrange import arrange, put_started_last
from whorl_core.platform.draw import MOST, draw_platforms
from whorl_core.platform.match import place_apps
from whorl_core.system.apps import apps_beside, find_apps

AWS = """
resource "aws_lb" "front" {
  name    = "shop-prod-front"
  subnets = aws_subnet.public[*].id
}
resource "aws_lb_target_group" "api" { name = "api" }
resource "aws_lb_listener" "http" {
  load_balancer_arn = aws_lb.front.arn
  default_action { target_group_arn = aws_lb_target_group.api.arn }
}
resource "aws_ecs_task_definition" "api" {
  container_definitions = jsonencode([{
    name = "api", image = "ghcr.io/shop/api:1", portMappings = [{ containerPort = 4000 }],
    environment = [{ name = "DATABASE_URL", value = "postgres://hunter2@${aws_db_instance.orders.address}" }],
    secrets = [{ name = "STRIPE_KEY", valueFrom = aws_secretsmanager_secret.stripe.arn }]
  }])
}
resource "aws_ecs_service" "api" {
  name            = "shop-prod-api"
  task_definition = aws_ecs_task_definition.api.arn
  network_configuration { subnets = aws_subnet.private[*].id }
  load_balancer { target_group_arn = aws_lb_target_group.api.arn }
}
resource "aws_db_instance" "orders" {
  identifier           = "shop-prod-orders"
  db_subnet_group_name = aws_db_subnet_group.private.name
}
resource "aws_db_subnet_group" "private" { subnet_ids = [] }
resource "aws_secretsmanager_secret" "stripe" { name = "stripe" }
resource "aws_secretsmanager_secret" "mail" { name = "mail" }
"""
"""A load balancer, a service, its database and two secrets."""

PACKAGE = json.dumps({"scripts": {"start": "node index.js"}, "dependencies": {"express": "1"}})
"""The ``package.json`` of an app."""


def pictures(**files):
    """
    Draw what some files deploy.

    Parameters
    ----------
    **files : str
        The text of each file, by its name with ``__`` for a dot.

    Returns
    -------
    list of dict
        The pictures.
    """
    texts = {"apps/api/package.json": PACKAGE, **{name.replace("__", "."): text for name, text in files.items()}}
    apps = find_apps(texts, "shop")
    placed = place_apps(texts, apps, "shop", beside=apps_beside(texts, "shop", apps))
    return draw_platforms(placed, {app.folder: {"id": f"system#{app.name}", "label": app.name} for app in apps})


def by_label(picture):
    """
    Look boxes up by what they say.

    Parameters
    ----------
    picture : dict
        A picture.

    Returns
    -------
    dict of str to dict
        The boxes.
    """
    return {box["label"]: box for box in picture["nodes"]}


def test_a_service_stands_between_what_comes_in_and_what_is_kept():
    [picture] = pictures(main__tf=AWS)
    boxes = by_label(picture)
    assert boxes.keys() == {"front", "api", "orders", "Secrets"}
    assert boxes["front"]["pos"]["x"] < boxes["api"]["pos"]["x"] < boxes["orders"]["pos"]["x"]
    ends = [(wire["from"].partition("#")[2], wire["to"].partition("#")[2], wire["kind"]) for wire in picture["edges"]]
    assert ends == [("shop-prod-api", "shop-prod-orders", "call"), ("shop-prod-front", "shop-prod-api", "http_call")]


def test_each_network_has_a_frame():
    [picture] = pictures(main__tf=AWS)
    inside = {one["title"]: [box.partition("#")[2] for box in one["nodes"]] for one in picture["graph"]["regions"]}
    assert inside == {
        "Public subnets": ["shop-prod-front"],
        "Private · app": ["shop-prod-api"],
        "Private · data": ["shop-prod-orders"],
    }


def test_a_service_leads_to_its_app_and_says_why():
    [picture] = pictures(main__tf=AWS)
    api = by_label(picture)["api"]
    assert api["same_as"] == "system#api"
    assert api["resource"]["name"] == "shop-prod-api"
    assert api["resource"]["why"] == "the image is called api"


def test_settings_and_secrets_are_names_only():
    [picture] = pictures(main__tf=AWS)
    boxes = by_label(picture)
    [program] = boxes["api"]["resource"]["programs"]
    assert program == {
        "name": "api", "image": "ghcr.io/shop/api:1", "ports": [4000], "settings": ["DATABASE_URL"], "secrets": ["STRIPE_KEY"],
    }  # fmt: skip
    assert boxes["Secrets"]["resource"]["read_by"] == ["shop-prod-api"]
    assert [one["name"] for one in boxes["Secrets"]["resource"]["all"]] == ["mail", "stripe"]
    assert "hunter2" not in json.dumps(picture)


def test_what_runs_nothing_known_says_so():
    [picture] = pictures(main__tf=AWS.replace("shop/api", "shop/ledger").replace("shop-prod-api", "shop-prod-ledger"))
    ledger = by_label(picture)["ledger"]
    assert ledger["resource"]["unmatched"] and "same_as" not in ledger


def test_what_runs_something_that_is_not_on_the_map_names_its_folder():
    changed = AWS.replace("shop/api", "shop/ledger").replace("shop-prod-api", "shop-prod-ledger")
    [picture] = pictures(main__tf=changed, **{"services/ledger/Dockerfile": "FROM golang:1.25"})
    ledger = by_label(picture)["ledger"]
    assert ledger["resource"]["unread"] == "services/ledger/"
    assert "unmatched" not in ledger["resource"] and "same_as" not in ledger


def test_a_map_has_the_platform_above_the_apps(git, write):
    write({"infra/main.tf": AWS, "apps/api/package.json": PACKAGE, "apps/api/index.ts": "export function pay() { return 1; }"})
    git("add", "-A")
    assert main(["export", str(git.root)]) == 0
    graph, *_ = load(git.root / ".whorl")  # it refuses a map whose links lead nowhere
    assert graph["graphs"][0]["id"] == "system"
    assert [one["title"] for one in graph["graphs"] if one["layer"] == "platform"] == ["Terraform · infra"]
    assert "hunter2" not in json.dumps([box for box in graph["nodes"] if "resource" in box])


def test_several_platforms_get_a_picture_that_leads_to_each():
    compose = json.dumps({"services": {"api": {"build": "apps/api"}, "db": {"image": "postgres:16"}}})
    first, *others = pictures(main__tf=AWS, compose__yml=compose)
    assert [box["opens"] for box in first["nodes"]] == [[one["graph"]["id"]] for one in others]
    assert [box["label"] for box in first["nodes"]] == ["Terraform", "compose.yml"]
    assert {one["graph"]["layer"] for one in (first, *others)} == {"platform"}


def test_many_parts_of_one_sort_share_a_box():
    topics = "\n".join(f'resource "aws_sns_topic" "t{at}" {{ name = "topic{at}" }}' for at in range(MOST + 5))
    [picture] = pictures(main__tf=AWS + topics)
    assert len(picture["nodes"]) == 5
    [shared] = [box for box in picture["nodes"] if box["sub"].startswith(f"{MOST + 5} · ")]
    assert len(shared["resource"]["all"]) == MOST + 5


def test_no_two_boxes_share_a_place_and_the_order_of_wires_does_not_matter():
    zones = {**{f"job{at}": "runs" for at in range(9)}, "db": "data", "queue": "rest"}
    wires = [("job1", "db"), ("job2", "job3"), ("job3", "job2"), ("job4", "queue")]
    places = arrange(dict(zones), wires)
    assert len(set(places.values())) == len(zones)
    assert places == arrange(dict(zones), wires[::-1])


@pytest.mark.parametrize(("wires", "zone"), [([("flow", "job")], "started"), ([("flow", "job"), ("job", "db")], "runs")])
def test_what_a_workflow_starts_stands_after_it(wires, zone):
    zones = {"flow": "rest", "job": "runs", "db": "rest"}
    put_started_last(zones, {"flow": "workflow", "job": "job", "db": "database"}, wires)
    assert zones["job"] == zone
