"""Turn a Python file's code into facts."""

from ..blocks import loop_blocks
from ..notes import read_note
from ..seen import Seen, look_with
from ..syntax import text
from .blocks import PythonWalk
from .classes import read_class
from .imports import is_for_types, read_imports
from .syntax import dotted, is_awaited, names_in, token_hash

TOP = "<file>"
"""The name of the code outside every function, as in a TypeScript file."""

FUNCTIONS = ("function_definition", "lambda")

GIVES = {
    "assignment": "left", "augmented_assignment": "left", "for_in_clause": "left", "for_statement": "left", "named_expression": "name",
    "as_pattern": "alias",
}  # fmt: skip
"""Code that gives a value to a name, with the part where the name is."""

SAID_AGAIN = ("overload", "typing.overload")
"""Decorators of a function that only states types. The real one follows."""


def read_python(code, looks):
    """
    Read the facts in a Python file.

    Parameters
    ----------
    code : bytes
        What the file holds.
    looks : dict of str to collections.abc.Callable
        As in `extract.extract`.

    Returns
    -------
    dict
        The facts, as `extract.extract` gives them.
    """
    import tree_sitter
    import tree_sitter_python

    parser = tree_sitter.Parser(tree_sitter.Language(tree_sitter_python.language()))
    return _Reader(parser.parse(code).root_node).read(looks)


