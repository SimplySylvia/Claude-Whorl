"""Find every rule there is. A rule is a file here named for its id, so adding the file is all it takes."""

import importlib
import pkgutil
import re

RULE_FILE = re.compile(r"wh\d{3}[a-z]?")
"""What the file of a rule is called."""


def _find():
    """
    Load the rules.

    Returns
    -------
    tuple of rule.Rule
        One for each file, by id.

    Raises
    ------
    ValueError
        When a file is named for another rule than the one in it.
    """
    package = importlib.import_module(__package__)
    rules = []
    for name in sorted(found.name for found in pkgutil.iter_modules(package.__path__) if RULE_FILE.fullmatch(found.name)):
        rule = importlib.import_module(f".{name}", __package__).RULE
        if rule.id.lower() != name:
            raise ValueError(f"{name}.py holds rule {rule.id}")
        rules.append(rule)
    return tuple(rules)


RULES = _find()
"""Every rule, by id."""
