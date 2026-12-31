"""home-reef: the ocellaris clownfish (Amphiprion ocellaris): its outline and its paint, for aquarium/tools/scene_fish.py (the platform's one way to
draw fish), through aquarium/tools/home_reef_fish.py.

Measured on photographs 9 to 16 of the hero sheet (iNaturalist 205281410, 1531121, 190552552, 381910764, 292286450, 212234275, 407627746,
255661195) and on the view's film. Lengths; x from the snout, y up.
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np

PADDLE = .21                                    # across that circle, lengths: the motion's fin length (photographs 9 to 11: a round paddle, not a wedge)


# The three white bands in the photograph's plane (lengths; x from the snout, y up), each a closed outline. Photographs 9, 10, 12 and 15 and
# the film: the head band runs from the nape behind the eye down to the throat; the middle band is narrow under the back fin's notch and
# pushes a rounded lobe forward along the flank, nearly to the side fin's root; the last rings the tail's stalk.
BANDS = (
    [(.125, .20), (.175, .20), (.182, .115), (.215, .055), (.238, .005), (.222, -.045), (.195, -.085), (.165, -.135), (.16, -.20), (.10, -.20), (.108, -.118),
     (.150, -.075), (.168, -.02), (.166, .025), (.150, .070), (.118, .118)],
    [(.455, .30), (.525, .30), (.522, .155), (.515, .05), (.505, -.05), (.500, -.17), (.495, -.30), (.415, -.30), (.425, -.165), (.415, -.10), (.378, -.050),
     (.356, -.002), (.376, .045), (.425, .085), (.458, .125), (.466, .170)],
    [(.735, .16), (.822, .16), (.836, .05), (.840, .0), (.836, -.05), (.822, -.16), (.735, -.16), (.748, -.075), (.742, .0), (.748, .055)])


def recipe():
    """The outline and the paint. The body's outline, its back, anal and tail fins are the reef's ocellaris (measured there on side-on
    photographs), with a finer mesh: it was made to be seen at three metres. This view's own, from its photographs: the side fins as the
    round paddles they are (their reach is the motion's: 0.21 lengths at the middle ray, 0.15 at the edges), shorter and broader belly
    fins, a bigger and darker eye, a shorter mouth, the bands above, and the colours."""
    from aquarium.tools import noise as N
    from aquarium.tools.assets_fish_cast import CAST, fill, hx, iris, line, live, mix
    from aquarium.tools.assets_fish_shape import Paired, distance, inside, rounded
    from aquarium.tools.assets_surface import Skin
    step = N.smoothstep
    shape, _, _ = CAST["clownfish"]()
    ex, ey, _ = shape.eye
    ray = np.radians(np.linspace(72, -72, 9))                               # a ray at this angle to the fin's middle line ends on the circle
    turn, out_ = np.radians(-10), PADDLE * np.cos(ray)
    paddle = [(.247 + r * np.cos(a + turn), -.052 + r * np.sin(a + turn)) for a, r in zip(ray, out_)]
    shape = replace(
        shape, detail=1.6, eye=(ex, ey, .0235), mouth=(.036, -.021),
        top=[(0, -.0045), (.004, .020), (.012, .042), (.04, .080), (.08, .110), (.13, .135)] + [p for p in shape.top if p[0] > .15],          # a blunt face
        bottom=[(0, -.0055), (.004, -.026), (.012, -.044), (.04, -.077), (.08, -.106), (.13, -.130)] + [p for p in shape.bottom if p[0] > .15],
        width=[(0, .0005), (.004, .018), (.02, .044), (.06, .066), (.12, .079)] + [p for p in shape.width if p[0] > .15],
        pectoral=Paired(((.243, -.020), (.250, -.085)), paddle, out=34, soft=19),
        pelvic=Paired(((.212, -.142), (.292, -.158)), [(.392, -.205), (.392, -.245), (.360, -.275), (.312, -.278), (.262, -.245), (.232, -.200)], out=14, soft=7))
    bands = [rounded(b) for b in BANDS]
    deep, orange, gold = hx("#E24C08"), hx("#F4660A"), hx("#FF8E1C")
    white, black = hx("#F6F6F3"), hx("#0B0908")

    def colour(part, f):
        x, y = f.x + .002 * f.fine, f.y + .002 * f.fine
        k = edge = np.zeros(x.shape)
        for poly in bands:
            k = np.maximum(k, inside(x, y, poly, .0020))
            edge = np.maximum(edge, line(distance(x, y, poly, True), .0080 + .0025 * f.soft, .003))
        if part == "body":
            c = mix(fill(f, deep), orange, step(.10, .55, f.t + .06 * f.soft))             # the back deeper, the flank orange,
            c = mix(c, gold, step(.55, 1.0, f.t + .06 * f.soft))                             # the belly gold,
            c = mix(c, gold, .75 * (1 - step(.04, .16, x)))                                 # and the face
            c = mix(c, deep, .22 * f.rim)
            c = live(c, f, .45)
        else:
            c = live(mix(fill(f, orange), gold, .45 * f.t), f, .35)
            keep = {"pelvic": 0.0, "pectoral": 0.0, "tail": 1.0}.get(part, (x < .70) * 1.0)     # the last band rings the tail's stalk only
            k, edge = k * keep, edge * keep
        c = mix(c, black, edge * (1 - k) * .97)
        c = mix(c, white * (1 + .025 * f.soft[..., None]), k)
        if part == "body":
            return Skin(c, rough=.44, metal=.04)
        rim = f.t + .012 * f.soft                                                           # a fin: a black band inside a thin pale edge
        start = {"dorsal": .86, "pectoral": .86, "tail": .80}.get(part, .82)
        c = mix(c, black, step(start, start + .06, rim))
        c = mix(c, hx("#DCE8F0"), step(.968, .985, rim) * .75)
        return Skin(c, rough=.5)
    return shape, colour, iris("#E08A2E", "#8E4714", "#6E300C", streaks=.20)
