"""What an image runs, when it is one that many apps use, such as a database."""

import re

from .sorts import Sort

KNOWN = [
    (r"([\w-]+-)?postgres(ql|-spilo|-ssl)?|spilo-\d+|postgis|pgvector|timescaledb(-ha)?|paradedb", "database", "PostgreSQL"),
    (r"mysql(-server)?|percona", "database", "MySQL"),
    (r"mariadb", "database", "MariaDB"),
    (r"mongo(db)?(-community-server)?", "database", "MongoDB"),
    (r"clickhouse(-server)?", "database", "ClickHouse"),
    (r"cockroach", "database", "CockroachDB"),
    (r"cassandra|scylla", "database", "Cassandra"),
    (r"neo4j", "database", "Neo4j"),
    (r"dynamodb-local", "database", "DynamoDB"),
    (r"mssql|azure-sql-edge|server", "database", "SQL Server"),
    (r"qdrant|weaviate|milvus|chroma", "database", "Vectors"),
    (r"redis(-stack(-server)?)?", "cache", "Redis"),
    (r"valkey(-server)?", "cache", "Valkey"),
    (r"keydb", "cache", "KeyDB"),
    (r"dragonfly(db)?", "cache", "Dragonfly"),
    (r"memcached", "cache", "Memcached"),
    (r"elasticsearch", "search", "Elasticsearch"),
    (r"opensearch", "search", "OpenSearch"),
    (r"meilisearch", "search", "Meilisearch"),
    (r"typesense", "search", "Typesense"),
    (r"minio|rustfs|fake-gcs-server|azurite", "bucket", "Files"),
    (r"localstack", "bucket", "AWS on your computer"),
    (r"rabbitmq", "queue", "RabbitMQ"),
    (r"(cp-)?kafka|redpanda", "queue", "Kafka"),
    (r"nats(-streaming)?", "queue", "NATS"),
    (r"elasticmq(-native)?", "queue", "SQS"),
    (r"(cp-)?zookeeper", "helper", "Zookeeper"),
    (r"nginx(-unprivileged)?|traefik|caddy|haproxy|envoy|kong", "way in", "Proxy"),
    (r"cloudflared", "way in", "Cloudflare Tunnel"),
    (r"mailhog|mailpit|inbucket|maildev", "email", "Mail"),
    (r"prometheus|grafana|jaeger|all-in-one|loki|tempo|opentelemetry-collector(-contrib)?|otel-lgtm|signoz", "analytics", "Monitoring"),
    (r"keycloak", "sign-in", "Keycloak"),
]  # fmt: skip
"""What each image is, by a pattern for its last word. ``server`` counts only for Microsoft's."""


def sort_of_image(image):
    """
    Say what an image is.

    Parameters
    ----------
    image : str
        Its name, such as ``docker.io/library/redis:7-alpine``.

    Returns
    -------
    sorts.Sort or None
        What it is. None for one that isn't known, which is most often the app's own.
    """
    path = image.partition("@")[0]
    name = path.rpartition("/")[2].partition(":")[0].lower()
    if not name or name == "server" and "mssql" not in path:
        return None
    return next((Sort(sort, about) for pattern, sort, about in KNOWN if re.fullmatch(pattern, name)), None)


def version_of(image):
    """
    Read the version of an image.

    Parameters
    ----------
    image : str
        Its name.

    Returns
    -------
    str
        What stands after the colon. Empty when nothing does.
    """
    return image.partition("@")[0].rpartition("/")[2].partition(":")[2]
