"""Put what Claude said on the map, where it can still be checked."""

from ..names.keys import key_of_app, key_of_code, key_of_flow
from ..page.parts import pictures_of
from ..store.words import labels_of, triage_of


def add_words(db, graph, findings):
    """
    Add Claude's explanations to the findings, and its names to the boxes.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    graph : dict
        What graph.json holds. Its boxes are changed.
    findings : dict
        What findings.json holds. Its findings are changed.

    Notes
    -----
    An explanation is left out when a box it cites is gone, since nobody can check it any more. A name stays when the
    code is another one now, and is marked as old.
    """
    boxes, said = {box["id"]: box for box in graph["nodes"]}, triage_of(db)
    for finding in findings["findings"]:
        words = said.get(finding["id"])
        if words and boxes.keys() >= set(words["cites"]):
            finding["triage"] = words
    named = {node: said for node, said in labels_of(db).items() if node in boxes}
    keys = _Keys(graph) if named else None
    for node, said in named.items():
        boxes[node]["llm_label"] = said.label
        if said.summary:
            boxes[node]["llm_summary"] = said.summary
        if said.key and said.key != keys.of(boxes[node]):
            boxes[node]["llm_old"] = True


class _Keys:
    """
    The keys that names given today would get.

    Parameters
    ----------
    graph : dict
        What graph.json holds.
    """

    def __init__(self, graph):
        self.pictures, self.sources = pictures_of(graph), graph["sources"]

    def of(self, box):
        """
        Make the key for a box.

        Parameters
        ----------
        box : dict
            The box.

        Returns
        -------
        str
            The key, from `names.keys`.
        """
        picture = self.pictures[box["id"].partition("#")[0]]
        graph = picture["graph"]
        if graph["kind"] == "system":
            return key_of_app(box, picture["nodes"], picture["edges"])
        if graph["kind"] == "flow":
            return key_of_flow(picture["nodes"])
        home = self.pictures[graph.get("code_of", graph["id"])]["graph"]
        return key_of_code(self.sources[home["file"]]["lines"][home["start_line"] - 1 : home["end_line"]])
