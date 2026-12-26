"""Check that every id in a graph.json leads somewhere.

The schema says what each field may hold. It can't say that a wire joins two boxes that exist, so that is here.
"""

from .repeats import repeats

# The parts of `runtime` that name boxes, and the fields that do.
RUNTIME_BOXES = {
    "metrics": ("node",),
    "edges": ("from", "to"),
    "log_patterns": ("node",),
    "db_queries": ("from", "to"),
    "db_labels": ("node",),
    "db_schema": ("table",),
}


def problems(graph):
    """
    List every link in a graph.json that leads nowhere.

    Parameters
    ----------
    graph : dict
        A graph.json that fits its schema.

    Returns
    -------
    list of str
        One line per problem, as ``where: what``.
    """
    return GraphLinks(graph).check()


def picture_of(node_id):
    """
    Name the picture a box is on.

    Parameters
    ----------
    node_id : str
        A box's id, ``<picture>#<box>``.

    Returns
    -------
    str
        The part before the ``#``.
    """
    return node_id.split("#")[0]


class GraphLinks:
    """
    The link checks of one graph.json.

    Parameters
    ----------
    graph : dict
        A graph.json that fits its schema.

    Attributes
    ----------
    graph : dict
        The same.
    pictures : set of str
        Every picture's id.
    boxes : set of str
        Every box's id.
    states : dict of str to set of str
        The names of each state machine's states, by the machine's id.
    found : list of str
        The problems so far.
    """

    def __init__(self, graph):
        self.graph = graph
        self.pictures = {g["id"] for g in graph["graphs"]}
        self.boxes = {n["id"] for n in graph["nodes"]}
        self.states = {m["id"]: {s["name"] for s in m["states"]} for m in graph["machines"]}
        self.found = []

    def check(self):
        """
        Run every check, in the order the file's sections come in.

        Returns
        -------
        list of str
            The problems, as ``where: what``.
        """
        for name in ("graphs", "nodes", "loops", "machines"):
            self.found += repeats(name, self.graph[name])
        self.check_pictures()
        self.check_boxes()
        self.check_wires()
        self.check_loops()
        self.check_machines()
        for node_id in self.graph.get("changed", []):
            self.need_box("changed", node_id)
        self.check_runtime()
        self.check_playthroughs()
        return self.found

    def need_picture(self, where, graph_id):
        """
        Note a problem unless there is such a picture.

        Parameters
        ----------
        where : str
            What refers to it.
        graph_id : str
            The picture's id.
        """
        if graph_id not in self.pictures:
            self.found.append(f"{where}: no graph is called {graph_id}")

    def need_box(self, where, node_id):
        """
        Note a problem unless there is such a box.

        Parameters
        ----------
        where : str
            What refers to it.
        node_id : str
            The box's id.
        """
        if node_id not in self.boxes:
            self.found.append(f"{where}: no box is called {node_id}")

    def need_state(self, where, machine_id, state=None):
        """
        Note a problem unless there is such a state machine, and such a state in it.

        Parameters
        ----------
        where : str
            What refers to it.
        machine_id : str
            The machine's id.
        state : str, optional
            The state's name. By default, only the machine is looked for.
        """
        if machine_id not in self.states:
            self.found.append(f"{where}: no machine is called {machine_id}")
        elif state is not None and state not in self.states[machine_id]:
            self.found.append(f"{where}: machine {machine_id} has no state called {state}")

    def check_pictures(self):
        """Check the picture each picture shows the code of, and that a region's boxes are on its own picture."""
        for g in self.graph["graphs"]:
            where = f"graph {g['id']}"
            if "code_of" in g:
                self.need_picture(where, g["code_of"])
            for region in g.get("regions", []):
                for node_id in region["nodes"]:
                    self.need_box(f"{where}, region {region['id']}", node_id)
                    if picture_of(node_id) != g["id"]:
                        self.found.append(f"{where}, region {region['id']}: {node_id} is on another graph")

    def check_boxes(self):
        """Check the picture each box is on, the ones it opens, and the boxes it leads to."""
        for n in self.graph["nodes"]:
            where = f"box {n['id']}"
            self.need_picture(where, picture_of(n["id"]))
            for graph_id in n.get("opens", []):
                self.need_picture(where, graph_id)
            if "same_as" in n:
                self.need_box(where, n["same_as"])
            for use in n.get("table", {}).get("uses", []):
                if "node" in use:
                    self.need_box(where, use["node"])

    def check_wires(self):
        """Check that a wire joins two boxes of one picture."""
        for e in self.graph["edges"]:
            where = f"wire {e['from']} > {e['to']}"
            self.need_box(where, e["from"])
            self.need_box(where, e["to"])
            if picture_of(e["from"]) != picture_of(e["to"]):
                self.found.append(f"{where}: joins two graphs")

    def check_loops(self):
        """Check the boxes a loop goes through and leaves by."""
        for loop in self.graph["loops"]:
            for node_id in [n for boxes in loop["witnesses"].values() for n in boxes] + loop["exits"]:
                self.need_box(f"loop {loop['id']}", node_id)

    def check_machines(self):
        """Check a state machine's own states, and the boxes and pictures that use it."""
        for m in self.graph["machines"]:
            where, writers = f"machine {m['id']}", m.get("writers", [])
            self.need_picture(where, m["id"])
            used = [m["initial"]] if "initial" in m else []
            used += [t[end] for t in m["transitions"] for end in ("from", "to")]
            used += [w["to"] for w in writers]
            known = {*self.states[m["id"]], "*"}  # * is any state
            self.found += [f"{where}: no state is called {s}" for s in dict.fromkeys(used) if s not in known]
            for node_id in m.get("services", []) + [w["node"] for w in writers]:
                self.need_box(where, node_id)
            for f in m.get("functions", []):
                self.need_picture(where, f["graph"])

    def check_runtime(self):
        """Check the boxes and states that production data is pinned to."""
        runtime = self.graph.get("runtime", {})
        for part, fields in RUNTIME_BOXES.items():
            for item in runtime.get(part, []):
                for field in fields:
                    if field in item:
                        self.need_box(f"runtime {part}", item[field])
        for q in runtime.get("db_queries", []):
            if "writes_state" in q:
                write = q["writes_state"]
                self.need_state(f"runtime db_queries {q.get('from', q['to'])}", write["machine"], write["to"])
        for table in runtime.get("db_schema", []):
            if "machine" in table:
                self.need_state(f"runtime db_schema {table['table']}", table["machine"])
        for trace in runtime.get("traces", []):
            for span in trace["spans"]:
                if "node" in span:
                    self.need_box(f"trace {trace['id']}", span["node"])

    def check_playthroughs(self):
        """Check the pictures a playthrough starts from, and the box and state of each of its steps."""
        for play in self.graph.get("playthroughs", []):
            where, machine = f"playthrough {play['id']}", play.get("machine")
            if machine is not None:
                self.need_state(where, machine)
            for graph_id in play.get("starts_for", []):
                self.need_picture(where, graph_id)
            for i, step in enumerate(play["steps"], 1):
                for field in ("node", "from"):
                    if field in step:
                        self.need_box(f"{where}, step {i}", step[field])
                if "state" in step and machine is not None:
                    self.need_state(f"{where}, step {i}", machine, step["state"])
