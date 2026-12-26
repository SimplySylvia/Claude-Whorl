"""Follow Terraform's modules, and give every resource its settings as they would be when it is deployed."""

import posixpath
from typing import NamedTuple

from .evaluate import evaluate, follow
from .hcl import read_blocks
from .values import Config, Ref, Unknown, is_known, refs

MOST_COPIES = 30
"""How many copies of one resource are told apart. With more, they count as one."""

DEEPEST = 12
"""How deep modules can lie in each other. Terraform allows no module to use itself, but a file may say so."""

ABOUT_ITSELF = (
    "count",
    "for_each",
    "provider",
    "depends_on",
    "lifecycle",
    "source",
    "version",
    "providers",
    "connection",
    "provisioner",
)
"""Settings that are meant for Terraform and not for what it deploys."""


class Resource(NamedTuple):
    """
    Something that is deployed.

    Attributes
    ----------
    address : str
        Its full name: ``module.api.aws_ecs_service.this["web"]``.
    type : str
        What it is, such as ``aws_ecs_service``. ``module`` for a module whose files aren't in the repo.
    label : str
        Its name in the files.
    config : values.Config
        Its settings.
    copies : object
        How many there are, when a single one stands for more: an int, or `Unknown`. 1 for one.
    made : bool
        False for what is only looked up, since something else made it.
    module : str
        The address of the module it is in, with a dot at the end. Empty for the top.
    """

    address: str
    type: str
    label: str
    config: Config
    copies: object
    made: bool
    module: str


class Scope(NamedTuple):
    """
    What names mean at one place.

    Attributes
    ----------
    module : Module
        The module it is in.
    names : dict of str to object
        The names that only this place knows, such as ``each``.
    """

    module: object
    names: dict

    def with_names(self, names):
        """
        Add names, for the inside of a ``for``.

        Parameters
        ----------
        names : dict of str to object
            What each means.

        Returns
        -------
        Scope
            A new scope.
        """
        return self._replace(names={**self.names, **names})

    def find(self, name, steps):
        """
        Work out a name and the way into it.

        Parameters
        ----------
        name : str
            The first word, as ``var``.
        steps : list
            The rest, from `evaluate._steps`.

        Returns
        -------
        object
            The value.
        """
        if name in self.names:
            return follow(self.names[name], steps)
        return self.module.find(name, steps)


