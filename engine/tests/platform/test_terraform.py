"""Tests for `whorl_core.platform.modules`: the settings a resource has once variables, modules and functions are worked out."""

import pytest

from whorl_core.platform.modules import open_modules
from whorl_core.platform.facts import get, line_at, say
from whorl_core.platform.values import read_json, refs


def deployed(texts):
    """
    Read what the only root of some files deploys.

    Parameters
    ----------
    texts : dict of str to str or str
        The files by path, or what ``main.tf`` holds.

    Returns
    -------
    dict of str to modules.Resource
        By address.
    """
    (root,) = open_modules({"main.tf": texts} if isinstance(texts, str) else texts)
    return {one.address: one for one in root.resources()}


def names_in(value):
    """
    List what a value is made from.

    Parameters
    ----------
    value : object
        The value.

    Returns
    -------
    set of str
        The addresses.
    """
    return {ref.address for ref in refs(value)}


@pytest.mark.parametrize(
    ("said", "means"),
    [
        ('"api"', "api"),
        ("30 * 2 + 1", 61),
        ('"${var.stage}-api"', "dev-api"),
        ('var.stage == "prod" ? 3 : 1', 1),
        ("local.sizes[var.stage]", "small"),
        ('lookup(local.sizes, "prod", "none")', "large"),
        ('merge(local.sizes, { extra = "x" }).extra', "x"),
        ('join("/", ["a", "b"])', "a/b"),
        ('format("%s-%02d", var.stage, 7)', "dev-7"),
        ("[for key, size in local.sizes : upper(size)][0]", "SMALL"),
        ('{ for key, size in local.sizes : key => "${size}!" }["dev"]', "small!"),
        ("element([1, 2, 3], 4)", 2),
        ("try(local.sizes.dev, 1)", "small"),
        ("local.around", None),
    ],
)
def test_settings_are_worked_out(said, means):
    """
    What the files say in full is known.

    Parameters
    ----------
    said : str
        What a setting says.
    means : object
        What it comes to. None when it can't be told.
    """
    code = f"""
      variable "stage" {{ default = "dev" }}
      locals {{
        sizes  = {{ dev = "small", prod = "large" }}
        around = local.around
      }}
      resource "aws_sqs_queue" "jobs" {{ it = {said} }}
    """
    value = deployed(code)["aws_sqs_queue.jobs"].config["it"]
    assert value == means if means is not None else not say(value)


def test_what_only_the_cloud_knows_names_its_source():
    """An address that is made while deploying isn't known. The rest of the text is, and so is what it comes from."""
    code = """
      resource "aws_elasticache_cluster" "store" {}
      resource "aws_sqs_queue" "jobs" { url = "redis://${aws_elasticache_cluster.store.cache_nodes[0].address}:6379" }
    """
    url = deployed(code)["aws_sqs_queue.jobs"].config["url"]
    assert say(url) == "redis://…:6379"
    assert names_in(url) == {"aws_elasticache_cluster.store"}


def test_a_function_of_an_unknown_list_is_unknown():
    """The first of a list that isn't known isn't known either, and still says where it is from."""
    code = 'module "lb" { source = "x/alb/aws" }\nresource "aws_x" "y" { it = element(module.lb.target_group_arns, 0) }'
    assert names_in(deployed(code)["aws_x.y"].config["it"]) == {"module.lb"}


def test_modules_are_followed_both_ways():
    """What a module is handed gets in, and what it gives back gets out. The line is where a person wrote the value."""
    files = {
        "main.tf": """
          module "api" {
            source = "./service"
            port   = 8080
          }
          resource "aws_x" "y" { it = module.api.queue }
        """,
        "service/main.tf": """
          variable "port" {}
          resource "aws_sqs_queue" "jobs" { port = var.port }
          output "queue" { value = aws_sqs_queue.jobs.arn }
        """,
    }
    found = deployed(files)
    queue = found["module.api.aws_sqs_queue.jobs"].config
    assert queue["port"] == 8080 and line_at(queue, "port") == ("main.tf", 4)
    assert names_in(found["aws_x.y"].config["it"]) == {"module.api.aws_sqs_queue.jobs"}


def test_a_module_kept_elsewhere_is_one_box():
    """Its files can't be read, so it stands for all it makes. What asks it for something names it."""
    code = """
      module "store" { source = "cloudposse/elasticache-redis/aws" }
      resource "aws_x" "y" { it = module.store.endpoint }
    """
    found = deployed(code)
    assert found["module.store"].type == "module"
    assert names_in(found["aws_x.y"].config["it"]) == {"module.store"}


def test_copies_are_told_apart_when_their_names_are_known():
    """One for each name, each with its own settings. How many there are of the last can't be told."""
    code = """
      variable "zones" {}
      resource "aws_sqs_queue" "each" {
        for_each = { mail = 10, bills = 20 }
        wait     = each.value
      }
      resource "aws_sqs_queue" "none" { count = 0 }
      resource "aws_sqs_queue" "some" { count = length(var.zones) }
    """
    found = deployed(code)
    assert [*found] == ['aws_sqs_queue.each["mail"]', 'aws_sqs_queue.each["bills"]', "aws_sqs_queue.some"]
    assert found['aws_sqs_queue.each["bills"]'].config["wait"] == 20
    assert found["aws_sqs_queue.some"].copies != 1


def test_dynamic_blocks_are_blocks():
    """A ``dynamic`` block gives one block for each item."""
    code = """
      resource "google_cloud_run_v2_service" "api" {
        dynamic "env" {
          for_each = { A = "1", B = "2" }
          content {
            name  = env.key
            value = env.value
          }
        }
      }
    """
    env = deployed(code)["google_cloud_run_v2_service.api"].config["env"]
    assert [(one["name"], one["value"]) for one in env] == [("A", "1"), ("B", "2")]


def test_json_in_a_text_is_read():
    """A list of containers is often a text with JSON in it, and holes where the cloud fills something in."""
    code = """
      resource "aws_db_instance" "main" {}
      resource "aws_ecs_task_definition" "api" {
        container_definitions = <<EOF
        [{"name": "api", "environment": [{"name": "DB", "value": "pg://${aws_db_instance.main.address}/shop"}], "cpu": ${2 * 128}}]
        EOF
      }
    """
    (one,) = read_json(deployed(code)["aws_ecs_task_definition.api"].config["container_definitions"])
    assert one["cpu"] == 256 and say(one["environment"][0]["value"]) == "pg://…/shop"
    assert names_in(one) == {"aws_db_instance.main"}


def test_broken_files_and_circles_end():
    """A file that can't be read in full gives what it can, and a module that uses itself isn't followed forever."""
    assert "aws_sqs_queue.a" in deployed('resource "aws_sqs_queue" "a" {}\nresource "aws_sqs_queue" "b" { x = ')
    files = {"a/main.tf": 'module "again" { source = "../a" }\nresource "aws_sqs_queue" "q" {}'}
    assert all(len([*root.resources()]) < 50 for root in open_modules(files))


def test_get_goes_into_blocks():
    """A way through blocks ends in the value, or in None where something isn't there."""
    code = 'resource "aws_x" "y" {\n  outer {\n    inner { size = 3 }\n  }\n}'
    config = deployed(code)["aws_x.y"].config
    assert (
        get(config, "outer.0.inner.0.size") == 3 and get(config, "outer.1.inner.0.size") is None and get(config, "outer.x") is None
    )
    assert line_at(config, "outer.0.inner.0.size") == ("main.tf", 3)
