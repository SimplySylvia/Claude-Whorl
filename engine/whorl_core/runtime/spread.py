"""Keep how long something took each time, in little room, and tell its percentiles."""

import math

STEP = math.log(1.1)
"""How far apart two groups are. A percentile is off by 5% at most."""


def group(ms):
    """
    Choose the group a time falls in.

    Parameters
    ----------
    ms : float
        The time.

    Returns
    -------
    int
        The group's number. It goes up by one when the time goes up by a tenth.
    """
    return math.ceil(math.log(max(ms, 0.001)) / STEP)


def percentile(spread, share):
    """
    Tell how long something took at most, for a share of the times it was done.

    Parameters
    ----------
    spread : dict of int to int
        How many times fell in each group.
    share : float
        The share, such as 0.95.

    Returns
    -------
    float
        The time in milliseconds, in the middle of its group.
    """
    wanted, seen = math.ceil(sum(spread.values()) * share), 0
    for number in sorted(spread):
        seen += spread[number]
        if seen >= wanted:
            return math.exp((number - 0.5) * STEP)
    return 0.0


def say_time(ms):
    """
    Write a time.

    Parameters
    ----------
    ms : float
        The time in milliseconds.

    Returns
    -------
    str
        In milliseconds, or in seconds from one second on.
    """
    return f"{ms / 1000:.1f} s" if ms >= 1000 else f"{ms:.0f} ms" if ms >= 10 else f"{ms:.1f} ms" if ms >= 0.1 else "under 0.1 ms"
