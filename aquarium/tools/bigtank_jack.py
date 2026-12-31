"""The big tank's trevally: a bigeye trevally (Caranx sexfasciatus, 0.55 m), and on the same body the golden trevally's colours (Gnathanodon
speciosus). One light mesh (it is seen in numbers), swimming by the sharks' closed form with its own travel along the body, so the sharks'
vertex shader moves it with other numbers.

Lengths are in body lengths, snout to tail tip; nose -Z, back +Y, right +X; height 0 is the line from the snout's tip to the middle of the tail's
stalk. The outline is TRACED (24 Dec; four rounds of adjusting a guessed one by eye beside photographs did not make the animal): digitised by
measurement, in pixels over the total length, off the side-on plate of the type of Carangus elacate Jordan & Evermann (a synonym of Caranx
sexfasciatus; Fishes of the Hawaiian Islands, 1905; public domain; Wikimedia Commons "FMIB 42436"): the back's and the belly's line at 42 places,
each fin's own outline, the eye and its pupil, the mouth's line, the gill cover's and the cheek plate's hind edges, the lateral line. The method is
in aquarium/handover/wip/fusilier/TRACE.md. Not traced, and marked where they stand: the widths (no top-down plate was found: a carangid's
compressed body, half as wide as it is deep at most, the head wider than the tail: ESTIMATE), the section's shape, and the tail's spread (the
plate's specimen holds its tail half shut: opened by an eighth, as the photographs of living fish have it). What the guess had wrong: the body
was a seventh too deep (0.287 of the length; it is 0.251), the tail's tips half as far out again as they are, the head blunt, and the eye small.

Swimming: Hunter and Zweifel 1971 (Fishery Bulletin 69: 253), the jack mackerel Trachurus symmetricus, a carangid: the tail's sweep is 0.23 of the
length peak to peak at every speed, and speed is set by the beat alone: V - V0 = 0.83 L (F - F0), V0 = 0.80 L^(2/3) cm/s, F0 = 3.98 L^(-1/3) beats
a second, L in cm (their fish were 4.5 to 28 cm: at 55 cm this is carried beyond what they measured). One wave of the body is a body length long
(Videler and Hess 1984, the saithe and the mackerel). The body in front of the dorsal fin's lobe hardly bends: the travel is least a quarter of the
way along and two thirds of it is in the last third.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.interpolate import PchipInterpolator

from aquarium.tools import bigtank_shark as SH
from aquarium.tools.bigtank_shark import _grid, _sheet, step

HALF, LENGTH, PIVOT = 0.158, 1.0, 0.38        # the maps' reach across and along; what the animal turns about, aft of the snout
AMP = (0.028, -0.13762, 0.27202)              # (24 Dec: 1.4 times what was drawn, the shape the same: a fish moved by its own body recoils against its tail)  # half the sideways travel along the body: 0.028 at the snout, 0.011 at a quarter, 0.162 at the tail's tip
END = 0.831                                   # where the body ends and the tail fin begins


def hertz(speed: float, metres: float) -> float:
    """Tail beats a second at a speed (m/s) for a fish that long: Hunter and Zweifel's jack mackerel. Below its least speed it glides at its least beat."""
    cm = metres * 100
    return float(3.98 * cm ** (-1 / 3) + max(speed * 100 - .80 * cm ** (2 / 3), 0) / (.83 * cm))


@dataclass(frozen=True)
class Kind:
    metres: float
    speed: float                              # m/s, cruising
    hertz: float                              # tail beats at that speed
    wave: float                               # body lengths in one wave
    at: tuple                                 # places along the body for the next three
    up: tuple                                 # the back's height
    down: tuple                               # the belly's depth
    wide: tuple                               # half the width
    eye: tuple                                # along, up, radius
    cover: tuple                              # the gill cover's hind edge: along at height 0, how far it leans forward above and below
    spot: tuple                               # the dark spot at its upper end: along, up, radius
    mouth: tuple                              # the gape: from (along, up) to (along, up)
    line: tuple                               # the lateral line: (along ...), (up ...); straight and armoured with scutes from `scutes` on
    scutes: float
    # (24 Dec) what follows has defaults: a kind made by place, as the fusilier's is, stays as it was
    section: tuple = None                     # the cross-section's two powers along the body: (along ...), (across ...), (up ...). None: Form.square for both
    edge: tuple = None                        # the gill cover's hind edge, traced: (up ...), (along ...), from below upwards. None: `cover`'s parabola
    cheek: tuple = None                       # the cheek plate's (preopercle's) hind edge, the same way
    pupil: tuple = None                       # along, up, radius
    gape: tuple = None                        # the mouth's line and the upper jaw's lower edge behind it, traced: (along ...), (up ...); the lips part as far as `mouth`'s end


