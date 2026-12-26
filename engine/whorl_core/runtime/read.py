"""Read a file of traces into the store."""

from ..entries.find import entries
from .kept import keep, runtime, seen
from .otlp import NotTraces, read_spans
from .places import Places
from .total import total


def read_traces(root, db, path, hours):
    """
    Add up a file of traces and keep the result.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    db : sqlite3.Connection
        The repo's map, from `store.update.update`.
    path : pathlib.Path
        The file, as `otlp.read_spans` takes it.
    hours : int
        How far back to go from the newest span in it.

    Returns
    -------
    total.Totals
        What it adds up to.
    list of kept.Seen
        What there is to see from this file, with what an earlier read of it left from older hours.

    Raises
    ------
    otlp.NotTraces
        When the file can't be read as traces, or has none. Nothing is changed then.
    """
    files = [file for (file,) in db.execute("SELECT path FROM files WHERE kind != 'settings'")]
    packages = [file.removesuffix("package.json") for (file,) in db.execute("SELECT path FROM files WHERE path LIKE '%package.json'")]
    totals = total(read_spans(path), Places(entries(db), files, packages), hours)
    if not totals.spans:
        raise NotTraces(f"{path} has no traces in it")
    name = str(path.resolve())
    with runtime(root / ".whorl") as numbers:
        keep(numbers, name, "otel", totals)
        return totals, seen(numbers, name)
