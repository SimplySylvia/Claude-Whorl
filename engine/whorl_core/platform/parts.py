"""Turn what Terraform deploys into parts of a platform and the wires between them."""

import re
from typing import NamedTuple

from .aws import AWS
from .containers import containers_of
from .google import GOOGLE, LEADS
from .images import sort_of_image
from .objects import KUBERNETES
from .registry import sort_of_module
from .sorts import EDGES, RUNS, WORK, Sort
from .values import Config, Text, Unknown, known_words, refs, spell

CLOUDS = {"aws": AWS, "google": GOOGLE, "kubernetes": KUBERNETES, "helm": KUBERNETES}
"""What is known about each cloud, by how its types begin."""

COMMON = re.compile(r"this|main|default|self|service|app|server|primary|instance|cluster|bucket|db|database|\d+")
"""Names that say nothing about which one it is."""

PERMISSIONS = re.compile(r"aws_iam_|google_\w+_iam_|google_service_account")
"""Types that say who may do what."""

SENDS = (*WORK, *EDGES, "bucket")
"""Sorts that the platform hands something on from, by itself."""

NOTHING = Sort("helper")
"""What a type is that isn't in a table. A wire can pass it."""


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


class Part(NamedTuple):
    """
    Something that an app runs on, or uses.

    Attributes
    ----------
    address : str
        Its name in the files, in full.
    sort : str
        What it is, in the words of `sorts`.
    about : str
        What its cloud calls it.
    name : str
        Its own name.
    file : str
        The file that makes it.
    line : int
        The line.
    facts : tuple of Fact
        What is worth telling.
    containers : tuple of containers.Container
        What runs on it.
    network : str
        The part of the network it is in: ``public``, ``private`` or empty.
    made : bool
        Whether these files make it. False when they only look it up.
    copies : object
        For how many it stands: an int, or `values.Unknown`.
    config : values.Config
        All its settings.
    """

    address: str
    sort: str
    about: str
    name: str
    file: str
    line: int
    facts: tuple
    containers: tuple
    network: str
    made: bool
    copies: object
    config: Config


class Wire(NamedTuple):
    """
    A way from one part to another.

    Attributes
    ----------
    start : str
        The address of the one that asks or sends.
    end : str
        The address of the other.
    how : str
        ``sends`` for traffic and work that the platform hands on, ``uses`` when the first is told about the second, and ``may
        use`` when it only has the right to.
    """

    start: str
    end: str
    how: str


def read_parts(resources):
    """
    Find the parts among all resources, and the wires between them.

    Parameters
    ----------
    resources : list of modules.Resource
        Everything that is deployed.

    Returns
    -------
    parts : list of Part
        In the order of the files.
    wires : list of Wire
        Sorted.
    """
    resources = [one for one in resources if not (one.type == "aws_ecs_task_definition" and not one.made)]
    sorts = {one.address: _sort_of(one) for one in resources}
    leads = _leads(resources, sorts)
    in_service = {end for one in resources if one.type == "aws_ecs_service" for end, _ in leads.get(one.address, ())}
    for one in resources:
        if one.type == "aws_ecs_task_definition" and one.address in in_service:
            sorts[one.address] = NOTHING
    by_address = {one.address: one for one in resources}
    shown = {address: sort for address, sort in sorts.items() if sort.sort not in ("helper", "network", "")}
    parts = [_part(one, shown[one.address], leads, by_address) for one in resources if one.address in shown]
    return parts, _wires(shown, leads, by_address)


def _sort_of(resource):
    """
    Say what a resource is.

    Parameters
    ----------
    resource : modules.Resource
        The resource.

    Returns
    -------
    sorts.Sort
        From the tables. `NOTHING` for a type that isn't in one.
    """
    if resource.type == "module":
        return sort_of_module(resource.config.get("source"))
    cloud = CLOUDS.get(resource.type.partition("_")[0])
    if cloud is None:
        return NOTHING
    if resource.type in cloud.types:
        sort = cloud.types[resource.type]
        boxes = containers_of(resource.type, resource.config) if cloud is KUBERNETES and sort.sort == "service" else ()
        known = sort_of_image(say(boxes[0].image)) if boxes else None
        return known._replace(facts=sort.facts, name=sort.name) if known else sort
    return NOTHING if resource.type.startswith(LEADS) or not resource.type.startswith(cloud.aside) else Sort("")


def _leads(resources, sorts):
    """
    List where each resource leads.

    Parameters
    ----------
    resources : list of modules.Resource
        Everything that is deployed.
    sorts : dict of str to sorts.Sort
        What each is.

    Returns
    -------
    dict of str to list of tuple of (str, str)
        For each address, the addresses of those that traffic, work or a right goes on to, and the setting that says so.
    """
    copies, by_address, found = {}, {one.address: one for one in resources}, _chosen(resources)
    for one in resources:
        copies.setdefault(_plain(one.address), []).append(one.address)
    for one in resources:
        cloud = CLOUDS.get(one.type.partition("_")[0])
        turned = cloud.turned.get(one.type) if cloud else None
        skipped = cloud.skipped.get(one.type, ()) if cloud else ()
        member = "member" if "_iam_" in one.type and one.type.startswith("google_") else None
        for key, value in one.config.items():
            if key in skipped or not sorts[one.address].sort:
                continue
            for ref in sorted(refs(value)):
                for other in _named(ref.address, copies):
                    if other == one.address or not sorts[other].sort:
                        continue
                    secret = sorts[other].sort == "secret" or "_secret" in by_address[other].type
                    back = key in (turned, member) and (not secret or one.type.endswith("secret_version"))
                    found.setdefault(other if back else one.address, []).append((one.address if back else other, key))
                    if back and one.type.endswith("secret_version"):  # it stands for the secret, and holds what the secret says
                        found.setdefault(one.address, []).append((other, key))
    return found