# The plate's numbers. _W, half the width, is the one table that is not traced (see the head of the file): ESTIMATE.
_AT = (0, .003, .008, .016, .028, .042, .060, .082, .1041, .1261, .1481, .1701, .1922, .2142, .2362, .2583, .2803, .3023, .3243, .3464, .3684, .3904,
       .4125, .4345, .4565, .4785, .5006, .5226, .5446, .5667, .5887, .6107, .6327, .6548, .6768, .6988, .7209, .7429, .7649, .7869, .8090, .8310, .868, 1)
# (the lower jaw leads: the first three places are the jaws' tips, set by hand off the plate's enlargement, where the two jaws cross in the trace)
_UP = (-.004, .000, .005, .0105, .0269, .0421, .0571, .0744, .0874, .0980, .1069, .1143, .1212, .1276, .1319, .1351, .1370, .1374, .1371, .1368, .1355,
       .1335, .1318, .1310, .1299, .1261, .1226, .1183, .1127, .1062, .0995, .0925, .0850, .0775, .0700, .0625, .0550, .0479, .0406, .0337, .0279, .0241,
       .0215, .002)
_DOWN = (.014, .024, .031, .0385, .0440, .0560, .0675, .0760, .0825, .0889, .0952, .1008, .1057, .1100, .1118, .1124, .1129, .1135, .1139, .1141, .1141,
         .1140, .1137, .1115, .1103, .1090, .1072, .1040, .0994, .0927, .0862, .0801, .0735, .0666, .0596, .0531, .0474, .0416, .0364, .0315, .0268,
         .0241, .0215, .002)
_W = ((0, .008, .028, .060, .090, .140, .200, .260, .320, .400, .480, .560, .640, .720, .780, .831, .868, 1),
      (.003, .011, .022, .033, .040, .048, .055, .0595, .061, .059, .053, .045, .035, .024, .016, .0105, .0012, .001))
CLOSE = .868                                  # the stalk's flesh runs on over the tail's rays and thins to nothing here (the body, as the water has it, ends at END)

KINDS = {
    "bigeye": Kind(
        .55, .50, hertz(.50, .55), 1.0, _AT, _UP, _DOWN, tuple(float(v) for v in np.round(PchipInterpolator(*_W)(_AT), 4)),
        (.0907, .0241, .0229), (.2545, .56, .90), (.2071, .0811, .0065), ((.0095, -.0095), (.0760, -.0410)),
        ((.2378, .2714, .3050, .3609, .3945, .4169, .4449, .4729, .4980, .5288, .5848, .6407, .6967, .7527, .8086, .8310),
         (.0767, .0789, .0795, .0783, .0755, .0722, .0616, .0476, .0353, .0280, .0196, .0140, .0095, .0056, .0017, .0000)), .498,
        # a tall oval with flat sides, a ridge along the back and a keel below: across under 2, up over 2; the head and the stalk rounder
        section=((0, .06, .14, .26, .60, .76, .831, 1), (2.0, 2.0, 1.85, 1.65, 1.65, 1.9, 2.2, 2.2), (2.0, 2.2, 2.5, 2.7, 2.7, 2.3, 2.0, 2.0)),
        edge=((-.0599, -.0476, -.0196, .0084, .0364, .0560, .0744, .0834), (.2222, .2322, .2445, .2535, .2563, .2518, .2378, .2154)),
        cheek=((-.0755, -.0588, -.0308, -.0028, .0308, .0616), (.1595, .1959, .2132, .2154, .2110, .2015)),
        pupil=(.0907, .0241, .0128),             # (measured off a photograph of a living fish: in the eye's middle, 0.56 of its ring; the plate's is smaller and behind it)
        gape=((.0095, .0364, .0699, .0990, .1102), (-.0095, -.0207, -.0375, -.0543, -.0576))),
}

