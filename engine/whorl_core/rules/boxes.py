"""Find the picture and the box that a rule talks about."""

from ..layout.contents import drawn_in
from ..layout.function import draw_function


def box_at(picture, line):
    """
    Find the box that a line of a loop is drawn in.

    Parameters
    ----------
    picture : dict
        The loop's picture.
    line : int
        The line.

    Returns
    -------
    dict
        The smallest box that has it. The loop's head when none does.
    """
    boxes = [box for box in picture["nodes"][1:] if box.get("lines") and box["lines"][0] <= line <= box["lines"][-1]]
    return min(boxes, key=lambda box: box["lines"][-1] - box["lines"][0], default=picture["nodes"][1])


def function_picture(db, node):
    """
    Draw the picture that shows a function's code.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    node : str
        The function's id.

    Returns
    -------
    dict
        Its own picture, or that of the function around it when it is only handed to a call there.
    """
    return draw_function(db, drawn_in(db, node))


def call_box(picture, line):
    """
    Find the box of a call on a function's picture.

    Parameters
    ----------
    picture : dict
        The function's picture.
    line : int
        The call's line.

    Returns
    -------
    dict
        The box with that line. The function's own when there is none, as for a small call that isn't drawn.
    """
    return next((box for box in picture["nodes"][1:] if line in box["lines"]), picture["nodes"][0])
