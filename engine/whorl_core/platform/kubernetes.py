"""Read what Kubernetes runs, from its YAML files, and Cloud Run from the same kind of file."""

import re

from .containers import Container, Setting
from .eviction import in_command
from .facts import Fact, get, line_at, say
from .hosts import asked_by, wires_from
from .idle import by_note
from .images import sort_of_image, version_of
from .parts import Part
from .sorts import RUNS, Sort
from .values import Config, Unknown
from .yaml_text import read_yaml

SCALE = (("Copies", "spec.replicas"),)
"""What is told about something that keeps running."""

RUN_SCALE = "spec.template.metadata.annotations"
"""Where Cloud Run keeps how far a service grows."""

KINDS = {
    "Deployment": Sort("service", "Deployment", SCALE), "StatefulSet": Sort("service", "StatefulSet", SCALE),
    "DaemonSet": Sort("service", "One on each machine"), "Pod": Sort("service", "Pod"), "Job": Sort("job", "Job"),
    "CronJob": Sort("job", "CronJob", (("When", "spec.schedule"),)),
    "Ingress": Sort("way in", "Ingress"), "HTTPRoute": Sort("way in", "Gateway"), "IngressRoute": Sort("way in", "Traefik"),
}  # fmt: skip
"""What each kind of object is that has a box."""

CLOUD_RUN = {
    "Service": Sort("service", "Cloud Run", (("Gives up after", "spec.template.spec.timeoutSeconds"),)),
    "Job": Sort("job", "Cloud Run job", (("Gives up after", "spec.template.spec.template.spec.timeoutSeconds"),)),
}
"""The same for Cloud Run."""

PODS = ("spec.template", "spec.jobTemplate.spec.template", "")
"""The ways to what is started. Empty for an object that is itself started."""

WAITS = re.compile(r"proxy-read-timeout|idle.?timeout|timeoutSec", re.IGNORECASE)
"""What a note on an Ingress is called that says when it gives up."""

OVERLAY = re.compile(r"(^|/)(overlays?|patches|components)/")
"""Folders that change objects which are written in full elsewhere."""

TOGETHER = re.compile(r"^(.*?(?:^|/)(?:k8s|kubernetes|kube|manifests?|deploy|deployments?|cloud-?run))/")
"""A folder whose files are deployed together, also those in folders below it."""


def read_kubernetes(texts):
    """
    Read every file with objects for Kubernetes or Cloud Run.

    Parameters
    ----------
    texts : dict of str to str
        The files, by path.

    Returns
    -------
    list of tuple of (str, str, list of parts.Part, list of parts.Wire)
        For each folder its path, ``Kubernetes`` or ``Cloud Run``, what is started and who asks whom.
    """
    folders = {}
    for path in sorted(texts, key=lambda path: (bool(OVERLAY.search(path)), path)):
        if "apiVersion:" not in texts[path]:
            continue
        for one in read_yaml(texts[path], path):
            kind, name = one.get("kind"), get(one, "metadata.name")
            if isinstance(kind, str) and isinstance(name, str):
                by = "Cloud Run" if _is_cloud_run(one) else "Kubernetes"
                folder = TOGETHER.match(path)
                objects = folders.setdefault((folder[1] if folder else path.rpartition("/")[0], by), {})
                objects.setdefault((kind, name), one)
    found = []
    for (folder, by), objects in sorted(folders.items()):
        parts, wires = _platform(objects, CLOUD_RUN if by == "Cloud Run" else KINDS)
        if parts:
            found.append((folder, by, parts, wires))
    return found


def _is_cloud_run(one):
    """
    Tell whether an object is for Cloud Run.

    Parameters
    ----------
    one : values.Config
        The object.

    Returns
    -------
    bool
        Whether its version says so.
    """
    return str(one.get("apiVersion")).startswith(("serving.knative.dev/", "run.googleapis.com/"))


def _platform(objects, kinds):
    """
    Turn objects into parts and wires.

    Parameters
    ----------
    objects : dict of tuple of (str, str) to values.Config
        Each object, by its kind and name.
    kinds : dict of str to sorts.Sort
        The kinds that have a box.

    Returns
    -------
    parts : list of parts.Part
        In the order of the files.
    wires : list of parts.Wire
        Who asks whom.
    """
    maps = {name: one for (kind, name), one in objects.items() if kind == "ConfigMap"}
    parts, labels = {}, {}
    for (kind, name), one in objects.items():
        if kind in kinds and (part := _part(kind, name, one, kinds[kind], maps)):
            parts[part.address] = part
            pod = _pod(one)
            labels[part.address] = get(pod, "metadata.labels") if pod is not None else None
    hosts = {}
    for (kind, name), one in objects.items():
        chosen = get(one, "spec.selector")
        if kind == "Service" and isinstance(chosen, dict) and chosen and kinds is KINDS:
            hosts[name] = [address for address, own in labels.items() if isinstance(own, dict) and chosen.items() <= own.items()]
    asks = {address: asked_by([one for box in part.containers for one in box.settings], hosts) for address, part in parts.items()}
    for address, part in parts.items():
        if part.sort == "way in":
            asks[address] |= {end for name in _named(part.config) for end in hosts.get(name, ())}
    ways_in = {address for address, part in parts.items() if part.sort == "way in"}
    return [part for part in parts.values() if part.sort != "helper"], wires_from(asks, ways_in)


