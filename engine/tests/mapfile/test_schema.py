"""The schema checker, held against the reference implementation where that is installed (CI installs it)."""

import pytest

from whorl_core.mapfile import schema


def broken(value, rules):
    """
    List how a value breaks a schema.

    Parameters
    ----------
    value : object
        Parsed JSON.
    rules : dict
        The schema.

    Returns
    -------
    list of str
        One line per problem, as ``where: what``.
    """
    return [f"{where}: {what}" for where, what in schema.errors(value, rules)]


CASES = [
    ({"type": "object", "required": ["a"], "additionalProperties": False, "properties": {"a": {"type": "string"}}},
     [{"a": "x"}], [{}, {"a": 1}, {"a": "x", "b": 1}, []]),
    ({"type": "integer", "minimum": 1}, [1, 2.0], [0, 1.5, True, "1", None]),
    ({"type": "number", "minimum": 0, "maximum": 100}, [0, 99.5, 100], [-1, 100.1, False]),
    ({"enum": ["a", 1]}, ["a", 1], ["b", True, None]),
    ({"const": True}, [True], [1, False, "true"]),
    ({"type": "string", "pattern": "^WH[0-9]{3}[a-z]?$"}, ["WH012a", "WH001"], ["LM001", "WH1", ""]),
    ({"type": "string", "minLength": 1}, ["x"], [""]),
    ({"type": "array", "minItems": 1, "uniqueItems": True, "items": {"type": "number"}}, [[1, 2]], [[], [1, 1], ["a"]]),
    ({"type": "object", "propertyNames": {"pattern": "^a"}, "additionalProperties": {"type": "number"}},
     [{}, {"ab": 1}], [{"b": 1}, {"a": "x"}]),
    ({"$defs": {"n": {"type": "number"}}, "items": {"$ref": "#/$defs/n"}, "type": "array"}, [[1]], [["x"]]),
    ({"type": "boolean"}, [True, False], [0, 1, "true"]),
]


@pytest.mark.parametrize("rules, good, bad", CASES)
def test_accepts_and_refuses(rules, good, bad):
    for value in good:
        assert broken(value, rules) == []
    for value in bad:
        assert broken(value, rules)


@pytest.mark.parametrize("rules, good, bad", CASES)
def test_agrees_with_the_reference_implementation(rules, good, bad):
    reference = pytest.importorskip("jsonschema").Draft202012Validator(rules)
    for value in good + bad:
        assert reference.is_valid(value) == (not broken(value, rules)), value


@pytest.mark.parametrize("name", ["graph", "findings"])
def test_our_schemas_are_valid_and_use_only_checked_keywords(name):
    rules = schema.load(name)

    def walk(node):
        """
        Check a part of a schema and everything inside it.

        Parameters
        ----------
        node : dict
            The part.
        """
        assert set(node) <= schema.ANNOTATIONS | schema.CHECKED, node
        children = list(node.get("$defs", {}).values()) + list(node.get("properties", {}).values())
        children += [node[k] for k in ("items", "additionalProperties", "propertyNames") if isinstance(node.get(k), dict)]
        for child in children:
            walk(child)

    walk(rules)
    pytest.importorskip("jsonschema").Draft202012Validator.check_schema(rules)


def test_an_unsupported_keyword_is_refused_not_skipped():
    with pytest.raises(schema.SchemaError, match="maxLength"):
        broken("x", {"type": "string", "maxLength": 3})


def test_a_problem_says_where_it_is():
    rules = {"type": "object", "properties": {"nodes": {"type": "array", "items": {"required": ["id"], "type": "object"}}}}
    assert broken({"nodes": [{"id": "a"}, {}]}, rules) == ["nodes[1]: has no id"]
