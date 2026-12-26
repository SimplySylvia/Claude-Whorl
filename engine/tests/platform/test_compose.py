"""Tests for `whorl_core.platform.compose`: what Docker Compose starts, how it is built and who asks whom."""

import pytest

from whorl_core.platform.find import platforms
from whorl_core.platform.facts import say

SHOP = """
x-shared: &shared
  DATABASE_URL: ${DATABASE_URL:-postgres://shop:shop@db:5432/shop}
  REDIS_HOST: redis
services:
  api:
    build: { context: ./apps/api, dockerfile: Dockerfile.prod }
    image: shop/api:${TAG}
    ports: ["127.0.0.1:8080:3000/tcp"]
    environment:
      <<: *shared
      POSTGRES_USER: mail
    env_file: .env
    depends_on:
      migrate: { condition: service_completed_successfully }
  worker:
    build: ./apps/worker
    environment: [REDIS_URL=redis://redis:6379, SECRET]
    deploy: { replicas: 2 }
  migrate: { image: "shop/api:1", environment: { DATABASE_URL: "postgres://db/shop" } }
  proxy: { image: "nginx:1.29", depends_on: [api] }
  mail: { image: "axllent/mailpit" }
  db: { image: "docker.io/library/postgres:17-alpine" }
  redis: { image: "redis:8" }
  db-backup: { image: "postgres:17", environment: { PGHOST: db } }
"""
"""A shop with each way to say who needs whom."""


def read(texts):
    """
    Read the one platform of some files.

    Parameters
    ----------
    texts : dict of str to str or str
        The files by path, or what ``docker-compose.yml`` holds.

    Returns
    -------
    platform : find.Platform
        All of it.
    parts : dict of str to parts.Part
        By name.
    wires : set of str
        Each as ``start how end``.
    """
    (one,) = platforms({"docker-compose.yml": texts} if isinstance(texts, str) else texts)
    names = {part.address: part.name for part in one.parts}
    return one, {part.name: part for part in one.parts}, {f"{names[wire.start]} {wire.how} {names[wire.end]}" for wire in one.wires}


def test_a_shop():
    """An image that many use says what it is. The rest is the app's own. What has to end first is a job."""
    _, parts, wires = read(SHOP)
    assert {name: part.sort for name, part in parts.items()} == {
        "api": "service", "worker": "service", "migrate": "job", "proxy": "way in", "mail": "email", "db": "database",
        "redis": "cache", "db-backup": "job",
    }  # fmt: skip
    assert wires == {
        "api uses db",
        "api uses redis",
        "worker uses redis",
        "migrate uses db",
        "proxy sends api",
        "db-backup uses db",
    }


def test_what_a_service_runs():
    """Its image, the port inside it, its Dockerfile and its settings, also when some are in a file that stays closed."""
    _, parts, _ = read(SHOP)
    (api,), (worker,) = parts["api"].containers, parts["worker"].containers
    assert (say(api.image), api.ports, api.built, api.whole) == ("shop/api:…", (3000,), "apps/api/Dockerfile.prod", False)
    assert {one.name: say(one.value) for one in worker.settings} == {"REDIS_URL": "redis://redis:6379", "SECRET": ""}
    assert worker.built == "apps/worker/Dockerfile" and worker.whole
    assert [(fact.about, fact.says) for fact in parts["worker"].facts] == [("Copies", "2")]
    assert [(fact.about, fact.says, fact.line) for fact in parts["db"].facts] == [("Version", "17-alpine", 23)]


@pytest.mark.parametrize("base", ["docker-compose.yml", "compose.yaml"])
def test_an_override_changes_the_file_beside_it(base):
    """
    What it says is laid over the first file, and isn't a platform of its own.

    Parameters
    ----------
    base : str
        The name of the first file.
    """
    texts = {
        base: "services:\n  api:\n    image: a\n  other:\n    image: b",
        "compose.override.yaml": "services:\n  api:\n    environment: [B=http://other]",
    }
    one, parts, wires = read(texts)
    assert one.folder == base and wires == {"api uses other"} and say(parts["api"].containers[0].image) == "a"


def test_included_and_extended_files():
    """What another file starts is there too, with the lines and folders of that file. One that includes itself ends."""
    texts = {
        "all/compose.yml": "include: [../api/compose.yml, compose.yml]\nservices:\n  web:\n    ports: ['80']\n    extends: { file: ../api/compose.yml, service: api }",
        "api/compose.yml": "services:\n  api:\n    build: .",
    }
    one, parts, _ = read(texts)
    assert one.folder == "all/compose.yml" and one.also == ("api/compose.yml",)
    assert (
        parts["api"].file == "api/compose.yml" and [part.containers[0].built for part in parts.values()] == ["api/Dockerfile"] * 2
    )


def test_files_that_only_say_how_to_build():
    """A second file for the same services isn't another platform. Where it builds them is kept."""
    texts = {
        "docker-compose.yml": "services:\n  api: { image: shop/api }\n  db: { image: postgres }",
        "docker-compose.build.yml": "services:\n  api: { build: . }",
        "docker-compose.dev.yml": "services:\n  db: { image: postgres }",
    }
    one, parts, _ = read(texts)
    assert one.folder == "docker-compose.yml" and parts["api"].containers[0].built == "Dockerfile"


def test_files_that_start_nothing():
    """Broken files, templates and files with only a database give no platform."""
    texts = {
        "a/compose.yml": "services: [",
        "b/compose.yml": "a: {{ x }}",
        "c/compose.yml": "services:\n  db: { image: postgres }",
        "d/compose.yml": "- a",
    }
    assert platforms(texts) == []
