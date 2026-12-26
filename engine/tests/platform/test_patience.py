"""Tests for `whorl_core.platform.patience`: how long each part waits, and when nothing is said about it."""

import pytest

from whorl_core.platform.find import platforms
from whorl_core.platform.patience import patience


def waits(type_, inside):
    """
    Read how long a part waits.

    Parameters
    ----------
    type_ : str
        The type of the resource.
    inside : str
        Its settings.

    Returns
    -------
    tuple of (float, int, bool) or None
        The seconds, the line, and whether that is what the cloud does by itself.
    """
    app = 'resource "aws_lambda_function" "app" {}\n'
    (one,) = platforms({"main.tf": f'resource "{type_}" "it" {{\n{inside}\n}}\n{app}'})
    [part] = [part for part in one.parts if part.address.endswith(".it")]
    found = patience(part)
    return found and (found.seconds, found.line, bool(found.source))


@pytest.mark.parametrize(("type_", "inside", "says"), [
    ("aws_lambda_function", "", (3, 1, True)),
    ("aws_lambda_function", "timeout = 30", (30, 2, False)),
    ("aws_lambda_function", "timeout = var.unknown", None),
    ("aws_lb", "", (60, 1, True)),
    ("aws_lb", 'load_balancer_type = "network"', None),
    ("aws_apigatewayv2_api", 'protocol_type = "HTTP"', (30, 1, True)),
    ("aws_apigatewayv2_api", 'protocol_type = "WEBSOCKET"', None),
    ("google_cloud_run_v2_service", 'template {\ntimeout = "90s"\n}', (90, 3, False)),
    ("google_cloud_run_v2_service", "", (300, 1, True)),
    ("google_cloudfunctions_function", "", (60, 1, True)),
    ("aws_sqs_queue", "", None),
])  # fmt: skip
def test_how_long_a_part_waits(type_, inside, says):
    assert waits(type_, inside) == says


def test_cloud_run_from_yaml():
    said = (
        "apiVersion: serving.knative.dev/v1\nkind: Service\nmetadata: { name: api }\n"
        "spec:\n  template:\n    spec:\n      timeoutSeconds: 20\n      containers: [{ image: shop/api }]\n"
    )
    (one,) = platforms({"service.yaml": said})
    assert patience(one.parts[0])[:3] == (20, "service.yaml", 7)
