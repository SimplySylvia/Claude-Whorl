"""The types of AWS resources that Whorl draws, and those that join them."""

from .sorts import Cloud, Sort

DATABASE = (("Engine", "engine"), ("Version", "engine_version"), ("Size", "instance_class"), ("Copy in another zone", "multi_az"))
"""What is told about a database."""

CACHE = (("Engine", "engine"), ("Version", "engine_version"), ("Size", "node_type"), ("Settings", "parameter_group_name"))
"""What is told about a cache."""

TYPES = {
    "aws_ecs_service": Sort("service", "ECS service", (("Copies", "desired_count"), ("Runs on", "launch_type"))),
    "aws_ecs_task_definition": Sort("job", "ECS task", (), ("family",)),
    "aws_apprunner_service": Sort("service", "App Runner", (), ("service_name",)),
    "aws_elastic_beanstalk_environment": Sort("service", "Elastic Beanstalk", (("Runs", "solution_stack_name"),)),
    "aws_lightsail_container_service": Sort("service", "Lightsail", (("Size", "power"), ("Copies", "scale"))),
    "aws_lambda_function": Sort(
        "function", "Lambda",
        (("Runs", "runtime"), ("Starts at", "handler"), ("Gives up after", "timeout"), ("Memory", "memory_size")),
        ("function_name",),
    ),
    "aws_batch_job_definition": Sort("job", "Batch job"),
    "aws_instance": Sort("machine", "EC2", (("Size", "instance_type"),), ("tags.Name",)),
    "aws_autoscaling_group": Sort("machine", "EC2 group", (("At least", "min_size"), ("At most", "max_size"))),
    "aws_amplify_app": Sort("site", "Amplify"),
    "aws_eks_cluster": Sort("cluster", "EKS", (("Version", "version"),)),
    "aws_lb": Sort("way in", "Load balancer", (("Gives up after", "idle_timeout"), ("Inside only", "internal"))),
    "aws_alb": Sort("way in", "Load balancer", (("Gives up after", "idle_timeout"), ("Inside only", "internal"))),
    "aws_elb": Sort("way in", "Load balancer", (("Gives up after", "idle_timeout"),)),
    "aws_cloudfront_distribution": Sort("way in", "CloudFront", (), ("comment", "aliases.0")),
    "aws_api_gateway_rest_api": Sort("way in", "API Gateway"),
    "aws_apigatewayv2_api": Sort("way in", "API Gateway", (("Speaks", "protocol_type"),)),
    "aws_nat_gateway": Sort("way out", "NAT gateway", (), ("tags.Name",)),
    "aws_db_instance": Sort("database", "RDS", DATABASE, ("identifier", "db_name")),
    "aws_rds_cluster": Sort("database", "Aurora", DATABASE, ("cluster_identifier", "database_name")),
    "aws_docdb_cluster": Sort("database", "DocumentDB", (), ("cluster_identifier",)),
    "aws_neptune_cluster": Sort("database", "Neptune", (), ("cluster_identifier",)),
    "aws_redshift_cluster": Sort("database", "Redshift", (("Size", "node_type"),), ("cluster_identifier",)),
    "aws_dynamodb_table": Sort("database", "DynamoDB", (("Key", "hash_key"), ("Paid by", "billing_mode"))),
    "aws_elasticache_cluster": Sort("cache", "ElastiCache", CACHE, ("cluster_id",)),
    "aws_elasticache_replication_group": Sort("cache", "ElastiCache", CACHE, ("replication_group_id",)),
    "aws_elasticache_serverless_cache": Sort("cache", "ElastiCache", (("Engine", "engine"),)),
    "aws_memorydb_cluster": Sort("cache", "MemoryDB", CACHE),
    "aws_opensearch_domain": Sort("search", "OpenSearch", (("Version", "engine_version"),), ("domain_name",)),
    "aws_elasticsearch_domain": Sort("search", "Elasticsearch", (("Version", "elasticsearch_version"),), ("domain_name",)),
    "aws_s3_bucket": Sort("bucket", "S3", (), ("bucket", "bucket_prefix")),
    "aws_efs_file_system": Sort("disk", "EFS", (), ("tags.Name", "creation_token")),
    "aws_sqs_queue": Sort("queue", "SQS", (("Comes back after", "visibility_timeout_seconds"),)),
    "aws_mq_broker": Sort("queue", "Amazon MQ", (("Engine", "engine_type"), ("Version", "engine_version")), ("broker_name",)),
    "aws_msk_cluster": Sort("queue", "Managed Kafka", (("Version", "kafka_version"),), ("cluster_name",)),
    "aws_kinesis_stream": Sort("queue", "Kinesis"),
    "aws_batch_job_queue": Sort("queue", "Batch queue"),
    "aws_sns_topic": Sort("topic", "SNS"),
    "aws_cloudwatch_event_bus": Sort("topic", "EventBridge"),
    "aws_sfn_state_machine": Sort("workflow", "Step Functions"),
    "aws_cloudwatch_event_rule": Sort("schedule", "EventBridge", (("When", "schedule_expression"),)),
    "aws_scheduler_schedule": Sort("schedule", "Scheduler", (("When", "schedule_expression"),)),
    "aws_secretsmanager_secret": Sort("secret", "Secrets Manager"),
    "aws_ssm_parameter": Sort("secret", "Parameter Store"),
    "aws_cognito_user_pool": Sort("sign-in", "Cognito"),
    "aws_ses_domain_identity": Sort("email", "SES", (), ("domain",)),
    "aws_sesv2_email_identity": Sort("email", "SES", (), ("email_identity",)),
    "aws_kinesis_firehose_delivery_stream": Sort("queue", "Firehose"),
}  # fmt: skip
"""Each type that has a box."""

