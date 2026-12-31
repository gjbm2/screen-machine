"""The big tank's sardine: the Pacific sardine (Sardinops sagax, 0.13 m), the small silver fish the big ocean tanks keep with their sharks. Yokohama
Hakkeijima Sea Paradise has tens of thousands with scalloped hammerheads, sandbar sharks and stingrays; the Enoshima Aquarium about 8,000 with
houndsharks and stingrays; Monterey Bay's Open Sea a large school with hammerheads and green turtles (their own pages and the press, 24 Dec).
None of those tanks keeps mantas with them that I could find.

The build is the fusilier's (bigtank_fusilier.py) with these tables: one light mesh, the sharks' stroke, the fusilier's travel along the body.
Lengths are in body lengths, snout to the tail's tips; nose -Z, back +Y, right +X; height 0 is the line from the snout's tip to the middle of the
tail's stalk.

The outline is traced, not guessed (aquarium/handover/wip/fusilier/TRACE.md): the plate "Sardinia neopilcharda", Fig. 53 (Wikimedia Commons, FMIB
45565, public domain; the Australian form of the same species), a true side view with the fins spread. Read off it: the back and the belly at 25
places, the dorsal's, the anal's, the pelvics' and the tail's places, the eye, the row of spots. The eye's size is from iNaturalist 104693181,
because the plate's is half lost in its shading. Not traced: the widths (no plate from above: a sardine is round-bodied, 0.57 of its depth: GUESS).
The dorsal is drawn half folded, as one is on a fish swimming in a school (iNaturalist 123396879).

Its beat is Hunter and Zweifel's jack mackerel rule as the fusilier's (their fish were 4.5 to 28 cm); a sardine's own has not been looked up.
"""
from __future__ import annotations

from importlib import import_module

import numpy as np
from scipy.interpolate import PchipInterpolator

from aquarium.tools import bigtank_fusilier as F
from aquarium.tools.bigtank_jack import Kind, hertz

HALF, LENGTH, PIVOT = 0.100, 1.0, F.PIVOT
AMP, S, swim, envelope, step = F.AMP, F.S, F.swim, F.envelope, F.step
END = 0.800                                   # where the body ends and the tail fin begins

KINDS = {
    "sardine": Kind(
        .13, .35, hertz(.35, .13), 1.0,
        (0, .003, .010, .020, .030, .050, .075, .100, .150, .200, .250, .300, .350, .400, .450, .500, .550, .600, .650, .700, .750, .785, .800, .820, 1),
        (.004, .013, .020, .026, .031, .039, .048, .055, .067, .076, .082, .085, .085, .082, .077, .072, .066, .060, .054, .047, .039, .033, .031, .004, .002),
        (.004, .009, .015, .023, .029, .040, .048, .056, .066, .074, .081, .084, .085, .085, .083, .079, .073, .068, .061, .052, .042, .035, .033, .004, .002),
        (.004, .008, .012, .016, .019, .024, .030, .034, .040, .044, .047, .048, .048, .047, .045, .042, .039, .035, .030, .024, .017, .012, .011, .002, .001),
        (.086, .014, .020), (.200, .30, .30), (.236, .029, .006), ((.004, .002), (.058, -.030)),
        ((.200, .300, .400, .500, .600, .700, .785), (.030, .034, .032, .026, .018, .009, .000)), 9.0),      # no lateral line: the row of spots
}

MEDIAN = {
    "dorsal": (1, (.366, .380, .400, .425, .455, .500), (.392, .428, .452, .470, .488, .515), (.000, .040, .046, .032, .016, .003)),
    "anal": (-1, (.690, .705, .725, .750, .775, .795), (.696, .720, .742, .764, .787, .806), (.000, .014, .014, .010, .007, .002)),
}
TAIL = (((.785, .033), (.830, .035), (.862, .049), (.900, .068), (.950, .086), (1.000, .100)),
        ((.800, .000), (.845, .000), (.886, .002), (.925, .034), (.962, .066), (.994, .097)))
PAIRED = {
    "pectoral": (((.000, .000), (.028, .012), (.057, .021), (.085, .028), (.106, .031), (.118, .032)),
                 ((.022, -.003), (.041, .003), (.060, .010), (.081, .018), (.101, .026), (.117, .031)), (.205, -.62, .90), (.30, -.954)),
    "pelvic": (((.000, .000), (.020, .012), (.040, .022), (.056, .028)), ((.018, -.002), (.032, .005), (.046, .015), (.056, .026)), (.420, -.93, .35), (.25, -.968)),
}


class Form(F.Form):
    """The body's surface, before any fin, on the sardine's own tables."""

    def __init__(self, kind: str = "sardine"):
        k = self.k = KINDS[kind]
        self.up, self.down, self.wide = (PchipInterpolator(k.at, q) for q in (k.up, k.down, k.wide))
        self.mid = lambda s: (self.up(s) - self.down(s)) / 2
        self.high = lambda s: np.maximum((self.up(s) + self.down(s)) / 2, 4e-4)


def shape(kind="sardine", ns=34, na=4, look="sardine"):
    """bigtank_fusilier.shape on the sardine's tables."""
    return F.shape(kind, ns, na, look, body=import_module("aquarium.tools.bigtank_sardine"))


def mass(metres: float) -> float:
    """Kilograms at a total length: W = 0.0080 L^3.05 (g, cm), a sardine's as I remember it (GUESS). 0.02 kg at 13 cm."""
    return float(.0080 * (metres * 100) ** 3.05 / 1000)


# What the shader draws, as bigtank_fusilier.DRAWN
_K = KINDS["sardine"]
DRAWN = {"metres": _K.metres, "wave": _K.wave, "envelope": AMP, "pivot": PIVOT, "bend_rad": 1.3,
         "tail": {"from": TAIL[0][0][0], "fork": TAIL[1][2][0], "height": TAIL[0][-1][1] * 2, "stalk": 2 * TAIL[0][0][1]},
         "depth": .170, "width": .096, "body_end": END, "speed": _K.speed, "hertz": _K.hertz, "mass_kg": mass(_K.metres)}
