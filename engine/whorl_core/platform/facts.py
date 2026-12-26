"""What is told about a part, and how a value is found in settings, with its line, and put into words."""

from typing import NamedTuple

from .values import Config, Text, Unknown, spell


class Fact(NamedTuple):
    """
    Something worth telling about a part.

    Attributes
    ----------
    about : str
        What it is about, such as ``Size``.
    says : str
        What the files say.
    file : str
        The file where it is written.
    line : int
        The line.
    """

    about: str
    says: str
    file: str
    line: int


def get(config, way):
    """
    Take a value from settings.

    Parameters
    ----------
    config : values.Config
        The settings.
    way : str
        The way to it, such as ``template.0.timeout``.

    Returns
    -------
    object
        The value. None when it isn't there.
    """
    value = config
    for step in way.split("."):
        if isinstance(value, list):
            value = value[int(step)] if step.isdigit() and int(step) < len(value) else None
        elif isinstance(value, dict):
            value = value.get(step)
        else:
            return None
    return value


def line_at(config, way):
    """
    Find where a value is written.

    Parameters
    ----------
    config : values.Config
        The settings.
    way : str
        The way to it.

    Returns
    -------
    tuple of (str, int)
        The file and the line.
    """
    at, value = config.at, config
    for step in way.split("."):
        if isinstance(value, list):
            value = value[int(step)] if step.isdigit() and int(step) < len(value) else None
        elif isinstance(value, dict):
            at = value.lines.get(step, at) if isinstance(value, Config) else at
            value = value.get(step)
    return at


def say(value):
    """
    Write a value for a person.

    Parameters
    ----------
    value : object
        The value.

    Returns
    -------
    str
        The value with ``…`` for each part that isn't known. Empty when nothing of it is.
    """
    if isinstance(value, Unknown):
        said = [say(option) for option in value.options]
        return " or ".join(dict.fromkeys(one for one in said if one))
    if isinstance(value, Text):
        return "".join(part if isinstance(part, str) else "…" for part in value.parts)
    if isinstance(value, bool):
        return "yes" if value else "no"
    return spell(value) if isinstance(value, (str, int, float)) else ""
