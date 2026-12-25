"""Keep the pictures of functions, since drawing them all takes longer than the rest of an update."""

import json


def kept_drawings(db):
    """
    Read the pictures that are still right.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Returns
    -------
    dict of str to dict
        The pictures, by the function's id.
    """
    return {node: json.loads(picture) for node, picture in db.execute("SELECT node, picture FROM drawings")}


def keep_drawings(db, drawn, revision):
    """
    Keep pictures for the next time.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    drawn : dict of str to dict
        The new ones, by the function's id.
    revision : str
        The ``graph_rev`` they were drawn from. When another command has brought the store up to date since, they aren't kept.
    """
    if not drawn:
        return
    with db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT value FROM meta WHERE key = 'graph_rev'").fetchone() == (revision,):
            rows = [(node, json.dumps(picture, separators=(",", ":"))) for node, picture in drawn.items()]
            db.executemany("INSERT OR REPLACE INTO drawings VALUES (?, ?)", rows)
