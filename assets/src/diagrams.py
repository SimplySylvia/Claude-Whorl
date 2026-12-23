#!/usr/bin/env python3
"""Draw the README's diagram in a light and a dark version from one layout, so the two never drift apart.

It writes ``assets/layers-light.svg`` and ``assets/layers-dark.svg``: a checkout in the sample shop, followed down the
four zoom layers. Run it again after changing it: ``python3 assets/src/diagrams.py``.
"""
import os
from xml.sax.saxutils import escape

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
W, H = 980, 300
FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

# GitHub's own light and dark palettes and the same teal, as in Claude-Quorum's diagrams.
THEMES = {
    "light": dict(fg="#1f2328", muted="#59636e", line="#d1d9e0", band="#f6f8fa", chip="#ffffff", wire="#818b98",
                  on="#0f8a7e", onfill="#e3f5f2"),
    "dark": dict(fg="#f0f6fc", muted="#9198a1", line="#3d444d", band="#151b23", chip="#0d1117", wire="#6e7681",
                 on="#3fb9a6", onfill="#10302c"),
}

COL_W, GAP, TOP = 218, 28, 12     # one column per layer, and the gap its zoom arrow sits in
BOX_W, BOX_H = 178, 40
ROWS = (92, 160, 228)             # top of each column's three boxes

# Per layer: name, what you see there, and its boxes (label, mono?, on the way down?). Code shows lines instead.
LAYERS = [
    ("System", "the services and how they talk", [("Web app", False, False), ("API gateway", False, True),
                                                  ("Payment service", False, False)]),
    ("Flow", "what one request does", [("Price cart", False, False), ("Charge card", False, True),
                                       ("Emit order.created", False, False)]),
    ("Function", "a function and what it calls", [("chargeCard()", True, True), ("stripe.charges.create", True, False),
                                                  ("log.warn", True, False)]),
    ("Code", "the lines behind the box", []),
]
CODE = [("84", "async function chargeCard("), ("", "  order: Order"), ("", ") {"), ("85", "  const key ="),
        ("", "    `charge-${order.id}`;"), ("", "  ..."), ("90", "  stripe.charges.create("), ("", "  ...")]
LABEL = ("Following a checkout down the map. System: Web app, API gateway, Payment service, with API gateway opened. "
         "Flow: Price cart, Charge card, Emit order.created, with Charge card opened. Function: chargeCard() and the "
         "calls it makes, stripe.charges.create and log.warn, with chargeCard() opened. Code: the lines of chargeCard.")


def draw(theme):
    """Draw the diagram.

    Parameters
    ----------
    theme : str
        A key of ``THEMES``.

    Returns
    -------
    str
        The whole SVG file.
    """
    t, out = THEMES[theme], []

    def text(x, y, s, size, color, weight=400, anchor="start", mono=False):
        """Add a line of text.

        Parameters
        ----------
        x, y : float
            Where it starts, or its middle or end for another anchor.
        s : str
            What it says.
        size : float
            The font size.
        color : str
            A key of the theme.
        weight : int, optional
            The font weight.
        anchor : str, optional
            SVG's ``text-anchor``.
        mono : bool, optional
            Whether to use the code font.
        """
        out.append(f'<text x="{x}" y="{y}" font-family="{MONO if mono else FONT}" font-size="{size}" '
                   f'font-weight="{weight}" fill="{t[color]}" text-anchor="{anchor}" xml:space="preserve">{escape(s)}</text>')

    def rect(x, y, w, h, fill, stroke, r, width=1):
        """Add a rounded box.

        Parameters
        ----------
        x, y : float
            Its top left corner.
        w, h : float
            Its size.
        fill, stroke : str
            Keys of the theme.
        r : float
            The corner radius.
        width : float, optional
            How thick its edge is.
        """
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{t[fill]}" '
                   f'stroke="{t[stroke]}" stroke-width="{width}"/>')

    def arrow(d, color):
        """Add a line that ends in an arrowhead.

        Parameters
        ----------
        d : str
            The SVG path it follows.
        color : str
            A key of the theme that has an arrowhead: ``wire`` or ``on``.
        """
        out.append(f'<path d="{d}" fill="none" stroke="{t[color]}" stroke-width="1.6" stroke-linejoin="round" '
                   f'marker-end="url(#arrow-{color})"/>')

    opened = None                     # height of the box opened in the column before
    for i, (name, sub, boxes) in enumerate(LAYERS):
        x = 12 + i * (COL_W + GAP)
        bx, mid = x + 20, x + COL_W / 2
        rect(x, TOP, COL_W, H - 2 * TOP, "band", "line", 12)
        text(bx, TOP + 32, name, 17, "fg", 700)
        text(bx, TOP + 53, sub, 12.5, "muted")
        if opened:
            arrow(f"M{x - GAP - 16},{opened} H{x - 5}", "on")
        for row, (label, mono, on) in zip(ROWS, boxes):
            rect(bx, row, BOX_W, BOX_H, "onfill" if on else "chip", "on" if on else "line", 8, 1.8 if on else 1)
            text(mid, row + 25, label, 12.5 if mono else 13.5, "fg", 600, "middle", mono)
            if on:
                opened = row + BOX_H / 2
        for a, b in zip(ROWS, ROWS[1:]) if boxes else ():
            arrow(f"M{mid},{a + BOX_H + 3} V{b - 4}", "wire")
        if not boxes:
            rect(x + 10, ROWS[0], COL_W - 20, ROWS[2] + BOX_H - ROWS[0], "chip", "on", 8, 1.8)
            for n, (num, line) in enumerate(CODE):
                y = ROWS[0] + 24 + n * 20
                text(x + 30, y, num, 10.5, "muted", anchor="end", mono=True)
                text(x + 36, y, line, 10.5, "fg", mono=True)

    defs = "".join(
        f'<marker id="arrow-{c}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
        f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{t[c]}"/></marker>' for c in ("wire", "on"))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
            f'aria-label="{escape(LABEL)}"><defs>{defs}</defs>{"".join(out)}</svg>\n')


if __name__ == "__main__":
    for theme in THEMES:
        with open(os.path.join(OUT, f"layers-{theme}.svg"), "w", encoding="utf-8", newline="\n") as f:
            f.write(draw(theme))
