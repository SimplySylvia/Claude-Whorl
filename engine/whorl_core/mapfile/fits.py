"""Tell quickly whether a value fits a JSON Schema, without saying why not.

A big app's map has millions of values, and nearly every map is good. So the schema is turned into functions once, and only a map that
doesn't fit goes through `schema.errors`, which is slower and finds the words for it. Both know the same keywords.
"""

import re

from .schema import known_only, resolve, same, type_of

PLAIN = {"string": str, "boolean": bool, "array": list, "object": dict, "null": type(None)}
"""The Python type of each JSON type that has only one."""


def fits(value, schema):
    """
    Tell whether a value fits a schema.

    Parameters
    ----------
    value : object
        Parsed JSON.
    schema : dict
        The schema.

    Returns
    -------
    bool
        Whether `schema.errors` would find nothing.

    Raises
    ------
    schema.SchemaError
        If the schema uses a keyword that isn't known.
    """
    return _test(schema, schema, {})(value)


def _test(schema, root, made):
    """
    Turn a schema into a function.

    Parameters
    ----------
    schema : dict or bool
        The schema, or a part of one.
    root : dict
        The whole schema.
    made : dict of str to collections.abc.Callable
        The functions for the parts that a ``$ref`` led to, by that reference. New ones are added.

    Returns
    -------
    collections.abc.Callable
        Takes a value and says whether it fits.
    """
    if isinstance(schema, bool):
        return lambda value: schema
    known_only(schema)
    tests = []
    if "$ref" in schema:
        tests.append(_part(schema["$ref"], root, made))
    if "type" in schema:
        tests.append(_type(schema["type"]))
    if "const" in schema:
        tests.append(lambda value, wanted=schema["const"]: same(value, wanted))
    if "enum" in schema:
        tests.append(_enum(schema["enum"]))
    if "minLength" in schema or "pattern" in schema:
        tests.append(_text(schema))
    if "minimum" in schema or "maximum" in schema:
        tests.append(_number(schema))
    if not schema.keys().isdisjoint(("items", "minItems", "maxItems", "uniqueItems")):
        tests.append(_list(schema, root, made))
    if not schema.keys().isdisjoint(("properties", "required", "additionalProperties", "propertyNames")):
        tests.append(_object(schema, root, made))
    if len(tests) == 1:
        return tests[0]
    if len(tests) == 2:
        first, second = tests
        return lambda value: first(value) and second(value)
    return lambda value: all(test(value) for test in tests)


def _part(ref, root, made):
    """
    Turn the part that a ``$ref`` leads to into a function, once.

    Parameters
    ----------
    ref : str
        The reference.
    root : dict
        The whole schema.
    made : dict
        As `_test` takes it.

    Returns
    -------
    collections.abc.Callable
        The function. It looks the real one up when it is called, so that a part may lead to itself.
    """
    if ref not in made:
        made[ref] = None
        made[ref] = _test(resolve(ref, root), root, made)
    return made[ref] or (lambda value: made[ref](value))


def _type(name):
    """
    Check a type.

    Parameters
    ----------
    name : str
        The JSON type.

    Returns
    -------
    collections.abc.Callable
        Takes a value and says whether it has it.
    """
    if name in PLAIN:
        return lambda value, wanted=PLAIN[name]: type(value) is wanted
    if name == "integer":
        return lambda value: type(value) is int or (type(value) is float and value.is_integer())
    return lambda value: type_of(value) == name


def _enum(options):
    """
    Check that a value is one of a few.

    Parameters
    ----------
    options : list
        The values.

    Returns
    -------
    collections.abc.Callable
        Takes a value and says whether it is.
    """
    if all(isinstance(option, str) for option in options):
        return lambda value, wanted=frozenset(options): type(value) is str and value in wanted
    return lambda value: any(same(value, option) for option in options)


def _text(schema):
    """
    Check a text's length and pattern.

    Parameters
    ----------
    schema : dict
        What it says.

    Returns
    -------
    collections.abc.Callable
        Takes a value and says whether it fits. Anything but a text does.
    """
    shortest, search = schema.get("minLength", 0), re.compile(schema.get("pattern", "")).search
    return lambda value: type(value) is not str or (len(value) >= shortest and search(value) is not None)


def _number(schema):
    """
    Check a number's size.

    Parameters
    ----------
    schema : dict
        What it says.

    Returns
    -------
    collections.abc.Callable
        Takes a value and says whether it fits. Anything but a number does.
    """
    least, most = schema.get("minimum", float("-inf")), schema.get("maximum", float("inf"))
    return lambda value: type(value) not in (int, float) or least <= value <= most


def _list(schema, root, made):
    """
    Check a list and what is in it.

    Parameters
    ----------
    schema : dict
        What it says.
    root, made : dict
        As `_test` takes them.

    Returns
    -------
    collections.abc.Callable
        Takes a value and says whether it fits. Anything but a list does.
    """
    least, most, unique = schema.get("minItems", 0), schema.get("maxItems", float("inf")), schema.get("uniqueItems")
    item = _test(schema.get("items", True), root, made)

    def check(value):
        """
        Check one.

        Parameters
        ----------
        value : object
            Parsed JSON.

        Returns
        -------
        bool
            Whether it fits.
        """
        if type(value) is not list:
            return True
        if not least <= len(value) <= most or (unique and any(same(a, b) for i, a in enumerate(value) for b in value[:i])):
            return False
        return all(map(item, value))

    return check


def _object(schema, root, made):
    """
    Check an object's fields.

    Parameters
    ----------
    schema : dict
        What it says.
    root, made : dict
        As `_test` takes them.

    Returns
    -------
    collections.abc.Callable
        Takes a value and says whether it fits. Anything but an object does.
    """
    known = {key: _test(part, root, made) for key, part in schema.get("properties", {}).items()}
    needed, other = schema.get("required", ()), _test(schema.get("additionalProperties", True), root, made)
    name = _test(schema["propertyNames"], root, made) if "propertyNames" in schema else None

    def check(value):
        """
        Check one.

        Parameters
        ----------
        value : object
            Parsed JSON.

        Returns
        -------
        bool
            Whether it fits.
        """
        if type(value) is not dict:
            return True
        for key in needed:
            if key not in value:
                return False
        for key, item in value.items():
            if not known.get(key, other)(item) or (name and not name(key)):
                return False
        return True

    return check
