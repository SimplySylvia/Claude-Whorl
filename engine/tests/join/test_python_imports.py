"""Where the imports and calls of Python files lead."""

import pytest

from whorl_core.facts import extract
from whorl_core.join.calls import Calls
from whorl_core.join.modules import MISSING, Modules
from whorl_core.join.settings import Settings

FILES = [
    "api/app/__init__.py", "api/app/mail.py", "api/app/core/__init__.py", "api/app/core/db.py", "api/main.py",
    "lib/src/tools/__init__.py", "x.py",
]  # fmt: skip


@pytest.mark.parametrize(
    ("file", "spec", "found"),
    [
        ("api/main.py", "py:app.mail", "api/app/mail.py"),
        ("api/main.py", "py:app", "api/app/__init__.py"),
        ("api/app/core/db.py", "py:app.mail", "api/app/mail.py"),
        ("api/app/core/db.py", "py:..mail", "api/app/mail.py"),
        ("api/app/core/db.py", "py:.", "api/app/core/__init__.py"),
        ("api/app/mail.py", "py:.gone", MISSING),
        ("api/app/mail.py", "py:core.db", None),
        ("lib/test.py", "py:tools", "lib/src/tools/__init__.py"),
        ("api/app/core/db.py", "py:x", "x.py"),
        ("api/main.py", "py:sqlalchemy.orm", None),
    ],
)
def test_a_python_import_leads_to_a_file(file, spec, found):
    assert Modules(FILES, Settings({})).resolve(file, spec, set()) == found


def leads(files, function="<file>"):
    """
    Follow the calls of one function in ``a.py``.

    Parameters
    ----------
    files : dict of str to str
        What each file holds.
    function : str, optional
        The function.

    Returns
    -------
    list of str
        For each call its kind, the file and the name.
    """
    facts = {path: extract(code.encode(), "py") for path, code in files.items()}
    found, _, _ = Calls(facts, Modules(facts.keys(), Settings({}))).follow("a.py")
    return [" ".join(filter(None, lead[:3])) for lead in found[function]]


@pytest.mark.parametrize(
    ("files", "lead"),
    [
        ({"a.py": "from b import f as g\ng()", "b.py": "def f(): pass"}, "function b.py f"),
        ({"a.py": "import b\nb.f()", "b.py": "def f(): pass"}, "function b.py f"),
        ({"a.py": "from b import *\nf()", "b.py": "def f(): pass"}, "function b.py f"),
        ({"a.py": "from b import *\nlen()", "b.py": ""}, "builtin len"),
        ({"a.py": "from p import f\nf()", "p/__init__.py": "from .f import f", "p/f.py": "def f(): pass"}, "function p/f.py f"),
        ({"a.py": "import p\np.b.f()", "p/__init__.py": "from . import b", "p/b.py": "def f(): pass"}, "function p/b.py f"),
        ({"a.py": "import p.b\np.b.f()", "p/__init__.py": "", "p/b.py": "def f(): pass"}, "function p/b.py f"),
        ({"a.py": "from p import b\nb.f()", "p/b.py": "def f(): pass"}, "function p/b.py f"),
        ({"a.py": "from p import f\nf()", "p/__init__.py": "from .b import f", "p/b.py": "def f(): pass"}, "function p/b.py f"),
        ({"a.py": "from p import f\nf()", "p/__init__.py": "from .b import *", "p/b.py": "def f(): pass"}, "function p/b.py f"),
        ({"a.py": "from b import C\nC()", "b.py": "class C:\n  def __init__(self): pass"}, "function b.py C.__init__"),
        ({"a.py": "from b import C\nC.d()", "b.py": "class C:\n  @classmethod\n  def d(cls): pass"}, "function b.py C.d"),
        ({"a.py": "import requests\nrequests.get(b)"}, "package requests"),
        ({"a.py": "from sqlalchemy.orm import Session\nSession()"}, "package sqlalchemy.orm"),
        ({"a.py": "len(b)"}, "builtin len"),
    ],
)
def test_a_python_call_leads_to_its_function(files, lead):
    assert leads(files)[-1] == lead


def test_a_method_finds_the_others_of_its_object():
    code = "from b import B\nclass A(B):\n  c: B\n  def __init__(self): pass\n"
    code += "  def f(self):\n    self.g()\n    self.h()\n    super().h()\n    self.c.h()\n  def g(self): pass"
    found = leads({"a.py": code, "b.py": "class B:\n  def h(self): pass"}, "A.f")
    assert found == ["function a.py A.g", "function b.py B.h", "function b.py B.h", "function b.py B.h"]
