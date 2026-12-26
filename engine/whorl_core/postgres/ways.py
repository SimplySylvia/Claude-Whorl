"""Say in a few words how the server would do a query."""

SCANS = {"Index Scan": "finds {} by the index {}", "Index Only Scan": "reads only the index {1} of {0}"}
"""How each kind of step reads a table with an index."""

MOST_STEPS = 6
"""How many tables are named."""


def _steps(plan):
    """
    List the steps of a plan.

    Parameters
    ----------
    plan : dict
        One step, as ``EXPLAIN`` with ``FORMAT JSON`` has it.

    Yields
    ------
    dict
        The step, and then each below it.
    """
    yield plan
    for below in plan.get("Plans", ()):
        yield from _steps(below)


def tables_of(plans):
    """
    List the tables a query uses.

    Parameters
    ----------
    plans : list of dict or None
        What ``EXPLAIN`` said, if anything.

    Returns
    -------
    list of str
        Their names, each once.
    """
    return list(dict.fromkeys(step["Relation Name"] for plan in plans or () for step in _steps(plan["Plan"]) if "Relation Name" in step))


def way(plans, rows):
    """
    Say how a query reads its tables.

    Parameters
    ----------
    plans : list of dict or None
        What ``EXPLAIN`` said, if anything.
    rows : dict of str to int
        About how many rows each table has.

    Returns
    -------
    str
        Such as ``goes through orders without an index (about 200 rows) · finds items by the index items_pkey``. Empty when nothing is known. The
        conditions aren't repeated.
    """
    said = []
    for plan in plans or ():
        for step in _steps(plan["Plan"]):
            kind, table = step["Node Type"], step.get("Relation Name")
            if kind == "Seq Scan":
                size = f" (about {rows[table]:,} rows)" if rows.get(table) else ""
                said.append(f"goes through {table} without an index{size}")
            elif kind in SCANS:
                said.append(SCANS[kind].format(table, step["Index Name"]))
            elif kind == "Bitmap Index Scan":
                said.append(f"uses the index {step['Index Name']}")
            elif kind == "Sort":
                said.append("sorts the result")
    said = list(dict.fromkeys(said))
    return " · ".join(said[:MOST_STEPS]) + (f" · and {len(said) - MOST_STEPS} more steps" if len(said) > MOST_STEPS else "")
