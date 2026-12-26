"""Read what Docker Compose starts."""

import posixpath
import re

from .containers import Container, Setting
from .eviction import in_command
from .facts import Fact, get, say
from .hosts import asked_by, wires_from
from .images import sort_of_image, version_of
from .parts import Part
from .sorts import Sort
from .values import Config, Text, Unknown, join
from .yaml_text import read_yaml

FILE = re.compile(r"(docker-|podman-)?compose([.-][\w.-]+)?\.ya?ml")
"""How the files are called."""

OVER = re.compile(r"[.-]override\.")
"""How a file is called that changes the one beside it."""

MAIN = ("compose.yaml", "compose.yml", "docker-compose.yml", "docker-compose.yaml")
"""The names that Docker Compose looks for by itself."""

HOLE = re.compile(r"\$(?:(\$)|\{(\w+)(?:(:?[-+?])([^{}]*(?:\{[^{}]*\}[^{}]*)*))?\}|(\w+))")
"""A variable of the shell in a setting: ``$$``, ``${NAME}``, ``${NAME:-default}`` or ``$NAME``."""

SIDE = re.compile(r"backup|dump|restore|migrat|(^|[-_])(init|setup)([-_]|$)", re.IGNORECASE)
"""How a service is called that uses the image of a database, and isn't one."""

OWN = Sort("service", "Container")
"""What a container is that runs an image of the app's own."""


def read_compose(texts):
    """
    Read every Compose file.

    Parameters
    ----------
    texts : dict of str to str
        The files, by path.

    Returns
    -------
    list of tuple of (str, list of parts.Part, list of parts.Wire)
        For each file its path, what it starts and who asks whom. An override is part of the file it changes.
    """
    files, found = _Files(texts), []
    for path in sorted(texts):
        if _base_of(path, texts):
            continue
        parts, wires = _platform(path, files.services(path))
        if parts:
            found.append((path, parts, wires))
    return found


def _base_of(path, texts):
    """
    Find the file that an override changes.

    Parameters
    ----------
    path : str
        A file.
    texts : collections.abc.Container of str
        The paths of all.

    Returns
    -------
    str
        The one with the same name, or else the main one beside it. Empty when the file isn't an override.
    """
    if not OVER.search(path):
        return ""
    names = [OVER.sub(".", path), *(_beside(path, name) for name in MAIN)]
    return next((name for name in names if name in texts), "")


class _Files:
    """
    Reads Compose files, with those that they include.

    Parameters
    ----------
    texts : dict of str to str
        The files, by path.
    """

    def __init__(self, texts):
        self.texts, self.read = texts, {}
        self.over = {base: path for path in sorted(texts) if (base := _base_of(path, texts))}

    def services(self, path):
        """
        List what a file starts.

        Parameters
        ----------
        path : str
            The file.

        Returns
        -------
        dict of str to values.Config
            The settings of each service, by name: those of the file, of its override and of what it includes.
        """
        if path not in self.read:
            self.read[path] = {}  # a file that includes itself gets nothing
            said = (read_yaml(self.texts[path], path) or [None])[0] if path in self.texts else None
            found = {}
            for other in _included(get(said, "include")):
                found.update(self.services(_beside(path, other)))
            own = get(said, "services")
            for name, one in own.items() if isinstance(own, dict) else ():
                if isinstance(one, Config):
                    one = self._extended(path, own, one)
                    found[name] = _over(found[name], one) if name in found else one
            over = self.over.get(path)
            for name, one in self.services(over).items() if over else ():
                found[name] = _over(found[name], one) if name in found else one
            self.read[path] = found
        return self.read[path]

    def _extended(self, path, own, one):
        """
        Add what a service takes over from another one.

        Parameters
        ----------
        path : str
            The file.
        own : values.Config
            The services in it.
        one : values.Config
            The settings of the service.

        Returns
        -------
        values.Config
            The same, laid over those that its ``extends`` names.
        """
        said = one.get("extends")
        name = said if isinstance(said, str) else get(said, "service")
        file = get(said, "file")
        under = (
            self.services(_beside(path, file)).get(name)
            if isinstance(file, str)
            else own.get(name)
            if isinstance(name, str)
            else None
        )
        return _over(under, one) if isinstance(under, Config) and under is not one else one


