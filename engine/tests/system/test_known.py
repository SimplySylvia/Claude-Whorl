"""Which service a package leads to."""

import pytest
from whorl_core.system.known import database, service_of
from whorl_core.system.uses import ways_to


@pytest.mark.parametrize(
    ("package", "name"),
    [
        ("ioredis", "Redis"), ("@aws-sdk/client-s3", "S3"), ("@prisma/adapter-pg", "PostgreSQL"), ("inngest/next", "Inngest"),
        ("@slack/web-api", "Slack"), ("@nestjs/bullmq", "BullMQ"), ("@nestjs/bull", "Bull"), ("firebase-admin/auth", "Firebase"),
    ],
)  # fmt: skip
def test_known(package, name):
    assert service_of(package).name == name


@pytest.mark.parametrize("package", ["react", "pgpass", "redis-errors", "lodash", "@acme/stripe"])
def test_unknown(package):
    assert service_of(package) is None


def test_a_database_without_a_name():
    assert (database("").name, database("SQL Server").kind, database("MySQL")) == ("Database", "db", service_of("mysql2"))


@pytest.mark.parametrize(
    ("package", "names", "answers", "ways"),
    [
        ("pg", {"query"}, False, ["reads"]), ("mongoose", {"find", "insertMany"}, False, ["writes"]), ("bullmq", {"add"}, False, ["emits"]),
        ("bullmq", {"add", "Worker"}, True, ["emits", "subscribes"]), ("bullmq", {"Worker"}, True, ["subscribes"]), ("stripe", {"create"}, False, ["http_call"]),
    ],
)  # fmt: skip
def test_ways(package, names, answers, ways):
    assert ways_to(service_of(package), names, answers) == ways
