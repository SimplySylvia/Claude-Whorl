"""Note, while a file is read, the code in it that lets work into the app."""

from .exports import look_at_exports
from .jobs import look_at_jobs
from .nest import look_at_nest
from .routers import look_at_routers
from .runs import look_at_values

NOTED_AS = "entries"
"""What the clues are kept under, where a rule has its id."""


def look(seen):
    """
    Find what may let work in, and the values it is made of.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        ``is`` in its data says what each one is. A file doesn't know its own path here, or what is in others, so `find`
        decides which of them are entries.
    """
    yield from look_at_exports(seen)
    yield from look_at_values(seen)
    yield from look_at_routers(seen)
    yield from look_at_nest(seen)
    yield from look_at_jobs(seen)