def _included(said):
    """
    List the files that a file includes.

    Parameters
    ----------
    said : object
        Its ``include``.

    Returns
    -------
    list of str
        The ways to them.
    """
    ways = [one.get("path") if isinstance(one, dict) else one for one in said] if isinstance(said, list) else []
    return [way for each in ways for way in (each if isinstance(each, list) else [each]) if isinstance(way, str)]


def _beside(path, way):
    """
    Follow a way from a file.

    Parameters
    ----------
    path : str
        The file.
    way : str
        The way from its folder.

    Returns
    -------
    str
        The path in the repo.
    """
    return posixpath.normpath(posixpath.join(posixpath.dirname(path), way))


def _over(under, over):
    """
    Lay settings over others.

    Parameters
    ----------
    under : values.Config
        The first.
    over : values.Config
        Those that win.

    Returns
    -------
    values.Config
        Both. Blocks are laid over each other too, and lists are put together.
    """
    made = Config(under.at)
    made.update(under)
    made.lines = {**under.lines, **over.lines}
    for name, value in over.items():
        before = under.get(name)
        if isinstance(before, Config) and isinstance(value, Config):
            made[name] = _over(before, value)
        else:
            made[name] = before + value if isinstance(before, list) and isinstance(value, list) else value
    return made


def _platform(path, services):
    """
    Turn the services of a file into parts and wires.

    Parameters
    ----------
    path : str
        The file.
    services : dict of str to values.Config
        The settings of each, by name.

    Returns
    -------
    parts : list of parts.Part
        One for each service.
    wires : list of parts.Wire
        Who asks whom.
    """
    waits = {name: _waits(one.get("depends_on")) for name, one in services.items()}
    ends = {other for each in waits.values() for other, until in each.items() if until == "service_completed_successfully"}
    parts, hosts = {}, {}
    for name, one in services.items():
        if "image" in one or "build" in one:
            parts[name] = _part(path, name, one, name in ends)
            for host in (name, one.get("container_name"), *_aliases(one)):
                if isinstance(host, str):
                    hosts.setdefault(host, []).append(parts[name].address)
    asks = {}
    for name, part in parts.items():
        asked = asked_by(part.containers[0].settings, hosts)
        asked |= {parts[other].address for other in waits[name] if other in parts and parts[other].sort != "job"}
        asks[part.address] = asked
    shown = [part for part in parts.values() if part.sort != "helper"]
    left_out = {part.address for part in parts.values() if part.sort == "helper"}
    asks = {start: ends - left_out for start, ends in asks.items() if start not in left_out}
    return shown, wires_from(asks, {part.address for part in shown if part.sort == "way in"})


def _waits(said):
    """
    List what a service waits for before it starts.

    Parameters
    ----------
    said : object
        Its ``depends_on``.

    Returns
    -------
    dict of str to str
        For each name, until when.
    """
    if isinstance(said, dict):
        return {name: one.get("condition", "") if isinstance(one, dict) else "" for name, one in said.items()}
    return {name: "" for name in said if isinstance(name, str)} if isinstance(said, list) else {}


def _aliases(one):
    """
    List the other names of a service in its networks.

    Parameters
    ----------
    one : values.Config
        Its settings.

    Returns
    -------
    list of str
        The names.
    """
    networks = one.get("networks")
    inside = networks.values() if isinstance(networks, dict) else ()
    return [name for network in inside if isinstance(network, dict) for name in network.get("aliases") or ()]


