"""Put what Claude said on the map, where it can still be checked."""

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
    An explanation is left out when a box it cites is gone, since nobody can check it any more.
    """
    boxes, said = {box["id"]: box for box in graph["nodes"]}, triage_of(db)
    for finding in findings["findings"]:
        words = said.get(finding["id"])
        if words and boxes.keys() >= set(words["cites"]):
            finding["triage"] = words
    for node, (label, summary) in labels_of(db).items():
        if node in boxes:
            boxes[node]["llm_label"] = label
            if summary:
                boxes[node]["llm_summary"] = summary
