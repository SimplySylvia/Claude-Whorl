"""Find who asks whom by the addresses in the settings of each, where every part has a name in a network of their own."""

import re

from .parts import Wire
from .values import Text, Unknown

ADDRESS = re.compile(r"(?:^|//|@|,)([a-z0-9][a-z0-9-_]*)(?:\.[\w.-]+)?(?=[:/,?]|$)", re.IGNORECASE)
"""A host in an address, or in a list of them."""

NAMES_ONE = re.compile(r"HOST|URL|URI|ADDR|ENDPOINT|SERVER|BROKER|NODE|SERVICE|DSN|ORIGIN", re.IGNORECASE)
"""How a setting is called that holds the name of a host alone."""


def asked_by(settings, hosts):
    """
    List whom the settings of a part lead to.

    Parameters
    ----------
    settings : list of containers.Setting
        What the part is told.
    hosts : dict of str to list of str
        The addresses of the parts that answer to each name.

    Returns
    -------
    set of str
        The addresses of those that an address in a setting names.
    """
    found = set()
    for setting in settings:
        for text in _texts(setting.value):
            for host in ADDRESS.findall(text):
                if host in hosts and (host != text or NAMES_ONE.search(setting.name)):
                    found.update(hosts[host])
    return found


def _texts(value):
    """
    List the texts that a value is or may be.

    Parameters
    ----------
    value : object
        The value.

    Returns
    -------
    list of str
        One for most. A part that isn't known is a mark that no host has in its name.
    """
    if isinstance(value, Unknown):
        return [text for option in value.options for text in _texts(option)]
    if isinstance(value, Text):
        return ["".join(part if isinstance(part, str) else "…" for part in value.parts)]
    return [value] if isinstance(value, str) else []


def wires_from(asks, sends=()):
    """
    Make the wires.

    Parameters
    ----------
    asks : dict of str to set of str
        Whom each part asks.
    sends : collections.abc.Container of str, optional
        The parts that pass traffic on, such as a proxy.

    Returns
    -------
    list of parts.Wire
        Sorted. None leads from a part to itself.
    """
    return sorted(
        Wire(start, end, "sends" if start in sends else "uses") for start, ends in asks.items() for end in ends if start != end
    )
