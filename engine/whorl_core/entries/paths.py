"""Read the web paths in code, and put them together."""

from ..facts.syntax import text, unquoted, unwrapped


def strings(node):
    """
    Read a path, or a list of them.

    Parameters
    ----------
    node : tree_sitter.Node
        The value.

    Returns
    -------
    list of str or None
        The paths. A part of a template that is only known when the code runs stays as it is written, ``${base}/users``. None
        when it is no text.
    """
    node = unwrapped(node)
    if node.type == "string":
        return [unquoted(node)]
    if node.type == "template_string":
        return [text(node)[1:-1]]
    if node.type == "regex":
        return [text(node)]
    if node.type == "array" and node.named_children:
        found = [strings(part) for part in node.named_children if part.type != "comment"]
        return [path for paths in found for path in paths] if all(found) else None
    return None


def written(node):
    """
    Read a path, or a list of them, also when a name stands for it.

    Parameters
    ----------
    node : tree_sitter.Node
        The value.

    Returns
    -------
    list of str
        The paths. A name stays as it would be in a template, ``${USERS_PATH}``.
    """
    node = unwrapped(node)
    if node.type == "array":
        return [path for part in node.named_children if part.type != "comment" for path in written(part)]
    return strings(node) or ["${" + text(node) + "}"]


def joined(*parts):
    """
    Put the parts of a path together.

    Parameters
    ----------
    *parts : str
        The parts.

    Returns
    -------
    str
        The whole, with one ``/`` between the parts and none at the end.
    """
    return "/" + "/".join(part.strip("/") for part in parts if part.strip("/"))
