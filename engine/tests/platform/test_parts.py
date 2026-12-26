"""Tests for `whorl_core.platform.find`: which parts a platform has, what runs on them, and who uses whom."""

import pytest

from whorl_core.platform.find import platforms
from whorl_core.platform.facts import say

SHOP = """
  resource "aws_lb" "front" {
    name         = "front"
    idle_timeout = 60
  }
  resource "aws_lb_target_group" "api" {}
  resource "aws_lb_listener" "https" {
    load_balancer_arn = aws_lb.front.arn
    default_action { target_group_arn = aws_lb_target_group.api.arn }
  }
  resource "aws_ecs_service" "this" {
    name            = "api"
    task_definition = aws_ecs_task_definition.this.arn
    load_balancer { target_group_arn = aws_lb_target_group.api.arn }
    network_configuration { subnets = module.vpc.private_subnets }
  }
  resource "aws_ecs_task_definition" "this" {
    execution_role_arn    = aws_iam_role.start.arn
    task_role_arn         = aws_iam_role.run.arn
    container_definitions = jsonencode([{
      name         = "api"
      image        = "${aws_ecr_repository.api.repository_url}/api:1"
      portMappings = [{ containerPort = 3000 }]
      environment  = [{ name = "REDIS_URL", value = "redis://${aws_elasticache_cluster.jobs.configuration_endpoint}" }]
      secrets      = [{ name = "DATABASE_URL", valueFrom = aws_secretsmanager_secret.db.arn }]
    }])
  }
  resource "aws_iam_role" "run" {}
  resource "aws_iam_role" "start" {}
  resource "aws_iam_role_policy" "files" {
    role   = aws_iam_role.run.name
    policy = jsonencode({ Resource = aws_s3_bucket.files.arn })
  }
  resource "aws_iam_role_policy" "logs" {
    role   = aws_iam_role.start.name
    policy = jsonencode({ Resource = aws_s3_bucket.logs.arn })
  }
  resource "aws_s3_bucket" "files" { bucket = "shop-files" }
  resource "aws_s3_bucket" "logs" { bucket = "shop-logs" }
  resource "aws_elasticache_cluster" "jobs" {
    engine    = "redis"
    node_type = "cache.t4g.small"
  }
  resource "aws_db_instance" "main" { identifier = "shop" }
  resource "aws_secretsmanager_secret" "db" { name = "db" }
  resource "aws_secretsmanager_secret_version" "db" {
    secret_id     = aws_secretsmanager_secret.db.id
    secret_string = "postgres://${aws_db_instance.main.address}"
  }
  resource "aws_ecr_repository" "api" {}
  module "vpc" { source = "terraform-aws-modules/vpc/aws" }
"""
"""A small shop on AWS, with a wire of each sort."""


def read(code):
    """
    Read the one platform of a file.

    Parameters
    ----------
    code : str
        What ``main.tf`` holds.

    Returns
    -------
    parts : dict of str to parts.Part
        By name.
    wires : set of str
        Each as ``start how end``.
    """
    (one,) = platforms({"main.tf": code})
    names = {part.address: part.name for part in one.parts}
    return {part.name: part for part in one.parts}, {f"{names[wire.start]} {wire.how} {names[wire.end]}" for wire in one.wires}


def test_a_shop_on_aws():
    """Each part is found with what it is, and each wire goes from the one that asks to the one that answers."""
    parts, wires = read(SHOP)
    assert {name: part.sort for name, part in parts.items()} == {
        "front": "way in", "api": "service", "shop-files": "bucket", "shop-logs": "bucket", "jobs": "cache", "shop": "database",
        "db": "secret",
    }  # fmt: skip
    assert wires == {"front sends api", "api uses jobs", "api uses db", "api uses shop", "api may use shop-files"}


def test_what_a_service_runs():
    """Its image, port and settings are known. A setting from a place for secrets says so, and nothing keeps its value."""
    api = read(SHOP)[0]["api"]
    (container,) = api.containers
    assert say(container.image) == "…/api:1" and container.ports == (3000,) and container.whole
    assert [(one.name, one.secret) for one in container.settings] == [("REDIS_URL", False), ("DATABASE_URL", True)]
    assert api.network == "private"


def test_facts_have_their_line():
    """Each fact says where it is written."""
    parts, _ = read(SHOP)
    assert [(fact.about, fact.says, fact.line) for fact in parts["front"].facts] == [("Gives up after", "60", 4)]
    assert [fact.about for fact in parts["jobs"].facts] == ["Engine", "Size", "When full"]


