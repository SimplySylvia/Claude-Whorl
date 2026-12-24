"""Find the box that a rule talks about."""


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
