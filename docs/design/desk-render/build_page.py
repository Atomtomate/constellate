"""Build concept.html: the render as an embedded WebP, crisp vector stars and HTML names over it.

    python3 build_page.py [render.png]

Reads layout.json (written by scene.py) for where the dial, the arm's sighting ring and the label
cards are, so the overlay stays on the picture when the scene is moved about. Needs Pillow.
"""

import base64
import io
import json
import math
import os
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = "desksample"
FONTS = (
    "https://fonts.googleapis.com/css2?family=Besley:ital,wght@0,400..900;1,400..900&display=swap"
)

# Stars as offsets from the dial's centre, in pixels of the 1600 x 1000 picture (y down), and
# where the name sits: s = right of the star, e = left of it, a = above, b = below.
NAMED = [
    ("Tolliver Dusk", None, None, "s"),  # sits in the arm's sighting ring
    ("Quiet Ordnance", 71, -64, "a"),
    ("Lanternfall", 143, 8, "e"),
    ("Halden Row", 73, 74, "b"),
    ("Paper Tide", -105, 40, "s"),
    ("Mire Atlas", -77, 116, "s"),
]
UNNAMED = [(-5, -72), (151, 68), (35, 158), (-137, 84)]
LINES = [
    ("Tolliver Dusk", 0),
    (0, "Quiet Ordnance"),
    ("Quiet Ordnance", "Lanternfall"),
    ("Halden Row", 1),
    ("Paper Tide", 3),
    ("Mire Atlas", 2),
    ("Paper Tide", "Mire Atlas"),
]
SIGHTED = "Tolliver Dusk"
GOLD = "Halden Row"
CARDS = ["Knowledge", "Sports"]
NAME_OFFSET = {"s": (14, 1), "e": (-13, 1), "a": (0, -23), "b": (6, 27)}
NAME_ANCHOR = {"s": "s", "e": "e", "a": "m", "b": "m"}

CSS = """
.cx-%(k)s{container-type:inline-size;margin:0;background:#1a1715;color:#f4efe8;line-height:1}
.cx-%(k)s .stage{position:relative;width:100%%;aspect-ratio:%(w)d/%(h)d;overflow:hidden;
 background:#1a1715}
.cx-%(k)s .stage>img,.cx-%(k)s .stage>svg{position:absolute;inset:0;width:100%%;height:100%%;
 display:block}
.cx-%(k)s .ln line{stroke:#e9c66f;stroke-opacity:.42;stroke-width:1.1;stroke-linecap:round}
.cx-%(k)s .nm,.cx-%(k)s .card{position:absolute;white-space:nowrap;line-height:1;
 font-family:Besley,Georgia,serif;font-size:clamp(1cqw,12px,1.1cqw)}
.cx-%(k)s .nm{font-weight:500;color:#f4efe8;
 text-shadow:0 0 .22em #040816,0 0 .5em #040816,0 .05em .12em #040816}
.cx-%(k)s .nm.s{transform:translate(0,-50%%)}
.cx-%(k)s .nm.m{transform:translate(-50%%,-50%%)}
.cx-%(k)s .nm.e{transform:translate(-100%%,-50%%)}
.cx-%(k)s .nm.gold{color:#ffd36b;font-weight:700}
.cx-%(k)s .card{transform:translate(-50%%,-50%%);color:#2b2016;font-weight:600;
 letter-spacing:.01em}
"""

DEFS = (
    '<radialGradient id="%(k)s-glow"><stop offset="0" stop-color="#fff3c9" stop-opacity=".85"/>'
    '<stop offset=".28" stop-color="#ffd36b" stop-opacity=".38"/>'
    '<stop offset="1" stop-color="#ffd36b" stop-opacity="0"/></radialGradient>'
    '<radialGradient id="%(k)s-halo"><stop offset="0" stop-color="#dfe8ff" stop-opacity=".5"/>'
    '<stop offset="1" stop-color="#9db4ff" stop-opacity="0"/></radialGradient>'
    '<path id="%(k)s-star" d="M0-1 .15-.15 1 0 .15.15 0 1-.15.15-1 0-.15-.15Z"/>'
)

PAGE = """<section class="cx cx-%(k)s" aria-label="%(label)s">
<style>%(css)s</style>
<div class="stage" id="%(k)s-stage">
<img alt="%(alt)s" width="%(w)d" height="%(h)d" src="%(uri)s">
<svg viewBox="0 0 %(w)d %(h)d" aria-hidden="true" focusable="false"><defs>%(defs)s</defs>
%(lines)s%(stars)s</svg>
%(names)s
%(cards)s
</div>
</section>
"""