# The fins that stand in the body's middle plane, traced ray by ray, so a spine's point and a lobe's tip stay where the plate has them: each ray
# (where its root is along the body, where its tip is along, the tip's height), from the fin's front to its back. The first dorsal: eight spines,
# the third the tallest. The second dorsal and the anal: a sickle lobe in front, then low and even to the tail's stalk.
RAYS = {
    "dorsal1": (1, ((.305, .3050, .1371), (.312, .3274, .1673), (.320, .3514, .1959), (.340, .3733, .1959), (.352, .3805, .1807), (.362, .3900, .1830),
                    (.374, .3945, .1651), (.384, .4007, .1623), (.394, .4035, .1427), (.404, .4169, .1382), (.415, .4152, .1321))),
    "dorsal": (1, ((.4516, .4516, .1304), (.455, .4896, .1539), (.459, .5288, .1791), (.463, .5568, .1959), (.468, .5747, .2054), (.476, .5725, .1903),
                   (.486, .5568, .1651), (.498, .5344, .1382), (.520, .5568, .1248), (.548, .5848, .1119), (.604, .6407, .0912), (.662, .6967, .0711),
                   (.720, .7527, .0532), (.772, .8030, .0492), (.7778, .7778, .0364))),
    "anal": (-1, ((.498, .4980, -.1130), (.502, .5288, -.1270), (.507, .5624, -.1427), (.512, .5960, -.1578), (.518, .6267, -.1696), (.527, .6284, -.1595),
                  (.538, .6128, -.1371), (.552, .5848, -.1035), (.575, .6128, -.0951), (.603, .6407, -.0867), (.660, .6967, -.0672), (.718, .7527, -.0520),
                  (.772, .8058, -.0420), (.7778, .7778, -.0336))),
}


# How far a fin stands: 1 as the plate has it (spread on a pinned specimen). A cruising trevally carries the first dorsal folded back into its
# groove (no photograph of a school shows it standing: upright it read as a little shark's fin), and its side fins furled to half their spread.
FOLD = {"dorsal1": .16}
FURL = {"pectoral": .55, "pelvic": .8}


def _rays(name):
    """A fin of RAYS as it is carried: (which way, rays (n, 3)). A folded fin's rays lie back along the body by what they lose in height."""
    way, rays = RAYS[name]
    r, f = np.array(rays), FOLD.get(name, 1.0)
    if f < 1:
        line = PchipInterpolator(_AT, _UP if way > 0 else _DOWN)
        tall = way * r[:, 2] - line(np.minimum(r[:, 1], END))
        r[:, 1] = r[:, 1] + .8 * (1 - f) * tall
        r[:, 2] = way * (line(np.minimum(r[:, 1], END)) + f * tall)
    return way, r


def _median():
    """RAYS in the form the tables had before the trace, which silhouette() and the school's swimming read: (which way, along the root, along the
    edge, the edge's height off the body: beyond 0.93 of the body's line under it). As the fins are carried (FOLD)."""
    up, down = PchipInterpolator(_AT, _UP), PchipInterpolator(_AT, _DOWN)
    out = {}
    for name in RAYS:
        way, r = _rays(name)
        line = (up if way > 0 else down)(np.minimum(r[:, 1], END)) * .93
        out[name] = (way, tuple(r[:, 0]), tuple(r[:, 1]), tuple(np.maximum(way * r[:, 2] - line, 0)))
    return out


MEDIAN = _median()
# The tail: each lobe between its outer edge and its inner one (the middle line as far as the fork, then the hind edge), from the stalk to its tip.
# Traced; opened by an eighth (the plate's specimen holds it half shut). The lobes are narrow and the fork deep: seven tenths of the fin's length.
# Its root runs forward inside the stalk (from 0.790), so no bend can open a gap between them.
TAIL = (((.790, .016), (.842, .027), (.870, .044), (.905, .071), (.940, .098), (.972, .117), (1.000, .124)),
        ((.790, .000), (.845, .000), (.890, .000), (.9306, .000), (.945, .022), (.970, .062), (.9985, .119)))
