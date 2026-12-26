"""Check a map: first each file against its schema, then the links between the things in it."""

from . import finding_links, graph_links, schema
from .fits import fits


def check_graph(graph):
    """
    List every problem in a graph.json.

    Parameters
    ----------
    graph : object
        The parsed file.

    Returns
    -------
    list of str
        One line per problem, as ``where: what``. Empty means it is good.

    Notes
    -----
    The links are only checked in a file that fits its schema, so the link checks can take every field as given.
    """
    problems = _against_schema(graph, "graph")
    return problems or graph_links.problems(graph)


def check_findings(findings, graph):
    """
    List every problem in a findings.json.

    Parameters
    ----------
    findings : object
        The parsed file.
    graph : dict
        The map the findings are about. It must have passed `check_graph`.

    Returns
    -------
    list of str
        One line per problem, as ``where: what``. Empty means it is good.
    """
    problems = _against_schema(findings, "findings")
    return problems or finding_links.problems(findings, graph)


def _against_schema(value, name):
    """
    List where a file breaks its schema.

    Parameters
    ----------
    value : object
        The parsed file.
    name : str
        The schema's name, which is also the file's name with no extension.

    Returns
    -------
    list of str
        One line per problem, as ``where: what``.
    """
    rules = schema.load(name)
    if fits(value, rules):
        return []
    return [f"{where or f'{name}.json'}: {what}" for where, what in schema.errors(value, rules)]
