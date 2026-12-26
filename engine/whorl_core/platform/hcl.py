"""Read Terraform's language into blocks and settings, without working out what they say."""

from functools import cache
from typing import NamedTuple


@cache
def _parser():
    """
    Make the reader, once. OpenTofu's language is the same.

    Returns
    -------
    tree_sitter.Parser
        The parser. `packages.ready` has to be called before.
    """
    import tree_sitter
    import tree_sitter_hcl

    return tree_sitter.Parser(tree_sitter.Language(tree_sitter_hcl.language()))


class Block(NamedTuple):
    """
    A block, as in ``resource "aws_sqs_queue" "jobs" { … }``.

    Attributes
    ----------
    type : str
        Its first word.
    labels : tuple of str
        The words after it.
    settings : dict of str to tree_sitter.Node
        What stands after each ``=``.
    blocks : list of Block
        The blocks in it.
    file : str
        The file.
    line : int
        The line it begins on.
    """

    type: str
    labels: tuple
    settings: dict
    blocks: list
    file: str
    line: int


def read_blocks(text, file):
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
    list of Block
        The blocks in it. What can't be read is left out.
    """
    root = _parser().parse(text.encode("utf-8", "surrogatepass")).root_node
    return [block for body in root.named_children if body.type == "body" for block in _body(body, file)[1]]


def _body(body, file):
    """
    Read what is between the braces of a block.

    Parameters
    ----------
    body : tree_sitter.Node or None
        The inside. None for an empty block.
    file : str
        The file's path.

    Returns
    -------
    settings : dict of str to tree_sitter.Node
        Each setting.
    blocks : list of Block
        Each block.
    """
    settings, blocks = {}, []
    for part in body.named_children if body else ():
        if part.type == "attribute" and len(part.named_children) > 1:
            name, *_, value = part.named_children
            settings[name.text.decode()] = value
        elif part.type == "block":
            words = [_word(one) for one in part.named_children if one.type in ("identifier", "string_lit")]
            inside = next((one for one in part.named_children if one.type == "body"), None)
            blocks.append(Block(words[0], tuple(words[1:]), *_body(inside, file), file, part.start_point.row + 1))
    return settings, blocks


def _word(node):
    """
    Read a word of a block's first line.

    Parameters
    ----------
    node : tree_sitter.Node
        A name or a text.

    Returns
    -------
    str
        The word without quotes.
    """
    return node.text.decode("utf-8", "replace").strip('"')