# The paired fins: (back along the fin's own line, out across it) for the front edge and the hind one, from the root to the tip; then where the
# root is (along, up as a share of the body's height there, out as a share of its width) and which way "out" points (right, up). The side fin is
# the plate's: long and sickle-shaped, a quarter of the animal's length, its front edge the upper one (so "out" is downwards and the edge begins
# above the root). SPLAY: how far the fin's line stands off the body's, radians (it lies back along the flank, clear of it).
PAIRED = {
    "pectoral": (((-.007, -.012), (.036, -.028), (.092, -.0325), (.148, -.025), (.204, .000), (.238, .022)),
                 ((.007, .014), (.045, .036), (.092, .022), (.148, .010), (.204, .012), (.238, .0225)), (.2686, -.255, .98), (.24, -.971)),
    "pelvic": (((.000, .000), (.030, .016), (.060, .030), (.088, .040)), ((.036, .002), (.055, .008), (.072, .020), (.088, .036)), (.262, -.93, .35), (.25, -.968)),
}
SPLAY = {"pectoral": .17, "pelvic": .0}


class Form:
    """The body's surface, before any fin: where it is at a place along it."""

    def __init__(self, kind: str = "bigeye"):
        k = self.k = KINDS[kind]
        self.up, self.down = PchipInterpolator(k.at, k.up), PchipInterpolator(k.at, k.down)
        self.wide = PchipInterpolator(k.at, k.wide)
        self.mid = lambda s: (self.up(s) - self.down(s)) / 2
        self.high = lambda s: np.maximum((self.up(s) + self.down(s)) / 2, 4e-4)

    @staticmethod
    def square(s):
        """How boxy the section is, for a kind with no `section` of its own: a rounder head, a lens of a body."""
        return 1.9 + .3 * np.exp(-((s - .05) / .08) ** 2)

    def powers(self, s):
        """The section's two powers (across, up): |x / wide| ** across + |(y - mid) / high| ** up = 1. Across under 2 draws the back and the belly
        to a ridge; up over 2 flattens the sides."""
        sec = getattr(self.k, "section", None)
        if sec is None:
            n = self.square(s)
            return n, n
        return np.interp(s, sec[0], sec[1]), np.interp(s, sec[0], sec[2])

    def out(self, y, s):
        """Half the width at a height."""
        p, q = self.powers(s)
        return self.wide(s) * np.maximum(1 - np.abs((y - self.mid(s)) / self.high(s)) ** q, 0) ** (1 / p)

    def height(self, x, s, side):
        """The skin's height at a place across: side 1 the back, -1 the belly."""
        p, q = self.powers(s)
        return self.mid(s) + side * self.high(s) * np.maximum(1 - np.abs(x / self.wide(s)) ** p, 0) ** (1 / q)

    def cover(self, y):
        """Where the gill cover's hind edge is at a height."""
        edge = getattr(self.k, "edge", None)
        if edge is not None:
            return PchipInterpolator(*edge)(np.clip(y, edge[0][0], edge[0][-1]))       # a curve through the traced points: straight between them it had corners
        at, above, below = self.k.cover
        return at - np.where(y > 0, above, below) * y ** 2 / .1

    def plate(self, y):
        """Where the cheek plate's hind edge is at a height (a kind with none: well in front of the gill cover's)."""
        cheek = getattr(self.k, "cheek", None)
        return PchipInterpolator(*cheek)(np.clip(y, cheek[0][0], cheek[0][-1])) if cheek is not None else self.cover(y) - .06

    def lips(self, s):
        """The mouth line's height at a place along the head."""
        gape = getattr(self.k, "gape", None)
        if gape is not None:
            return np.interp(s, gape[0], gape[1])
        (a0, b0), (a1, b1) = self.k.mouth
        return b0 + (b1 - b0) * np.clip((s - a0) / (a1 - a0), 0, 1) ** 1.25


# ------------------------------------------------------------------------------------------------------------ swimming

S = np.linspace(0, 1, 65)


def swim(P, phase, amp=1.0, bend=0.0, wave=1.0):
    """bigtank_shark.swim, with the trevally's own travel along the body (AMP): rest points -> points now. `phase` in tail beats; `amp` 1 the full
    beat; `bend`: radians between snout and tail tip, positive in a turn to the right."""
    old = SH.AMP, SH.S, SH.PIVOT
    SH.AMP, SH.S, SH.PIVOT = AMP, S, PIVOT
    try:
        return SH.swim(P, phase, amp, bend, wave)
    finally:
        SH.AMP, SH.S, SH.PIVOT = old


# ------------------------------------------------------------------------------ the drawn wave, as numbers for the world

def envelope(s):
    """Half the sideways travel of the body's middle line at a place along it (0 the snout .. 1 the tail's tip), in body lengths, at amp 1.
    The snout is not held: it swings 0.028 either way, the body is quietest a quarter of the way along (0.011), the tail's tip is asked 0.162."""
    return AMP[0] + AMP[1] * s + AMP[2] * s * s