def _chosen(resources):
    """
    List what each service of Kubernetes sends its traffic to, which it chooses by labels.

    Parameters
    ----------
    resources : list of modules.Resource
        Everything that is deployed.

    Returns
    -------
    dict of str to list of tuple of (str, str)
        In the form of `_leads`.
    """
    found = {}
    for one in resources:
        wanted = get(one.config, "spec.0.selector") if one.type.startswith("kubernetes_service") else None
        if isinstance(wanted, dict) and wanted:
            for other in resources:
                labels = get(other.config, "spec.0.template.0.metadata.0.labels")
                if isinstance(labels, dict) and all(labels.get(name) == value for name, value in wanted.items()):
                    found.setdefault(one.address, []).append((other.address, "selector"))
    return found


def _plain(address):
    """
    Take the last key off an address.

    Parameters
    ----------
    address : str
        The address.

    Returns
    -------
    str
        ``aws_sqs_queue.jobs`` for ``aws_sqs_queue.jobs["mail"]``.
    """
    return re.sub(r"\[[^\]]*\]$", "", address)


def _named(address, copies):
    """
    Find the resources that an address names.

    Parameters
    ----------
    address : str
        The address, from a `values.Ref`.
    copies : dict of str to list of str
        All addresses, by the same without its last key.

    Returns
    -------
    list of str
        One, or all copies when it doesn't say which.
    """
    alike = copies.get(_plain(address), [])
    return [address] if address in alike else alike


def _wires(shown, leads, by_address):
    """
    Follow what leads where, from each part to the next one that has a box.

    Parameters
    ----------
    shown : dict of str to sorts.Sort
        The parts.
    leads : dict of str to list of tuple of (str, str)
        Where each resource leads.
    by_address : dict of str to modules.Resource
        Everything that is deployed.

    Returns
    -------
    list of Wire
        Sorted. Between two parts there is one at most in each direction.
    """
    found, strength = {}, ("may use", "uses", "sends")
    for start, sort in shown.items():
        if sort.sort == "secret":  # what a password is for says nothing of who asks whom
            continue
        waiting, been = [(start, False)], set()
        while waiting:
            at, by_right = waiting.pop()
            for other, _ in leads.get(at, ()):
                right = by_right or bool(PERMISSIONS.match(by_address[other].type))
                if (other, right) in been or other == start:
                    continue
                been.add((other, right))
                if by_address[other].type == "google_pubsub_subscription" and sort.sort in RUNS:  # it fetches the work itself
                    found.update(
                        {(topic, start): "sends" for topic, ends in leads.items() if topic in shown and other in dict(ends)}
                    )
                if other not in shown or shown[other].sort == "secret":
                    waiting.append((other, right))
                if other in shown and shown[other].sort != "cluster":
                    how = "may use" if right else "sends" if sort.sort in SENDS else "uses"
                    found[start, other] = max(how, found.get((start, other), how), key=strength.index)
    return [Wire(*pair, how) for pair, how in sorted(found.items())]


def _part(resource, sort, leads, by_address):
    """
    Describe a part.

    Parameters
    ----------
    resource : modules.Resource
        What is deployed.
    sort : sorts.Sort
        What it is.
    leads : dict of str to list of tuple of (str, str)
        Where each resource leads.
    by_address : dict of str to modules.Resource
        Everything that is deployed.

    Returns
    -------
    Part
        The part.
    """
    config, facts = resource.config, []
    for about, way in sort.facts:
        said = say(get(config, way))
        if said:
            facts.append(Fact(about, said, *line_at(config, way)))
    behind = [
        by_address[other] for other, _ in leads.get(resource.address, ()) if by_address[other].type == "aws_ecs_task_definition"
    ]
    inside = behind[0].config if behind and resource.type == "aws_ecs_service" else config
    containers = containers_of(resource.type, inside) if sort.sort in RUNS or resource.type.startswith("kubernetes_") else ()
    network = _network(config)
    name = _name(resource, sort)
    return Part(
        resource.address,
        sort.sort,
        sort.about,
        name,
        *config.at,
        tuple(facts),
        containers,
        network,
        resource.made,
        resource.copies,
        config,
    )


def _name(resource, sort):
    """
    Name a part as a person would.

    Parameters
    ----------
    resource : modules.Resource
        What is deployed.
    sort : sorts.Sort
        What it is.

    Returns
    -------
    str
        What its settings call it, as far as that is known. Else its label in the files, or the module's when that says nothing.
    """
    for way in sort.name:
        if words := known_words(get(resource.config, way)):
            return words
    key = re.search(r'\["([^"]+)"\]$', resource.address)
    names = [key[1]] if key else [resource.label]
    names += [re.sub(r"\[.*", "", word) for word in reversed(resource.module.split(".")) if word and word != "module"]
    return next((name for name in names if not COMMON.fullmatch(name)), names[0])


def _network(config):
    """
    Tell in which part of the network something is.

    Parameters
    ----------
    config : values.Config
        Its settings.

    Returns
    -------
    str
        ``public`` or ``private``, by the names of its subnets. Empty when they don't say.
    """
    said = [
        config.get(key)
        for key in ("subnets", "subnet_ids", "subnet_id", "vpc_zone_identifier", "db_subnet_group_name", "subnet_group_name")
    ]
    said += [get(config, way) for way in ("network_configuration.0.subnets", "vpc_config.0.subnet_ids")]
    words = {
        word for value in said for ref in refs(value) for word in re.findall(r"public|private", f"{ref.address}.{ref.path}".lower())
    }
    return words.pop() if len(words) == 1 else ""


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
