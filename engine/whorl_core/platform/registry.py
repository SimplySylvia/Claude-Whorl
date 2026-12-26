"""What a module does whose files aren't in the repo, told by its address in a registry."""

import re

from .sorts import Sort

FUNCTION = (("Runs", "runtime"), ("Starts at", "handler"), ("Gives up after", "timeout"))
"""What is told about a function."""

ENGINE = (("Engine", "engine"), ("Version", "engine_version"))
"""What is told about a database."""

KNOWN = [
    (r"cloud-nat|\bnat\b", Sort("way out", "NAT gateway")),
    (r"\bvpc|network|subnet|security-group|firewall|\biam\b|kms|label|dns|route53|acm|ecr\b|artifact|project", Sort("network")),
    (r"service-accounts?|blueprints-addons|log-export", Sort("network")),
    (r"\balb\b|load-?balancer|\belb\b|\bnlb\b|lb-http", Sort("way in", "Load balancer")),
    (r"cloudfront|cdn", Sort("way in", "CloudFront")),
    (r"apigateway|api-gateway", Sort("way in", "API Gateway")),
    (r"dynamodb", Sort("database", "DynamoDB")),
    (r"aurora|\brds\b|\bdb\b|sql-db|cloud-sql|postgres|mysql", Sort("database", "Database", ENGINE)),
    (r"redis|elasticache|memorystore|valkey", Sort("cache", "Cache", (("Version", "engine_version"), ("Size", "instance_type")))),
    (r"opensearch|elasticsearch", Sort("search", "Search")),
    (r"s3-bucket|cloud-storage|\bgcs\b", Sort("bucket", "Bucket", (), ("bucket", "name"))),
    (r"\bsqs\b", Sort("queue", "SQS")),
    (r"\bsns\b|pubsub", Sort("topic", "Topic")),
    (r"lambda|cloud-functions", Sort("function", "Function", FUNCTION, ("function_name", "name"))),
    (r"ecs.*service", Sort("service", "ECS service", (("Copies", "desired_count"),))),
    (r"app-runner", Sort("service", "App Runner", (), ("service_name", "name"))),
    (r"cloud-run", Sort("service", "Cloud Run", (), ("service_name", "name"))),
    (r"\baks\b|\beks\b|kubernetes-engine|\bgke\b", Sort("cluster", "Kubernetes", (), ("cluster_name", "name"))),
    (r"\becs\b", Sort("network")),
    (r"ec2-instance", Sort("machine", "EC2", (("Size", "instance_type"),))),
]  # fmt: skip
"""What a module makes, by a pattern for its address. The first that fits counts."""

CLOSED = Sort("module", "Module", (("From", "source"),), ())
"""A module that isn't in the table."""


def sort_of_module(source):
    """
    Say what a module makes.

    Parameters
    ----------
    source : object
        Its address, such as ``terraform-aws-modules/alb/aws``.

    Returns
    -------
    sorts.Sort
        From the table. `CLOSED` for one that isn't in it.
    """
    said = source.lower() if isinstance(source, str) else ""
    words = said.replace("terraform-aws-modules", "").replace("terraform-google-modules", "").replace("terraform-google-", "")
    return next((sort for pattern, sort in KNOWN if re.search(pattern, words)), CLOSED)
