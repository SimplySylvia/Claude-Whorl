"""The types of Google Cloud resources that Whorl draws, and those that join them."""

from .sorts import Cloud, Sort

RUN = (("At least", "template.0.scaling.0.min_instance_count"), ("At most", "template.0.scaling.0.max_instance_count"),
       ("Gives up after", "template.0.timeout"), ("Who can reach it", "ingress"))  # fmt: skip
"""What is told about a Cloud Run service."""

FUNCTION = (("Runs", "build_config.0.runtime"), ("Starts at", "build_config.0.entry_point"),
            ("Gives up after", "service_config.0.timeout_seconds"),
            ("Memory", "service_config.0.available_memory"))  # fmt: skip
"""What is told about a function."""

TYPES = {
    "google_cloud_run_v2_service": Sort("service", "Cloud Run", RUN),
    "google_cloud_run_service": Sort("service", "Cloud Run", (("Gives up after", "template.0.spec.0.timeout_seconds"),)),
    "google_cloud_run_v2_job": Sort("job", "Cloud Run job", (("Gives up after", "template.0.template.0.timeout"),)),
    "google_cloudfunctions2_function": Sort("function", "Cloud Functions", FUNCTION),
    "google_cloudfunctions_function": Sort(
        "function", "Cloud Functions",
        (("Runs", "runtime"), ("Starts at", "entry_point"), ("Gives up after", "timeout"), ("Memory", "available_memory_mb")),
    ),
    "google_app_engine_standard_app_version": Sort("service", "App Engine", (("Runs", "runtime"),), ("service",)),
    "google_app_engine_flexible_app_version": Sort("service", "App Engine", (("Runs", "runtime"),), ("service",)),
    "google_compute_instance": Sort("machine", "Compute Engine", (("Size", "machine_type"),)),
    "google_compute_instance_group_manager": Sort("machine", "Machine group", (("Copies", "target_size"),)),
    "google_compute_region_instance_group_manager": Sort("machine", "Machine group", (("Copies", "target_size"),)),
    "google_container_cluster": Sort("cluster", "GKE", (("Autopilot", "enable_autopilot"),)),
    "google_firebase_hosting_site": Sort("site", "Firebase Hosting", (), ("site_id",)),
    "google_firebase_app_hosting_backend": Sort("site", "Firebase App Hosting", (), ("backend_id",)),
    "google_compute_global_forwarding_rule": Sort("way in", "Load balancer", (("Listens on", "port_range"),)),
    "google_compute_forwarding_rule": Sort("way in", "Load balancer", (("Listens on", "port_range"),)),
    "google_api_gateway_gateway": Sort("way in", "API Gateway", (), ("gateway_id",)),
    "google_compute_router_nat": Sort("way out", "Cloud NAT"),
    "google_sql_database_instance": Sort(
        "database", "Cloud SQL",
        (("Engine", "database_version"), ("Size", "settings.0.tier"), ("Runs in", "settings.0.availability_type")),
    ),
    "google_alloydb_cluster": Sort("database", "AlloyDB", (), ("cluster_id",)),
    "google_spanner_instance": Sort("database", "Spanner"),
    "google_firestore_database": Sort("database", "Firestore", (("Kind", "type"),)),
    "google_bigtable_instance": Sort("database", "Bigtable"),
    "google_bigquery_dataset": Sort("analytics", "BigQuery", (), ("dataset_id",)),
    "google_redis_instance": Sort(
        "cache", "Memorystore", (("Version", "redis_version"), ("Size in GB", "memory_size_gb"), ("Tier", "tier")),
    ),
    "google_redis_cluster": Sort("cache", "Memorystore", (("Shards", "shard_count"),)),
    "google_memorystore_instance": Sort("cache", "Memorystore", (("Shards", "shard_count"),), ("instance_id",)),
    "google_memcache_instance": Sort("cache", "Memorystore"),
    "google_storage_bucket": Sort("bucket", "Cloud Storage"),
    "google_filestore_instance": Sort("disk", "Filestore"),
    "google_pubsub_topic": Sort("topic", "Pub/Sub"),
    "google_cloud_tasks_queue": Sort("queue", "Cloud Tasks"),
    "google_workflows_workflow": Sort("workflow", "Workflows"),
    "google_cloud_scheduler_job": Sort("schedule", "Cloud Scheduler", (("When", "schedule"), ("Time zone", "time_zone"))),
    "google_secret_manager_secret": Sort("secret", "Secret Manager", (), ("secret_id",)),
    "google_identity_platform_config": Sort("sign-in", "Identity Platform"),
}  # fmt: skip
"""Each type that has a box."""

TURNED = {
    "google_pubsub_subscription": "topic", "google_secret_manager_secret_version": "secret",
    "google_eventarc_trigger": "matching_criteria",
    "google_api_gateway_api_config": "",
}  # fmt: skip
"""The types that name what comes before them, and the setting that does."""

ASIDE = (
    "google_compute_network", "google_compute_subnetwork", "google_compute_firewall", "google_compute_global_address",
    "google_compute_address",
    "google_compute_router", "google_project", "google_service_networking", "google_vpc_access", "google_artifact_registry",
    "google_container_registry",
    "google_kms", "google_dns", "google_compute_managed_ssl", "google_compute_ssl", "google_compute_security_policy",
    "google_logging", "google_monitoring",
    "google_cloudbuild", "google_compute_zones", "google_client",
)  # fmt: skip
"""How the types begin that no wire goes through. A network endpoint group is told apart in `google.LEADS`."""

GOOGLE = Cloud("Google Cloud", TYPES, TURNED, ASIDE, {})
"""All of it."""

LEADS = ("google_compute_network_endpoint", "google_compute_region_network_endpoint", "google_compute_router_nat")
"""Types that begin like one that is left aside, and aren't."""
