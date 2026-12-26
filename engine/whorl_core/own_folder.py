"""The ``.whorl`` folder in a person's repo."""

# What Whorl writes for itself. The rest of .whorl/ is the team's, to commit (PRD.md, "Files Whorl writes in a repo").
IGNORED = "graph.db*\ngraph.json\nfindings.json\nview/\nhistory/\ndiagrams/\ningest.log\n"


class BadSettings(Exception):
    """The settings can't be used. The message says what is wrong, for the person to read."""


def make_own_folder(folder):
    """
    Make the folder, with a ``.gitignore`` for the files that aren't for committing.

    Parameters
    ----------
    folder : pathlib.Path
        The ``.whorl`` folder. A ``.gitignore`` that is already there is left as it is.

    Returns
    -------
    pathlib.Path
        The folder.
    """
    folder.mkdir(parents=True, exist_ok=True)
    ignore = folder / ".gitignore"
    if not ignore.exists():
        ignore.write_text(IGNORED, encoding="utf-8")
    return folder
