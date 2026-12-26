"""Tests for `whorl_core.platform.kubernetes`: Kubernetes from YAML and from Terraform, and Cloud Run from YAML."""

from whorl_core.platform.find import platforms
from whorl_core.platform.facts import say

API = """
apiVersion: apps/v1
kind: Deployment
metadata: { name: api }
spec:
  replicas: 3
  template:
    metadata: { labels: { app: api, tier: web } }
    spec:
      containers:
        - name: api
          image: shop/api:1
          ports: [{ containerPort: 3000 }]
          envFrom: [{ configMapRef: { name: settings } }]
          env:
            - { name: CACHE, value: "redis://cache.shop.svc.cluster.local:6379" }
            - { name: KEY, valueFrom: { secretKeyRef: { name: keys, key: key } } }
---
apiVersion: v1
kind: Service
metadata: { name: api-http }
spec: { selector: { app: api } }
---
apiVersion: v1
kind: ConfigMap
metadata: { name: settings }
data: { DB_HOST: db }
"""

REST = """
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: front
  annotations: { nginx.ingress.kubernetes.io/proxy-read-timeout: "30" }
spec: { rules: [{ http: { paths: [{ backend: { service: { name: api-http } } }] } }] }
---
apiVersion: apps/v1
kind: Deployment
metadata: { name: cache }
spec: { template: { metadata: { labels: { app: cache } }, spec: { containers: [{ image: "redis:8" }] } } }
---
apiVersion: v1
kind: Service
metadata: { name: cache }
spec: { selector: { app: cache } }
---
apiVersion: apps/v1
kind: StatefulSet
metadata: { name: db }
spec: { template: { metadata: { labels: { app: db } }, spec: { containers: [{ image: "postgres:17" }] } } }
---
apiVersion: v1
kind: Service
metadata: { name: db }
spec: { selector: { app: db } }
---
apiVersion: batch/v1
kind: CronJob
metadata: { name: clean }
spec: { schedule: "0 3 * * *", jobTemplate: { spec: { template: { spec: { containers: [{ image: "shop/api:1" }] } } } } }
---
apiVersion: v1
kind: Secret
metadata: { name: keys }
stringData: { key: very-secret }
"""


def drawn(platform):
    """
    Name the parts and wires of a platform.

    Parameters
    ----------
    platform : find.Platform
        The platform.

    Returns
    -------
    parts : dict of str to str
        The sort of each part, by name.
    wires : set of str
        Each as ``start how end``.
    """
    names = {part.address: part.name for part in platform.parts}
    wires = {f"{names[wire.start]} {wire.how} {names[wire.end]}" for wire in platform.wires}
    return {part.name: part.sort for part in platform.parts}, wires


def test_objects_in_several_files_are_one_platform():
    """Files below one folder belong together. A change for one environment is no part of its own."""
    texts = {
        "k8s/api/api.yaml": API,
        "k8s/rest.yaml": REST,
        "k8s/overlays/prod/api.yaml": "apiVersion: apps/v1\nkind: Deployment\nmetadata: { name: api }\nspec: { replicas: 9 }",
    }
    (one,) = platforms(texts)
    parts, wires = drawn(one)
    assert (one.folder, one.by) == ("k8s", "Kubernetes")
    assert parts == {"api": "service", "front": "way in", "cache": "cache", "db": "database", "clean": "job"}
    assert wires == {"front sends api", "api uses cache", "api uses db"}


def test_what_a_deployment_is_told():
    """Settings from a ConfigMap count. Of a secret there is the name, and never what it says."""
    (one,) = platforms({"k8s/api.yaml": API, "k8s/rest.yaml": REST})
    parts = {part.name: part for part in one.parts}
    (api,) = parts["api"].containers
    assert [(each.name, say(each.value), each.secret) for each in api.settings][::2] == [
        ("DB_HOST", "db", False),
        ("KEY", "", True),
    ]
    assert api.ports == (3000,) and api.whole
    assert [(fact.about, fact.says) for name in ("api", "front", "clean") for fact in parts[name].facts] == [
        ("Copies", "3"), ("Gives up after", "30"), ("When", "0 3 * * *"),
    ]  # fmt: skip
    assert "very-secret" not in repr(one)


def test_cloud_run():
    """A service of Cloud Run is written in the same way, and isn't a Service of Kubernetes."""
    code = """
apiVersion: serving.knative.dev/v1
kind: Service
metadata: { name: api }
spec:
  template:
    metadata: { annotations: { autoscaling.knative.dev/minScale: "1" } }
    spec:
      timeoutSeconds: 60
      containers: [{ image: "europe-docker.pkg.dev/shop/api", ports: [{ containerPort: 8080 }] }]
"""
    (one,) = platforms({"apps/api/service.yaml": code})
    (part,) = one.parts
    assert (one.by, part.sort, part.about, part.name) == ("Cloud Run", "service", "Cloud Run", "api")
    assert [(fact.about, fact.says, fact.line) for fact in part.facts] == [
        ("Gives up after", "60", 9),
        ("At least", "1", 7),
        ("Between requests", "no CPU, the default", 2),
    ]


def test_kubernetes_made_by_terraform():
    """The same objects as Terraform writes them, joined by labels too."""
    code = """
      resource "kubernetes_deployment" "api" {
        metadata { name = "api" }
        spec {
          template {
            metadata { labels = { app = "api" } }
            spec {
              container {
                image = "shop/api:1"
                port { container_port = 3000 }
                env {
                  name  = "REDIS_URL"
                  value = "redis://${kubernetes_service.cache.metadata.0.name}:6379"
                }
              }
            }
          }
        }
      }
      resource "kubernetes_deployment" "cache" {
        metadata { name = "cache" }
        spec {
          template {
            metadata { labels = { app = "cache" } }
            spec { container { image = "redis:8" } }
          }
        }
      }
      resource "kubernetes_service" "cache" {
        metadata { name = "cache" }
        spec { selector = { app = "cache" } }
      }
    """
    (one,) = platforms({"main.tf": code})
    assert drawn(one) == ({"api": "service", "cache": "cache"}, {"api uses cache"})
    assert one.parts[0].containers[0].ports == (3000,)


def test_templates_and_other_files_are_passed_over():
    """A chart's templates can't be read as they are, and other YAML says nothing of what runs."""
    texts = {
        "chart/templates/deployment.yaml": API,
        "k8s/broken.yaml": "apiVersion: v1\nkind: {{ .Values.kind }}\n",
        "deploy/x.yaml": "a: 1",
        "deploy/y.yaml": "apiVersion: v1\nkind: Deployment\nmetadata: { name: a }",
    }
    assert platforms(texts) == []