class Module:
    """
    A folder of Terraform files, as it is used at one place.

    Parameters
    ----------
    files : dict of str to list of hcl.Block
        The blocks of every folder in the repo.
    folder : str
        This one.
    prefix : str
        Its address with a dot at the end. Empty for the top.
    given : dict of str to tuple of (tree_sitter.Node, Scope)
        What it is handed for its variables, and where that is written.
    used_in : str
        The file that uses it. Empty for the top.
    """

    def __init__(self, files, folder, prefix="", given=None, used_in=""):
        self.files, self.folder, self.prefix, self.given, self.used_in = files, folder, prefix, given or {}, used_in
        self.blocks, self.known, self.busy = {}, {}, set()
        for block in files.get(folder, ()):
            self.blocks.setdefault(block.type, []).append(block)
        self.settings = {name: (node, block) for block in self.blocks.get("locals", ()) for name, node in block.settings.items()}
        self.variables = {block.labels[0]: block for block in self.blocks.get("variable", ()) if block.labels}
        self.outputs = {block.labels[0]: block for block in self.blocks.get("output", ()) if block.labels}
        self.uses = {block.labels[0]: block for block in self.blocks.get("module", ()) if block.labels}
        self.children = {}

    def find(self, name, steps):
        """
        Work out a name that all of the module knows.

        Parameters
        ----------
        name : str
            The first word: ``var``, ``local``, ``module``, ``data`` or the type of a resource.
        steps : list
            The rest of the way.

        Returns
        -------
        object
            The value. Something that is deployed gives an `Unknown` that names it.
        """
        if name in ("var", "local") and steps and isinstance(steps[0], str):
            return follow(self._value(name, steps[0]), steps[1:])
        if name == "module" and steps and steps[0] in self.uses:
            return self._output(steps[0], steps[1:])
        if name == "path":
            return self.folder or "."
        if name == "resource" and len(steps) > 1:
            return self.find(steps[0], steps[1:])
        if name == "data" and len(steps) > 1:
            return _named(f"{self.prefix}data.{steps[0]}.{steps[1]}", steps[2:])
        if "_" in name and steps and isinstance(steps[0], str):
            return _named(f"{self.prefix}{name}.{steps[0]}", steps[1:])
        return Unknown()

    def _value(self, sort, name):
        """
        Work out a variable or a local value, once.

        Parameters
        ----------
        sort : str
            ``var`` or ``local``.
        name : str
            Its name.

        Returns
        -------
        object
            The value. `Unknown` when it isn't given, or leads back to itself.
        """
        key = (sort, name)
        if key in self.busy:
            return Unknown()
        if key not in self.known:
            self.busy.add(key)
            node, scope = self.where(sort, name)
            self.known[key] = evaluate(node, scope) if node is not None else Unknown()
            self.busy.discard(key)
        return self.known[key]

    def where(self, sort, name):
        """
        Find where a variable or a local value is given.

        Parameters
        ----------
        sort : str
            ``var`` or ``local``.
        name : str
            Its name.

        Returns
        -------
        node : tree_sitter.Node or None
            What stands there. None when nothing is given.
        scope : Scope
            Where it stands.
        """
        here = Scope(self, {})
        if sort == "local":
            return self.settings[name][0] if name in self.settings else None, here
        if name in self.given:
            return self.given[name]
        return self.variables[name].settings.get("default") if name in self.variables else None, here

    def line_of(self, node, scope, file):
        """
        Find the line where a value is really written.

        Parameters
        ----------
        node : tree_sitter.Node
            A setting.
        scope : Scope
            Where it stands.
        file : str
            The file it is in.

        Returns
        -------
        tuple of (str, int)
            The file and the line. For ``var.port``, those of what the module is handed, or of the variable's default.
        """
        for _ in range(DEEPEST):
            words = node.text.decode("utf-8", "replace").split(".")
            if len(words) != 2 or words[0] not in ("var", "local") or not words[1].isidentifier():
                break
            module, (said, at) = scope.module, scope.module.where(*words)
            if said is None:
                break
            if words[0] == "local":
                file = module.settings[words[1]][1].file
            else:
                file = module.used_in if words[1] in module.given else module.variables[words[1]].file
            node, scope = said, at
        return file, node.start_point.row + 1

    def _output(self, name, steps):
        """
        Work out what another module gives back.

        Parameters
        ----------
        name : str
            The module's name.
        steps : list
            The way to the value: which copy, when there are several, then the output's name.

        Returns
        -------
        object
            The value. For a module whose files aren't here, an `Unknown` that names it.
        """
        copies = self.child(name)
        several = [*copies] != [None]
        key = steps[0] if steps and (steps[0] in copies or several and not isinstance(steps[0], str)) else None
        rest = steps[1:] if key is not None else steps
        chosen = [copies[key]] if key in copies else [*copies.values()]
        said = [_given_back(one, rest) for one in chosen]
        if key is ...:
            return said
        return said[0] if len(said) == 1 else Unknown(frozenset(refs(said)))

    def child(self, name):
        """
        Open another module that this one uses.

        Parameters
        ----------
        name : str
            Its name here.

        Returns
        -------
        dict of (str or int or None) to (Module or str)
            Each copy of it by its key, which is None for a single one. For a module whose files aren't here, its address.
        """
        if name not in self.children:
            block, here = self.uses[name], Scope(self, {})
            source = evaluate(block.settings["source"], here) if "source" in block.settings else ""
            local = isinstance(source, str) and source.startswith(".")
            folder = _folder_of(self.folder, source, self.files) if local else None
            there = folder in self.files and self.prefix.count("module.") < DEEPEST
            made = self.children[name] = {}
            for key, names, _ in copies_of(block, here):
                address = f"{self.prefix}module.{name}{_index(key)}"
                given = {word: (node, Scope(self, names)) for word, node in block.settings.items() if word not in ABOUT_ITSELF}
                made[key] = Module(self.files, folder, address + ".", given, block.file) if there else address
        return self.children[name]

    def resources(self):
        """
        List everything that this module and those it uses deploy.

        Yields
        ------
        Resource
            In the order of the files.
        """
        here = Scope(self, {})
        for sort in ("data", "resource"):
            for block in self.blocks.get(sort, ()):
                if len(block.labels) == 2:
                    base = f"{self.prefix}{'data.' if sort == 'data' else ''}{'.'.join(block.labels)}"
                    for key, names, copies in copies_of(block, here):
                        config = settings_of(block, Scope(self, names))
                        yield Resource(f"{base}{_index(key)}", *block.labels, config, copies, sort == "resource", self.prefix)
        for name, block in self.uses.items():
            for (_, names, copies), child in zip(copies_of(block, here), self.child(name).values(), strict=False):
                if isinstance(child, Module):
                    yield from child.resources()
                else:
                    config = settings_of(block, Scope(self, names), also=("source",))
                    yield Resource(child, "module", name, config, copies, True, self.prefix)

    def renamed(self):
        """
        List what has another address than before, as ``moved`` and ``removed`` blocks say.

        Yields
        ------
        tuple of (str, str)
            The old address and the new one. The new one is empty for what these files let go of without deleting it.
        """
        for block in self.blocks.get("moved", ()):
            if {"from", "to"} <= block.settings.keys():
                yield tuple(self.prefix + block.settings[end].text.decode().strip() for end in ("from", "to"))
        for block in self.blocks.get("removed", ()):
            kept = [one.settings["destroy"].text for one in block.blocks if one.type == "lifecycle" and "destroy" in one.settings]
            if "from" in block.settings and kept == [b"false"]:
                yield self.prefix + block.settings["from"].text.decode().strip(), ""
        for name in self.uses:
            for child in self.child(name).values():
                if isinstance(child, Module):
                    yield from child.renamed()


