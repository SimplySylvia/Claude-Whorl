"""The types of Kubernetes objects that Terraform can make, and Helm charts."""

from .sorts import Cloud, Sort

NAMED = ("metadata.0.name", "metadata.0.generate_name")
"""Where Terraform keeps the name of an object."""

KUBERNETES = Cloud(
    "Kubernetes",
    {
        **{
            f"kubernetes_{name}{version}": Sort(sort, about, facts, NAMED)
            for version in ("", "_v1")
            for name, sort, about, facts in (
                ("deployment", "service", "Deployment", (("Copies", "spec.0.replicas"),)),
                ("stateful_set", "service", "StatefulSet", (("Copies", "spec.0.replicas"),)),
                ("daemonset", "service", "One on each machine", ()),
                ("daemon_set", "service", "One on each machine", ()),
                ("job", "job", "Job", ()),
                ("cron_job", "job", "CronJob", (("When", "spec.0.schedule"),)),
                ("ingress", "way in", "Ingress", ()),
            )
        },
        "helm_release": Sort("module", "Helm chart", (("Chart", "chart"), ("Version", "version"))),
    },
    {},
    ("kubernetes_namespace", "kubernetes_persistent", "kubernetes_storage", "kubernetes_role",
     "kubernetes_cluster_role", "kubernetes_service_account"),
    {},
)  # fmt: skip
"""All of it."""
