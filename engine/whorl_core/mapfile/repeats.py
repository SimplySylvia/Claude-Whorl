"""Find ids that are used twice."""


def repeats(name, items):
    """
    List the ids that more than one item has.

    Parameters
    ----------
    name : str
        What the items are, for the message.
    items : list of dict
        Things with an ``id``.

    Returns
    -------
    list of str
        One line for each repeat.
    """
    seen, out = set(), []
    for item in items:
        if item["id"] in seen:
            out.append(f"{name}: {item['id']} is there twice")
        seen.add(item["id"])
    return out