def _folder_of(folder, source, files):
    """
    Find the folder that a module's ``source`` names.

    Parameters
    ----------
    folder : str
        The folder that uses it.
    source : str
        The way there, such as ``../modules/api``.
    files : dict of str to list of hcl.Block
        Every folder with Terraform files.

    Returns
    -------
    str
        The folder. When there is none and only one other ends the same way, that one: the way led through a link.
    """
    there = posixpath.normpath(posixpath.join(folder, source))
    tail = "/" + posixpath.normpath(source).replace("../", "")
    alike = [other for other in files if f"/{other}".endswith(tail)]
    return alike[0] if there not in files and len(alike) == 1 else there


def _given_back(module, steps):
    """
    Work out one output of a module.

    Parameters
    ----------
    module : Module or str
        The module, or the address of one whose files aren't here.
    steps : list
        The output's name, then the way into it.

    Returns
    -------
    object
        The value.
    """
    if isinstance(module, str):
        return _named(module, steps)
    block = module.outputs.get(steps[0]) if steps and isinstance(steps[0], str) else None
    key = ("output", steps[0] if block else "")
    if block is None or "value" not in block.settings or key in module.busy:
        return Unknown()
    if key not in module.known:
        module.busy.add(key)
        module.known[key] = evaluate(block.settings["value"], Scope(module, {}))
        module.busy.discard(key)
    return follow(module.known[key], steps[1:])


def _named(address, steps):
    """
    Name a value of something that is deployed.

    Parameters
    ----------
    address : str
        What it belongs to, without a key.
    steps : list
        The way to the value. It begins with the key when there are several copies.

    Returns
    -------
    values.Unknown or list of values.Unknown
        The value. A list for ``[*]``.
    """
    many = bool(steps) and steps[0] is ...
    if steps and (many or not isinstance(steps[0], str) or not steps[0].isidentifier()):
        key, steps = steps[0], steps[1:]
        address += _index(key) if isinstance(key, (str, int)) else ""
    said = Unknown(frozenset({Ref(address, ".".join(str(step) for step in steps if isinstance(step, (str, int))))}))
    return [said] if many else said


def _index(key):
    """
    Write which copy it is.

    Parameters
    ----------
    key : str or int or None
        Its key. None for a single one.

    Returns
    -------
    str
        Such as ``["web"]`` or ``[0]``.
    """
    return "" if key is None else f"[{key}]" if isinstance(key, int) else f'["{key}"]'


