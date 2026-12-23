"""Turning a typed name into ids."""

from whorl_core.mapfile.find import find


def test_find_prefers_an_exact_name():
    graph = {"graphs": [], "nodes": [{"id": "a#1", "label": "Cart"}, {"id": "a#2", "label": "Cart page"}]}
    assert find("cart", graph, {"findings": []}) == ["a#1"]