def midline(phase, amp=1.0, bend=0.0, n=65, kind="bigeye"):
    """The body's middle line as it is drawn now, exactly: (n, 2) of (to its right, towards its tail) in body lengths, in the instance's own frame
    (its origin: the point PIVOT along the animal at rest), from the snout to the tail's tip. `bend` in radians between snout and tail tip."""
    q = swim(np.stack([np.zeros(n), np.zeros(n), np.linspace(0, 1, n) - PIVOT], 1), phase, amp, bend, KINDS[kind].wave)
    return q[:, [0, 2]]


def mass(metres: float) -> float:
    """Kilograms at a total length: FishBase's length-weight estimate for Caranx sexfasciatus, W = 0.01778 L^2.96 (g, cm; summary 1917)."""
    return float(.01778 * (metres * 100) ** 2.96 / 1000)


def silhouette(n=101, kind="bigeye"):
    """The animal side on, from the same tables the mesh is built from: {s, top, bottom, body_top, body_bottom, gap} in body lengths. top and
    bottom: the outline with every fin that stands in the middle plane (the dorsals, the anal, the tail); body_top and body_bottom: the body
    alone (it ends at END; the tail's stalk is 0.048 deep); gap: the height that is open water inside the outline (the tail's fork, from 0.93
    back). The side fins are not in it."""
    form, s = Form(kind), np.linspace(0, 1, n)
    body = s <= END
    top, bottom = np.where(body, form.up(np.minimum(s, END)), 0.0), np.where(body, -form.down(np.minimum(s, END)), 0.0)
    out = {"s": s, "body_top": top.copy(), "body_bottom": bottom.copy(), "gap": np.zeros(n)}
    for way, root, edge, tall in MEDIAN.values():
        t = np.linspace(0, 1, 400)
        es, eh, rs = (_along(q, 400)[1] for q in (edge, tall, root))
        line = (lambda q: form.up(q)) if way > 0 else (lambda q: -form.down(q))
        y = line(np.minimum(es, END)) * .93 + way * eh
        for a, b, v in zip(np.minimum(rs, es), np.maximum(rs, es), y):              # each ray shades the stretch between its root and its tip
            m = (s >= a - .5 / n) & (s <= b + .5 / n)
            top[m], bottom[m] = (np.maximum(top[m], v), bottom[m]) if way > 0 else (top[m], np.minimum(bottom[m], v))
    outer, inner = (_along(q, 400)[1] for q in TAIL)
    for a, hi, lo in zip(np.minimum(outer[:, 0], inner[:, 0]), outer[:, 1], inner[:, 1]):
        m = np.abs(s - a) <= .6 / n
        top[m], bottom[m] = np.maximum(top[m], hi), np.minimum(bottom[m], -.97 * hi)
        out["gap"][m] = np.maximum(out["gap"][m], 1.97 * lo)
    out["top"], out["bottom"] = top, bottom
    return out


# What the shader draws (aquarium/unreal/Shaders/bigtank_shark_move.hlsl filled in with bigtank_export_jack.numbers(); swim() here is the same
# closed form), for whoever works thrust and recoil out of it. In body lengths unless it says otherwise; s runs 0 at the snout to 1 at the tail's tip.
#   The middle line's sideways place, in the instance's own frame:  x(s, t) = amp * envelope(s) * sin(2 pi (phase - s / wave)),  phase in beats
#   It is drawn through its slope, so the line keeps its length, and that costs the tail some of its sweep as the beat grows (measured on this
#   travel, 1.4 times the first; bigtank_jack_check `wave`): as far as half way along it is amp * envelope(s) within 1 % at every amp; three
#   quarters along 95 % of it at amp 1; the tail's tip 98 % at amp 0.25, 94 % at 0.5, 89 % at 0.75 and 83 % at 1 (0.136 either way: a sweep of
#   0.27 of the length). midline() is the line itself.
#   amp 0: straight but for the bend. bend: the line's angle gains bend_rad * (s - pivot), a circular arc that the beat does not change.
#   Nothing is pinned: the instance's origin is the point `pivot` of the animal at rest; with the beat that point itself swings envelope(pivot).
DRAWN = {"metres": KINDS["bigeye"].metres, "wave": KINDS["bigeye"].wave, "envelope": AMP, "pivot": PIVOT, "bend_rad": 1.3,
         "tail": {"from": TAIL[0][1][0], "fork": TAIL[1][3][0], "height": TAIL[0][-1][1] * 1.97, "stalk": 2 * TAIL[0][1][1]},
         "depth": .251, "width": .122, "body_end": END, "speed": KINDS["bigeye"].speed, "hertz": KINDS["bigeye"].hertz, "mass_kg": mass(KINDS["bigeye"].metres)}