def copies_of(block, scope):
    """
    List the copies that ``count`` or ``for_each`` makes of a block.

    Parameters
    ----------
    block : hcl.Block
        The block.
    scope : Scope
        Where it stands.

    Returns
    -------
    list of tuple of (object, dict, object)
        The key of each, the names that only it knows, and how many it stands for. None at all when the count is 0. When the
        copies can't be told apart, one stands for all.
    """
    if "for_each" in block.settings:
        items = evaluate(block.settings["for_each"], scope)
        if isinstance(items, list):
            items = {item if isinstance(item, str) else f"\0{at}": item for at, item in enumerate(items)}
        if isinstance(items, dict) and len(items) <= MOST_COPIES and all(isinstance(key, str) and key[:1] != "\0" for key in items):
            return [(key, {"each": {"key": key, "value": value}}, 1) for key, value in items.items()]
        among = Unknown(frozenset(refs(items)))
        return [(None, {"each": {"key": among, "value": among}}, len(items) if isinstance(items, dict) else Unknown())]
    if "count" in block.settings:
        many = evaluate(block.settings["count"], scope)
        if isinstance(many, int) and not isinstance(many, bool) and many <= MOST_COPIES:
            return [(at, {"count": {"index": at}}, 1) for at in range(many)]
        perhaps = isinstance(many, Unknown) and set(map(str, many.options)) == {"0", "1"}
        return [(None, {"count": {"index": 0 if perhaps else Unknown()}}, 1 if perhaps else many if is_known(many) else Unknown())]
    return [(None, {}, 1)]


def settings_of(block, scope, also=()):
    """
    Work out all settings of a block.

    Parameters
    ----------
    block : hcl.Block
        The block.
    scope : Scope
        Where it stands.
    also : tuple of str, optional
        Settings meant for Terraform that are wanted too.

    Returns
    -------
    values.Config
        The settings, with a list for each kind of block in it.
    """
    config = Config((block.file, block.line))
    for name, node in block.settings.items():
        if name not in ABOUT_ITSELF or name in also:
            config[name] = evaluate(node, scope)
            config.lines[name] = scope.module.line_of(node, scope, block.file)
    for inside in block.blocks:
        if inside.type == "dynamic" and inside.labels:
            name = inside.labels[0]
            config.setdefault(name, []).extend(_dynamic(inside, name, scope))
        elif inside.type not in ABOUT_ITSELF:
            name = inside.type
            config.setdefault(name, []).append(settings_of(inside, scope))
        else:
            continue
        config.lines.setdefault(name, (block.file, inside.line))
    return config


def _dynamic(block, name, scope):
    """
    Work out a ``dynamic`` block, which stands for one block for each item of a list.

    Parameters
    ----------
    block : hcl.Block
        The block.
    name : str
        What the blocks it makes are called.
    scope : Scope
        Where it stands.

    Returns
    -------
    list of values.Config
        The blocks it makes. One when the list isn't known.
    """
    content = next((inside for inside in block.blocks if inside.type == "content"), None)
    if content is None or "for_each" not in block.settings:
        return []
    if "iterator" in block.settings:
        name = block.settings["iterator"].text.decode()
    items = evaluate(block.settings["for_each"], scope)
    if isinstance(items, dict):
        pairs = [*items.items()]
    elif isinstance(items, list):
        pairs = [(item if isinstance(item, str) else at, item) for at, item in enumerate(items)]
    else:
        pairs = [(Unknown(frozenset(refs(items))),) * 2]
    return [settings_of(content, scope.with_names({name: {"key": key, "value": value}})) for key, value in pairs]


def open_modules(texts):
    """
    Find each folder that Terraform can be run in.

    Parameters
    ----------
    texts : dict of str to str
        The Terraform files, by path.

    Returns
    -------
    list of Module
        By folder. A folder that another one uses as a module isn't one of them.
    """
    files = {}
    for path in sorted(texts):
        files.setdefault(posixpath.dirname(path), []).extend(read_blocks(texts[path], path))
    used = set()
    for folder, blocks in files.items():
        for block in blocks:
            source = (
                evaluate(block.settings["source"], Scope(None, {}))
                if block.type == "module" and "source" in block.settings
                else None
            )
            if isinstance(source, str) and source.startswith("."):
                used.add(_folder_of(folder, source, files))
    return [Module(files, folder) for folder in sorted(files) if folder not in used]
