"""Check a value against a JSON Schema, with the standard library only.

Hooks run this on every edit, so the engine doesn't take a dependency for it. It covers the keywords Whorl's own
schemas use. A schema with any other keyword is refused, so a rule can't be written and then silently not checked.
"""

import json
import math
import re
from pathlib import Path

SCHEMA_DIR = Path(__file__).resolve().parents[2] / "schema"

ANNOTATIONS = {"$schema", "$id", "$defs", "title", "description"}
CHECKED = {
    "$ref", "type", "const", "enum", "pattern", "minLength", "minimum", "maximum", "items", "minItems", "maxItems", "uniqueItems",
    "properties", "required", "additionalProperties", "propertyNames",
}


class SchemaError(Exception):
    """A schema that uses something this checker doesn't know."""


def load(name):
    """
    Read one of the engine's own schemas.

    Parameters
    ----------
    name : str
        The schema's name, such as ``graph``.

    Returns
    -------
    dict
        The parsed schema.
    """
    return json.loads((SCHEMA_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))


def errors(value, schema, root=None, where=""):
    """
    Find each way a value breaks a schema.

    Parameters
    ----------
    value : object
        Parsed JSON.
    schema : dict or bool
        The schema, or a part of one.
    root : dict, optional
        The whole schema, which ``$ref`` starts from. By default, `schema` itself.
    where : str, optional
        The path to `value` in the file, such as ``nodes[3].id``.

    Yields
    ------
    where : str
        The path to the bad value.
    what : str
        What is wrong, to follow the path in a sentence.

    Raises
    ------
    SchemaError
        If the schema uses a keyword this checker doesn't know.
    """
    root = schema if root is None else root
    if schema is True:
        return
    if schema is False:
        yield where, "is not allowed here"
        return
    known_only(schema)

    if "$ref" in schema:
        yield from errors(value, resolve(schema["$ref"], root), root, where)
    if "type" in schema and not _is_type(value, schema["type"]):
        yield where, f"should be {_a(schema['type'])}, not {_a(type_of(value))}"
        return
    if "const" in schema and not same(value, schema["const"]):
        yield where, f"should be {json.dumps(schema['const'])}, not {_show(value)}"
    if "enum" in schema and not any(same(value, option) for option in schema["enum"]):
        yield where, f"is {_show(value)}, which isn't one of: {', '.join(map(str, schema['enum']))}"

    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0):
            yield where, "is empty"
        elif "pattern" in schema and not re.search(schema["pattern"], value):
            yield where, f"is {_show(value)}, which doesn't match {schema['pattern']}"
    elif _is_type(value, "number"):
        if value < schema.get("minimum", -math.inf):
            yield where, f"is {value}, below the minimum of {schema['minimum']}"
        if value > schema.get("maximum", math.inf):
            yield where, f"is {value}, above the maximum of {schema['maximum']}"
    elif isinstance(value, list):
        if len(value) < schema.get("minItems", 0):
            yield where, f"needs at least {schema['minItems']}"
        if len(value) > schema.get("maxItems", math.inf):
            yield where, f"has {len(value)}, and {schema['maxItems']} is the most"
        if schema.get("uniqueItems") and any(same(a, b) for i, a in enumerate(value) for b in value[:i]):
            yield where, "lists the same thing twice"
        if "items" in schema:
            for i, item in enumerate(value):
                yield from errors(item, schema["items"], root, f"{where}[{i}]")
    elif isinstance(value, dict):
        yield from _object_errors(value, schema, root, where)


def known_only(schema):
    """
    Refuse a schema that says something this checker doesn't know.

    Parameters
    ----------
    schema : dict
        The schema, or a part of one. Its own parts aren't looked at.

    Raises
    ------
    SchemaError
        If it does.
    """
    unknown = set(schema) - ANNOTATIONS - CHECKED
    if unknown:
        raise SchemaError(f"unsupported schema keyword: {', '.join(sorted(unknown))}")


def _object_errors(value, schema, root, where):
    """
    Check an object's fields.

    Parameters
    ----------
    value : dict
        The object.
    schema : dict
        Its schema.
    root : dict
        The whole schema.
    where : str
        The path to the object.

    Yields
    ------
    where : str
        The path to the bad value.
    what : str
        What is wrong, to follow the path in a sentence.
    """
    known = schema.get("properties", {})
    for key in schema.get("required", []):
        if key not in value:
            yield where, f"has no {key}"
    for key, item in value.items():
        here = f"{where}.{key}" if where else key
        if "propertyNames" in schema:
            yield from errors(key, schema["propertyNames"], root, here)
        if key in known:
            yield from errors(item, known[key], root, here)
        elif schema.get("additionalProperties", True) is False:
            yield here, "isn't a known field"
        else:
            yield from errors(item, schema.get("additionalProperties", True), root, here)


def resolve(ref, root):
    """
    Follow a ``$ref``.

    Parameters
    ----------
    ref : str
        A reference inside the same file, such as ``#/$defs/id``.
    root : dict
        The whole schema.

    Returns
    -------
    dict
        The part it points to.

    Raises
    ------
    SchemaError
        If the reference leads to another file.
    """
    if not ref.startswith("#/"):
        raise SchemaError(f"only local references are supported: {ref}")
    found = root
    for part in ref[2:].split("/"):
        found = found[part]
    return found


def type_of(value):
    """
    Name a value's JSON type.

    Parameters
    ----------
    value : object
        Parsed JSON.

    Returns
    -------
    str
        One of null, boolean, number, string, array and object.
    """
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    return {str: "string", list: "array", dict: "object"}[type(value)]


def _is_type(value, name):
    """
    Tell whether a value has a JSON type.

    Parameters
    ----------
    value : object
        Parsed JSON.
    name : str
        The type. ``integer`` takes 2.0 too, as JSON Schema does.

    Returns
    -------
    bool
        Whether it does.
    """
    if name == "integer":
        return type_of(value) == "number" and float(value).is_integer()
    return type_of(value) == name


def same(a, b):
    """
    Compare two JSON values.

    Parameters
    ----------
    a : object
        Parsed JSON.
    b : object
        Parsed JSON.

    Returns
    -------
    bool
        Whether they are the same value of the same type. In Python True equals 1, and in JSON it doesn't.
    """
    return type_of(a) == type_of(b) and a == b


def _a(name):
    """
    Put "a" or "an" before a type's name.

    Parameters
    ----------
    name : str
        A JSON type.

    Returns
    -------
    str
        For example ``an array``. Null stays as it is.
    """
    return f"{'an' if name[0] in 'aeiou' else 'a'} {name}" if name != "null" else name


def _show(value):
    """
    Write a value for a message.

    Parameters
    ----------
    value : object
        Parsed JSON.

    Returns
    -------
    str
        The value as JSON, cut to 60 characters.
    """
    text = json.dumps(value, ensure_ascii=False)
    return text if len(text) <= 60 else text[:57] + "..."
