"""Read and write what is kept of past commits, in ``.whorl/history/``."""

import base64
import json
import os
import zlib

from ..own_folder import make_own_folder
from ..page.parts import compact

STOPS = "window.WHORL_HISTORY="
"""How the list of commits starts. The rest of its line is JSON."""


class Kept:
    """
    The folder with the changes between commits.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    made_by : str
        What the maps depend on beside the commits: the version of Whorl's code and the settings of the rules. What was kept with
        anything else is left out.

    Attributes
    ----------
    stops : dict of str to dict
        What is known about each commit, by its hash.
    places : dict of str to tuple of (int, int)
        Where the boxes of the first picture stood that are gone today.
    whole : str or None
        The commit that ``whole.js`` has the map of.
    """

    def __init__(self, root, made_by):
        self.folder, self.made_by = make_own_folder(root / ".whorl") / "history", made_by
        self.folder.mkdir(exist_ok=True)
        try:
            text = (self.folder / "stops.js").read_text(encoding="utf-8")
            said = json.loads(text.removeprefix(STOPS).rstrip(";\n"))
            if said["made_by"] != made_by:
                raise ValueError
            self.stops = {stop["id"]: stop for stop in [*said["stops"], *said["beyond"]]}
            self.places = {key: tuple(at) for key, at in said["places"].items()}
            self.whole = said["whole"] if (self.folder / "whole.js").exists() else None
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            self.stops, self.places, self.whole = {}, {}, None

    def step(self, older, newer):
        """
        Get what is kept of the step from one commit to the one before it.

        Parameters
        ----------
        older, newer : str
            Their hashes.

        Returns
        -------
        dict or None
            What `write_step` was given. None when the step has to be made.
        """
        stop = self.stops.get(older)
        there = stop and stop.get("after") == newer and (stop.get("same") or self._place(older).exists())
        return stop if there else None

    def write_step(self, stop, change):
        """
        Keep the step to a commit from the next newer one.

        Parameters
        ----------
        stop : dict
            What the list says about the commit: its ``id``, and ``after``, the newer one's.
        change : dict or None
            From `changes.change`. None when the maps are the same.
        """
        if change is not None:
            self._write(self._place(stop["id"]), f'(window.WHORL_BACK??={{}})["{stop["id"]}"]="{_packed(change, 9)}";\n')

    def write_whole(self, commit, change):
        """
        Keep a whole map to start from, for a page whose own map isn't the one of the newest commit.

        Parameters
        ----------
        commit : str
            The hash of the commit it is of.
        change : dict
            From `changes.change`, from a map with nothing on it.
        """
        self._write(self.folder / "whole.js", f'window.WHORL_WHOLE="{_packed(change, 3)}";\n')
        self.whole = commit

    def write_stops(self, stops, start):
        """
        Write the list of commits.

        Parameters
        ----------
        stops : list of dict
            What is known about each, the newest first.
        start : str
            Why the list ends where it does: ``more`` when it is as long as it was asked to be, ``first``, ``shallow``,
            ``no code``, or ``filling`` when it isn't done.
        """
        listed = {stop["id"] for stop in stops}
        beyond = [stop for id, stop in self.stops.items() if id not in listed] if start == "filling" else []
        about = {"made_by": self.made_by, "start": start, "whole": self.whole}
        said = {**about, "stops": stops, "places": self.places, "beyond": beyond}
        self._write(self.folder / "stops.js", f"{STOPS}{compact(said)};\n")
        self.stops = {stop["id"]: stop for stop in [*stops, *beyond]}

    def tidy(self):
        """Delete the scripts of commits that aren't on the list."""
        for script in self.folder.glob("*.js"):
            if script.stem not in ("stops", "whole", *self.stops):
                script.unlink(missing_ok=True)

    def _place(self, commit):
        """
        Get the script of a commit.

        Parameters
        ----------
        commit : str
            Its hash.

        Returns
        -------
        pathlib.Path
            The script.
        """
        return self.folder / f"{commit}.js"

    def _write(self, path, text):
        """
        Write a script whole.

        Parameters
        ----------
        path : pathlib.Path
            The script.
        text : str
            What it holds.
        """
        half = path.with_suffix(f".{os.getpid()}")
        half.write_text(text, encoding="utf-8", newline="\n")
        half.replace(path)


def _packed(value, level):
    """
    Write a value as short as it gets, for a script.

    Parameters
    ----------
    value : object
        Anything JSON can hold.
    level : int
        How hard to try, from 1 to 9.

    Returns
    -------
    str
        Its JSON, packed with zlib and written in base64.
    """
    return base64.b64encode(zlib.compress(compact(value).encode(), level)).decode()
