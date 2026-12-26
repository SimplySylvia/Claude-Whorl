"""Tell whether something is still what it was when Claude named it."""

import hashlib


def key_of_code(lines):
    """
    Make the key of a function. A loop has that of the function it is in.

    Parameters
    ----------
    lines : iterable of str
        Its lines of code.

    Returns
    -------
    str
        The same as long as only blank lines and the space around the lines differ.
    """
    return _key(line.strip() for line in lines if line.strip())


def key_of_flow(boxes):
    """
    Make the key of a flow.

    Parameters
    ----------
    boxes : iterable of dict
        The boxes of its picture.

    Returns
    -------
    str
        The same as long as its steps are.
    """
    return _key(box["label"] for box in boxes)


def key_of_app(app, boxes, wires):
    """
    Make the key of an app.

    Parameters
    ----------
    app : dict
        Its box on the first picture.
    boxes, wires : iterable of dict
        All that is on that picture.

    Returns
    -------
    str
        The same as long as it has the same framework and uses the same things.
    """
    return _key([app["label"], app.get("sub", "").partition(" · ")[0], *uses(app, boxes, wires)])


def uses(app, boxes, wires):
    """
    List what an app uses.

    Parameters
    ----------
    app : dict
        Its box.
    boxes, wires : iterable of dict
        All that is on the first picture.

    Returns
    -------
    list of str
        The names of the boxes it leads to, sorted.
    """
    names = {box["id"]: box["label"] for box in boxes}
    return sorted({names[wire["to"]] for wire in wires if wire["from"] == app["id"]})


def _key(words):
    """
    Make one short key of many words.

    Parameters
    ----------
    words : iterable of str
        The words, in their order.

    Returns
    -------
    str
        16 letters and digits.
    """
    return hashlib.sha1("\0".join(words).encode("utf-8", "surrogatepass")).hexdigest()[:16]
