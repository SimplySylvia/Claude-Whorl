"""Read YAML into settings that know their lines."""

from .values import Config

LARGEST = 400_000
"""How long a file can be. Longer ones are lists of data, not of what is deployed."""


def read_yaml(text, file):
    """
    Read a file.

    Parameters
    ----------
    text : str
        What it holds.
    file : str
        Its path.

    Returns
    -------
    list of values.Config
        The documents in it that hold settings. Empty when it can't be read, as with a template.
    """
    import yaml

    if len(text) > LARGEST:
        return []
    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    try:
        nodes = [node for node in yaml.compose_all(text, Loader=loader) if isinstance(node, yaml.MappingNode)]
        reader = _Reader(yaml, file)
        return [reader.value(node) for node in nodes]
    except (yaml.YAMLError, ValueError, RecursionError):
        return []


class _Reader:
    """
    Turns what the parser gives into settings.

    Parameters
    ----------
    yaml : module
        PyYAML.
    file : str
        The path of the file.
    """

    def __init__(self, yaml, file):
        self.yaml, self.file, self.done = yaml, file, {}
        self.plain = yaml.SafeLoader("")

    def value(self, node):
        """
        Read a value.

        Parameters
        ----------
        node : yaml.Node
            What the parser found.

        Returns
        -------
        object
            Settings, a list or a plain value. One that is used in several places is read once.
        """
        if id(node) in self.done:
            return self.done[id(node)]
        if isinstance(node, self.yaml.MappingNode):
            made = self.done[id(node)] = Config((self.file, node.start_mark.line + 1))
            self._fill(made, node)
        elif isinstance(node, self.yaml.SequenceNode):
            made = self.done[id(node)] = []
            made += [self.value(item) for item in node.value]
        elif node.tag in ("tag:yaml.org,2002:int", "tag:yaml.org,2002:bool", "tag:yaml.org,2002:null"):
            made = self.plain.construct_object(node)
        else:
            made = node.value
        return made

    def _fill(self, made, node):
        """
        Put the settings of a block in place.

        Parameters
        ----------
        made : values.Config
            Where they go.
        node : yaml.MappingNode
            The block.
        """
        for key, value in node.value:
            if key.tag == "tag:yaml.org,2002:merge":  # <<: *shared
                shared = self.value(value)
                for one in reversed(shared if isinstance(shared, list) else [shared]):
                    if isinstance(one, Config):
                        made.lines = {**one.lines, **made.lines}
                        for name, said in one.items():
                            made.setdefault(name, said)
        for key, value in node.value:
            if isinstance(key, self.yaml.ScalarNode) and key.tag != "tag:yaml.org,2002:merge":
                made[key.value] = self.value(value)
                made.lines[key.value] = (self.file, key.start_mark.line + 1)
