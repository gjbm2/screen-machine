"""The big tank's sharks: a sand tiger (2.3 m) and a blacktip reef shark (1.4 m), one body builder, and their swimming as a closed form that a
vertex shader can repeat.

Lengths are in body lengths, snout to tail tip; nose -Z, back +Y, right +X. Outlines are measured off photographs, side on: iNaturalist 234346103
(sand tiger) and 335229677 (blacktip); heads and undersides from 7335551, 144571849, 18322591, 69565528 and Commons "Carcharhinus melanopterus Luc
Viatour". The fins' and tails' edges (EDGES) and the
sand tiger's back and belly were traced again off the same two, side on and level, over a grid of body lengths (24 Dec, round six), and checked
against 150516634 (sand tiger) and 229528098 (blacktip). Widths are read off the front views and are rougher (GUESS to a tenth).
Swimming: Webb and Keyes 1982, Tate 2013, Weihs 1981 (research_notes/Aquarium views/open-water.md, sections 3 and 6).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.interpolate import PchipInterpolator

HALF, LENGTH, PIVOT = 0.13, 1.0, 0.38         # the maps' reach across and along; what the animal turns about, aft of the snout
AMP = (0.0, 0.0, 0.19)                        # half the sideways travel along the body, before the whole animal's answer to it. The tail does the
#                                               work and the head is quiet (owner, 24 Dec, a top view with the paths of three points: the middle
#                                               swings 34% and the tail's stalk 68% as far as the fin's root; ours 39 to 41% and 72 to 76%, the nose
#                                               a fifth of the tail's tip; it was 57%, 85% and 60%: an eel's)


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
    fins: dict                                # name -> (base from, base to, tip, free rear tip, height, 0), out of EDGES: for the swimming and the skin
    pect: tuple                               # paired fins' droop in radians: pectoral, pelvic
    # The next two are the swimming's figures, as tuned together with SWING and DRAG (bigtank_shark_swim.py). The tail that is drawn is the traced one in
    # EDGES, and the backbone inside it in INSIDE (the last three rows of `up` and `down` belong to the swimming's tail).
    # The old blacktip's lower lobe was undersampled at STATIONS: its wake span reads .170 there, the traced tail's .234 (sand tiger .170, .164).
    tail_top: tuple                           # (along, up) points of the tail's upper edge ...
    tail_low: tuple                           # ... and of its lower one, round the lower lobe and the fork
    mouth: tuple                              # middle of the lip, corner, half width, how far it stands open
    eye: tuple                                # along, up, radius
    gills: tuple                              # along, for the five
    gill_y: tuple                             # their lower and upper ends
    nostril: tuple                            # along, out


# The fins' edges as traced, body lengths. A fin that stands on the back or hangs from the belly: (along, up) as in the photograph, whose own skin line it
# starts and ends on (shape() moves it to ours). A paired one: (aft of where it starts, out from its root), its height in the photograph undone for the
# droop. First the front edge, root to tip; then the hind one, root, round the free rear tip, up to the same tip. A tail: the upper edge from the stalk to the
# tip, then the lower one, round the lower lobe, up the hind edge, over the notch and round the last lobe to the same tip.
EDGES = {
    "sandtiger": {
        "dorsal": (((.462, .0935), (.480, .1010), (.500, .1140), (.520, .1265), (.533, .1325), (.542, .1352), (.5475, .1345), (.5502, .1305)),
                   ((.5450, .0675), (.5545, .0660), (.5588, .0672), (.5562, .0740), (.5535, .0830), (.5510, .0940), (.5496, .1040), (.5498, .1150), (.5506, .1240), (.5502, .1305))),
        "dorsal2": (((.668, .0425), (.680, .0480), (.690, .0555), (.700, .0650), (.713, .0745), (.725, .0810), (.735, .0845), (.7415, .0838), (.7450, .0795)),
                    ((.7360, .0235), (.7480, .0216), (.7535, .0226), (.7500, .0290), (.7462, .0380), (.7440, .0480), (.7452, .0610), (.7466, .0720), (.7450, .0795))),
        "anal": (((.706, -.0460), (.716, -.0510), (.730, -.0630), (.745, -.0770), (.758, -.0860), (.7680, -.0904), (.7755, -.0908), (.7802, -.0870)),
                 ((.7760, -.0310), (.7900, -.0298), (.7958, -.0315), (.7915, -.0410), (.7865, -.0520), (.7825, -.0640), (.7806, -.0760), (.7802, -.0870))),
        "pectoral": (((0, 0), (.020, .024), (.042, .050), (.064, .076), (.084, .098), (.100, .1125), (.112, .1205), (.121, .1245), (.1285, .1230)),
                     ((.100, 0), (.113, .002), (.1215, .0070), (.1255, .0140), (.1245, .0220), (.1208, .0350), (.1195, .0500), (.1210, .0680), (.1250, .0870), (.1300, .1040), (.1325, .1140), (.1285, .1230))),
        "pelvic": (((0, 0), (.020, .018), (.040, .036), (.056, .0495), (.070, .0580), (.080, .0600), (.0880, .0570)),
                   ((.077, 0), (.091, .001), (.1010, .0030), (.1045, .0070), (.1020, .0140), (.0965, .0250), (.0935, .0360), (.0932, .0470), (.0880, .0570))),
        "tail": (((.788, .0165), (.800, .0185), (.820, .0290), (.840, .0395), (.870, .0520), (.900, .0660), (.920, .0785), (.945, .0905), (.960, .1010), (.975, .1120), (.986, .1200), (.994, .1238), (1.0, .1215)),
                 ((.788, -.0295), (.805, -.0278), (.820, -.0320), (.830, -.0410), (.845, -.0530), (.860, -.0660), (.873, -.0735), (.883, -.0757), (.8905, -.0738), (.8932, -.0675), (.8902, -.0550), (.8895, -.0420),
                  (.8930, -.0280), (.8990, -.0190), (.9130, -.0060), (.9300, .0110), (.9450, .0270), (.9580, .0430), (.9670, .0580), (.9725, .0700), (.9735, .0790), (.9705, .0875), (.9730, .0850), (.9775, .0818),
                  (.9825, .0835), (.9875, .0900), (.9930, .1000), (.9975, .1120), (1.0, .1215)))},
    "blacktip": {
        "dorsal": (((.336, .0925), (.350, .0975), (.370, .1180), (.390, .1410), (.405, .1580), (.415, .1660), (.4245, .1695), (.4345, .1680), (.4415, .1610)),
                   ((.4560, .0778), (.4700, .0752), (.4752, .0758), (.4640, .0830), (.4520, .0930), (.4440, .1060), (.4418, .1200), (.4425, .1380), (.4436, .1500), (.4415, .1610))),
        "dorsal2": (((.655, .0345), (.666, .0368), (.680, .0435), (.695, .0500), (.706, .0537), (.7145, .0545), (.7205, .0515), (.7225, .0460)),
                    ((.7205, .0095), (.7300, .0060), (.7345, .0055), (.7300, .0135), (.7235, .0205), (.7185, .0310), (.7200, .0390), (.7225, .0460))),
        "anal": (((.655, -.0435), (.668, -.0540), (.680, -.0670), (.690, -.0765), (.700, -.0830), (.7075, -.0855), (.7130, -.0835), (.7145, -.0780)),
                 ((.7180, -.0438), (.7290, -.0438), (.7338, -.0450), (.7260, -.0478), (.7160, -.0520), (.7095, -.0585), (.7118, -.0680), (.7145, -.0780))),
        "pectoral": (((0, 0), (.018, .030), (.038, .060), (.058, .085), (.078, .109), (.098, .130), (.113, .1435), (.128, .1530), (.1380, .1575), (.1440, .1580), (.1480, .1550)),
                     ((.095, 0), (.107, .002), (.1135, .0080), (.1125, .0170), (.1070, .0290), (.1055, .0430), (.1095, .0600), (.1180, .0800), (.1280, .1010), (.1370, .1230), (.1440, .1400), (.1480, .1500), (.1480, .1550))),
        "pelvic": (((0, 0), (.022, .017), (.040, .031), (.053, .0435), (.060, .0500), (.0655, .0518), (.0695, .0490)),
                   ((.062, 0), (.076, .001), (.0855, .0025), (.0875, .0060), (.0815, .0120), (.0745, .0190), (.0705, .0300), (.0705, .0410), (.0695, .0490))),
        "tail": (((.780, -.0098), (.790, -.0085), (.810, -.0020), (.840, .0055), (.870, .0140), (.900, .0270), (.930, .0420), (.950, .0550), (.970, .0730), (.980, .0840), (.988, .0930), (.996, .1000), (1.0, .1005)),
                 ((.780, -.0485), (.790, -.0550), (.810, -.0730), (.830, -.0940), (.850, -.1130), (.870, -.1300), (.887, -.1410), (.8985, -.1455), (.9042, -.1430), (.9045, -.1350), (.8980, -.1180), (.8880, -.0980),
                  (.8790, -.0800), (.8757, -.0680), (.8820, -.0550), (.9000, -.0360), (.9200, -.0150), (.9400, .0050), (.9600, .0260), (.9700, .0400), (.9780, .0490), (.9792, .0545), (.9745, .0595), (.9790, .0575),
                  (.9860, .0600), (.9950, .0660), (1.0, .0750), (1.0015, .0880), (1.0, .1005)))},
}


def _lie(kind):
    """The tails as ours carry them. The sand tiger's lies lower than in the first photograph, a third of the way to the second's (its tip .12 and .07 of
    a length over the snout's line), and its lower lobe keeps the depth both show. The blacktip in its photograph lets its stalk hang by .0215.
    As drawn, area and span: sand tiger .0147 and .169 (the swimming's figures .0136 and .201), blacktip .0160 and .246 (.0135 and .232)."""
    top, low = (np.array(e, float) for e in EDGES[kind]["tail"])
    for e in (top, low):
        if kind == "sandtiger":
            e[:, 1] -= .13 * (e[:, 0] - .79)
        else:
            e[:, 1] += .0215
    if kind == "sandtiger":
        low[:, 1] += np.where(low[:, 1] < -.03, .28 * (-.03 - low[:, 1]), 0)
    return top, low


PAIRED = {"sandtiger": {"pectoral": .272, "pelvic": .545}, "blacktip": {"pectoral": .240, "pelvic": .510}}      # where along the body each starts


def _fins(kind):
    """What the swimming and the skin ask of a fin: (base from, base to, tip, free rear tip, height, 0)."""
    out = {}
    for name, (front, hind) in EDGES[kind].items():
        if name == "tail":
            continue
        f, h, at = np.array(front), np.array(hind), PAIRED[kind].get(name, 0.0)
        low = np.abs(h[:, 1] - h[0, 1]) < .35 * np.abs(h[:, 1] - h[0, 1]).max()
        skin = f[0, 1] + (h[0, 1] - f[0, 1]) * (f[:, 0] - f[0, 0]) / (h[0, 0] - f[0, 0])
        out[name] = tuple(round(float(v), 4) for v in (at + f[0, 0], at + h[0, 0], at + f[-1, 0], h[low, 0].max() - h[0, 0], np.abs(f[:, 1] - skin).max(), 0))
    return out


KINDS = {
    "sandtiger": Kind(
        2.3, .65, 1 / 2.72, 1.13,
        (0, .006, .015, .03, .045, .065, .10, .15, .25, .35, .45, .50, .55, .62, .70, .78, .86, .94, 1),
        (.001, .0040, .0060, .0092, .0128, .0178, .0272, .0420, .0675, .0845, .0915, .0815, .0685, .0510, .0345, .0180, .058, .098, .131),
        (.002, .0055, .0095, .0165, .0215, .0325, .0430, .0535, .0655, .0630, .0600, .0575, .0555, .0490, .0455, .0285, -.040, -.088, -.1295),
        (.003, .013, .0190, .0270, .0322, .038, .048, .057, .064, .067, .062, .057, .045, .032, .0215, .0125, .006, .003, .001),
        _fins("sandtiger"),
        (.55, .75),      # (fourth round) the pectorals held lower, as in the photographs: at 0.40 they were nearly edge-on from the side and read as rods
        ((.785, .024), (.80, .028), (.82, .034), (.838, .042), (.855, .052), (.90, .077), (.95, .104), (.985, .125), (1.0, .133)),
        ((.79, -.022), (.845, -.052), (.890, -.068), (.880, -.035), (.882, -.005), (.915, .028), (.955, .062), (.975, .092), (1.0, .130)),
        (.050, .0965, .041, .0175), (.066, .0072, .0042), (.217, .231, .245, .259, .271), (-.055, .013), (.031, .021)),
    "blacktip": Kind(
        1.4, .85, .86, 1.1,
        (0, .006, .015, .03, .05, .10, .15, .25, .35, .45, .55, .65, .75, .785, .86, .94, 1),
        (.001, .008, .0130, .0180, .0245, .040, .055, .081, .099, .080, .062, .040, .016, .009, .034, .070, .099),
        (.002, .007, .0110, .0150, .0215, .037, .043, .048, .050, .047, .040, .035, .030, .026, -.018, -.061, -.0975),
        (.003, .018, .0270, .0360, .0430, .053, .060, .066, .067, .059, .042, .0265, .0142, .0102, .0055, .003, .001),
        # the pelvic plate too is the swimming's as tuned (area .00151; as traced .0023): the mesh takes EDGES
        {**_fins("blacktip"), "pelvic": (.512, .560, .572, .016, .044, .006)},
        (.58, .80),
        ((.780, .008), (.80, .009), (.815, .012), (.83, .019), (.845, .028), (.885, .046), (.935, .070), (.978, .090), (1.0, .100)),
        ((.780, -.026), (.84, -.082), (.904, -.132), (.876, -.075), (.868, -.038), (.900, .000), (.945, .042), (.975, .068), (1.0, .098)),
        (.060, .099, .040, .0042), (.076, .0035, .0092), (.208, .220, .232, .244, .256), (-.036, .012), (.030, .027)),
}


# the body's last three rows (.86, .94, 1) inside the traced tails: the back's height, the belly's depth
INSIDE = {"sandtiger": ((.0355, .0620, .0925), (-.0150, -.0490, -.0920)), "blacktip": ((.0285, .0640, .1182), (-.0085, -.0530, -.1178))}

# and the sand tiger's snout as it is drawn, up to .045 of the body (along, up, down): deeper than the swimming's as tuned, round at its tip, its top
# nearly straight to the eye, from its depth against the distance to the eye in iNaturalist 150646864, 68481348 and 234346103. Its width is the
# same, and KINDS, which the water model reads, is left alone
SNOUT = {"sandtiger": ((0, .0012, .003, .006, .015, .030, .045), (.0006, .0027, .0042, .0058, .0079, .0109, .0138), (.0010, .0035, .0054, .0073, .0119, .0176, .0215)),
         "blacktip": ((), (), ())}


class Form:
    """The body's surface, before any fin: where it is at a place along it."""

    def __init__(self, kind: str):
        k = self.k = KINDS[kind]
        near, *tips = SNOUT[kind]
        rest = sum(a <= near[-1] for a in k.at) if near else 0
        up, down = (PchipInterpolator((*near, *k.at[rest:]), (*tip, *rows[rest:-3], *inside)) for rows, tip, inside in zip((k.up, k.down), tips, INSIDE[kind]))
        self.wide = PchipInterpolator(k.at, k.wide)
        self.mid = lambda s: (up(s) - down(s)) / 2
        self.high = lambda s: np.maximum((up(s) + down(s)) / 2, 4e-4)
        # the mouth's plan (2 a round bow, more a squarer one) and the shelf behind the opening: the sand tiger's jaw hangs, and its gum shows from the side
        self.bow, self.shelf = (2.7, .0175) if kind == "sandtiger" else (2.0, 0.0)

    @staticmethod
    def square(s):
        """How boxy the section is: a flat-bottomed head, a round body."""
        return 2.0 + .55 * np.exp(-((s - .05) / .07) ** 2)

    def out(self, y, s):
        """Half the width at a height."""
        n = self.square(s)
        return self.wide(s) * np.maximum(1 - np.abs((y - self.mid(s)) / self.high(s)) ** n, 0) ** (1 / n)

    def height(self, x, s, side):
        """The skin's height at a place across: side 1 the back, -1 the belly."""
        n = self.square(s)
        return self.mid(s) + side * self.high(s) * np.maximum(1 - np.abs(x / self.wide(s)) ** n, 0) ** (1 / n)

    def lip(self, x, s):
        """Distance behind the middle of the mouth's opening, and 0..1 inside its width."""
        a, b, wide, _ = self.k.mouth
        q = np.abs(x) / wide
        return s - (a + (b - a) * q ** self.bow), step(1.06, .90, q)

    def jaw(self, q):
        """How far round the jaw's own curve a place is, 0 in front and 1 at the corner; `q`: its share of the mouth's half width."""
        a, b, wide, _ = self.k.mouth
        t = np.linspace(0, 1, 400)
        far = np.concatenate([[0], np.cumsum(np.hypot(np.diff(t * wide), np.diff((b - a) * t ** self.bow)))])
        return np.interp(q, t, far / far[-1])

    def part(self, q):
        """How far the mouth is open before its middle line and behind it, at a share of its half width. The sand tiger's closes towards the corner:
        its toothed opening ends at .100 of the body, not at .13 (measured in iNaturalist 234346103, side on)."""
        gap, near = self.k.mouth[3], step(.45, 1.0, np.abs(q)) if self.shelf else 0 * np.abs(q)
        return gap * (1 - .62 * near), self.shelf * (1 - .80 * near)

    def open(self, x, y, s):
        """The underside with the mouth in it: a trench, steep under the upper lip and easing out over the lower jaw."""
        d, on = self.lip(x, s)
        gap, sill = self.part(x / self.k.mouth[2])
        on = on * step(-.05, -.25, (y - self.mid(s)) / self.high(s))
        cut = np.where(d < 0, np.exp(-(np.abs(d) / (gap * .62 + .0008)) ** 3), np.exp(-(np.abs(d) / (gap * 1.05 + .0030)) ** 2)) * on
        lift = cut
        if self.shelf:                                                 # behind the opening a sunken shelf of gum as far as the lower lip, which the teeth stand on
            back = np.exp(-(np.abs(d) / sill) ** 7) * on
            cut, lift = np.where(d < 0, cut, back), np.where(d < 0, cut, back * np.exp(-(np.abs(d) / (.42 * sill)) ** 2))
        return x * (1 - 10 * gap * cut), y + 1.1 * gap * lift


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def _grid(nu, nv, flip=False):
    i = np.arange((nu - 1) * nv).reshape(nu - 1, nv)[:, :-1].ravel()
    f = np.concatenate([np.stack([i, i + nv, i + 1], 1), np.stack([i + 1, i + nv, i + nv + 1], 1)])
    return f[:, ::-1] if flip else f


# ------------------------------------------------------------------------------------------------------------ swimming

S = np.linspace(0, 1, 65)


def swim(P, phase, amp=1.0, bend=0.0, wave=1.0):
    """Rest points -> points now. `phase` in tail beats; `bend`: radians between snout and tail tip, positive in a turn to the right.
    The body's middle line keeps its length; every slice turns with it."""
    a = AMP[0] + AMP[1] * S + AMP[2] * S ** 2
    k = 2 * np.pi * (phase - S / wave)
    slope = amp * ((AMP[1] + 2 * AMP[2] * S) * np.sin(k) - a * 2 * np.pi / wave * np.cos(k))
    angle = np.arctan(slope) + bend * (S - PIVOT)
    d = S[1]
    x = np.concatenate([[0], np.cumsum((np.sin(angle[1:]) + np.sin(angle[:-1])) / 2)]) * d
    z = np.concatenate([[0], np.cumsum((np.cos(angle[1:]) + np.cos(angle[:-1])) / 2)]) * d
    x += amp * np.interp(PIVOT, S, a * np.sin(k)) - np.interp(PIVOT, S, x)
    z -= np.interp(PIVOT, S, z)
    s = P[:, 2] + PIVOT
    t, X, Z = (np.interp(s, S, q) for q in (angle, x, z))
    return np.stack([X + np.cos(t) * P[:, 0], P[:, 1], Z - np.sin(t) * P[:, 0]], 1)


# --------------------------------------------------------------------------------------------------------------- shape

def gill(k, i, y):
    """Slit i's own run at heights y: (how much of it is there 0..1, how far its line lies aft of the kind's place). No two begin or end at one
    height, and each bows (24 Dec, beside photographs: five alike and level read as a comb). The mesh's flaps and the skin's slits both use it."""
    low, high = k.gill_y
    tall, own = high - low, np.random.default_rng([int(k.metres * 100), i]).uniform(-1, 1, 4)
    low, high = low + tall * (.07 + .07 * own[0]), high - tall * (.10 + .10 * own[1])
    t = np.clip((y - low) / (high - low), 0, 1)
    return step(0, .16, t) * step(1, .74, t), tall * (.05 * own[2] + (.10 + .05 * own[3]) * (2 * t - 1) ** 2)


def frayed(u, rng):
    """How much of the chord is gone from a fin's hind edge, root to tip: a few bites and nicks of their own size, and a fine fray all along
    that thickens towards the tip. No grown shark's is whole."""
    out = 0 * u
    for _ in range(rng.integers(3, 6)):                                # (deeper and evener, the fins looked chewed)
        wide = rng.uniform(.008, .022)
        out = out + rng.uniform(.25, 1) ** 4 * .075 * np.exp(-np.abs((u - rng.uniform(.25, .94)) / wide) ** 1.6)
    knots = np.linspace(0, 1, 72)
    return out + np.interp(u, knots, rng.uniform(0, 1, 72) ** 2) * .017 * step(.12, .75, u)


def _edge(points, n, t):
    """A traced edge as a smooth line, at shares t of its own length."""
    q = np.array(points, float)
    far = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
    return PchipInterpolator(far / far[-1], q)(t)


def _fin(front, hind, rng, nu=72, nv=34, root=.12, tip=.07, fray=.6):
    """A flat fin between two traced edges: places (.., 2), half its thickness, u (root to tip) and v (front edge to hind edge). In section it is a
    foil: round and thickest at a third, running out thin behind; `root`, `tip`: its thickness there, as a share of the chord."""
    t = np.sin(np.linspace(0, np.pi / 2, nu))[:, None]
    v = (1 - np.cos(np.linspace(0, np.pi, nv)))[None] / 2
    f, h = _edge(front, nu, t[:, 0]), _edge(hind, nu, t[:, 0])
    gone = fray * frayed(t, rng) * step(.5, 1, v) * step(.80, .66, t) * step(.10, .25, t)              # nicks: only in the hind edge, clear of the tips
    at = f[:, None] + (h - f)[:, None] * (v * (1 - gone))[..., None]
    chord = np.hypot(*(h - f).T)[:, None]
    foil = np.sqrt(v) * (1 - v) ** .9 / .43
    return at, np.maximum(.5 * chord * (root + (tip - root) * t) * foil, 2e-5), t * np.ones_like(v), v * np.ones_like(t)


def _sheet(parts, at, normal, thick, colour, u=None, v=None):
    """Both faces of a thin fin. `u`, `v`: its own place (root to tip, front edge to hind edge); kept as `flat` plus one, so that a fin's points
    can be told from the other plain parts (teeth, eyes), whose flat is nought: the skin's shader draws the fin's rays from it."""
    for side in (1, -1):
        flat = None if u is None else np.stack([u + 1, v + 1], -1) * np.ones(thick.shape + (1,))
        parts.append((at + side * thick[..., None] * normal, _grid(*thick.shape, side < 0), colour(side), flat, -1))


def shape(kind="sandtiger", ns=320, na=26):
    """{points, faces, colours, flat, skin}: skin 0 the flanks (flat: up, along), 1 the belly and 2 the back (flat: right, along)."""
    from aquarium.tools.bigtank_shark_skin import _paint, fin_colour
    form, k, parts = Form(kind), KINDS[kind], []
    # rows close together on the head, where the mouth, eye and gills are
    s = np.interp(np.linspace(0, 1, ns), [0, .05, .50, .66, 1], [.0005, .008, .125, .29, .985])[:, None]
    wide, mid, high, n = form.wide(s), form.mid(s), form.high(s), form.square(s)
    close = np.concatenate([[.01, .55, .85], np.ones(ns - 3)])[:, None]              # the snout's tip is shut
    runout = lambda s: step(1.002, .972, s)                               # the spine runs out to nothing before the tip   # noqa: E731
    wide, high = wide * close * (1 - .06 * step(.783, .802, s)) * runout(s), high * close       # along the tail the lobe itself is this wide, and holds the spine inside it
    fine = na >= 40                                                    # drawn for the glass: the fins' markings are painted on their points, and coarse ones gave them saw teeth
    for a0, a1, skin in ((-42, 42, 0), (138, 222, 0), (222, 318, 1), (42, 138, 2)):
        a = np.radians(np.linspace(a0, a1, na * (3 if skin == 1 else 1)))[None]
        c, e = np.cos(a), np.sin(a)
        x, y = wide * np.sign(c) * np.abs(c) ** (2 / n), mid + high * np.sign(e) * np.abs(e) ** (2 / n)
        flat = np.stack([y if skin == 0 else x, s * np.ones_like(a)], -1)
        x, y = form.open(x, y, s)
        # the gills: each slit's hind edge lies over the next
        if skin < 2:
            for i, g in enumerate(k.gills):
                on, aft = gill(k, i, y)
                g = g + aft
                x = x * (1 + (.006 * np.exp(-((s - g + .004) / .004) ** 2) - .013 * np.exp(-((s - g - .0012) / .0016) ** 2)) * on)
        parts.append((np.stack([x, y, s - PIVOT + 0 * x], -1), _grid(ns, a.shape[1], True), None, flat, skin))

    def paint(name, u, v, at=None, root=None):
        """A fin's colour; `root`: how far it is still the body's own at each place (a fin begins in the hide's colour: painted apart it looked stuck on)."""
        def colour(side):
            c = fin_colour(kind, name, u, v, side, at)
            if root is None:
                return c
            s = np.clip(at[..., 0], 0, .98)
            up = np.clip((at[..., 1] - form.mid(s)) / form.high(s), -.98, .98)
            s = np.minimum(s, .80)                                     # a tail's root has the stalk's colours where the two meet, and keeps them beyond
            y = form.mid(s) + up * form.high(s)
            return c + (_paint(kind, form, form.out(y, s), y, s)[0] - c) * root[..., None]
        return colour

    seed = int(k.metres * 100)
    for i, name in enumerate(("dorsal", "dorsal2", "anal")):
        front, hind = (np.array(e, float) for e in EDGES[kind][name])
        way = -1 if name == "anal" else 1
        skin = lambda s: form.mid(s) + way * form.high(s)                                # noqa: E731
        ends = np.array([front[0], hind[0]])
        lift = skin(ends[:, 0]) - ends[:, 1]                           # from the photograph's back to ours
        for e in (front, hind):
            e[:, 1] += np.interp(e[:, 0], ends[:, 0], lift)
        at, thick, u, v = _fin(front, hind, np.random.default_rng([seed, i]), *((150, 110) if fine else (72, 34)))
        s = np.minimum(at[..., 0], .80)
        at[..., 1] -= (at[:1, :, 1] - skin(s[:1])) * step(.35, 0, u)                       # its foot lies along the back, bent as the back is
        out = np.maximum(way * (at[..., 1] - skin(np.minimum(at[..., 0], .80))), 0)
        tall = out.max()
        # it grows out of the back, not on it: a hollow curve that leaves the back level and meets the fin upright (steeper, its foot was a dark seam)
        r = np.minimum(.16 * tall, .30 * form.wide(s))
        near = np.clip(1 - out / r, 0, 1)
        thick = np.minimum(thick + r * (1 - np.sqrt(1 - near ** 2)) * np.sqrt(4 * v * (1 - v)), np.maximum(thick, .62 * form.wide(s)))
        sink = lambda t, s: form.high(s) * (1 - np.sqrt(np.maximum(1 - (t / form.wide(s)) ** 2, .05)))      # how far the round back has fallen away that far out  # noqa: E731
        at[..., 1] -= way * sink(thick, s) * near ** 2
        foot, under = at[:1].copy(), thick[:1] * 1.25 + .0004            # and goes on just under the hide, the way the hide lies
        foot[..., 1] = skin(s[:1]) - way * (sink(under, s[:1]) + .0016)
        at, thick, u, v, out = (np.concatenate([a, b]) for a, b in ((foot, at), (under, thick), (u[:1], u), (v[:1], v), (0 * out[:1], out)))
        _sheet(parts, np.stack([0 * u, at[..., 1], at[..., 0] - PIVOT], -1), np.array([1.0, 0, 0]), thick, paint(name, out / tall, v, at, step(.30, .04, out / tall)), u, v)
    for name, droop in zip(("pectoral", "pelvic"), k.pect):
        start, end, _, _, high, _ = _fins(kind)[name]
        for side in (1, -1):
            at, thick, u, v = _fin(*EDGES[kind][name], np.random.default_rng([seed, 10 + len(name), side + 1]), 90 if name == "pectoral" else 60, 40, .13, .08, .15)
            z, out = start + at[..., 0], at[..., 1]
            thick = thick + .0040 * np.exp(-out / .008) * np.sqrt(4 * v * (1 - v)) * (1 - u) ** 2
            z, out, thick, u, v = (np.concatenate([a, b]) for a, b in ((z[:1], z), (out[:1] - .022, out), (thick[:1] * 1.4, thick), (u[:1], u), (v[:1], v)))
            base = np.clip(start + (end - start) * v[:1], 0, .78)
            x0, y0 = form.wide(base) * (.80 if name == "pectoral" else .52), form.mid(base) - form.high(base) * (.52 if name == "pectoral" else .80)
            sag = droop + .13 * np.clip(out / high, 0, 1) ** 2             # the outer half bends down a little under its load (GUESS)
            at = np.stack([side * (x0 + out * np.cos(sag)), y0 - out * np.sin(sag) - .16 * (z - z[:, :1]), z - PIVOT], -1)
            normal = np.stack([side * np.sin(sag), np.cos(sag), 0 * sag], -1)
            _sheet(parts, at, normal, thick, paint(name, np.clip(out / high, 0, 1), v), u, v)
    at, thick, u, v = _fin(*_lie(kind), np.random.default_rng([seed, 9]), *((260, 150) if fine else (150, 44)), .085, .05, .35)
    s = np.clip(at[..., 0], 0, 1)
    lim = .95 * form.high(s) + .2 * step(.782, .865, s)                 # it comes out of the stalk, not over it
    at[..., 1] = form.mid(s) + np.clip(at[..., 1] - form.mid(s), -lim, lim)
    # the spine lies inside the lobe, not on it: one body, thickest along the spine (as wide as the spine is, no wider), falling away to a blunt upper
    # edge and, further, into the web below (24 Dec: a tube on a thin sheet read as a rope laid along the tail, ending in a rod)
    mid, high = form.mid(s), form.high(s)
    over = np.maximum(np.interp(s, *_lie(kind)[0].T) - mid, 1e-4)
    away = np.where(at[..., 1] > mid, (at[..., 1] - mid) / over, (mid - at[..., 1]) / (2.6 * high + .010))
    full = np.maximum(1 - away ** 2, 0) ** np.where(at[..., 1] > mid, .7, 1.3) * step(1.0, .80, v)
    stalk = .99 * np.sqrt(np.maximum(1 - ((at[..., 1] - mid) / high) ** 2, 0))           # where it begins it has the stalk's own section: another one began with a step
    full = stalk + (full - stalk) * step(.785, .870, s)
    thick = thick + (np.maximum(form.wide(s) * runout(s), thick) - thick) * full
    _sheet(parts, np.stack([0 * u, at[..., 1], at[..., 0] - PIVOT], -1), np.array([1.0, 0, 0]), thick, paint("tail", u, v, at, step(.91, .80, s) * full ** .5), u, v)
    _eyes(parts, form, kind)
    _teeth(parts, form, kind)
    out = {q: [] for q in ("points", "faces", "colours", "flat", "skin")}
    count = 0
    for p, f, c, flat, skin in parts:
        p = p.reshape(-1, 3)
        out["points"].append(p)
        out["faces"].append(f + count)
        out["colours"].append(np.zeros((len(p), 3)) if c is None else np.clip(c.reshape(-1, 3), 0, 1))
        out["flat"].append(np.zeros((len(p), 2)) if flat is None else flat.reshape(-1, 2))
        out["skin"].append(np.full(len(p), skin))
        count += len(p)
    out = {q: np.concatenate(v) for q, v in out.items()}
    out["faces"] = out["faces"].astype(np.int32)
    return out


def _eyes(parts, form, kind):
    at, up, r = form.k.eye
    q, a = np.meshgrid(np.linspace(0, 1, 26), np.linspace(0, 2 * np.pi, 48), indexing="ij")
    b, c = q * np.cos(a), q * np.sin(a)                                # along (tailward) and up, in radii
    if kind == "sandtiger":
        # as bigtank_shark_skin.hlsl draws it in Unreal: the eye itself is .78 of the ball, dull, darker at its rim, a small pupil, the brow's shade above;
        # round it a dark groove and an uneven lid, paler below and in front than above (photographs)
        qe, round_ = q / .78, np.arctan2(c, b)
        col = np.array([.27, .25, .165]) * ((1 - .55 * step(.45, 1.0, qe)) * (.02 + .98 * step(.85, 1.15, np.hypot(b / .164, c / .211))) * (1 - .72 * step(-.156, .546, c)))[..., None]
        lid = np.exp(-((qe - 1.13) / .075) ** 2) * np.clip(.30 - .55 * np.sin(round_ + .5) + .22 * np.sin(3 * round_ + 1) + .14 * np.sin(7 * round_), 0, 1)
        socket = np.array([.120, .083, .048]) * ((.42 + .58 * step(1.0, 1.28, qe)) * (1 - .45 * np.exp(-((qe - 1.02) / .05) ** 2)) + 1.5 * lid)[..., None]
        col = col + (socket - col) * step(.88, 1.06, qe)[..., None] + .004
        col = col + .55 * step(1.0, .5, np.hypot(b + .17, c - .28) / .09)[..., None]    # the lamp's glint, painted: it can't move
    else:                                                              # a ringed eye with an upright slit
        iris, pupil = np.array([.36, .33, .22]), np.hypot(b / .40, c / .70)
        col = iris * (1 - .35 * step(.45, .80, q))[..., None]
        col = col * (1 - .97 * step(1.12, .88, pupil))[..., None]
        col = col * (1 - .90 * step(.80, .90, q))[..., None] + .015
        col = col + .75 * step(1.0, .5, np.hypot(b + .22, c - .36) / .13)[..., None]    # the lamp's glint, painted: it can't move
    x0 = form.out(up, at)
    lean = np.gradient(form.out(up, np.array([at - .012, at, at + .012])), .012)[1]     # the head narrows forward: the eye looks a little ahead
    for side in (1, -1):
        x = form.out(up + c * r, at + b * r) * .5 + (x0 + lean * b * r) * .5 + r * (.34 * np.sqrt(np.maximum(1 - q ** 2, 0)) + .02)
        parts.append((np.stack([side * x, up + c * r, at + b * r - PIVOT], -1), _grid(26, 48, side > 0), col, None, -1))


def _teeth(parts, form, kind):
    """The sand tiger's: slender awls standing in the gum of both jaws, curved back, long in front and small towards the corners, the lower ones showing
    most (photographs: iNaturalist 150646864, 68481348 and 22460029). The blacktip's stay behind its lip and are left out."""
    if kind != "sandtiger":
        return
    a, b, wide, gap = form.k.mouth
    rng = np.random.default_rng(7)
    ring, even = np.linspace(0, 2 * np.pi, 9), np.linspace(0, 1, 400)
    # (which jaw, how far behind the lip's middle line as a share of the opening's own depth there, how many, how long, how far round to the corner):
    # sized against the distance from eye to snout in iNaturalist 150646864 and 68481348, the front ones an eighth to a sixth of it; three rows below and two
    # above, crowded and crossing in front, further apart at the sides; the front lower ones point more forward than up, out past their lip
    for jaw, share, count, long, far in ((-1, .36, 23, .0094, .93), (-1, .10, 19, .0078, .86), (1, .90, 25, .0124, .95), (1, .66, 23, .0112, .90),
                                         (1, .42, 17, .0094, .70)):
        even_t = np.linspace(-1, 1, count)                             # along the jaw's own curve, not across the mouth, and closer together in front
        for t in far * np.sign(even_t) * np.abs(even_t) ** 1.35 + rng.normal(0, .017, count):
            q = np.sign(t) * np.interp(abs(t), form.jaw(even), even)
            if rng.random() < .05:                                     # one here and there is out
                continue
            top, sill = form.part(q)
            s = a + (b - a) * abs(q) ** form.bow + (sill if jaw > 0 else -top) * share
            x = q * wide
            x, y = form.open(x, form.height(x, s, -1), s)              # on the mouth's own wall, where the gum is
            front = 1 - q * q
            size = long * rng.uniform(.62, 1.12) * (1 - .68 * abs(t) ** 1.7)
            if jaw < 0:
                way, bow = np.array([.10 * q, -1.0, .10]), np.array([-.22 * q, 0, .30])
            else:
                way, bow = np.array([.50 * q, 1.0 - .45 * front * (share > .8), -(.85 + 1.25 * (share > .8)) * front]), np.array([-.26 * q, .30 * front, .20 + .10 * front])
            way = way / np.linalg.norm(way) + rng.normal(0, .20, 3) * (1, .3, .8)       # no two lean alike: they cross
            u = np.array([0, .07, .13, .19, .28, .42, .60, .80, 1])[:, None]
            taper = size * (.098 * (1 - u ** 2.1) + .085 * np.exp(-(u / .10) ** 2))     # a stout awl out of a low, broad lobe of gum
            root = np.array([x, y, s - PIVOT]) - way * size * .14      # its foot is inside the gum
            p = root + u[..., None] * way * size * 1.14 + (u ** 2)[..., None] * bow * size
            p = p + np.stack([np.cos(ring) * taper, 0 * ring * taper, np.sin(ring) * taper], -1)
            c = np.array([.60, .595, .545]) * (.90 + .16 * u)
            c = c + (np.array([.43, .315, .31]) * rng.uniform(.80, 1.10) - c) * step(.21, .12, u)                    # gum round its foot
            parts.append((p, _grid(9, 9), np.repeat(c[:, None], 9, 1), None, -1))


class SharkSkin:
    """What bigtank_film.picture draws a shark from (bigtank_film.Skin says what each part means)."""
    half, length, across = HALF, LENGTH, np.array([1, 0, 0])

    def __init__(self, kind="sandtiger", px=2048):
        from aquarium.tools import bigtank_shark_skin as skin
        from aquarium.tools.bigtank_film import kept
        self.mesh = shape(kind)
        m = kept(f"shark-{kind}-{px}", lambda: dict(zip(("maps", "relief"), skin.maps(kind, px))), skin.__file__, __file__)
        self.maps, self.relief = m["maps"], m["relief"]