# --------------------------------------------------------------------------------------------------------------- shape

def _along(q, n, front=1.0):
    """n places from 0 to 1, closer together at the front the larger `front` is, and the table q read there."""
    t = np.linspace(0, 1, n) ** front
    k = np.linspace(0, 1, len(q))
    return t, PchipInterpolator(k, np.asarray(q, float))(t)


def _proud(form, k, s, y):
    """How far the head's skin stands out of the plain section or in, as a share of the half width there: the eyeball in its sunk ring, the gill
    cover lying over the body behind it (a soft step, not a line), the cheek plate, the mouth's groove. The fine edges are the relief's."""
    ex, ey, er = k.eye
    q = np.hypot(s - ex, y - ey) / er
    f = .06 * np.exp(-(q / .70) ** 2) - .085 * np.exp(-((q - 1.15) / .30) ** 2)
    lo, hi = (k.edge[0][0], k.edge[0][-1]) if getattr(k, "edge", None) else (-.105, .07)
    head = step(lo - .012, lo + .012, y) * step(hi + .012, hi - .012, y)
    d = s - form.cover(y)
    f = f + .050 * np.where(d < 0, np.exp(d / .05), np.exp(-d / .011)) * head
    d = s - form.plate(y)
    f = f + .018 * np.where(d < 0, np.exp(d / .03), np.exp(-d / .010)) * head * step(.02, .05, s)
    (a0, _), (a1, _) = k.mouth
    f = f - .16 * np.exp(-((y - form.lips(s)) / .0065) ** 2) * step(a0 - .004, a0 + .006, s) * step(a1 + .012, a1 - .012, s)
    return 1 + f


