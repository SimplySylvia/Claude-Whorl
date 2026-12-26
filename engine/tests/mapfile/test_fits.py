"""The quick check of a schema has to say the same as the one that explains."""

import copy
import json
from pathlib import Path

import pytest

from test_schema import CASES
from whorl_core.mapfile import schema
from whorl_core.mapfile.check import check_graph
from whorl_core.mapfile.fits import fits

SAMPLE = Path(__file__).resolve().parents[3] / "fixtures" / "shopfront"
"""A whole map."""


@pytest.mark.parametrize("rules, good, bad", CASES)
def test_it_agrees_with_the_slow_one(rules, good, bad):
    assert [fits(value, rules) for value in good + bad] == [True] * len(good) + [False] * len(bad)


def test_a_part_may_lead_to_itself():
    rules = {"$ref": "#/$defs/tree", "$defs": {"tree": {"type": "object", "additionalProperties": {"$ref": "#/$defs/tree"}}}}
    assert fits({"a": {"b": {}}}, rules)
    assert not fits({"a": {"b": 1}}, rules)


def test_an_unknown_keyword_is_refused():
    with pytest.raises(schema.SchemaError, match="maxLength"):
        fits("x", {"type": "string", "maxLength": 3})


def test_every_way_to_break_a_real_map_is_seen():
    """Each value of a map is spoilt once: both checks have to agree on all of them."""
    graph, rules = small(), schema.load("graph")
    assert fits(graph, rules)
    for path in places(graph):
        broken = copy.deepcopy(graph)
        holder = broken
        for key in path[:-1]:
            holder = holder[key]
        for value in (None, "", -1, [], {}):
            holder[path[-1]] = value
            assert fits(broken, rules) == (not list(schema.errors(broken, rules))), (path, value)


def test_a_bad_map_still_says_what_is_wrong():
    graph = small()
    del graph["nodes"][0]["label"]
    assert check_graph(graph) == ["nodes[0]: has no label"]


def small():
    """
    Cut the sample map down to a few things of each sort.

    Returns
    -------
    dict
        A graph.json that fits its schema. Its links may lead nowhere.
    """
    graph = json.loads((SAMPLE / "graph.json").read_text(encoding="utf-8"))
    for name in ("graphs", "nodes", "edges", "loops", "machines"):
        graph[name] = graph[name][:3]
    graph["sources"] = dict(list(graph["sources"].items())[:1])
    return {name: graph[name] for name in schema.load("graph")["required"]}


def places(value, path=()):
    """
    List the path to everything in a value.

    Parameters
    ----------
    value : object
        Parsed JSON.
    path : tuple
        The way to it.

    Yields
    ------
    tuple
        Each path.
    """
    for key, inside in value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ():
        yield (*path, key)
        yield from places(inside, (*path, key))
