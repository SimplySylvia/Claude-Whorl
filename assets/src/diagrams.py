#!/usr/bin/env python3
"""Draw the README's diagram in a light and a dark version from one layout, so the two never drift apart.

- assets/layers-*.svg: one retry loop from the sample shop, seen at each of the four zoom layers.

Run it again after changing it:
    python3 assets/src/diagrams.py
"""
import os
from xml.sax.saxutils import escape

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
W, H = 980, 334
FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

# GitHub's own light and dark palettes, as in Claude-Quorum's diagrams.
THEMES = {
    "light": dict(fg="#1f2328", muted="#59636e", line="#d1d9e0", band="#f6f8fa", chip="#ffffff", wire="#818b98",
                  bad="#cf222e", badfill="#ffebe9"),
    "dark": dict(fg="#f0f6fc", muted="#9198a1", line="#3d444d", band="#151b23", chip="#0d1117", wire="#6e7681",
                 bad="#f85149", badfill="#2d1416"),
}

COL_W, GAP, TOP = 218, 28, 12     # one column per layer, and the gap its zoom arrow sits in
BOX_W, BOX_H = 178, 40
ROWS = (92, 160, 228)             # top of each column's three boxes

# Per layer: name, what a box is, and three boxes (label, mono?, holds the finding?).
LAYERS = [
    ("System", "a box is a service", [("API gateway", False, False), ("Payment service", False, True),
                                      ("Stripe", False, False)]),
    ("Flow", "a box is a step", [("Price cart", False, False), ("Charge card", False, True),
                                 ("Emit order.created", False, False)]),
    ("Function", "a box is a call or a loop", [("chargeCard()", True, False), ("while (true)", True, True),
                                               ("sleep(500)", True, False)]),
    ("Loop", "a box is a few lines", [("while (true)", True, True), ("stripe.charges.create", True, True),
                                      ("catch, sleep(500)", True, True)]),
]
LABEL = ("One retry loop at four zoom layers. System: API gateway, Payment service, Stripe, with Payment service "
         "marked. Flow: Price cart, Charge card, Emit order.created, with Charge card marked. Function: chargeCard(), "
         "while (true), sleep(500), with while (true) marked. Loop: while (true), stripe.charges.create, and the catch "
         "with its sleep, all marked, with a wire from the last back to the first labelled again, forever.")


def draw(theme):
    t, out = THEMES[theme], []

    def text(x, y, s, size, color, weight=400, anchor="start", mono=False):
        out.append(f'<text x="{x}" y="{y}" font-family="{MONO if mono else FONT}" font-size="{size}" '
                   f'font-weight="{weight}" fill="{t[color]}" text-anchor="{anchor}">{escape(s)}</text>')

    def rect(x, y, w, h, fill, stroke, r, width=1):
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{t[fill]}" '
                   f'stroke="{t[stroke]}" stroke-width="{width}"/>')

    def arrow(d, color):
        out.append(f'<path d="{d}" fill="none" stroke="{t[color]}" stroke-width="1.6" stroke-linejoin="round" '
                   f'marker-end="url(#arrow-{color})"/>')

    for i, (name, sub, boxes) in enumerate(LAYERS):
        x = 12 + i * (COL_W + GAP)
        loop = name == "Loop"
        rect(x, TOP, COL_W, H - 2 * TOP, "band", "line", 12)
        bx = x + 12 if loop else x + 20      # the Loop column leaves room for the wire that goes back up
        text(bx, TOP + 32, name, 17, "fg", 700)
        text(bx, TOP + 53, sub, 12.5, "muted")
        mid = bx + BOX_W / 2
        for row, (label, mono, bad) in zip(ROWS, boxes):
            rect(bx, row, BOX_W, BOX_H, "badfill" if bad else "chip", "bad" if bad else "line", 8, 1.8 if bad else 1)
            text(mid, row + 25, label, 12.5 if mono else 13.5, "fg", 600, "middle", mono)
        for a, b in zip(ROWS, ROWS[1:]):
            arrow(f"M{mid},{a + BOX_H + 3} V{b - 4}", "bad" if loop else "wire")
        if loop:
            right = bx + BOX_W
            arrow(f"M{right + 2},{ROWS[2] + 20} H{right + 15} V{ROWS[0] + 20} H{right + 4}", "bad")
            text(mid, ROWS[2] + BOX_H + 24, "again, forever", 12.5, "bad", 600, "middle")
        if i:
            arrow(f"M{x - GAP + 5},{ROWS[1] + 20} H{x - 5}", "bad")
    text(12 + 20, ROWS[2] + BOX_H + 24, "one finding, seen from afar", 12.5, "bad", 600)

    defs = "".join(
        f'<marker id="arrow-{c}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
        f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{t[c]}"/></marker>' for c in ("wire", "bad"))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
            f'aria-label="{escape(LABEL)}"><defs>{defs}</defs>{"".join(out)}</svg>\n')


if __name__ == "__main__":
    for theme in THEMES:
        with open(os.path.join(OUT, f"layers-{theme}.svg"), "w", encoding="utf-8", newline="\n") as f:
            f.write(draw(theme))