def shape(kind="bigeye", ns=58, na=5, look="bigeye"):
    """{points, faces, colours, flat, skin, hint}: skin 0 the flanks (flat: up, along), 1 the belly and 2 the back (flat: right, along), -1 a plain
    part with its own colour (the fins, coloured as `look` has them; flat: the fin's own place plus one, bigtank_shark._sheet: from the root to
    the free edge or the tip, from the front edge to the hind one). hint: on a plain part, which way its face looks."""
    from aquarium.tools.bigtank_jack_skin import fin_colour
    form, k, parts = Form(kind), KINDS[kind], []
    # rows close together on the head (the eye is four rows across) and where the tail's stalk bends
    s = np.interp(np.linspace(0, 1, ns), [0, .053, .31, .58, .95, 1], [.0005, .008, .155, .58, END, CLOSE])[:, None]      # (three rows in the first hundredth: the jaws are blunt and deep there; with one, the snout was a cone, a beak)
    wide, mid, high = form.wide(s), form.mid(s), form.high(s)
    p, q = form.powers(s)
    close = np.concatenate([[.01, .82], np.ones(ns - 2)])[:, None]                     # the snout's tip is shut
    wide, high = wide * close, high * close
    for a0, a1, skin, count in ((-62, 62, 0, 2 * na + 3), (118, 242, 0, 2 * na + 3), (242, 298, 1, na), (62, 118, 2, na)):
        a = np.radians(np.linspace(a0, a1, count))[None]
        c, e = np.cos(a), np.sin(a)
        x, y = wide * np.sign(c) * np.abs(c) ** (2 / p), mid + high * np.sign(e) * np.abs(e) ** (2 / q)
        flat = np.stack([y if skin == 0 else x, s * np.ones_like(a)], -1)
        x = x * _proud(form, k, s, y)
        parts.append((np.stack([x, y, s - PIVOT + 0 * x], -1), _grid(ns, count, True), None, flat, skin))

    def paint(name, u, v):
        return lambda side: fin_colour(look, name, u, v, side)

    def sheet(name, at, normal, thick, u, v):
        u, v = u * np.ones_like(thick), v * np.ones_like(thick)
        _sheet(parts, at, normal, thick, paint(name, u, v), u, v + 2 * (name == "pectoral"))      # (two more: a fin so clear that the flank shows through it)

    for name in RAYS:
        way, r = _rays(name)
        line = form.up if way > 0 else (lambda g: -form.down(g))                      # noqa: E731
        v = np.linspace(0, 1, 3 if name == "dorsal1" else 4)[None]
        root = np.stack([r[:, 0], line(r[:, 0]) * .93], -1)[:, None]                  # sunk a little into the body
        m = root + (r[:, None, 1:3] - root) * v[..., None]
        t = np.linspace(0, 1, len(r))[:, None]
        thick = np.maximum(.0030 * (1 - .85 * v) * np.ones_like(t), 2.5e-4)
        sheet(name, np.stack([0 * m[..., 0], m[..., 1], m[..., 0] - PIVOT], -1), np.array([1.0, 0, 0]), thick, v, t)
    v = np.linspace(0, 1, 5)[None]
    for lobe, low in ((1, 1.0), (-1, .97)):
        t, outer = _along(TAIL[0], 10)
        inner = _along(TAIL[1], 10)[1]
        m = outer[:, None] + (inner - outer)[:, None] * v[..., None]
        m = m * [1, lobe * low]
        thick = np.maximum(.0036 * (1 - t[:, None]) ** .7 * (1 - .6 * np.abs(2 * v - 1)), 2.5e-4)
        sheet("tail", np.stack([0 * m[..., 0], m[..., 1], m[..., 0] - PIVOT], -1), np.array([1.0, 0, 0]), thick, t[:, None], v)
    for name, (lead, trail, (at, up, out), way) in PAIRED.items():
        n, across = (8, 4) if name == "pectoral" else (5, 3)
        v = np.linspace(0, 1, across)[None]
        t, a = _along(lead, n)
        b = _along(trail, n)[1]
        m = a[:, None] + (b - a)[:, None] * v[..., None]                              # (back along the fin's line, out across it)
        m = m * [1, FURL.get(name, 1.0)]
        y0 = form.mid(at) + up * form.high(at)
        x0 = float(form.out(y0, at)) * out
        lean = SPLAY.get(name, 0.0)
        thick = np.maximum(.0020 * (1 - .8 * t[:, None]) * np.ones_like(v), 2.5e-4)
        for side in (1, -1):
            pt = np.stack([side * (x0 + m[..., 1] * way[0] + m[..., 0] * np.sin(lean)), y0 + m[..., 1] * way[1], at + m[..., 0] * np.cos(lean) - PIVOT], -1)
            normal = np.array([side * -way[1], way[0], 0.0])                          # the upper face's
            sheet(name, pt, normal, thick, t[:, None], v)
    out = {q: [] for q in ("points", "faces", "colours", "flat", "skin", "hint")}
    count = 0
    for i, (p, f, c, flat, skin) in enumerate(parts):
        hint = np.zeros((p.reshape(-1, 3).shape[0], 3))
        if skin < 0:                                                                  # the two faces of a sheet follow each other: the first looks one way
            first = parts[i - 1] if i % 2 == 1 else parts[i + 1]                      # (four body strips come before the sheets, so pairs start even)
            hint = (p - first[0]).reshape(-1, 3)
        p = p.reshape(-1, 3)
        out["points"].append(p)
        out["faces"].append(f + count)
        out["colours"].append(np.zeros((len(p), 3)) if c is None else np.clip(c.reshape(-1, 3), 0, 1))
        out["flat"].append(np.zeros((len(p), 2)) if flat is None else flat.reshape(-1, 2))
        out["skin"].append(np.full(len(p), skin))
        out["hint"].append(hint)
        count += len(p)
    out = {q: np.concatenate(v) for q, v in out.items()}
    out["faces"] = out["faces"].astype(np.int32)
    return out


class JackSkin:
    """What bigtank_film.picture draws a trevally from (bigtank_film.Skin says what each part means)."""
    half, length, across = HALF, LENGTH, np.array([1, 0, 0])

    def __init__(self, look="bigeye", px=1024):
        from aquarium.tools import bigtank_jack_skin as skin
        from aquarium.tools.bigtank_film import kept
        self.mesh = shape("bigeye", look=look)
        m = kept(f"jack-{look}-{px}", lambda: dict(zip(("maps", "relief"), skin.maps(look, px))), skin.__file__, __file__)
        self.maps, self.relief = m["maps"], m["relief"]
