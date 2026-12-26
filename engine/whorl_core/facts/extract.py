"""Turn one file's code into facts."""

from .blocks import loop_blocks
from .classes import read_class
from .modules import names_in, read_export, read_import
from .names import class_name, is_key, key_name, made_from, own_name
from .needs import needs
from .notes import read_note
from .python.reader import read_python
from .seen import Seen
from .syntax import called, dotted, is_awaited, text, token_hash, unquoted, unwrapped
from .variables import FUNCTIONS, Variables

VERSION = 21
"""Raise this when the same code would give different facts, so that nothing kept from before is used."""

CLASSES = {"class_declaration", "abstract_class_declaration", "class"}

NAMES = {"identifier", "shorthand_property_identifier", "type_identifier"}
"""A name where it is used. That of a type counts too: a framework may ask for it while the code runs."""

LOOPS = {"for_statement": "for", "while_statement": "while", "do_statement": "do"}

TOP = "<file>"
"""The name of the code outside every function, which runs when the file is loaded."""


def extract(code, language, looks=None):
    """
    Read the facts in a file.

    Parameters
    ----------
    code : bytes
        What the file holds.
    language : str
        ``ts``, ``tsx`` or ``py``.
    looks : dict of str to collections.abc.Callable, optional
        What rules look for in TypeScript, by the rule's id. Each gets a `seen.Seen` and yields a `seen.Clue` for what it sees.

    Returns
    -------
    dict
        The facts, and under ``lines`` where each is. ``whorl_core/facts/README.md`` says what every field holds.

    Notes
    -----
    Windows line ends are read as plain ones, so that a checkout there gives the same facts.
    """
    code = code.replace(b"\r\n", b"\n")
    if language == "py":
        return read_python(code)
    import tree_sitter
    import tree_sitter_typescript

    grammar = tree_sitter_typescript.language_tsx() if language == "tsx" else tree_sitter_typescript.language_typescript()
    parser = tree_sitter.Parser(tree_sitter.Language(grammar))
    root = parser.parse(code).root_node
    return _Reader(root).read(looks or {})


