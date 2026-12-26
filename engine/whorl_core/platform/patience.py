"""Tell how long a part waits for an answer before it gives up, also when no file says it."""

import re
from typing import NamedTuple

from .facts import get, line_at

LAMBDA = "https://docs.aws.amazon.com/lambda/latest/dg/configuration-timeout.html"
BALANCER = "https://docs.aws.amazon.com/elasticloadbalancing/latest/application/edit-load-balancer-attributes.html"
GATEWAY = "https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-quotas.html"
RUN = "https://docs.cloud.google.com/run/docs/configuring/request-timeout"
FUNCTIONS = "https://docs.cloud.google.com/functions/1stgendocs/configuring/timeout"

LIMITS = {
    "aws_lambda_function": ("timeout", 3, LAMBDA),
    "aws_lb": ("idle_timeout", 60, BALANCER),
    "aws_alb": ("idle_timeout", 60, BALANCER),
    "aws_apigatewayv2_api": ("", 30, GATEWAY),
    "google_cloud_run_v2_service": ("template.0.timeout", 300, RUN),
    "google_cloud_run_service": ("template.0.spec.0.timeout_seconds", 300, RUN),
    "google_cloudfunctions_function": ("timeout", 60, FUNCTIONS),
    "Service": ("spec.template.spec.timeoutSeconds", 300, RUN),
}
"""For each type: the setting, the seconds when no file has it, and where the cloud writes that down. Without a setting it is fixed."""


class Patience(NamedTuple):
    """
    How long a part waits.

    Attributes
    ----------
    seconds : float
        The time.
    file : str
        The file that says it, or that makes the part.
    line : int
        The line.
    source : str
        Where the cloud writes down what it does by itself. Empty when the file says it.
    """

    seconds: float
    file: str
    line: int
    source: str


def patience(part):
    """
    Read how long a part waits for an answer.

    Parameters
    ----------
    part : parts.Part
        The part.

    Returns
    -------
    Patience or None
        None for a part of another type, and when a setting is there and what it says isn't known.
    """
    kind = part.address.rpartition(".")[0].rpartition(".")[2]
    if kind not in LIMITS or kind == "Service" and part.about != "Cloud Run":
        return None
    if part.about == "Load balancer" and part.config.get("load_balancer_type", "application") != "application":
        return None
    if part.about == "API Gateway" and part.config.get("protocol_type") != "HTTP":
        return None
    way, usual, source = LIMITS[kind]
    said = get(part.config, way) if way else None
    if said is None:
        return Patience(usual, *part.config.at, source)
    found = re.fullmatch(r"(\d+(?:\.\d+)?)s?", str(said)) if isinstance(said, (str, int, float)) else None
    return Patience(float(found[1]), *line_at(part.config, way), "") if found else None
