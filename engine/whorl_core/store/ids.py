"""Give boxes and loops ids that are the same on every machine and don't change when code moves."""

import hashlib


def node_id(file, name):
    """
    Make the id of a function.

    Parameters
    ----------
    file : str
        Its file.
    name : str
        Its full name there.

    Returns
    -------
    str
        16 hexadecimal digits.
    """
    return _hash("function", file, name)


def loop_ids(file, name, loops):
    """
    Make the ids of the loops of a function.

    Parameters
    ----------
    file : str
        The function's file.
    name : str
        Its full name there.
    loops : list of dict
        Its loops, as the facts have them.

    Returns
    -------
    list of str
        An id for each. It is made of what the loop goes round on, so adding another loop above doesn't change it.
    """
    seen, found = {}, []
    for loop in loops:
        words = (loop["kind"], loop["blocks"][0]["text"])
        seen[words] = seen.get(words, 0) + 1
        found.append(_hash("loop", file, name, *words, str(seen[words])))
    return found


def circle_id(nodes):
    """
    Make the id of a recursion.

    Parameters
    ----------
    nodes : list of str
        The ids of the functions on the way round.

    Returns
    -------
    str
        16 hexadecimal digits.
    """
    return _hash("recursion", *nodes)


def place_id(path):
    """
    Make the id of a file or a folder.

    Parameters
    ----------
    path : str
        Its path in the repo. The front page has an empty one.

    Returns
    -------
    str
        16 hexadecimal digits.
    """
    return _hash("place", path)


def _hash(*words):
    """
    Hash some words.

    Parameters
    ----------
    *words : str
        The words.

    Returns
    -------
    str
        16 hexadecimal digits.
    """
    return hashlib.sha256("\0".join(words).encode("utf-8", "surrogateescape")).hexdigest()[:16]