TURNED = {
    "aws_lb_listener": "load_balancer_arn", "aws_alb_listener": "load_balancer_arn", "aws_lb_listener_rule": "listener_arn",
    "aws_alb_listener_rule": "listener_arn", "aws_lb_target_group_attachment": "target_group_arn",
    "aws_ecs_service": "load_balancer",
    "aws_autoscaling_group": "target_group_arns", "aws_autoscaling_attachment": "lb_target_group_arn",
    "aws_lambda_event_source_mapping": "event_source_arn", "aws_sns_topic_subscription": "topic_arn",
    "aws_cloudwatch_event_target": "rule",
    "aws_cloudwatch_event_rule": "event_bus_name", "aws_apigatewayv2_route": "api_id", "aws_apigatewayv2_integration": "api_id",
    "aws_api_gateway_integration": "rest_api_id", "aws_s3_bucket_notification": "bucket", "aws_iam_role_policy": "role",
    "aws_iam_role_policy_attachment": "role", "aws_iam_policy_attachment": "roles",
    "aws_secretsmanager_secret_version": "secret_id",
    "aws_iam_instance_profile": "", "aws_apigatewayv2_vpc_link": "",
}  # fmt: skip
"""The types that name what comes before them, and the setting that does."""

ASIDE = (
    "aws_vpc", "aws_subnet", "aws_security_group", "aws_route", "aws_cloudwatch_log", "aws_cloudwatch_metric", "aws_kms",
    "aws_acm", "aws_ecr",
    "aws_eip", "aws_internet_gateway", "aws_region", "aws_caller", "aws_partition", "aws_availability", "aws_ecs_cluster",
    "aws_wafv2", "aws_ami",
    "aws_db_subnet", "aws_db_parameter", "aws_rds_cluster_parameter", "aws_elasticache_subnet", "aws_elasticache_parameter",
    "aws_key_pair",
    "aws_service_discovery", "aws_lambda_permission", "aws_network_acl", "aws_flow_log", "aws_appautoscaling",
)  # fmt: skip
"""How the types begin that no wire goes through."""

SKIPPED = {
    "aws_ecs_task_definition": ("execution_role_arn",), "aws_batch_job_definition": ("execution_role_arn",),
    "aws_iam_role": ("assume_role_policy",), "aws_ecs_service": ("cluster",), "aws_lb": ("access_logs",),
}  # fmt: skip
"""Settings that lead to what only the cloud itself needs."""

AWS = Cloud("AWS", TYPES, TURNED, ASIDE, SKIPPED)
"""All of it."""
