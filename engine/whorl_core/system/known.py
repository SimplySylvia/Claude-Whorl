"""What packages stand for: the databases, queues and outside services an app reaches through them."""

import re
from typing import NamedTuple


class Service(NamedTuple):
    """
    Something outside the app's own code.

    Attributes
    ----------
    name : str
        Its name, as people know it.
    kind : str
        ``db`` for what keeps data, ``queue`` for what hands out work, ``external`` for a service of somebody else.
    about : str
        What it is, in a few words.
    icon : str
        Its pictogram in the viewer.
    """

    name: str
    kind: str
    about: str
    icon: str


def _all(kind, about, icon, **packages):
    """
    Describe services of one sort.

    Parameters
    ----------
    kind, about, icon : str
        As `Service` has them.
    **packages : str
        The packages that lead to each, as a pattern, by its name with ``_`` for a space.

    Returns
    -------
    list of tuple of (re.Pattern, Service)
        One for each. A pattern also fits what is inside a package, such as ``ioredis/built`` and ``redis.asyncio``.
    """
    return [
        (re.compile(f"(?:{pattern})(?:[/.].*)?"), Service(name.replace("_", " "), kind, about, icon))
        for name, pattern in packages.items()
    ]


SERVICES = [
    *_all(
        "db", "database", "db",
        PostgreSQL=r"pg|pg-promise|postgres|@prisma/adapter-pg|@neondatabase/serverless|@vercel/postgres|@mastra/pg|psycopg2?|"
        r"psycopg_pool|asyncpg",
        MySQL=r"mysql2?|@planetscale/database|@prisma/adapter-planetscale|MySQLdb|pymysql|aiomysql",
        SQLite=r"better-sqlite3|sqlite3|@libsql/client",
        MongoDB=r"mongodb|mongoose|@nestjs/mongoose|pymongo|motor|mongoengine|beanie",
        ClickHouse=r"@clickhouse/client(-web)?|clickhouse_(connect|driver)",
        DynamoDB=r"@aws-sdk/(client|lib)-dynamodb",
        Supabase=r"@supabase/(supabase-js|ssr)|supabase",
        Firebase=r"firebase|firebase-admin|@firebase/.*|firebase_admin",
    ),
    *_all("db", "key-value store", "bolt",
        Redis=r"ioredis|redis|@upstash/redis|@keyv/redis|@upstash/ratelimit|@vercel/kv|aioredis|django_redis"),
    *_all(
        "db", "search", "db",
        Elasticsearch=r"@elastic/elasticsearch|elasticsearch", Meilisearch=r"meilisearch", Algolia=r"algoliasearch", Typesense=r"typesense",
        Pinecone=r"@pinecone-database/pinecone|pinecone", Qdrant=r"@qdrant/js-client-rest|qdrant_client",
    ),
    *_all("db", "analytics data", "db", Tinybird=r"@chronark/zod-bird|@tinybirdco/.*"),
    *_all(
        "queue", "job queue", "queue",
        BullMQ=r"bullmq|@nestjs/bullmq", Bull=r"bull|@nestjs/bull", Inngest=r"inngest", Trigger_dev=r"@trigger\.dev/sdk",
        QStash=r"@upstash/qstash", SQS=r"@aws-sdk/client-sqs", Restate=r"@restatedev/.*", Temporal=r"@temporalio/.*|nestjs-temporal-core",
        Celery=r"celery", Dramatiq=r"dramatiq", RQ=r"rq", pg_boss=r"pg-boss", Graphile_Worker=r"graphile-worker",
    ),
    *_all("queue", "message broker", "queue", Kafka=r"kafkajs|@confluentinc/.*|kafka|confluent_kafka|aiokafka",
        RabbitMQ=r"amqplib|amqp-connection-manager|pika|aio_pika", NATS=r"nats"),
    *_all("queue", "messages by topic", "bell", SNS=r"@aws-sdk/client-sns", EventBridge=r"@aws-sdk/client-eventbridge"),
    *_all(
        "external", "file storage", "bucket",
        S3=r"@aws-sdk/(client-s3|lib-storage|s3-request-presigner|s3-presigned-post)|minio",
        Azure_Blob_Storage=r"@azure/storage-blob", Google_Cloud_Storage=r"@google-cloud/storage|google\.cloud\.storage",
        Vercel_Blob=r"@vercel/blob",
        UploadThing=r"uploadthing", Cloudinary=r"cloudinary",
    ),
    *_all("external", "payments", "card", Stripe=r"stripe|@stripe/.*", Paddle=r"@paddle/.*", Lemon_Squeezy=r"@lemonsqueezy/.*",
        PayPal=r"@paypal/.*"),
    *_all(
        "external", "email", "mail",
        Resend=r"resend|@documenso/nodemailer-resend", SendGrid=r"@sendgrid/(mail|client)|sendgrid", Amazon_SES=r"@aws-sdk/client-ses(v2)?",
        Postmark=r"postmark|postmarker", Mailgun=r"mailgun\.js", Plunk=r"@plunk/node",
        Mail_server=r"nodemailer|@nestjs-modules/mailer|smtplib|aiosmtplib|django\.core\.mail|fastapi_mail|flask_mail|emails",
    ),
    *_all(
        "external", "messages to people", "bell",
        Twilio=r"twilio", Slack=r"@slack/.*|slack_(sdk|bolt)", Firebase_Messaging=r"firebase-admin/messaging",
        Discord=r"discord\.js|@discordjs/.*",
        Expo_Push=r"expo-server-sdk", Novu=r"@novu/(node|api|framework)",
    ),
    *_all(
        "external", "AI models", "box",
        OpenAI=r"openai|@ai-sdk/openai|@langchain/openai|langchain_openai",
        Anthropic=r"@anthropic-ai/.*|@ai-sdk/anthropic|@langchain/anthropic|anthropic|langchain_anthropic",
        Google_AI=r"@google/(genai|generative-ai)|@ai-sdk/google|@langchain/google-genai|google\.(genai|generativeai)",
        Vertex_AI=r"@ai-sdk/google-vertex|@langchain/google-vertexai",
        Amazon_Bedrock=r"@aws-sdk/client-bedrock-runtime|@ai-sdk/amazon-bedrock|@langchain/aws",
        Azure_OpenAI=r"@ai-sdk/azure", OpenRouter=r"@openrouter/.*", Ollama=r"ollama",
    ),
    *_all(
        "external", "sign-in", "key",
        Clerk=r"@clerk/.*", Auth0=r"auth0|@auth0/.*", WorkOS=r"@workos-inc/.*", Kinde=r"@kinde-oss/.*",
    ),
    *_all(
        "external", "errors and usage", "gauge",
        Sentry=r"@sentry/.*|sentry_sdk", PostHog=r"posthog-(js|node)|posthog", Datadog=r"dd-trace|@datadog/.*|ddtrace|datadog",
        Axiom=r"@axiomhq/.*",
        Segment=r"@segment/.*", Mixpanel=r"mixpanel(-browser)?", LaunchDarkly=r"@launchdarkly/.*|launchdarkly-.*", New_Relic=r"newrelic",
    ),
    *_all(
        "external", "outside service", "ext",
        AWS=r"boto3|botocore|aioboto3|aiobotocore", AWS_Lambda=r"@aws-sdk/client-lambda",
        GitHub=r"@octokit/.*|octokit|github|githubkit", Google_APIs=r"googleapis", HubSpot=r"@hubspot/api-client",
        Vercel_Edge_Config=r"@vercel/edge-config", Sanity=r"@sanity/client|next-sanity", Contentful=r"contentful", Linear=r"@linear/sdk",
        Notion=r"@notionhq/client", Plain=r"@team-plain/typescript-sdk", Svix=r"svix", Pusher=r"pusher(-js)?",
        Firecrawl=r"@mendable/firecrawl-js",
    ),
]  # fmt: skip
"""Every service Whorl knows, with the packages that lead there. The first that fits counts."""