def _part(path, name, one, ends):
    """
    Describe a service.

    Parameters
    ----------
    path : str
        The file.
    name : str
        Its name there.
    one : values.Config
        Its settings.
    ends : bool
        Whether others wait until it is done.

    Returns
    -------
    parts.Part
        The part.
    """
    image = _filled(one["image"]) if isinstance(one.get("image"), str) else None
    known = sort_of_image(say(image)) if image else None
    sort = Sort("job", "Runs once") if ends or known and SIDE.search(name) else known or OWN
    facts = []
    if known and version_of(say(image)):
        facts.append(Fact("Version", version_of(say(image)), *one.lines.get("image", one.at)))
    deploy = one.get("deploy")
    copies = deploy.get("replicas") if isinstance(deploy, Config) else None
    if isinstance(copies, int):
        facts.append(Fact("Copies", str(copies), *deploy.lines["replicas"]))
    settings, whole = _settings(one)
    command = _filled(one["command"]) if isinstance(one.get("command"), str) else one.get("command")
    if sort.sort == "cache" and (full := in_command(command, one.lines.get("command", one.at))):
        facts.append(full)
    container = Container(
        name, image, _ports(one), settings, command, whole, _built(_said_in(one, "build", path), one.get("build"))
    )
    return Part(f"compose.{name}", sort.sort, sort.about, name, *one.at, tuple(facts), (container,), "", True, 1, one)


def _settings(one):
    """
    Read what a service is told.

    Parameters
    ----------
    one : values.Config
        Its settings.

    Returns
    -------
    settings : tuple of containers.Setting
        Those that the file names.
    whole : bool
        False when there are more in a file such as ``.env``, which is never opened.
    """
    said = one.get("environment")
    pairs = [*said.items()] if isinstance(said, dict) else []
    for item in said if isinstance(said, list) else ():
        if isinstance(item, str):
            name, given, value = item.partition("=")
            pairs.append((name, value if given else None))
    settings = [
        Setting(name, Unknown() if value is None else _filled(value) if isinstance(value, str) else value, False)
        for name, value in pairs
    ]
    return tuple(settings), "env_file" not in one


def _ports(one):
    """
    List the ports a service listens on.

    Parameters
    ----------
    one : values.Config
        Its settings.

    Returns
    -------
    tuple of int
        The ports inside it, not those on the computer it runs on.
    """
    found = []
    for port in [*(one.get("ports") or ()), *(one.get("expose") or ())]:
        said = port.get("target") if isinstance(port, dict) else say(_filled(str(port))).partition("/")[0].rpartition(":")[2]
        if str(said).isdigit():
            found.append(int(said))
    return tuple(dict.fromkeys(found))


def _said_in(one, name, path):
    """
    Name the file in which a setting is written.

    Parameters
    ----------
    one : values.Config
        The settings.
    name : str
        The setting.
    path : str
        The file to name when it isn't there.

    Returns
    -------
    str
        The file. It is another one for what is included.
    """
    return one.lines.get(name, (path, 0))[0]


def _built(path, said):
    """
    Find the Dockerfile that an image is built from.

    Parameters
    ----------
    path : str
        The Compose file.
    said : object
        Its ``build``.

    Returns
    -------
    str
        The path in the repo. Empty when it isn't built here.
    """
    context = said if isinstance(said, str) else said.get("context", ".") if isinstance(said, dict) else None
    if not isinstance(context, str) or "://" in context or "$" in context:
        return ""
    file = said.get("dockerfile", "Dockerfile") if isinstance(said, dict) else "Dockerfile"
    built = _beside(path, posixpath.join(context, str(file)))
    return "" if built.startswith("../") else built


def _filled(text):
    """
    Fill in the shell's variables, as far as the file has a default for them.

    Parameters
    ----------
    text : str
        What the file says.

    Returns
    -------
    object
        The text, with a hole for each variable without a default.
    """
    parts, at = [], 0
    for hole in HOLE.finditer(text):
        parts.append(text[at : hole.start()])
        at = hole.end()
        if hole[1]:
            parts.append("$")
        else:
            parts.append(_filled(hole[4]) if hole[3] in (":-", "-") else Unknown())
    whole = join([*parts, text[at:]])
    return whole if isinstance(whole, (str, Text)) else Text((whole,))
