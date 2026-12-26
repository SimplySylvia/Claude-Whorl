"""Turn an SVG into a PNG, without a browser."""

from ..packages import DRAWING, ready
from .text import FONTS

SHARP = 2
"""How many pixels of the PNG stand for one of the picture, so that it is sharp on every screen."""


def png(svg, tell=lambda message: None):
    """
    Draw an SVG.

    Parameters
    ----------
    svg : str
        The SVG.
    tell : collections.abc.Callable, optional
        Called with a line for the person before the drawing package is installed.

    Returns
    -------
    bytes
        The PNG. The same SVG gives the same bytes.

    Raises
    ------
    packages.PackagesMissing
        When the package can't be installed.
    """
    ready(tell, DRAWING)
    import resvg_py

    fonts = [str(file) for file in sorted(FONTS.glob("*.ttf"))]
    return bytes(resvg_py.svg_to_bytes(svg_string=svg, zoom=SHARP, skip_system_fonts=True, font_files=fonts))
