"""What is read from a Python file."""

import pytest

from whorl_core.facts import extract


def facts(code):
    """
    Read Python code.

    Parameters
    ----------
    code : str
        The code.

    Returns
    -------
    dict
        Its facts.
    """
    return extract(code.encode(), "py")


def calls(code, function="<file>"):
    """
    List what a function calls.

    Parameters
    ----------
    code : str
        The code.
    function : str, optional
        The function's full name.

    Returns
    -------
    list of str
        The name of each call, in order.
    """
    return [call["to"] for call in facts(code)["functions"][function]["calls"]]


def drawn(code, number=0):
    """
    Draw a loop's blocks as text.

    Parameters
    ----------
    code : str
        Code with the loop outside any function.
    number : int, optional
        Which loop.

    Returns
    -------
    list of str
        For each block its kind, then where it can go and how.
    """
    loop = facts(code)["functions"]["<file>"]["loops"][number]
    return [" ".join([block["kind"], *(f"{to}:{how}" for to, how in block["next"])]) for block in loop["blocks"]]


@pytest.mark.parametrize(
    ("code", "names"),
    [
        ("def a(): pass", ["a"]),
        ("def a():\n  def b(): pass", ["a", "a/b"]),
        ("class A:\n  def b(self): pass\n  class C:\n    def d(self): pass", ["A.b", "A.C.d"]),
        ("a = lambda: 1", ["a"]),
        ("sorted(a, key=lambda b: b)", ["<key>"]),
        ("map(lambda b: b, c)", ["<map>"]),
        ("if a:\n  def b(): pass\nelse:\n  def b(): pass", ["b", "b~2"]),
        ("@overload\ndef a(b: int): ...\ndef a(b): pass", ["a"]),
    ],
)
def test_each_function_gets_a_name(code, names):
    assert list(facts(code)["functions"])[1:] == names


@pytest.mark.parametrize(
    ("code", "function", "found"),
    [
        ("a(b(), c.d())", "<file>", ["a", "b", "c.d"]),
        ("a().b()", "<file>", ["?.b", "a"]),
        ("class A:\n  def b(self):\n    self.c()\n    super().b()", "A.b", ["this.c", "super.b"]),
        ("class A:\n  @classmethod\n  def b(cls):\n    cls()", "A.b", ["this"]),
        ("class A:\n  @staticmethod\n  def b(c):\n    c.d()", "A.b", ["c.d"]),
        ("class A:\n  def b(self):\n    def c():\n      self.d()", "A.b/c", ["this.d"]),
        ("@app.get('/')\ndef a(b=Depends(c)): d()", "<file>", ["app.get", "Depends"]),
        ("@app.get('/')\ndef a(b=Depends(c)): d()", "a", ["d"]),
        ("a(b for b in c())", "<file>", ["a", "c"]),
    ],
)
def test_calls_are_in_the_function_that_makes_them(code, function, found):
    assert sorted(calls(code, function)) == sorted(found)


def test_a_function_says_how_it_runs():
    found = facts("async def a():\n  await b()\n  async for c in d: yield c\ndef e(): return f()")["functions"]
    assert found["a"]["async"] and found["a"]["generator"] and found["a"]["calls"][0]["await"]
    assert found["a"]["loops"][0]["await"] and found["a"]["loops"][0]["kind"] == "for-in"
    assert not found["e"]["async"] and not found["e"]["generator"] and not found["e"]["calls"][0]["await"]


def test_what_loops_and_what_does_not():
    found = facts("while a:\n  for b in c(): d()\n  else: e()\nf = [g() for h in i]")["functions"]["<file>"]
    assert [(loop["kind"], loop["in"]) for loop in found["loops"]] == [("while", None), ("for-in", 0)]
    assert {call["to"]: call["loop"] for call in found["calls"]} == {"c": 0, "d": 1, "e": 0, "g": None}