ORMS = re.compile(r"@prisma/client|\.prisma/client|typeorm|@nestjs/typeorm|sequelize|sequelize-typescript|knex|kysely|"
r"drizzle-orm(/.*)?|@mikro-orm/.*"
                  r"|(sqlalchemy|sqlmodel|django\.db|tortoise|peewee|flask_sqlalchemy)(\..*)?")
"""Packages that reach a database without saying which."""

ENGINES = {
    "postgresql": "PostgreSQL", "postgres": "PostgreSQL", "cockroachdb": "CockroachDB", "mysql": "MySQL", "sqlite": "SQLite",
    "mongodb": "MongoDB", "sqlserver": "SQL Server",
}  # fmt: skip
"""The databases that a Prisma schema names."""


def service_of(package):
    """
    Say what a package leads to.

    Parameters
    ----------
    package : str
        What is imported, such as ``@aws-sdk/client-s3``.

    Returns
    -------
    Service or None
        The service. None for a package that stays in the app, and for one that Whorl doesn't know.
    """
    return next((service for pattern, service in SERVICES if pattern.fullmatch(package)), None)


def database(name):
    """
    Describe a database.

    Parameters
    ----------
    name : str
        Its name, or nothing when the code doesn't say.

    Returns
    -------
    Service
        The service.
    """
    known = next((service for _, service in SERVICES if service.name == name), None)
    return known or Service(name or "Database", "db", "database", "db")
