"""Find every rule there is. A rule is a file here named for its id, so adding the file is all it takes."""

import hashlib
import importlib
import pkgutil
import re
from pathlib import Path

from ..entries import look as entries
from ..flows import replies
from ..machines import look as states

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

LOOKS = {**{rule.id: rule.look for rule in RULES if rule.look}, states.NOTED_AS: states.look, entries.NOTED_AS: entries.look}
LOOKS[replies.NOTED_AS] = replies.look
"""What each rule does with a file while it is read, for the rules that need it. The States view and the flows need one too."""

HERE = (Path(__file__).parent, Path(states.__file__).parent, Path(entries.__file__).parent, Path(replies.__file__).parent)
"""The folders whose code looks at files."""

VERSION = hashlib.sha256(
    b"\0".join(file.read_bytes().replace(b"\r\n", b"\n") for folder in HERE for file in sorted(folder.glob("*.py")))
).hexdigest()[:8]
"""Changes when the code of the rules does, so that nothing an older one saw is used."""