class _Reader:
    """
    One walk over a file's syntax tree.

    Parameters
    ----------
    root : tree_sitter.Node
        The top of the tree.

    Attributes
    ----------
    functions : dict of str to dict
        The facts of each function, by its full name.
    lines : dict of str to dict
        Where each function, call and loop is, by the same names.
    imports, passed_on : list of dict
        As `modules.read_import` and `modules.read_export` write them.
    exports : dict of str to str
        The name here of each thing the file exports.
    statements : list of tuple of (dict or None, tree_sitter.Node)
        Each import statement with what `modules.read_import` gave for it, and each export straight from another module.
    used : list of tuple of (str, tree_sitter.Node)
        Each place with a name in it, with the function it is in. Empty when nothing is imported before it.
    repeats : dict of str to int
        How many functions have had each name so far.
    classes : dict of str to dict
        As `classes.read_class` writes them, by full name.
    notes : list of dict
        As `notes.read_note` writes them.
    note_lines : list of list of int
        The first and last line of each.
    places : list of tuple of (str, tree_sitter.Node)
        Each function's full name, with its code.
    loops : list of tuple of (str, tree_sitter.Node)
        Each loop, with the function it is in.
    numbers : dict of int to int
        The number each loop has in its function, by its node's id.
    call_numbers : dict of int to int
        The same for each call.
    calls : dict of str to list of tuple of (int, tree_sitter.Node)
        The calls of each function, with their numbers.
    kept : dict of int to str
        The full name of each function that a field of a class or an object keeps the wrapped form of, by its node's id.
    """

    def __init__(self, root):
        self.root = root
        self.functions, self.lines, self.places = {}, {}, []
        self.imports, self.passed_on, self.exports = [], [], {}
        self.statements, self.used = [], []
        self.repeats, self.classes, self.kept = {}, {}, {}
        self.notes, self.note_lines = [], []
        self.loops, self.numbers, self.call_numbers, self.calls = [], {}, {}, {}

    def read(self, looks):
        """
        Walk the tree in the order the code is written.

        Parameters
        ----------
        looks : dict of str to collections.abc.Callable
            As in `extract`.

        Returns
        -------
        dict
            The file's facts.
        """
        self._add(TOP, self.root)
        # Each entry: a node, the function it is in, what comes before a name declared there, and the loop it is in.
        waiting = [(self.root, TOP, "", None)]
        while waiting:
            node, function, prefix, loop = waiting.pop()
            if node.type == "import_statement":
                if (found := read_import(node)) is not None:
                    self.imports.append(found)
                    self.statements.append((found, node))
                continue
            if node.type in NAMES and self.statements:
                self.used.append((function, node))
            if node.type == "export_statement":
                count = len(self.passed_on)
                read_export(node, self.exports, self.passed_on)
                if len(self.passed_on) > count:
                    self.statements.append((None, node))
            if node.type == "comment" and (note := read_note(node)) is not None:
                self.notes.append(note)
                self.note_lines.append([node.start_point.row + 1, node.end_point.row + 1])
            inside = self._visit(node, function, prefix, loop)
            waiting.extend((child, *inside) for child in reversed(node.named_children))
        for function, node in self.loops:
            fact = self.functions[function]["loops"][self.numbers[node.id]]
            fact["hash"] = token_hash(node)
            fact["blocks"], lines, fact["dead"], dead_lines = loop_blocks(node, self.numbers)
            self.lines[function]["blocks"].append(lines)
            self.lines[function]["dead"].append(dead_lines)
        for facts in self.functions.values():
            facts["names"] = sorted(set(facts["names"]))
        clues, clue_lines = self._clues(looks)
        needed = needs(self.statements, self.used, TOP)
        return {
            "functions": self.functions,
            "classes": self.classes,
            "imports": self.imports,
            "exports": self.exports,
            "passed_on": self.passed_on,
            "needs": [one for one, _ in needed],
            "broken": self.root.has_error,
            "notes": self.notes,
            "clues": clues,
            "lines": self.lines,
            "need_lines": [line for _, line in needed],
            "note_lines": self.note_lines,
            "clue_lines": clue_lines,
        }

    def _clues(self, looks):
        """
        Let the rules look at the file.

        Parameters
        ----------
        looks : dict of str to collections.abc.Callable
            As in `extract`.

        Returns
        -------
        clues : list of dict
            What each saw: ``rule``, ``function``, ``loop``, ``data`` and ``names``.
        lines : list of list of int
            The lines each is about.
        """
        loops = [(function, self.numbers[node.id], node) for function, node in self.loops]
        seen = Seen(self.root, self.places, loops, self.calls, Variables(self.root))
        clues, lines = [], []
        for rule, look in looks.items():
            for clue in look(seen):
                clues.append({"rule": rule, "function": clue.function, "loop": clue.loop, "data": clue.data, "names": clue.names})
                lines.append(list(clue.lines))
        return clues, lines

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
        tuple of (str, str, int or None)
            The same three for the nodes inside it.
        """
        kind = node.type
        if kind in FUNCTIONS:
            if node.id in self.kept:
                function = self._add(self.kept[node.id], node, loop)
                return function, function + "/", None
            if kind.endswith("_declaration"):  # the key of an object or a class isn't a name the code around it can use
                self.functions[function]["names"].append(own_name(node))
            name = own_name(node)
            if not prefix.endswith(".") and is_key(node):  # { onDrop() {} } makes no name that other code can call
                name = f"<{name}>"
            function = self._add(prefix + name, node, loop)
            return function, function + "/", None
        if kind in CLASSES:
            name = class_name(node)
            self.functions[function]["names"].append(name)
            self.classes.setdefault(prefix + name, read_class(node))
            return function, f"{prefix}{name}.", loop
        if kind in ("pair", "public_field_definition") and prefix.endswith("."):
            value = unwrapped(node.child_by_field_name("value"))
            if value is not None and value.type == "object":
                return function, f"{prefix}{key_name(node)}.", loop
            if value is not None and value.type not in FUNCTIONS:
                if (made := made_from(value)) is not None:  # static show = handled(async (req) => …)
                    self.kept[made.id] = prefix + key_name(node)
                return function, prefix[:-1] + "/", loop
        elif kind == "variable_declarator":
            names = names_in(node.child_by_field_name("name"))
            self.functions[function]["names"].extend(names)
            value = unwrapped(node.child_by_field_name("value"))
            if names and value is not None and value.type == "object":  # const api = { load() {} }
                return function, f"{prefix}{names[0]}.", loop
        elif kind == "catch_clause":
            self.functions[function]["names"].extend(names_in(node.child_by_field_name("parameter")))
        elif kind in LOOPS or kind == "for_in_statement":
            return function, prefix, self._loop(node, function, loop)
        elif kind in ("call_expression", "new_expression"):
            self._call(node, function, loop)
        elif kind in ("jsx_opening_element", "jsx_self_closing_element"):
            name = node.child_by_field_name("name")
            if name is not None and (text(name)[:1].isupper() or "." in text(name)):  # <div> is the browser's own
                self._add_call(node, function, {"to": dotted(name), "how": "jsx", "loop": loop})
        return function, prefix, loop

    def _add(self, name, node, loop=None):
        """
        Start the facts of a function.

        Parameters
        ----------
        name : str
            Its full name. A second one with the same name becomes ``name~2``.
        node : tree_sitter.Node
            The function.
        loop : int, optional
            The number of the loop it is made in, in the function around it.

        Returns
        -------
        str
            The name it got.
        """
        number = self.repeats[name] = self.repeats.get(name, 0) + 1
        if number > 1:
            name = f"{name}~{number}"
        words = {child.type for child in node.children}
        self.functions[name] = {
            "hash": token_hash(node) if node is not self.root else "",
            "named": node.type in ("function_expression", "generator_function") and node.child_by_field_name("name") is not None,
            "arrow": node.type == "arrow_function",
            "async": "async" in words,
            "generator": "*" in words or node.type.startswith("generator"),
            "loop": loop,
            "handed": self._handed(node),
            "names": _parameters(node),
            "calls": [],
            "loops": [],
        }
        at = [node.start_point.row + 1, node.end_point.row + 1]
        self.places.append((name, node))
        self.lines[name] = {"at": at, "calls": [], "loops": [], "blocks": [], "dead": []}
        return name

    def _handed(self, node):
        """
        Find the call that a function is handed to.

        Parameters
        ----------
        node : tree_sitter.Node
            The function.

        Returns
        -------
        int or None
            The call's number in the function around it. An object or a list may stand between them.
        """
        around = node.parent
        while around is not None and around.type not in FUNCTIONS and around.type not in CLASSES:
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
        kind = LOOPS.get(node.type)
        if kind is None:
            kind = "for-of" if any(child.type == "of" for child in node.children) else "for-in"
            self.functions[function]["names"].extend(names_in(node.child_by_field_name("left")))
        loops = self.functions[function]["loops"]
        loops.append({"kind": kind, "in": inside, "await": any(child.type == "await" for child in node.children)})
        self.lines[function]["loops"].append([node.start_point.row + 1, node.end_point.row + 1])
        self.loops.append((function, node))
        self.numbers[node.id] = len(loops) - 1
        return len(loops) - 1

    def _call(self, node, function, loop):
        """
        Write down a call, or an import made while the code runs.

        Parameters
        ----------
        node : tree_sitter.Node
            The call.
        function : str
            The function it is in.
        loop : int or None
            The number of the loop it is in.
        """
        what = called(node)
        if what is not None and what.type == "import":
            given = node.child_by_field_name("arguments").named_children
            if given and given[0].type == "string":
                self.imports.append({"from": unquoted(given[0]), "names": {}, "later": True})
            return
        how = "new" if node.type == "new_expression" else "call"
        self._add_call(node, function, {"to": dotted(what), "how": how, "loop": loop})

    def _add_call(self, node, function, call):
        """
        Add a call to a function's facts.

        Parameters
        ----------
        node : tree_sitter.Node
            Where it is.
        function : str
            The function it is in.
        call : dict
            ``to``, ``how`` and ``loop``.
        """
        call["await"] = is_awaited(node)
        number = self.call_numbers[node.id] = len(self.functions[function]["calls"])
        self.calls.setdefault(function, []).append((number, node))
        self.functions[function]["calls"].append(call)
        self.lines[function]["calls"].append(node.start_point.row + 1)


def _parameters(node):
    """
    List the names of a function's parameters.

    Parameters
    ----------
    node : tree_sitter.Node
        A function.

    Returns
    -------
    list of str
        The names, also those taken out of an object.
    """
    single = node.child_by_field_name("parameter")  # x => x + 1
    listed = node.child_by_field_name("parameters")
    patterns = [single] if single is not None else []
    if listed is not None:
        patterns += [part.child_by_field_name("pattern") for part in listed.named_children if part.type != "comment"]
    return [name for pattern in patterns for name in names_in(pattern)]
