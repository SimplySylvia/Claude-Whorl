"""Tests for `whorl_core.platform.idle`: which parts stand still between requests."""

import pytest

from whorl_core.platform.find import platforms

BY_ITSELF = "no CPU, the default"


def between(texts):
    """
    Read what the one part of some files does between requests.

    Parameters
    ----------
    texts : dict of str to str
        The files, by path.

    Returns
    -------
    str
        As the box says it, with the line. Empty when nothing is said.
    """
    (one,) = platforms(texts)
    [part] = one.parts
    return "".join(f"{fact.says} :{fact.line}" for fact in part.facts if fact.about == "Between requests")


@pytest.mark.parametrize(("inside", "says"), [
    ("", f"{BY_ITSELF} :1"),
    ("resources {\n cpu_idle = true\n }", "no CPU :5"),
    ("resources {\n cpu_idle = false\n }", ""),
    ('resources {\n limits = { cpu = "1" }\n }', ""),
    ("resources {\n cpu_idle = var.unknown\n }", ""),
])  # fmt: skip
def test_cloud_run(inside, says):
    """With ``resources`` that say nothing about it, Terraform keeps the CPU on."""
    box = f'containers {{ image = "shop/api"\n {inside}\n }}'
    assert between({"main.tf": f'resource "google_cloud_run_v2_service" "api" {{\n template {{\n {box}\n }}\n}}\n'}) == says


@pytest.mark.parametrize(("notes", "says"), [
    ("{}", f"{BY_ITSELF} :1"),
    ('{ "run.googleapis.com/cpu-throttling" = "false" }', ""),
    ('{ "run.googleapis.com/cpu-throttling" = true }', "no CPU :3"),
    ("var.unknown", ""),
])  # fmt: skip
def test_the_older_type_of_cloud_run(notes, says):
    inside = f'metadata {{\n annotations = {notes}\n }}\n spec {{\n containers {{\n image = "shop/api"\n }}\n }}'
    assert between({"main.tf": f'resource "google_cloud_run_service" "api" {{\n template {{ {inside} }}\n}}\n'}) == says


@pytest.mark.parametrize(("note", "says"), [
    ("autoscaling.knative.dev/minScale: '1'", f"{BY_ITSELF} :1"),
    ("run.googleapis.com/cpu-throttling: 'false'", ""),
])  # fmt: skip
def test_cloud_run_from_yaml(note, says):
    said = f"apiVersion: serving.knative.dev/v1\nkind: Service\nmetadata: {{ name: api }}\nspec:\n  template:\n    metadata:\n      annotations:\n        {note}\n    spec: {{ containers: [{{ image: shop/api }}] }}\n"
    assert between({"service.yaml": said}) == says


def test_lambda_always_stands_still():
    code = 'resource "aws_lambda_function" "api" {\n handler = "index.handler"\n}\n'
    assert between({"main.tf": code}) == "no CPU :1"