def _named(value):
    """
    List the services that a way in names.

    Parameters
    ----------
    value : object
        Its settings, or a part of them.

    Returns
    -------
    set of str
        Every name in a place for services. More than services may be among them.
    """
    if isinstance(value, list):
        return {name for item in value for name in _named(item)}
    if not isinstance(value, dict):
        return set()
    found = {name for item in value.values() for name in _named(item)}
    for key in ("name", "serviceName"):
        if isinstance(value.get(key), str):
            found.add(value[key])
    return found


def _pod(one):
    """
    Find what an object starts.

    Parameters
    ----------
    one : values.Config
        The object.

    Returns
    -------
    values.Config or None
        The settings with ``spec.containers`` in them. None when it starts nothing.
    """
    for way in PODS:
        pod = get(one, way) if way else one
        if isinstance(get(pod, "spec.containers"), list):
            return pod
        inner = get(pod, "spec.template")  # a job of Cloud Run has one more
        if isinstance(get(inner, "spec.containers"), list):
            return inner
    return None


def _part(kind, name, one, sort, maps):
    """
    Describe an object.

    Parameters
    ----------
    kind : str
        Its kind.
    name : str
        Its name.
    one : values.Config
        The object.
    sort : sorts.Sort
        What its kind is.
    maps : dict of str to values.Config
        The ConfigMaps, by name.

    Returns
    -------
    parts.Part or None
        The part. None for something that runs code when it doesn't say which, as in a file that only changes another one.
    """
    pod = _pod(one)
    boxes = tuple(_container(box, maps) for box in get(pod, "spec.containers") or () if isinstance(box, Config))
    if sort.sort in RUNS and not any(box.image for box in boxes):
        return None
    known = sort_of_image(say(boxes[0].image)) if sort.sort == "service" and boxes else None
    facts = [Fact(about, say(get(one, way)), *line_at(one, way)) for about, way in sort.facts if say(get(one, way))]
    if known and (version := version_of(say(boxes[0].image))):
        facts.append(Fact("Version", version, *get(pod, "spec.containers")[0].lines["image"]))
    if known and known.sort == "cache":
        box = get(pod, "spec.containers")[0]
        said = [word for key in ("command", "args") if isinstance(box.get(key), list) for word in box[key]]
        facts += [full for full in [in_command(said, line_at(box, "args" if "args" in box else "command"))] if full]
    notes = get(one, "metadata.annotations")
    if sort.sort == "way in" and isinstance(notes, Config):
        facts += [Fact("Gives up after", str(said), *notes.lines[note]) for note, said in notes.items() if WAITS.search(note)]
    grows = get(one, RUN_SCALE)
    if sort.about == "Cloud Run" and isinstance(grows, Config):
        for about, note in (("At least", "autoscaling.knative.dev/minScale"), ("At most", "autoscaling.knative.dev/maxScale")):
            if note in grows:
                facts.append(Fact(about, str(grows[note]), *grows.lines[note]))
    if kind == "Service" and sort.about == "Cloud Run" and (still := by_note(one, RUN_SCALE)):
        facts.append(still)
    sort = known or sort
    return Part(f"{kind}.{name}", sort.sort, sort.about, name, *one.at, tuple(facts), boxes, "", True, 1, one)


def _container(box, maps):
    """
    Read a container.

    Parameters
    ----------
    box : values.Config
        Its settings.
    maps : dict of str to values.Config
        The ConfigMaps, by name.

    Returns
    -------
    containers.Container
        The container. Of a secret only the name is kept.
    """
    settings, whole = [], True
    for source in box.get("envFrom") or ():
        said = get(maps.get(get(source, "configMapRef.name")), "data")
        if isinstance(said, dict):
            settings += [Setting(name, value, False) for name, value in said.items()]
        else:
            whole = False
    for item in box.get("env") or ():
        name = item.get("name") if isinstance(item, dict) else None
        if not isinstance(name, str):
            whole = False
            continue
        key = get(item, "valueFrom.configMapKeyRef")
        value = get(maps.get(key.get("name")), "data") if isinstance(key, dict) else item.get("value")
        value = value.get(key.get("key")) if isinstance(key, dict) and isinstance(value, dict) else value
        secret = get(item, "valueFrom.secretKeyRef") is not None
        settings.append(Setting(name, Unknown() if value is None or secret else value, secret))
    ports = tuple(port["containerPort"] for port in box.get("ports") or () if isinstance(get(port, "containerPort"), int))
    name = box.get("name")
    command = box.get("args") or box.get("command")
    return Container(name if isinstance(name, str) else "", box.get("image"), ports, tuple(settings), command, whole)
