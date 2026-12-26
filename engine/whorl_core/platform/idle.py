"""Tell what a part does between requests: some only have a CPU while they answer one."""

from .facts import Fact, get, line_at
from .values import Config, Unknown

ABOUT = "Between requests"
"""What the fact is about."""

STOPS = "no CPU"
"""What it says of a part that stands still."""

BY_ITSELF = "no CPU, the default"
"""The same when no file says it."""

RUN = "https://docs.cloud.google.com/run/docs/configuring/billing-settings"
"""Where Google Cloud writes down what Cloud Run does, and so does what is built on it."""

WRITTEN = {
    "Lambda": "https://docs.aws.amazon.com/lambda/latest/dg/lambda-runtime-environment.html",
    "Cloud Run": RUN,
}
"""Where each cloud writes that down, by what `parts.Part` calls the part."""

THROTTLED = "run.googleapis.com/cpu-throttling"
"""The note on a Cloud Run service that says it, in YAML and in Terraform's older type."""


def between_requests(type_, config):
    """
    Read what a part made with Terraform does between requests.

    Parameters
    ----------
    type_ : str
        The type of the resource.
    config : values.Config
        Its settings.

    Returns
    -------
    facts.Fact or None
        That it stands still, and where that is written. None when it runs on, and when that isn't known.
    """
    if type_ == "aws_lambda_function":
        return Fact(ABOUT, STOPS, *config.at)
    if type_ == "google_cloud_run_service":
        return by_note(config, "template.0.metadata.0.annotations")
    if type_ == "google_cloud_run_v2_service":
        return _by_resources(config)
    return None


def by_note(config, way):
    """
    Read it from the notes on a Cloud Run service.

    Parameters
    ----------
    config : values.Config
        The settings of the service.
    way : str
        The way to the notes.

    Returns
    -------
    facts.Fact or None
        As `between_requests` gives it.
    """
    notes = get(config, way)
    if isinstance(notes, Unknown) or isinstance(notes, dict) and any(isinstance(name, Unknown) for name in notes):
        return None
    if not isinstance(notes, dict) or THROTTLED not in notes:
        return Fact(ABOUT, BY_ITSELF, *config.at)
    at = notes.lines[THROTTLED] if isinstance(notes, Config) else line_at(config, way)
    return Fact(ABOUT, STOPS, *at) if str(notes[THROTTLED]).lower() == "true" else None


def _by_resources(config):
    """
    Read it from the newer type of Cloud Run service.

    Parameters
    ----------
    config : values.Config
        The settings of the service.

    Returns
    -------
    facts.Fact or None
        As `between_requests` gives it. A service with ``resources`` that don't say it runs on, as Terraform's documentation has it.
    """
    boxes = get(config, "template.0.containers")
    if not isinstance(boxes, list):
        return None
    for at, box in enumerate(boxes):
        asked = box.get("resources") if isinstance(box, dict) else Unknown()
        if asked:
            way = f"template.0.containers.{at}.resources.0.cpu_idle"
            return Fact(ABOUT, STOPS, *line_at(config, way)) if get(config, way) is True else None
    return Fact(ABOUT, BY_ITSELF, *config.at)
