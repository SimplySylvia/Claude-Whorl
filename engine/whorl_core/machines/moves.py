"""Work out how a state machine goes from one state to the next."""

from typing import NamedTuple

ANY = None
"""Where a move starts when the code doesn't look at the state first."""


class Move(NamedTuple):
    """
    A way from one state to another.

    Attributes
    ----------
    start : str or None
        The state before. `ANY` when it can be more than the code says.
    end : str
        The state after.
    never : tuple of str
        For a move from `ANY`: the states that it doesn't start from.
    uses : tuple of carriers.Use
        The places in the code that make it.
    """

    start: str | None
    end: str
    never: tuple
    uses: tuple

    @property
    def checked(self):
        """
        Tell whether the code looks at the state first.

        Returns
        -------
        bool
            Whether it does.
        """
        return self.start is not ANY or bool(self.never)


class Chart(NamedTuple):
    """
    A machine with its moves.

    Attributes
    ----------
    states : list of str
        Its states: those of its type, and then the others that the code sets.
    start : str or None
        The one it begins in. None when the code doesn't say.
    moves : list of Move
        In the order of the code.
    ends : frozenset of str
        The states that nothing leaves.
    dead : frozenset of str
        Those of its type that no code sets.
    unknown : frozenset of str
        Those that the code sets and its type doesn't have.
    """

    states: list
    start: str | None
    moves: list
    ends: frozenset
    dead: frozenset
    unknown: frozenset


def chart(carrier):
    """
    Work out the states of a machine and the moves between them.

    Parameters
    ----------
    carrier : carriers.Carrier
        The value.

    Returns
    -------
    Chart
        What is known of it. A state that the code only compares with isn't there unless the type has it.
    """
    declared = list(carrier.declared or ()) if carrier.kind != "flags" else []
    made = [use.state for use in carrier.uses if use.how == "makes" and use.state]
    sets = [use for use in carrier.uses if use.how == "sets"]
    written = list(dict.fromkeys([*made, *(use.state for use in sets if use.state)]))
    known = [*declared, *(state for state in written if state not in declared)]
    asked = dict.fromkeys(state for use in sets for state in use.only or () if state not in known)
    states = [*known, *([] if declared else asked)]
    found = {}
    for use in sets:
        if use.state:
            for start in _starts(use, states):
                found.setdefault((start, use.state, () if start is not ANY else use.never), []).append(use)
    moves = [Move(*key, tuple(uses)) for key, uses in found.items()]
    loose = carrier.handed or any(not use.state for use in carrier.uses if use.how != "compares")
    start = carrier.start or (max(made, key=made.count) if made else None)
    return Chart(
        states,
        start if start in states else None,
        moves,
        frozenset() if loose else frozenset(_ends(states, moves, {*written, start})),
        frozenset() if loose or not written else frozenset(declared) - {*written, start},
        frozenset(written) - frozenset(declared) if declared else frozenset(),
    )


def _starts(use, states):
    """
    List the states that a use can start from.

    Parameters
    ----------
    use : carriers.Use
        A place that sets the state.
    states : list of str
        All states.

    Returns
    -------
    list of str or None
        The states, without the one it sets when there are others. `ANY` alone when the code doesn't say.
    """
    if use.only is None:
        return [ANY]
    starts = [state for state in use.only if state in states and state not in use.never]
    return [state for state in starts if state != use.state] or starts or [ANY]


def _ends(states, moves, reached):
    """
    List the states that nothing leaves.

    Parameters
    ----------
    states : list of str
        All states.
    moves : list of Move
        The moves.
    reached : set of str
        The states that the code sets, or starts with.

    Yields
    ------
    str
        A state that is reached, and that no move can start from.
    """
    for state in states:
        leaves = any(move.end != state and (move.start == state or (move.start is ANY and state not in move.never)) for move in moves)
        if state in reached and moves and not leaves:
            yield state