class _Reader:
    """
    One walk over a file's syntax tree.

    Parameters
    ----------
    root : tree_sitter.Node
        The top of the tree.

    Attributes
    ----------
    functions, lines, classes : dict of str to dict
        As in `extract`, by full name.
    imports, passed_on, notes, note_lines : list
        As in `extract`.
    needed : list of tuple of (str, str or None, bool, int)
        Each module that an import statement names, the name taken from it, whether that is outside every function, and the line.
    used : set of str
        The names that code uses while the file loads.
    itself : dict of str to str
        What each method, and each function in one, calls the method's own object.
    repeats : dict of str to int
        How many functions have had each name so far.
    numbers, call_numbers : dict of int to int
        The number of each loop and each call in its function, by its node's id.
    loops : list of tuple of (str, tree_sitter.Node)
        Each loop, with the function it is in.
    places : list of tuple of (str, tree_sitter.Node)
        Each function's full name, with its code.
    calls : dict of str to list of tuple of (int, tree_sitter.Node)
        The calls of each function, with their numbers.
    """

    def __init__(self, root):
        self.root = root
        self.functions, self.lines, self.classes = {}, {}, {}
        self.imports, self.passed_on, self.notes, self.note_lines = [], [], [], []
        self.needed, self.used, self.itself = [], set(), {}
        self.repeats, self.numbers, self.call_numbers, self.loops = {}, {}, {}, []
        self.places, self.calls = [], {}

    def read(self, looks):
        """
        Walk the tree in the order the code is written.

        Parameters
        ----------
        looks : dict of str to collections.abc.Callable
            As in `extract.extract`.

        Returns
        -------
        dict
            The file's facts.
        """
        self._add(TOP, self.root, self.root)
        # Each entry: a node, the function it is in, what comes before a name declared there, and the loop it is in.
        waiting = [(self.root, TOP, "", None)]
        while waiting:
            node, function, prefix, loop = waiting.pop()
            if node.type == "comment" and (note := read_note(node)) is not None:
                self.notes.append(note)
                self.note_lines.append([node.start_point.row + 1, node.end_point.row + 1])
            waiting.extend(reversed(self._visit(node, function, prefix, loop)))
        for function, node in self.loops:
            fact = self.functions[function]["loops"][self.numbers[node.id]]
            fact["hash"] = token_hash(node)
            fact["blocks"], lines, fact["dead"], dead_lines = loop_blocks(node, self.numbers, PythonWalk)
            self.lines[function]["blocks"].append(lines)
            self.lines[function]["dead"].append(dead_lines)
        given = [name for item in self.imports for name in item["names"]]
        for facts in self.functions.values():
            facts["names"] = sorted(set(facts["names"]))
        needs, need_lines = self._needs()
        loops = [(function, self.numbers[node.id], node) for function, node in self.loops]
        clues, clue_lines = look_with(looks, Seen(self.root, self.places, loops, self.calls, None))
        return {
            "functions": self.functions,
            "classes": self.classes,
            "imports": self.imports,
            "exports": {name: name for name in sorted({*self.functions[TOP]["names"], *given})},
            "passed_on": self.passed_on,
            "needs": needs,
            "broken": self.root.has_error,
            "notes": self.notes,
            "clues": clues,
            "lines": self.lines,
            "need_lines": need_lines,
            "note_lines": self.note_lines,
            "clue_lines": clue_lines,
        }

    def _needs(self):
        """
        Say when the file needs each of its imports.

        Returns
        -------
        list of dict
            As `needs.needs` gives them, with ``name`` for a name that is taken from the module. Taking one is a ``load``: Python looks
            it up right there. A module as a whole is only that when code uses it while the file loads. An import in a function is
            ``inside``: it doesn't happen until the function runs.
        list of int
            Their lines.
        """
        found, lines = [], []
        for module, name, outside, line in self.needed:
            own = module.removeprefix("py:").partition(".")[0]
            early = name is not None or own in self.used
            use = ("load" if early else "later") if outside else "inside"
            found.append({"from": module, "use": use, **({"name": name} if name else {})})
            lines.append(line)
        return found, lines

    def _visit(self, node, function, prefix, loop):
        """
        Write down what one node says.

        Parameters
        ----------
        node : tree_sitter.Node
            The node.
        function : str
            The full name of the function it is in.
        prefix : str
            What comes before a name declared here.
        loop : int or None
            The number of the loop it is in.

        Returns
        -------
        list of tuple of (tree_sitter.Node, str, str, int or None)
            The nodes inside it, each with the same three.
        """
        kind = node.type
        if kind in ("import_statement", "import_from_statement"):
            self._import(node, function == TOP)
            return []
        if kind in ("future_import_statement", "type"):
            return []
        if kind == "if_statement" and is_for_types(node):
            return [(part, function, prefix, loop) for part in node.children_by_field_name("alternative")]
        if kind == "decorated_definition":
            made = node.child_by_field_name("definition")
            said = [part for part in node.named_children if part.type == "decorator"]
            if any(text(part)[1:].strip() in SAID_AGAIN for part in said):
                return []
            return [*((part, function, prefix, loop) for part in said), (made, function, prefix, loop)]
        if kind in FUNCTIONS:
            return self._function(node, function, prefix, loop)
        if kind == "class_definition":
            name = text(node.child_by_field_name("name"))
            self.functions[function]["names"].append(name)
            self.classes.setdefault(prefix + name, read_class(node))
            around = [(part, function, prefix, loop) for part in node.named_children if part.type == "argument_list"]
            return [*around, (node.child_by_field_name("body"), function, f"{prefix}{name}.", loop)]
        if kind in GIVES and not prefix.endswith("."):
            self.functions[function]["names"].extend(names_in(node.child_by_field_name(GIVES[kind])))
        if kind in ("for_statement", "while_statement"):
            inside = self._loop(node, function, loop)
            once = [node.child_by_field_name(part) for part in ("right", "alternative")]  # these run before and after all turns
            return [(part, function, prefix, loop if part in once else inside) for part in node.named_children]
        if kind == "yield" and function != TOP:
            self.functions[function]["generator"] = True
        elif kind == "call":
            self._call(node, function, loop)
        elif kind == "identifier" and function == TOP:
            self.used.add(text(node))
        return [(part, function, prefix, loop) for part in node.named_children]

    def _import(self, node, outside):
        """
        Write down an import statement.

        Parameters
        ----------
        node : tree_sitter.Node
            The statement.
        outside : bool
            Whether it is outside every function.
        """
        found, needed = read_imports(node)
        for module, names in found:
            if names == {"*": "*"}:
                self.passed_on.append({"as": "*", "name": "*", "from": module})
            else:
                self.imports.append({"from": module, "names": names})
        self.needed += [(module, name, outside, node.start_point.row + 1) for module, name in needed]

    def _function(self, node, function, prefix, loop):
        """
        Write down a function.

        Parameters
        ----------
        node : tree_sitter.Node
            A ``def`` or a ``lambda``.
        function, prefix, loop : str, str, int or None
            As in `_visit`.

        Returns
        -------
        list of tuple of (tree_sitter.Node, str, str, int or None)
            As in `_visit`. What a parameter is by default is worked out outside the function.
        """
        whole = node.parent if node.parent.type == "decorated_definition" else node
        listed = node.child_by_field_name("parameters")
        if node.type == "lambda":
            name = _lambda_name(node)
        else:
            name = text(node.child_by_field_name("name"))
            if not prefix.endswith("."):
                self.functions[function]["names"].append(name)
        full = self._add(prefix + name, node, whole, loop)
        self.functions[full]["arrow"] = "/" in full
        first = names_in(listed)[:1]
        is_static = whole is not node and any(text(part)[1:].strip() == "staticmethod" for part in whole.named_children[:-1])
        if prefix.endswith(".") and node.type != "lambda" and first and not is_static:
            self.itself[full] = first[0]
        elif function in self.itself:
            self.itself[full] = self.itself[function]
        values = [part.child_by_field_name("value") for part in (listed.named_children if listed is not None else ())]
        inside = [(value, function, prefix, loop) for value in values if value is not None]
        return [*inside, (node.child_by_field_name("body"), full, full + "/", None)]

    def _add(self, name, node, whole, loop=None):
        """
        Start the facts of a function.

        Parameters
        ----------
        name : str
            Its full name. A second one with the same name becomes ``name~2``.
        node : tree_sitter.Node
            The function.
        whole : tree_sitter.Node
            The same with its decorators.
        loop : int, optional
            The number of the loop it is made in, in the function around it.

        Returns
        -------
        str
            The name it got.
        """
        number = self.repeats[name] = self.repeats.get(name, 0) + 1
        name = name if number == 1 else f"{name}~{number}"
        self.places.append((name, node))
        self.functions[name] = {
            "hash": token_hash(whole) if node is not self.root else "",
            "named": False,
            "arrow": False,
            "async": any(child.type == "async" for child in node.children),
            "generator": False,
            "loop": loop,
            "handed": self._handed(node),
            "names": names_in(node.child_by_field_name("parameters")),
            "calls": [],
            "loops": [],
        }
        at = [whole.start_point.row + 1, whole.end_point.row + 1]
        self.lines[name] = {"at": at, "calls": [], "loops": [], "blocks": [], "dead": []}
        return name

    def _handed(self, node):
        """
        Find the call that a ``lambda`` is handed to.

        Parameters
        ----------
        node : tree_sitter.Node
            The function.

        Returns
        -------
        int or None
            The call's number in the function around it.
        """
        around = node.parent
        while around is not None and around.type not in FUNCTIONS and around.type != "class_definition":
            if around.id in self.call_numbers:
                return self.call_numbers[around.id]
            around = around.parent
        return None

    def _loop(self, node, function, inside):
        """
        Write down a loop.

        Parameters
        ----------
        node : tree_sitter.Node
            The loop.
        function : str
            The function it is in.
        inside : int or None
            The number of the loop around it.

        Returns
        -------
        int
            Its own number in the function.
        """
        loops = self.functions[function]["loops"]
        kind = "while" if node.type == "while_statement" else "for-in"
        loops.append({"kind": kind, "in": inside, "await": any(child.type == "async" for child in node.children)})
        self.lines[function]["loops"].append([node.start_point.row + 1, node.child_by_field_name("body").end_point.row + 1])
        self.loops.append((function, node))
        self.numbers[node.id] = len(loops) - 1
        return len(loops) - 1

    def _call(self, node, function, loop):
        """
        Write down a call.

        Parameters
        ----------
        node : tree_sitter.Node
            The call.
        function : str
            The function it is in.
        loop : int or None
            The number of the loop it is in.
        """
        to = dotted(node.child_by_field_name("function"), self.itself.get(function))
        if to == "super":  # super() says whose method comes next, and that call is noted by itself
            return
        calls = self.functions[function]["calls"]
        self.call_numbers[node.id] = len(calls)
        self.calls.setdefault(function, []).append((len(calls), node))
        calls.append({"to": to, "how": "call", "loop": loop, "await": is_awaited(node)})
        self.lines[function]["calls"].append(node.start_point.row + 1)


def _lambda_name(node):
    """
    Name a ``lambda`` by what it is given to.

    Parameters
    ----------
    node : tree_sitter.Node
        The function.

    Returns
    -------
    str
        ``total`` for ``total = lambda …``. In angle brackets where no code can call it by that name: ``<key>`` for ``key=lambda …``
        and ``<map>`` for one that is handed to ``map``.
    """
    around = node.parent
    if around.type == "assignment" and around.child_by_field_name("left").type == "identifier":
        return text(around.child_by_field_name("left"))
    if around.type == "keyword_argument":
        return f"<{text(around.child_by_field_name('name'))}>"
    if around.type == "argument_list":
        return f"<{dotted(around.parent.child_by_field_name('function')).rpartition('.')[2]}>"
    return "<function>"