def test_a_shop_on_google_cloud():
    """The same on Google Cloud: a load balancer, two services, a topic between them, and a right to use a bucket."""
    parts, wires = read("""
      resource "google_compute_global_forwarding_rule" "front" { target = google_compute_target_https_proxy.front.id }
      resource "google_compute_target_https_proxy" "front" { url_map = google_compute_url_map.front.id }
      resource "google_compute_url_map" "front" { default_service = google_compute_backend_service.api.id }
      resource "google_compute_backend_service" "api" { backend { group = google_compute_region_network_endpoint_group.api.id } }
      resource "google_compute_region_network_endpoint_group" "api" { cloud_run { service = google_cloud_run_v2_service.api.name } }
      resource "google_service_account" "api" {}
      resource "google_cloud_run_v2_service" "api" {
        name = "api"
        template {
          service_account = google_service_account.api.email
          timeout         = "300s"
          containers {
            image = "europe-docker.pkg.dev/shop/api"
            ports { container_port = 8080 }
            env {
              name  = "TOPIC"
              value = google_pubsub_topic.orders.name
            }
            env {
              name = "KEY"
              value_source { secret_key_ref { secret = google_secret_manager_secret.key.secret_id } }
            }
          }
        }
      }
      resource "google_pubsub_topic" "orders" { name = "orders" }
      resource "google_pubsub_subscription" "orders" {
        topic = google_pubsub_topic.orders.name
        push_config { push_endpoint = google_cloud_run_v2_service.worker.uri }
      }
      resource "google_cloud_run_v2_service" "worker" { name = "worker" }
      resource "google_storage_bucket" "files" { name = "files" }
      resource "google_storage_bucket_iam_member" "files" {
        bucket = google_storage_bucket.files.name
        member = "serviceAccount:${google_service_account.api.email}"
      }
      resource "google_secret_manager_secret" "key" { secret_id = "key" }
    """)
    assert wires == {"front sends api", "api uses orders", "orders sends worker", "api may use files", "api uses key"}
    assert ("Gives up after", "300s") in [(fact.about, fact.says) for fact in parts["api"].facts]
    assert [(one.name, one.secret) for one in parts["api"].containers[0].settings] == [("TOPIC", False), ("KEY", True)]


def test_work_goes_from_the_queue_to_its_function():
    """A queue and a clock start a function, whichever way round the files say it."""
    _, wires = read("""
      resource "aws_lambda_function" "mail" { function_name = "mail" }
      resource "aws_sqs_queue" "jobs" { name = "jobs" }
      resource "aws_lambda_event_source_mapping" "jobs" {
        event_source_arn = aws_sqs_queue.jobs.arn
        function_name    = aws_lambda_function.mail.arn
      }
      resource "aws_cloudwatch_event_rule" "night" { schedule_expression = "rate(1 day)" }
      resource "aws_cloudwatch_event_target" "night" {
        rule = aws_cloudwatch_event_rule.night.name
        arn  = aws_lambda_function.mail.arn
      }
    """)
    assert wires == {"jobs sends mail", "night sends mail"}


def test_two_that_read_the_same_secret_are_not_joined():
    """A secret that holds addresses for all says nothing of who asks whom."""
    _, wires = read("""
      data "aws_secretsmanager_secret_version" "all" { secret_id = "all" }
      locals { all = jsondecode(data.aws_secretsmanager_secret_version.all.secret_string) }
      resource "aws_lambda_function" "a" { environment { variables = { DB = local.all.db } } }
      resource "aws_lambda_function" "b" { role = local.all.role }
      resource "aws_lb_listener_rule" "b" {
        listener_arn = local.all.listener
        action { target_group_arn = aws_lambda_function.b.arn }
      }
    """)
    assert wires == set()


@pytest.mark.parametrize(
    ("source", "sort"),
    [
        ("terraform-aws-modules/alb/aws", "way in"),
        ("terraform-aws-modules/rds-aurora/aws", "database"),
        ("cloudposse/elasticache-redis/aws", "cache"),
        ("terraform-aws-modules/ecs/aws//modules/service", "service"),
        ("GoogleCloudPlatform/sql-db/google//modules/postgresql", "database"),
        ("example/our-own-thing/aws", "module"),
    ],
)
def test_known_modules(source, sort):
    """
    A module from a registry is what its address says.

    Parameters
    ----------
    source : str
        The address.
    sort : str
        What it makes.
    """
    code = f'module "it" {{ source = "{source}" }}\nresource "aws_sqs_queue" "jobs" {{}}'
    assert read(code)[0]["it"].sort == sort


def test_environments_are_one_platform():
    """The same for production and for staging counts once, as production. Examples don't count at all."""
    texts = {f"envs/{name}/main.tf": SHOP for name in ("dev", "prod")}
    texts["modules/x/examples/all/main.tf"] = SHOP
    texts["other/main.tf"] = 'resource "aws_sqs_queue" "a" {}\nresource "aws_sqs_queue" "b" {}'
    assert [(one.folder, one.also) for one in platforms(texts)] == [("envs/prod", ("envs/dev",)), ("other", ())]
