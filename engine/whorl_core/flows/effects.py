"""Find which functions reach out of the app, by themselves or through what they call."""

import re

from ..layout.words import EVERYDAY, call_tags

EMITS = re.compile(r"[qQ]ueue\w*\.add(Bulk)?$|\.(publish|publishJSON|emit|enqueue|sendEvent|triggerJob)$|^inngest\.send$|\.inngest\.send$")
"""What hands work to a queue, or tells others that something happened."""

STORES = re.compile(r"\.(find(Many|First|Unique|One)\w*|(create|update|delete)Many|upsert|queryRaw\w*|executeRaw\w*|groupBy|aggregate)$")
"""What only a database client has. Often the code returns it without waiting, so that it looks like any other call."""

CHAINED = re.compile(r"\.(then|catch|finally)$")
"""What only says what happens after a call."""

READS = re.compile(r"\.(json|text|arrayBuffer|formData|blob|toBuffer)$")
"""What reads the body of a request or of an answer that is already there."""


def effect(name, leads, waits):
    """
    Say how a call reaches out of the app.

    Parameters
    ----------
    name : str
        What it calls, as the facts have it.
    leads : str
        Where it leads: ``function``, ``value``, ``package``, ``builtin`` or ``unresolved``.
    waits : bool
        Whether it is awaited.

    Returns
    -------
    str or None
        ``emit`` for an event or a queue. ``io`` for a database, a network or anything else that is waited for. ``timer`` or
        ``wait`` when it only lets time pass. None when it doesn't.
    """
    if leads == "function" or CHAINED.search(name) or READS.search(name):
        return None
    if EMITS.search(name):
        return "emit"
    if tags := call_tags(name, leads, waits):
        return tags[0]
    if STORES.search(name) or (waits and leads != "builtin" and name.rpartition(".")[2] not in EVERYDAY):
        return "io"
    return None


def reaching(db, also=()):
    """
    Find the functions that reach out of the app.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    also : iterable of str, optional
        The ids of functions that are known to do so, such as those that hand work to a queue.

    Returns
    -------
    set of str
        Their ids. Those that call one of them, or in which one is made, count too.
    """
    callers, found = {}, set(also)
    for caller, name, waits, leads, target in db.execute("SELECT caller, name, await, leads, to_node FROM calls"):
        if target:
            callers.setdefault(target, []).append(caller)
        elif caller not in found and effect(name, leads, waits):
            found.add(caller)
    for node, around in db.execute("SELECT id, around FROM nodes WHERE handed IS NOT NULL"):
        callers.setdefault(node, []).append(around)
    waiting = list(found)
    while waiting:
        for caller in callers.get(waiting.pop(), ()):
            if caller not in found:
                found.add(caller)
                waiting.append(caller)
    return found