@pytest.mark.parametrize(
    ("code", "blocks"),
    [
        ("for a in b:\n  c()\n  d()", ["head 1:yes out:no", "step 0:back"]),
        ("while True:\n  a()", ["head 1:yes", "step 0:back"]),
        ("while a:\n  pass", ["head 0:yes out:no"]),
        (
            "while a:\n  if b: continue\n  elif c: break\n  d()",
            ["head 1:yes out:no", "if 2:yes 3:no", "step 0:continue", "if 4:yes 5:no", "step out:break", "step 0:back"],
        ),
        (
            "while a:\n  try:\n    b()\n  except C:\n    d()\n  else:\n    break\n  finally:\n    e()",
            ["head 1:yes out:no", "try 2:next 3:error", "step out:break", "step 4:next", "step 0:back"],
        ),
        (
            "while a:\n  match b:\n    case 1: c()\n    case _: return",
            ["head 1:yes out:no", "switch 2:1 3:default", "step 0:back", "step return:return"],
        ),
        ("while True:\n  for a in b:\n    return", ["head 1:yes", "loop return:return 0:back"]),
        ("while True:\n  with suppress(A):\n    return\n  b()", ["head 1:yes", "step return:return 2:error", "step 0:back"]),
        ("while True:\n  with a:\n    return", ["head 1:yes", "step return:return"]),
        ("while True:\n  await a()", ["head 1:yes throw:cancelled", "step 0:back"]),
        (
            "while a:\n  try:\n    b()\n  except* C:\n    break",
            ["head 1:yes out:no", "try 2:next 3:error", "step 0:back", "step out:break"],
        ),
        ("try:\n  while True:\n    a()\nexcept B:\n  pass", ["head 1:yes throw:error", "step 0:back"]),
    ],
)
def test_a_python_loop_becomes_blocks(code, blocks):
    assert drawn(code) == blocks


@pytest.mark.parametrize(
    ("code", "dead"),
    [
        ("while a:\n  break\n  b()", ["b()"]),
        ("while a:\n  if False: b()\n  c()", ["b()"]),
        ("while a:\n  with suppress(B):\n    return\n  c()", []),
        ("while a:\n  return\n  yield", []),
        ("while a:\n  raise B\n  'a text'", []),
    ],
)
def test_code_that_never_runs(code, dead):
    assert [one["text"] for one in facts(code)["functions"]["<file>"]["loops"][0]["dead"]] == dead


def test_imports_and_what_they_are_needed_for():
    found = facts(
        "import os\nimport a.b\nimport c.d as e\nfrom .f import g as h\nfrom i import *\nif TYPE_CHECKING:\n  from j import k\n"
        "os.getcwd()\ndef l():\n  from m import n"
    )
    assert {one["from"]: one["names"] for one in found["imports"]} == {
        "py:os": {"os": "*"},
        "py:a": {"a": "*"},
        "py:c.d": {"e": "*"},
        "py:.f": {"h": "g"},
        "py:m": {"n": "n"},
    }
    assert found["passed_on"] == [{"as": "*", "name": "*", "from": "py:i"}]
    uses = {one["from"]: one["use"] for one in found["needs"]}
    assert uses == {"py:os": "load", "py:a.b": "later", "py:c.d": "later", "py:.f": "load", "py:i": "load", "py:m": "inside"}


LAID_OUT = (
    "def a():\n  if b: c()\n  d()",
    "# why\n\ndef a():\n    if b:\n        c()  # so\n    d()",
    "def a():\n  if b:\n    c()\n    d()",
    "@x\ndef a(): pass",
    "def a(): pass",
)
"""The same function twice, one with a line moved into the ``if``, and one with and without a decorator."""


def test_a_hash_follows_the_code_and_not_its_layout():
    of = {code: facts(code)["functions"]["a"]["hash"] for code in LAID_OUT}
    first, same, inside, decorated, plain = (of[code] for code in LAID_OUT)
    assert first == same != inside and decorated != plain


def test_a_class_says_what_it_extends_and_holds():
    code = "class A(b.C):\n  d: E\n  def __init__(self, f: F):\n    self.f = f\n    self.g = G()"
    assert facts(code)["classes"] == {"A": {"extends": "b.C", "fields": {"d": "E", "f": "F", "g": "G"}}}


def test_a_note_for_whorl_is_read():
    assert facts('# whorl-ignore WH001: reason="a worker"\nwhile True: pass')["notes"] == [{"rules": ["WH001"], "reason": "a worker"}]


def test_code_that_is_not_right_is_marked():
    assert facts("def a(:\n  b()")["broken"] and not facts("a()")["broken"]
