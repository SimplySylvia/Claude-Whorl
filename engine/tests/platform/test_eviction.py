"""Tests for `whorl_core.platform.eviction`: what a cache does when it is full, and when nothing is said about it."""

import pytest

from whorl_core.platform.find import platforms

BY_ITSELF = "volatile-lru, the default"
APP = 'resource "aws_lambda_function" "app" {}\n'
"""A platform needs something that runs."""

GROUP = """
resource "aws_elasticache_parameter_group" "own" {{
  name   = "own"
  family = "redis7"
{inside}
}}
"""


def full(texts):
    """
    Read what the one cache of some files does when it is full.

    Parameters
    ----------
    texts : str or dict of str to str
        What ``main.tf`` holds, or the files by path.

    Returns
    -------
    str
        As the box says it, with the line. Empty when nothing is said.
    """
    (one,) = platforms({"main.tf": texts + APP} if isinstance(texts, str) else texts)
    [cache] = [part for part in one.parts if part.sort == "cache"]
    return "".join(f"{fact.says} :{fact.line}" for fact in cache.facts if fact.about == "When full")


def redis(more, type_="aws_elasticache_replication_group"):
    """
    Write a cache.

    Parameters
    ----------
    more : str
        A setting.
    type_ : str, optional
        The type of the resource.

    Returns
    -------
    str
        The resource, with the setting on its second line.
    """
    return f'resource "{type_}" "jobs" {{\n  {more}\n}}\n'


@pytest.mark.parametrize(("code", "says"), [
    (redis(""), f"{BY_ITSELF} :1"),
    (redis('parameter_group_name = "default.redis7.cluster.on"'), f"{BY_ITSELF} :2"),
    (redis('parameter_group_name = "made-by-hand"'), ""),
    (redis('engine = "valkey"', "aws_elasticache_cluster"), f"{BY_ITSELF} :1"),
    (redis('engine = "memcached"', "aws_elasticache_cluster"), ""),
    (redis('replication_group_id = "others"\n  engine = "redis"', "aws_elasticache_cluster"), ""),
    (redis('engine = "redis"', "aws_elasticache_serverless_cache"), ""),
])  # fmt: skip
def test_elasticache_as_it_comes(code, says):
    assert full(code) == says


@pytest.mark.parametrize(("inside", "says"), [
    ('parameter {\n name = "maxmemory-policy"\n value = "allkeys-lfu"\n }', "allkeys-lfu :10"),
    ('parameter {\n name = "timeout"\n value = "60"\n }', f"{BY_ITSELF} :5"),
    ('dynamic "parameter" {\n for_each = var.unknown\n content {\n name = parameter.key\n value = parameter.value\n }\n }', ""),
])  # fmt: skip
@pytest.mark.parametrize("name", ["aws_elasticache_parameter_group.own.name", '"own"'])
def test_elasticache_with_a_group_of_its_own(inside, says, name):
    assert full(redis(f"parameter_group_name = {name}") + GROUP.format(inside=inside)) == says


@pytest.mark.parametrize(("code", "says"), [
    (redis("", "google_redis_instance"), f"{BY_ITSELF} :1"),
    (redis('redis_configs = { maxmemory-policy = "noeviction" }', "google_redis_instance"), "noeviction :2"),
    (redis("redis_configs = var.unknown", "google_redis_instance"), ""),
    (redis("", "google_memorystore_instance"), ""),
    (redis('engine_configs = { maxmemory-policy = "volatile-ttl" }', "google_memorystore_instance"), "volatile-ttl :2"),
    (redis("", "google_memcache_instance"), ""),
])  # fmt: skip
def test_google_cloud(code, says):
    assert full(code) == says


@pytest.mark.parametrize(("command", "says"), [
    ("redis-server --maxmemory 256mb --maxmemory-policy allkeys-lru", "allkeys-lru :4"),
    ('["redis-server", "--maxmemory", "256mb", "--maxmemory-policy", "noeviction"]', "noeviction :4"),
    ("redis-server --maxmemory-policy allkeys-lru", ""),
    ("redis-server", ""),
])  # fmt: skip
def test_a_container_says_it_in_its_command(command, says):
    """A cache without a limit is never full, so its policy says nothing."""
    assert (
        full({"compose.yaml": f"services:\n  jobs:\n    image: redis:8\n    command: {command}\n  app: {{ build: . }}\n"}) == says
    )


@pytest.mark.parametrize(("source", "more", "says"), [
    ("terraform-aws-modules/elasticache/aws", '[{ name = "maxmemory-policy", value = "allkeys-lru" }]', "allkeys-lru :3"),
    ("terraform-aws-modules/elasticache/aws", "[]", ""),
    ("terraform-google-modules/memorystore/google", '{ maxmemory-policy = "noeviction" }', "noeviction :3"),
])  # fmt: skip
def test_a_module_kept_elsewhere_only_says_what_it_is_handed(source, more, says):
    key = "parameters" if more[0] == "[" else "redis_configs"
    assert full(f'module "jobs" {{\n  source = "{source}"\n  {key} = {more}\n}}\n') == says


def test_kubernetes():
    pod = "containers: [{ name: a, image: 'redis:8', args: [--maxmemory, 1gb, --maxmemory-policy, allkeys-random] }]"
    said = f"apiVersion: apps/v1\nkind: Deployment\nmetadata: {{ name: jobs }}\nspec:\n  template:\n    spec:\n      {pod}\n"
    said += "---\n" + said.replace("jobs", "app").replace("redis:8", "shop/app")
    assert full({"k8s/jobs.yaml": said}) == "allkeys-random :7"
