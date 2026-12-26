"""Know every box of a map that stands for a flow, a function, a call or a service."""


class Boxes:
    """
    The boxes of a map, to look them up by what they stand for.

    Parameters
    ----------
    graph : dict
        What graph.json holds.
    """

    def __init__(self, graph):
        self.kinds, self.base = {}, {}
        for picture in graph["graphs"]:
            self.kinds[picture["id"]] = picture["kind"]
            self.base[picture["id"]] = picture.get("code_of", picture["id"])
        self.of_flow, self.of_function, self.of_step, self.over = {}, {}, {}, {}
        self.system, starts = [], {}
        for box in graph["nodes"]:
            picture, opens = box["id"].partition("#")[0], box.get("opens", [])
            if self.kinds[picture] == "system":
                self.system.append(box)
            if "entry" in box.get("tags", ()) and self.kinds[picture] == "flow":
                self.of_flow.setdefault(picture, []).append(box["id"])
                starts[picture] = opens
            else:
                self._note(box, picture, opens)
        for picture, opens in starts.items():  # a flow shows the calls of the function that it starts with
            for function in opens:
                self.of_step.setdefault(function, {}).update(self._lines_of(graph, picture, function))

    def _note(self, box, picture, opens):
        """
        Note what a box stands for.

        Parameters
        ----------
        box : dict
            The box.
        picture : str
            The id of its picture.
        opens : list of str
            The pictures it opens.
        """
        kinds = {self.kinds.get(one) for one in opens}
        if box["kind"] == "flow" and kinds == {"flow"} and len(opens) == 1:
            self.of_flow.setdefault(opens[0], []).append(box["id"])
        elif "flows-index" in kinds:
            self.over[box["id"]] = [one for one in opens if self.kinds[one] == "flows-index"]
        if kinds == {"function"} and len(opens) == 1:
            self.of_function.setdefault(opens[0], []).append(box["id"])
        elif box["id"] == f"{picture}#fn":
            self.of_function.setdefault(picture, []).append(box["id"])
        elif "same_as" in box:
            self.of_function.setdefault(box["same_as"].partition("#")[0], []).append(box["id"])
        for line in box.get("lines", ()):
            self.of_step.setdefault(self.base[picture], {}).setdefault((line, box["label"]), []).append(box["id"])

    def _lines_of(self, graph, picture, function):
        """
        Add the steps of a flow to those of its function.

        Parameters
        ----------
        graph : dict
            What graph.json holds.
        picture : str
            The id of the flow's picture.
        function : str
            That of the function's.

        Returns
        -------
        dict of tuple of (int, str) to list of str
            The boxes of each call, by its line and its label.
        """
        return {at: [*self.of_step.get(function, {}).get(at, ()), *boxes] for at, boxes in self.of_step.pop(picture, {}).items()}

    def app(self, file):
        """
        Find the app that a file belongs to.

        Parameters
        ----------
        file : str
            The file.

        Returns
        -------
        str or None
            The id of its box on the first picture. None when it is in no app's folder.
        """
        found = [(len(path), box["id"]) for box in self.system if (path := _folder(box)) is not None and file.startswith(path)]
        return max(found)[1] if found else None

    def service(self, kind, fits):
        """
        Find a database, a queue or an outside service on the first picture.

        Parameters
        ----------
        kind : str
            The kind of box.
        fits : collections.abc.Callable
            Told a label, says whether it is the one.

        Returns
        -------
        str or None
            The id of its box, or None when none or several fit.
        """
        found = [box["id"] for box in self.system if box["kind"] == kind and fits(box["label"])]
        return found[0] if len(found) == 1 else None

    def lists(self, flows):
        """
        Find the boxes that lead to flows through lists.

        Parameters
        ----------
        flows : collections.abc.Iterable of str
            The ids of the flows.

        Returns
        -------
        dict of str to set of str
            The flows below each such box, by the box's id. Those of the first picture aren't there, as `app` has them.
        """
        inside = {}
        for flow in flows:
            for box in self.of_flow.get(flow, ()):
                inside.setdefault(box.partition("#")[0], set()).add(flow)
        nested = {}
        for box, lists in self.over.items():
            nested.setdefault(box.partition("#")[0], []).append((box, lists))

        def below(picture, seen=()):
            """
            Gather the flows below a list.

            Parameters
            ----------
            picture : str
                The list's id.
            seen : tuple of str, optional
                The lists above it.

            Returns
            -------
            set of str
                The flows.
            """
            found = set(inside.get(picture, ()))
            for _, lists in nested.get(picture, ()) if picture not in seen else ():
                found |= {flow for one in lists for flow in below(one, (*seen, picture))}
            return found

        over = {box: {flow for one in lists for flow in below(one)} for box, lists in self.over.items()}
        return {box: found for box, found in over.items() if found and self.kinds[box.partition("#")[0]] != "system"}


def _folder(box):
    """
    Get the folder of an app.

    Parameters
    ----------
    box : dict
        A box of the first picture.

    Returns
    -------
    str or None
        The folder with a ``/`` at the end, or nothing for the whole repo. None when the box isn't an app.
    """
    if box["kind"] != "service":
        return None
    path = box["repo"]["path"].rstrip("/")
    return "" if path == "." else f"{path}/"
