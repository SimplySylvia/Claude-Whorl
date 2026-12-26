"""Note, while a Python file is read, the code in it that lets work into the app, and that hands work on."""

from .asks import look_at_asks
from .django import look_at_django
from .tasks import look_at_tasks
from .values import Values
from .web import look_at_web


def look(seen):
    """
    Find what may let work in or hand it on, and the values it is made of.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        As `entries.look.look` gives them for a TypeScript file.
    """
    values = Values(seen)
    yield from look_at_web(seen, values)
    yield from look_at_django(seen, values)
    yield from look_at_tasks(seen, values)
    yield from look_at_asks(seen, values)
    yield from values.clues()
