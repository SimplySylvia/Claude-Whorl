"""Find the route and the file in a repo that a trace is about."""

from ..entries.answers import Routes


class Places:
    """
    The routes and the files of a repo.

    Parameters
    ----------
    entries : list of entries.find.Entry
        Where work enters the app.
    files : list of str
        The path of each code file.
    packages : list of str
        The folder of every package.
    """

    def __init__(self, entries, files, packages):
        self.routes, self.found, self.by_end = Routes(entries, packages), {}, {}
        for file in files:
            parts = _parts(file)
            for size in range(1, len(parts) + 1):
                self.by_end.setdefault(parts[-size:], []).append(file)

    def route(self, method, path):
        """
        Find the route that answers at an address.

        Parameters
        ----------
        method : str
            The web method.
        path : str
            The path that was asked for.

        Returns
        -------
        str
            The route's own path. Empty when no route fits, or routes of several apps do.
        """
        answers = self.routes.answer("", method, path, False)
        return answers[0].path if answers else ""

    def file(self, path):
        """
        Find the file in the repo that ran as another.

        Parameters
        ----------
        path : str
            Where the code was when it ran, such as ``/srv/app/dist/orders.js``.

        Returns
        -------
        str
            The file whose path ends the same way, whatever the ending of its name. Empty when none or several do.
        """
        if path not in self.found:
            parts, best = _parts(path.replace("\\", "/")) if "node_modules" not in path else (), []
            for size in range(1, len(parts) + 1):
                best = self.by_end.get(parts[-size:]) or best
            self.found[path] = best[0] if len(best) == 1 else ""
        return self.found[path]

    @staticmethod
    def same_lines(facts):
        """
        Tell whether a line that a trace names is also the line in the repo.

        Parameters
        ----------
        facts : dict
            The span's attributes.

        Returns
        -------
        bool
            True for a TypeScript or Python file. One that was turned into JavaScript has other lines.
        """
        return str(facts.get("code.file.path", facts.get("code.filepath", ""))).endswith((".ts", ".tsx", ".py"))


def _parts(path):
    """
    Split a path.

    Parameters
    ----------
    path : str
        The path.

    Returns
    -------
    tuple of str
        Its parts, the last one without its ending.
    """
    *folders, name = path.split("/")
    return (*folders, name.rpartition(".")[0] or name) if name else ()