def data_uri(path, limit=1_500_000):
    """The picture as a WebP data URI, stepping the quality down until it fits."""
    im = Image.open(path).convert("RGB")
    for q in (97, 95, 92, 90, 86, 82):
        buf = io.BytesIO()
        im.save(buf, "WEBP", quality=q, method=6)
        if buf.tell() <= limit:
            break
    uri = "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode()
    return uri, buf.tell(), q, im.size


def star(x, y, kind):
    """One star as SVG: 'gold' for the highlighted name, 'named' or 'small' otherwise."""
    at = '<g transform="translate(%.1f %.1f)">' % (x, y)
    if kind == "gold":
        return (
            at
            + '<circle r="30" fill="url(#%s-glow)"/>' % KEY
            + '<use href="#%s-star" transform="scale(15)" fill="#ffd36b"/>' % KEY
            + '<use href="#%s-star" transform="rotate(45) scale(6.5)" fill="#ffe9a8"/>' % KEY
            + '<circle r="2.4" fill="#fffbe9"/></g>'
        )
    if kind == "named":
        return (
            at
            + '<circle r="12" fill="url(#%s-halo)"/>' % KEY
            + '<use href="#%s-star" transform="scale(8)" fill="#f4f1ea"/>' % KEY
            + '<circle r="1.6" fill="#fff"/></g>'
        )
    return at + '<circle r="7" fill="url(#%s-halo)"/><circle r="1.7" fill="#eef2ff"/></g>' % KEY


def main():
    """Read the render and its layout, write concept.html and fonts.txt beside them."""
    render = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "render.png")
    with open(os.path.join(HERE, "layout.json")) as f:
        lay = json.load(f)
    W, H = lay["px"]
    cx, cy = lay["dial"]["cx"], lay["dial"]["cy"]
    a = math.radians(lay["arm_deg"])
    pos = {}
    for name, dx, dy, _ in NAMED:
        if name == SIGHTED:
            pos[name] = (cx + lay["lunette"] * math.cos(a), cy - lay["lunette"] * math.sin(a))
        else:
            pos[name] = (cx + dx, cy + dy)
    for i, (dx, dy) in enumerate(UNNAMED):
        pos[i] = (cx + dx, cy + dy)

    lines = []
    for p, q in LINES:
        (x1, y1), (x2, y2) = pos[p], pos[q]
        d = math.hypot(x2 - x1, y2 - y1)
        ux, uy = (x2 - x1) / d, (y2 - y1) / d
        g1 = 17 if p == SIGHTED else 8  # stay clear of the sighting ring, which is in the render
        lines.append(
            '<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f"/>'
            % (x1 + ux * g1, y1 + uy * g1, x2 - ux * 8, y2 - uy * 8)
        )
    stars = [star(*pos[i], "small") for i in range(len(UNNAMED))]
    stars += [star(*pos[n], "gold" if n == GOLD else "named") for n, _, _, _ in NAMED]
    names = []
    for name, _, _, side in NAMED:
        x, y = pos[name]
        ox, oy = (20, -14) if name == SIGHTED else NAME_OFFSET[side]
        names.append(
            '<span class="nm %s%s" style="left:%.3f%%;top:%.3f%%">%s</span>'
            % (
                NAME_ANCHOR[side],
                " gold" if name == GOLD else "",
                (x + ox) / W * 100,
                (y + oy) / H * 100,
                name,
            )
        )
    cards = [
        '<span class="card" style="left:%.3f%%;top:%.3f%%">%s</span>'
        % (c["cx"] / W * 100, c["cy"] / H * 100, text)
        for c, text in zip(lay["cards"], CARDS, strict=False)
    ]

    uri, size, q, dims = data_uri(render)
    html = PAGE % {
        "k": KEY,
        "label": "A rendered corner of the desk, with vector stars laid over its dial",
        "alt": "A corner of a walnut desk with a leather top, a brass star instrument, "
        "a name plate and two drawers",
        "css": CSS % {"k": KEY, "w": W, "h": H},
        "defs": DEFS % {"k": KEY},
        "w": W,
        "h": H,
        "uri": uri,
        "lines": '<g class="ln">' + "".join(lines) + "</g>",
        "stars": "".join(stars),
        "names": "\n".join(names),
        "cards": "\n".join(cards),
    }
    with open(os.path.join(HERE, "concept.html"), "w") as f:
        f.write(html)
    with open(os.path.join(HERE, "fonts.txt"), "w") as f:
        f.write(FONTS + "\n")
    print(
        "image %dx%d webp q%d %.0f KB; concept.html %.0f KB"
        % (dims[0], dims[1], q, size / 1024, len(html) / 1024)
    )


if __name__ == "__main__":
    main()
