"""The deep sea's lanternfish (Myctophum, 5 to 8 cm) for the shared small-fish generator, aquarium/tools/scene_fish.py: its outline and paint.

    aquarium/tools/builder_cpu.sh python -W ignore -m aquarium.tools.scene_fish check aquarium/tools/deep_sea_lanternfish.py:kind
    aquarium/tools/builder_cpu.sh python -W ignore -m aquarium.tools.scene_fish look OUT.jpg aquarium/tools/deep_sea_lanternfish.py:kind

The outline is the scene row's own (`aquarium/scene/deep-sea.json`, lanternfish `body.outline`: photographs of Myctophum): a blunt head with a big eye and a
wide slanting mouth, a deep shoulder, a thin stalk, a forked tail, a small fat fin on the back before the tail. Paint, from open photographs of trawled and
living myctophids: a blue-black back, sides of loose silver scales that take the lamp as a mirror, and rows of small round lights (photophores) low on the
flank and along the belly, pale blue-green: the only thing of it that shows when the sphere's lamps go down. The fins are clear.
The stroke and the side fins come from the row (`scene_fish.from_row`): the drawn fish swims by the numbers that push it.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from aquarium.tools import noise as N
from aquarium.tools.assets_fish_cast import fill, hx, iris, live, mix, tail
from aquarium.tools.assets_fish_shape import Fin, Paired, Shape
from aquarium.tools.assets_surface import Skin
from aquarium.tools.scene_fish import Kind, from_row

step = N.smoothstep
ROW = next(r for r in json.loads((Path(__file__).resolve().parents[1] / "scene" / "deep-sea.json").read_text())["species"] if r["name"] == "lanternfish")

# the photophores (x, y in body lengths): two rows low on the flank, one along the belly, a few on the head and tail stalk
_DOTS = np.array([(x, -.052 - .02 * np.sin(np.pi * (x - .14) / .6)) for x in np.arange(.16, .74, .042)]
                 + [(x, -.080 + .02 * (x - .14)) for x in np.arange(.18, .62, .038)]
                 + [(x, -.096 + .03 * max(x - .42, 0)) for x in np.arange(.14, .56, .045)]
                 + [(.045, -.030), (.11, -.060), (.76, -.030), (.80, -.028), (.78, .010)])


def dots(x, y):
    """Distance from each point to the nearest photophore's middle (body lengths)."""
    d = np.full(np.shape(x), 9.0)
    for a, b in _DOTS:
        d = np.minimum(d, np.hypot(x - a, y - b))
    return d


def myctophum():
    shape = Shape(
        top=[(0, -.006), (.006, .004), (.02, .028), (.05, .058), (.1, .086), (.15, .101), (.22, .110), (.32, .110), (.42, .098), (.52, .080), (.62, .060), (.72, .042), (.80, .033),
             (.84, .036)],
        bottom=[(0, -.012), (.006, -.022), (.02, -.042), (.05, -.064), (.1, -.086), (.15, -.098), (.22, -.105), (.32, -.108), (.42, -.095), (.52, -.080), (.62, -.062), (.72, -.044),
                (.80, -.034), (.84, -.036)],
        width=[(0, .0015), (.006, .012), (.02, .028), (.06, .050), (.12, .062), (.22, .066), (.32, .062), (.42, .055), (.55, .042), (.68, .028), (.78, .017), (.84, .010)],
        eye=(.080, .020, .036),
        dorsal=[Fin([(.38, .42, .165), (.41, .47, .172), (.45, .52, .152), (.49, .56, .125), (.53, .59, .100)], soft=12),
                Fin([(.735, .752, .062), (.75, .772, .066), (.765, .785, .052)], soft=3)],
        anal=[Fin([(.52, .58, -.160), (.555, .62, -.166), (.59, .66, -.142), (.63, .69, -.112), (.67, .72, -.082), (.70, .74, -.060)], soft=14)],
        tail=tail([(0, .99, .145), (0, 1.0, .135), (0, .95, .075), (0, .90, .025), (0, .885, 0), (0, .90, -.025), (0, .95, -.075), (0, 1.0, -.135), (0, .99, -.145)], soft=18),
        pectoral=Paired(((.215, -.040), (.225, -.062)), [(.335, -.030), (.355, -.052), (.345, -.080), (.315, -.092)], out=26, soft=10),
        pelvic=Paired(((.40, -.100), (.43, -.100)), [(.52, -.140), (.49, -.150), (.46, -.130)], out=12, soft=6),
        gill=(.22, -.012, .080, .032), mouth=(.030, -.030), scale=.0300, scaled_from=.18, detail=1.5, ridge=(1.0, 1.0))
    back, steel, silver, glow, glass = hx("#0C1118"), hx("#2E3946"), hx("#7E8996"), hx("#A8F0FF"), hx("#C8D0D4")

    def colour(part, f):
        x, y = f.x, f.y
        if part == "body":
            c = mix(fill(f, silver), steel, .35 * f.rim)                                            # loose silver scales, each edged darker
            dark = step(.42, .20, f.t + .06 * f.soft + .02 * f.fine)                               # the back, blue-black, down to a third of the side
            c = mix(c, back, dark)
            c = mix(c, back * 1.6, (1 - step(.10, .17, x + .02 * f.soft)) * step(.010, .045, y) * .8)      # the crown dark over the eye
            light = 1 - step(.0045, .0075, dots(x, y))                                              # the photophores: small round lights in a dark ring
            ring = (1 - step(.0075, .0105, dots(x, y))) * (1 - light)
            c = mix(c, back * .6, .7 * ring)
            c = mix(c, glow, light)
            metal = np.clip(.85 * (1 - dark) * (1 - light) - .25 * f.rim, 0, 1)
            return Skin(live(c, f, .40), rough=.30 + .12 * f.rim, metal=metal)
        c = mix(fill(f, glass), hx("#8A939A"), .35 * f.rim)
        if part == "tail":
            c = mix(c, back * 2.0, (1 - step(.10, .40, f.t)) * .7)                                  # its root as dark as the stalk
        return Skin(c, rough=.38)
    return shape, colour, iris("#5E6A74", "#2A323A", "#101418", streaks=.15)          # a dark eye with a dull silver ring, not a white one


kind = Kind(myctophum, **from_row(ROW["body"]), length=float(np.mean(ROW["length_range"])), sheen=(1.0, .25, .30, 1.15),
            clear={"pectoral": .04, "dorsal": .10, "anal": .10, "pelvic": .06, "tail": lambda t: .10 + .80 * (1 - step(.14, .45, t))})
