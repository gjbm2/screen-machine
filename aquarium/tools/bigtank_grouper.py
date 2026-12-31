"""The big tank's giant grouper (Epinephelus lanceolatus, 1.6 m): its body, and everything it does with it as a closed form that a vertex shader
repeats (aquarium/unreal/Shaders/bigtank_grouper_move.hlsl; bigtank_grouper_check.py runs that file beside this one): the tail's beat down the
spine (the sharks' form, the grouper's own travel), the side fins' sculling, the jaw's yawn.

Lengths are in body lengths, snout to the tail fin's hind edge; nose -Z, back +Y, right +X; height 0 is the body's middle at its deepest.
The outline is read off photographs, side on: Commons "Epinephelus lanceolatus Otaru 2" (the outline, the fins, the eye, the markings), "Serranidae
Epinephelus lanceolatus 1" (a big grey adult: the lips, the gill cover, the side fin held out), "Epinephelus lanceolatus head" and "Otaru 1" (the
head close: the eye, the lips, the mouth's corner), iNaturalist 190568883 (on the sand: the fins' spots). Widths are from "GiantGrouper018" (head
on) and rougher (GUESS to a tenth). The photographs are not kept in the repo.

Weight: FishBase's length-weight estimates for the species (W = a L^b g, cm: a 0.0117 to 0.0173, b 3.0 to 3.04) give 59 to 71 kg at 1.6 m; the
largest on record (2.7 m, 400 kg) scales to 83 kg. The body here holds 80 litres.

How it moves (Webb 1994, Blake 2004 on slow swimming; Walker and Westneat 2002 on rowing fins): a grouper hovers and manoeuvres with its side
fins: it rows with them (broadside on the stroke that pushes, edge on coming back) and so goes forward, backs, turns on the spot and holds its
height; to travel it folds them and beats a short broad tail, the wave growing over the hind half of the body (subcarangiform). The beat and the
stride are a GUESS from that family (about half a body length a beat when slow): no one has filmed a giant grouper in a flume.
"""
from __future__ import annotations

import functools

import numpy as np
from scipy.interpolate import PchipInterpolator

from aquarium.tools import bigtank_shark as SH
from aquarium.tools.bigtank_shark import _grid, step

HALF, LENGTH, PIVOT = 0.158, 1.0, 0.36        # the maps' reach across and along; what the animal turns about, aft of the snout
AMP = (0.016, -0.084, 0.168)                  # half the sideways travel along the body: 0.016 at the snout, 0.006 a quarter along, 0.10 at the tail's edge
END = 0.83                                    # where the body ends and the tail fin begins
METRES, SPEED, HERTZ, WAVE = 1.6, 0.30, 0.42, 1.0      # its length; m/s travelling; tail beats a second then; body lengths in one wave of the body
BEND = 1.3                                    # radians between snout and tail when the record's bend is 1 (the sharks' own)

AT = (0, .006, .015, .03, .06, .10, .15, .20, .26, .33, .40, .47, .54, .61, .68, .74, .79, .83)
UP = (.010, .018, .027, .039, .060, .086, .110, .128, .142, .150, .149, .141, .127, .109, .089, .071, .059, .056)
DOWN = (.018, .031, .041, .054, .075, .098, .121, .138, .149, .154, .152, .144, .129, .108, .083, .064, .054, .052)
WIDE = (.016, .031, .042, .054, .069, .081, .089, .092, .093, .090, .083, .073, .061, .048, .036, .027, .021, .018)
EYE = (.094, .064, .0108)                     # along, up, radius: small, high on the head, each in a turret of skin
TURRET = (.0078, 1.75)                        # how high the turret stands off the head, and how wide it is in eye radii
MOUTH = ((.000, -.004), (.158, -.078))        # the gape: from the snout's tip back and down to its corner, turned down, behind the eye
HINGE = (.172, -.080)                         # the jaw's joint: along, up
GAPE = 0.62                                   # radians the lower jaw drops in a full yawn
BREATH = .2                                   # the record's pamp up to here is breathing, above it the yawn (pose)
AJAR, FLARE = .055, .020                      # breathing: how far the mouth stands open between breaths (a share of GAPE's swing), how far the gill covers' hind edge lifts
PLATE = ((.036, .017, .0085), (.150, .008, .0215))      # the upper jaw's broad plate: (along, above the gape, half as wide) at its front end and its hind one
NOSE, CHIN = .012, .034                       # over how much of the length the upper and the lower jaw's tips round off
JUT = .022                                    # how far the lower jaw stands out before the upper
COVER = (.345, 7.0, .010)                     # the gill cover's hind edge: furthest back, how fast it leans forward above and below, at which height

# The fins that stand in the body's middle plane: (which way, along the root, along the free edge, the edge's height off the body), front to back.
# The dorsal is one fin: eleven spines, low and notched, then the soft rays, higher and rounded.
MEDIAN = {
    "dorsal": (1, (.335, .370, .420, .470, .520, .570, .600, .640, .690, .740, .790, .805), (.345, .385, .435, .485, .535, .580, .612, .665, .725, .785, .825, .830),
               (.000, .040, .050, .050, .046, .040, .044, .075, .088, .080, .045, .000)),
    "anal": (-1, (.600, .630, .670, .710, .750, .775), (.605, .655, .705, .745, .785, .795), (.000, .055, .075, .070, .040, .000)),
}
SPINES = (.335, .600, 11)                     # the dorsal's spines: from, to along its root, and how many
TAIL = (.815, .052, .185, .122)               # the tail fin, a rounded paddle: its root along and half as high; how far it reaches back; half its height

# The side fins: broad rounded fans. `base`: where the root's middle is (along, up as a share of the body's half height there, out as a share of its
# width at that height); `long`: its longest ray; `root`: half the root's height; `fan`: how far the outer rays lean from the middle one.
PECT = {"base": (.335, -.30, .96), "long": .175, "root": .036, "fan": .66}
# The belly fins are held half spread, their front edge out and down, so that a broad blade shows from the side. `turn`: how far that is, 0 lying flat.
PELVIC = {"base": (.350, -.90, .45), "long": .118, "root": .024, "fan": .62, "out": .24, "down": .46, "turn": .85}
# How the side fins are held and moved (radians). Each pose is (the fin's angle out from the flank, its angle up, how far the blade is turned: 0 the
# open fan upright, its face to the side; a quarter turn: lying flat). `rest`: doing nothing, a broad open fan carried back along the flank and
# a little down (film of a Malabar rockcod hovering, UShaka: about 15 degrees below level, never hanging). `hover`: the middle of its stroke when it
# works hard: it rows OUT from the flank, for held 65 degrees out the strokes go fore and aft and turn it on the spot; at 40 degrees they mostly
# pushed it sideways. The harder it works, the further it goes from the one to the other. `fold`: travelling, still open, nearer the flank (the same
# film); upright, the two only press the water aside, each against the other. Tilted, front edge up or down, they are planes that lift or sink it (`plane`: how far they
# tilt either way at the most, and how far out they go for it, clear of the flank).
# `swing`: the stroke's half sweep at full strength; `lag`: how many beats the tip is behind the root; `feather`: how far the blade turns either way from
# the middle of its stroke; `flutter`: the rays' own ripple when it does nothing.
SCULL = {"rest": (.60, -.22, -.15), "hover": (1.14, -.17, np.pi / 4), "fold": (.42, .0, .0), "swing": .85, "lag": .10, "feather": .78, "flutter": .12, "plane": (.55, .30)}
# Each fin's number (bigtank_grouper_fins.py has its rays, its edge and its marks).
FINS = {"dorsal": 2, "anal": 3, "right": 4, "left": 4, "belly right": 5, "belly left": 5, "tail": 6}
# A side fin is not flat: its upper and lower rays curl to one face, and its tips droop to it (body lengths). The belly fins by half as much.
CUP, DROOP = .016, .012
# The soft parts of its other fins (the back fin behind its spines, the anal fin, the belly fins) are never quite still: a small slow wave runs back
# through them, out at the edge and nought at the root, once to each beat of the side fins; less when it travels. It is only seen: it is far too
# small to push, and the water knows nothing of it. (half the sway at the edge, waves to a body length, how much of it is left when travelling)
RIPPLE = (.011, 5.0, .4)
BELLY_WAY = (.75, .66)                        # the belly fins sway this way, off their own face: outward and up


class Form:
    """The body's surface, before any fin: where it is at a place along it."""

    def __init__(self):
        self.up, self.down = PchipInterpolator(AT, UP), PchipInterpolator(AT, DOWN)
        self.wide = PchipInterpolator(AT, WIDE)
        self.mid = lambda s: (self.up(s) - self.down(s)) / 2
        self.high = lambda s: np.maximum((self.up(s) + self.down(s)) / 2, 4e-4)

    @staticmethod
    def square(s):
        """How boxy the section is: a broad flat-topped head, a rounder body, a lens of a tail stalk."""
        return 2.0 + .45 * np.exp(-((s - .08) / .09) ** 2) - .15 * step(.55, .80, s)

    def out(self, y, s):
        """Half the width at a height."""
        n = self.square(s)
        return self.wide(s) * np.maximum(1 - np.abs((y - self.mid(s)) / self.high(s)) ** n, 0) ** (1 / n)

    def height(self, x, s, side):
        """The skin's height at a place across: side 1 the back, -1 the belly."""
        n = self.square(s)
        return self.mid(s) + side * self.high(s) * np.maximum(1 - np.abs(x / self.wide(s)) ** n, 0) ** (1 / n)

    @staticmethod
    def cover(y):
        """Where the gill cover's hind edge is at a height."""
        return COVER[0] - COVER[1] * (y - COVER[2]) ** 2

    @staticmethod
    def gape(s):
        """The mouth's line: its height at a place along the head."""
        (a0, b0), (a1, b1) = MOUTH
        t = np.clip((s - a0) / (a1 - a0), 0, 1)
        return b0 + (b1 - b0) * (.80 * t ** 1.10 + .20 * t ** 5)        # the corner turned down


def plate(y, s):
    """How far a point of the head is inside (below nought) or outside the outline of the upper jaw's plate: a paddle, broad and round behind."""
    (s0, d0, r0), (s1, d1, r1) = PLATE
    t = np.clip((s - s0) / (s1 - s0), 0, 1)
    mid = d0 + (d1 - d0) * t + Form.gape(s0 + (s1 - s0) * t)
    return np.hypot(s - (s0 + (s1 - s0) * t), y - mid) - (r0 + (r1 - r0) * t)


def tip(s, up):
    """How far out from the gape the skin is near the end of the snout: the tips of the two jaws are round and shut, the chin the blunter."""
    close = np.clip(s / (CHIN + (NOSE - CHIN) * up), 0, 1)
    return np.sqrt(close * (2 - close))


def jaw_weight(y, s, lower=None):
    """How much of the lower jaw's swing a point of the head takes (0..1), from where it is at rest: all of it below the gape in front of its
    corner, none above the gape, on the upper jaw's plate, behind the joint or deep in the throat (whose skin stretches). `lower`: on the mesh the
    two lips are cut apart, and a point says itself which it is on."""
    under = step(.0004, -.0004, y - Form.gape(s)) if lower is None else lower
    free = step(0, .012, np.where(s > MOUTH[1][0] - .045, plate(y, s) + .004, 1.0))          # the plate's hind end hangs over the lower jaw and stays with the head
    return under * free * step(HINGE[0] - .004, HINGE[0] - .055, s) * step(HINGE[1] - .080, HINGE[1] - .022, y)


def mass(metres: float = METRES) -> float:
    """Kilograms: the body's own volume (bigtank_grouper_swim cuts it into pieces of the same) at the water's weight."""
    form, s = Form(), np.linspace(0, END, 400)
    return float(1025 * np.pi * np.trapezoid(form.high(s) * form.wide(s), s) * metres ** 3)


# ------------------------------------------------------------------------------------------------------------ moving

S = np.linspace(0, 1, 65)


def swim(P, phase, amp=1.0, bend=0.0):
    """bigtank_shark.swim with the grouper's own travel along the body: rest points -> points now. `phase` in tail beats; `amp` 1 the full beat;
    `bend`: radians between snout and tail, positive in a turn to the right."""
    old = SH.AMP, SH.S, SH.PIVOT
    SH.AMP, SH.S, SH.PIVOT = AMP, S, PIVOT
    try:
        return SH.swim(P, phase, amp, bend, WAVE)
    finally:
        SH.AMP, SH.S, SH.PIVOT = old


@functools.lru_cache(None)
def fin_base(side):
    """Where a side fin is hinged (its root's middle), in the body's rest frame. Worked out once: do not write to it."""
    form = Form()
    at, up, out = PECT["base"]
    y = float(form.mid(at) + up * form.high(at))
    base = np.array([side * float(form.out(y, at)) * out, y, at - PIVOT])
    base.setflags(write=False)
    return base


def fin_frame(side, u, pect, row, heave, fold):
    """A side fin's own axes where it is `u` of the way from root to tip: (e along its rays, c across the blade, n the blade's face), each (..., 3),
    body frame. `pect`: the sculling beat, in turns; `row`: this fin's rowing, -1..1 (forward thrust positive); `heave`: both fins' flapping, -1..1
    (lifting positive; travelling, the tilt of the fins as planes: up positive); `fold`: 0 held out to scull .. 1 swept back flat for travelling
    (the tail's beat, `amp`). The two fins are each other's mirror image.
    Asked nothing it is a fan lying back at `rest`, and does not sweep. Asked to work it moves out toward `hover` and sweeps (forward and out, or
    up) by a sine, as far as it is asked to work whichever way; its blade turns toward broadside on the half of the sweep that pushes the wanted
    way and toward edge on for the other half: which half is which is the sign of what is asked."""
    u, k = np.asarray(u, float), SCULL
    ph = 2 * np.pi * (pect - k["lag"] * u)
    held, work = 1 - fold, np.clip(np.abs(row) + np.abs(heave), 0, 1)
    out = work * (2 - work)                                            # how far it has gone from rest to its working place: most of the way for a small stroke
    reach = (.55 + .45 * u) * k["swing"] * held
    phi, th, turned = ((a + (b - a) * out) * held + c * fold for a, b, c in zip(k["rest"], k["hover"], k["fold"]))
    phi = phi + reach * np.abs(row) * np.sin(ph) + k["plane"][1] * np.abs(heave) * fold
    th = th + reach * np.abs(heave) * np.sin(ph)
    twist = turned - k["plane"][0] * heave * fold + (k["feather"] * np.clip(row - heave, -1, 1) * (2 - work) * np.tanh(3 * np.cos(ph))
                                                  + k["flutter"] * u * np.sin(2 * ph + 1.3)) * held
    sp, cp, st, ct = np.sin(phi), np.cos(phi), np.sin(th), np.cos(th)
    e = np.stack([side * sp * ct, st, cp * ct], -1)
    f = np.stack([side * cp, 0 * sp, -sp], -1)                         # the way the tip goes when the fin sweeps forward
    g = np.stack([-side * sp * st, ct, -cp * st], -1)                  # and when it lifts
    cn, sn = np.cos(twist)[..., None], np.sin(twist)[..., None]
    return e, -sn * f + cn * g, cn * f + sn * g


REST = {side: fin_frame(side, 0.0, 0.0, 0.0, 0.0, 0.0) for side in (1, -1)}     # as the mesh holds them: at rest


def pose(m, phase=0.0, amp=0.0, bend=0.0, pect=0.0, rows=(0.0, 0.0), heave=0.0, pamp=0.0):
    """A mesh's points (`shape()`, or any part of it with the same keys) as the animal holds itself now: the jaw, the side fins, then the spine.
    `rows`: (the left fin's rowing, the right's). `pamp`: up to BREATH a breath (0 the mouth a little open, BREATH shut and the gill covers out),
    above it the yawn, 0 to 1. Body lengths, the body's own frame."""
    P = m["points"].copy()
    breath, yawn = min(pamp / BREATH, 1.0), max((pamp - BREATH) / (1 - BREATH), 0.0)
    w = m["jaw"] * (yawn + AJAR * (1 - breath))
    if np.any(w > 0):                                                   # the lower jaw swings down about its joint; the throat fills
        a = w * GAPE
        y, z = P[:, 1] - HINGE[1], P[:, 2] - (HINGE[0] - PIVOT)
        P[:, 1], P[:, 2] = HINGE[1] + y * np.cos(a) + z * np.sin(a), HINGE[0] - PIVOT + z * np.cos(a) - y * np.sin(a)
    s, body = P[:, 2] + PIVOT, (m["part"] == 0) & (m["skin"] >= 0)     # a breath lifts the gill covers' hind edges; a yawn flares them and drops the throat
    hind = COVER[0] - .012 - COVER[1] * (P[:, 1] - COVER[2]) ** 2
    lift = breath * FLARE * np.exp(-((s - hind) / np.where(s < hind, .055, .012)) ** 2) * step(-.150, -.110, P[:, 1]) * step(.100, .060, P[:, 1]) * body
    swell = yawn * np.exp(-((s - .22) / .09) ** 2) * body
    P[:, 1] -= .012 * swell * step(.02, -.06, P[:, 1])
    P[:, 0] = P[:, 0] * (1 + .10 * swell) + lift * np.tanh(P[:, 0] / .02)
    fold = float(np.clip(amp, 0, 1))
    for side, part, row in ((1, 1, rows[1]), (-1, 2, rows[0])):
        on = m["part"] == part
        if not on.any():
            continue
        base = fin_base(side)
        e0, c0, n0 = REST[side]
        q = P[on] - base
        e, c, n = fin_frame(side, m["fu"][on], pect, row, heave, fold)
        P[on] = base + (q @ e0)[:, None] * e + (q @ c0)[:, None] * c + (q @ n0)[:, None] * n
    side = m["sway"]                                                    # 2 the back and anal fins, 1 and -1 the right and left belly fin, else 0
    if side.any():
        w = RIPPLE[0] * (1 - (1 - RIPPLE[2]) * fold) * m["soft"] * np.sin(2 * np.pi * (pect - RIPPLE[1] * P[:, 2]))
        P[:, 0] += w * np.select([side == 2, side != 0], [1.0, side * BELLY_WAY[0]], 0.0)
        P[:, 1] += w * np.where(np.abs(side) == 1, BELLY_WAY[1], 0.0)
    return swim(P, phase, amp, bend)


def reach() -> float:
    """The furthest any point moves from rest, in body lengths: every beat of tail and fin, the hardest turn, the fins folded and rowing, a yawn."""
    m = shape(90, 8)
    far = 0.0
    for amp, row, heave, pamp in ((1, 0, 0, 0), (0, 1, 0, 0), (0, -1, 0, 1), (0, 0, 1, 0), (0, 0, -1, 1), (.5, 1, 0, 0)):
        for q in np.linspace(0, 1, 12, False):
            for b in (-BEND, 0, BEND):
                far = max(far, float(np.linalg.norm(pose(m, q, amp, b, q, (row, -row), heave, pamp) - m["points"], axis=1).max()))
    return far


# --------------------------------------------------------------------------------------------------------------- shape

def _along(q, n):
    t = np.linspace(0, 1, n)
    return t, PchipInterpolator(np.linspace(0, 1, len(q)), np.asarray(q, float))(t)


def _fan(spec, name, nu, nv):
    """A side fin lying in its own plane: (along its middle ray, across, how far it is cupped off that plane) for a grid nu from root to tip by nv
    from its upper edge to its lower one, and u, v themselves. The rays fan out from the root; the middle ones are the longest; the edge is what
    its rays leave (bigtank_grouper_fins.edge)."""
    from aquarium.tools import bigtank_grouper_fins as R
    u, v = np.broadcast_arrays(_out(nu)[:, None], np.linspace(0, 1, nv)[None])
    lean = spec["fan"] * (1 - 2 * v)
    long = u * spec["long"] * (1 - .46 * np.abs(1 - 2 * v) ** 2.6) * R.edge(name, u, v)
    root = spec["root"] * (1 - 2 * v)
    size = spec["long"] / PECT["long"]
    return long * np.cos(lean), root * (1 - .6 * u) + long * np.sin(lean), size * (CUP * u * (1 - 2 * v) ** 2 + DROOP * u ** 2), u, v


def _out(n):
    """n places from a fin's root (0) to its edge (1), closer together at the edge, where its outline is."""
    t = np.linspace(0, 1, n)
    return t * (1.45 - .45 * t)


def _skin_at(form, s, a, skin, lip):
    """The body's skin at angles `a` round slices `s`: (x, y, z, its place on its map). `lip`: 1 above the gape, -1 below it: the edge there is a lip."""
    wide, mid, high, n = form.wide(s), form.mid(s), form.high(s), form.square(s)
    up = 1.0 * (lip > 0) + (lip == 0) * (skin == 2)
    shut = tip(s, up)
    c, e = np.cos(a), np.sin(a)
    x0, y0 = np.sign(c) * np.abs(c) ** (2 / n), np.sign(e) * np.abs(e) ** (2 / n)
    y, z = mid + high * y0, s * np.ones_like(a)
    flat = np.stack([y if skin == 0 else wide * x0, z], -1)
    gape = form.gape(s)
    x, yy = wide * shut * x0, gape * (1 - shut) + shut * y + 0 * a
    # which way is out, near enough: round the slice, and ahead at the snout
    nx, ny = np.sign(c) * np.abs(c) ** (2 - 2 / n) / wide, np.sign(e) * np.abs(e) ** (2 - 2 / n) / high
    ln = np.hypot(nx, ny) + 1e-12
    nx, ny = nx / ln, ny / ln
    fore = np.clip(1 - s / .05, 0, 1) ** 1.5 * np.ones_like(a)
    d = y - gape
    here = step(MOUTH[1][0] + .003, MOUTH[1][0] - .012, z)
    h = 0 * x
    # the lips: heavy rolls either side of the gape, turned in at their edge
    edge = np.abs(d)
    h = h + here * (.0088 * np.exp(-((d + .0150) / .0105) ** 2) * (1 - up) + .0058 * np.exp(-((d - .0110) / .0080) ** 2) * up)
    h = (h - here * (.0100 * np.exp(-(edge / .0036) ** 1.5)) * (lip != 0)) * step(-.004, .026, z)      # in front the jaws' own round tips are the lips
    # under the lower lip the chin's groove, and a second fold below it, back to under the cheek
    under = (1 - up) * step(.016, .055, z)
    h = h - .0042 * np.exp(-((d + .0335 + .05 * z) / .0030) ** 2) * under * step(.225, .180, z)
    h = h - .0030 * np.exp(-((d + .0560 + .10 * z) / .0032) ** 2) * under * step(.260, .200, z) * step(.03, .07, z)
    # the upper jaw's plate: a slab laid over the cheek, its rim proud, a crease all round it, its round hind end over the mouth's corner
    q = plate(y, z)
    side = step(.020, .040, z) * (skin == 0)
    h = h + side * (.0062 * step(.0012, -.0018, q) + .0022 * np.exp(-((q + .0035) / .0028) ** 2) - .0040 * np.exp(-((q - .0032) / .0024) ** 2))
    # between it and the eye two creases run back and down over the cheek
    for k, (off, deep) in enumerate(((.0135, .0026), (.0255, .0018))):
        h = h - side * deep * np.exp(-((q - off) / .0024) ** 2) * step(-.004, .012, d - .010) * step(.045, .075, z) * step(.215, .175, z)
    # the eye's turret: a round hill of skin, a thick lid round the eye, and the hollow the eye sits in
    mid_e, n_e, t_e, u_e = eye_frame(form)
    P = np.stack([np.abs(x), yy, z - PIVOT], -1) - mid_e
    r_e = np.hypot(P @ t_e, P @ u_e) / EYE[2]
    face = step(.030, .015, np.abs(P @ n_e))
    hill = TURRET[0] * step(TURRET[1] + .95, .95, r_e) + .0016 * np.exp(-((r_e - 1.16) / .16) ** 2) - (TURRET[0] + .0055) * step(1.04, .86, r_e)
    # the gill cover: its hind edge stands off the body, soft folds behind it down to the side fin's root; the cheek's plate a fainter step
    band = step(-.152, -.125, y) * step(.105, .080, y) * (skin == 0)
    dc = z - form.cover(y)
    h = h + band * .0062 * np.where(dc < 0, np.exp(dc / .034), np.exp(-dc / .0022))
    for off, deep in ((.0085, .0040), (.0185, .0030), (.0300, .0020)):
        h = h - deep * np.exp(-((dc - off - .10 * (y + .06)) / .0030) ** 2) * step(-.150, -.115, y) * step(.045, -.010, y) * (skin == 0)
    dp = z - (form.cover(y) - .092 - 1.7 * (y + .02) ** 2)
    h = h + .0030 * np.where(dp < 0, np.exp(dp / .022), np.exp(-dp / .0024)) * step(-.128, -.100, y) * step(.062, .044, y) * (skin == 0)
    # and the hide is not smooth: broad low lumps and slack folds, most on the head and the nape
    from aquarium.tools.bigtank_shark_skin import fbm
    p3 = np.stack([np.abs(x), yy, z], -1)
    slack = .4 + .6 * step(.50, .30, z)
    h = h + slack * (.0016 * fbm(p3 * 16, 2, 71) + .0010 * fbm(p3 * [40, 40, 24], 2, 72)) * step(.004, .03, z) * step(END, END - .1, z)
    out = np.stack([nx * np.sqrt(1 - fore ** 2), ny * np.sqrt(1 - fore ** 2), -fore], -1)
    P = np.stack([x, yy, z], -1) + h[..., None] * out + (hill * face)[..., None] * (n_e * np.stack([np.sign(x) + (x == 0), np.ones_like(x), np.ones_like(x)], -1))
    # the lower jaw stands out before the upper, its chin thick, its lip a little raised in front
    j = (1 - up) * np.exp(-(z / .055) ** 2)
    P[..., 2] -= JUT * j
    P[..., 1] += .0045 * j * np.exp(-((d + .010) / .014) ** 2)
    return P[..., 0], P[..., 1], P[..., 2], flat


def _inside(parts, lips, s):
    """The mouth's lining: a palate from the upper lips' edge and a floor from the lower ones', each drawn in and back to the same line across
    the throat, where they meet: whatever opens, one looks into a closed dark mouth. The floor goes with the jaw, less and less toward the throat."""
    k = np.flatnonzero(s < MOUTH[1][0] + .012)
    pick = k                                                             # every point of the lips: a lining cut across them left a slit in a wide yawn
    for name, arch in (("up", .020), ("low", -.016)):
        (r, wr), (l, wl) = lips["right " + name], lips["left " + name]
        edge = np.concatenate([r[pick[::-1]], l[pick]])                   # from the right corner round the snout to the left one
        w = np.concatenate([wr[pick[::-1]], wl[pick]])
        n = len(edge)
        across = np.linspace(.052, -.052, n)
        throat = np.stack([across, np.full(n, -.050) - .10 * across ** 2, np.full(n, .195 - PIVOT)], -1)
        t = np.linspace(0, 1, 26)[None]
        q = t ** 1.15
        p = edge[:, None] * (1 - q[..., None]) + throat[:, None] * q[..., None]
        round_ = np.sin(np.linspace(0, np.pi, n))[:, None] ** .7
        p[..., 1] += arch * np.sin(np.pi * t ** .7) * round_
        p[..., 0] *= 1 - .05 * np.sin(np.pi * np.clip(t * 3, 0, 1))
        pale, deep = np.array([.150, .105, .082]), np.array([.016, .008, .007])
        c = deep + (pale - deep) * step(.30, .02, t)[..., None] * np.ones((n, 1, 1))
        parts.append(dict(p=p, f=_grid(n, 26), skin=-1, c=c, part=4, jaw=w[:, None] * (1 - t) ** 1.3 * np.ones_like(p[..., 0]),
                          away=np.array([0, -1.0 if name == "up" else 1.0, 0]) * np.ones(p.shape)))


def shape(ns=300, na=22, fine=1.0, solid=False):
    """{points, faces, colours, flat, skin, hint, part, fu, jaw, soft, sway}: skin 0 the right flank and 3 the left (flat: up, along), 1 the belly
    and 2 the back (flat: right, along), -1 a plain part with its own colour (the fins, the eyes; a fin's flat is its own place plus one: root to edge, front to back).
    part: 1 the right side fin, 2 the left, 3 an eyeball (its flat: its own place, towards the tail and up, 1 at its rim), 4 the mouth's lining, else 0; fu: on a side fin, how far from its root (0..1); jaw: bigtank_grouper.jaw_weight;
    which: the fin it is on (FINS), else 0; fin: the same, as a place in FINS, else -1;
    soft, sway: how much of the soft fins' ripple a point takes (0..1) and which fin it is on (pose);
    hint: on a plain part, which way its face looks. `fine`: the fins' grids, as a multiple of the engine's. `solid`: with the fins' rays and
    colours in the mesh itself, for the processor's pictures (the engine has them from the sheet); it wants `fine` 2.5 or so."""
    from aquarium.tools import bigtank_grouper_fins as R
    grid = lambda q: max(int(q * fine), 4)                                # noqa: E731
    form, parts = Form(), []
    # rows close together on the head, where the mouth, the eyes and the gill covers are
    s = np.interp(np.linspace(0, 1, ns), [0, .06, .50, .66, 1], [.0004, .006, .20, .37, END])[:, None]
    n = form.square(s)
    cover = lambda q: (np.degrees(np.arcsin(np.clip(np.sign(q) * np.abs(q) ** (n[:, 0] / 2), -1, 1))))      # noqa: E731: the angle round the body of a height
    cut = cover(np.clip((form.gape(s) - form.mid(s)) / form.high(s), -.98, .98)[:, 0])[:, None]
    cut = np.clip(cut, -57, 57)                                          # where, round the body, the gape runs; behind its corner the same two parts just meet
    lo, hi = np.full_like(s, -58.0), np.full_like(s, 58.0)
    lips = {}
    # (from, to: degrees round the body; which map; points across; the right side's lower lip is -1, upper 1, else 0)
    flank = 3 * na
    for name, q0, q1, skin, count, lip in (("right low", lo, cut, 0, flank, -1), ("right up", cut, hi, 0, flank, 1), ("left up", 180 - hi, 180 - cut, 0, flank, 1),
                                           ("left low", 180 - cut, 180 - lo, 0, flank, -1), ("belly", 180 - lo, 360 + lo, 1, na, 0), ("back", hi, 180 - hi, 2, na, 0)):
        t = np.linspace(0, 1, count)[None]
        if lip:                                                          # the points crowd at the lip
            near = t if (name in ("right up", "left low")) else 1 - t
            near = .35 * near + .65 * near ** 2
            t = near if (name in ("right up", "left low")) else 1 - near
        a = np.radians(q0 + (q1 - q0) * t)
        x, y, z, flat = _skin_at(form, s, a, skin, lip)
        rest = form.mid(s) + form.high(s) * np.sign(np.sin(a)) * np.abs(np.sin(a)) ** (2 / n)
        jaw = jaw_weight(rest, s * np.ones_like(a), 1.0 if lip < 0 or skin == 1 else 0.0)
        p = np.stack([x, y, z - PIVOT], -1)
        parts.append(dict(p=p, f=_grid(ns, count, True), flat=flat, skin=3 if name.startswith("left") else skin, jaw=jaw))
        if lip:
            edge = 0 if name in ("right up", "left low") else -1
            lips[name] = p[:, edge], jaw[:, edge]
    _inside(parts, lips, s[:, 0])

    def sheet(at, normal, thick, name, u, v, part=0, sway=0, soft=0.0):
        """Both faces of a thin fin, its points' own place on it kept (u from root to edge, v front to back)."""
        u, v = np.broadcast_to(u, thick.shape), np.broadcast_to(v, thick.shape)
        high, c = (R.read(name, "relief", u, v) / METRES, R.read(name, "colour", u, v)) if solid else (0, np.zeros(thick.shape + (3,)))
        for side in (1, -1):
            parts.append(dict(p=at + (side * (thick + high))[..., None] * normal, f=_grid(*thick.shape, side < 0), flat=np.stack([u + 1, v + 1], -1),
                              skin=-1, c=c, part=part, which=FINS[name], fin=list(FINS).index(name), fu=u, sway=sway, soft=soft * np.ones(thick.shape), away=side * normal * np.ones(at.shape)))

    for name, (way, root, edge, tall) in MEDIAN.items():
        v = _out(grid(18))[None]
        n = grid(210 if name == "dorsal" else 90)
        t, rs = _along(root, n)
        es, eh = (_along(q, n)[1] for q in (edge, tall))
        if name == "dorsal":                                           # the spines: the skin between them hangs in notches
            a, b, count = SPINES
            k = np.clip((rs - a) / (b - a), 0, 1) * count
            eh = eh * (1 - .30 * np.abs(np.sin(np.pi * k)) ** .7 * step(b + .01, b - .02, rs))
            t = np.interp(rs, [root[0], b, root[-1]], [0, R.SPINY[1], 1])    # along its root, so that its spines are where the skin hangs from them
        line = lambda q: form.up(q) if way > 0 else -form.down(q)                     # noqa: E731
        r = np.stack([rs, line(rs) * .92], -1)[:, None]
        e = np.stack([es, line(np.minimum(es, END)) * .93 + way * eh], -1)[:, None]
        m = r + (e - r) * (v * R.edge(name, v, t[:, None]))[..., None]
        thick = np.maximum((.0042 * (1 - .92 * v) + .0070 * step(.45, 0, v)) * np.sin(np.pi * np.clip(t, .03, .97))[:, None] ** .5, 1.8e-4)
        sheet(np.stack([0 * m[..., 0], m[..., 1], m[..., 0] - PIVOT], -1), np.array([1.0, 0, 0]), thick, name, v, t[:, None],
              sway=2, soft=v ** 1.4 * (step(.50, .72, t) if name == "dorsal" else step(.0, .30, t))[:, None])
    # the tail: a rounded paddle from the stalk, thick and fleshy at its root
    at, half, back, tall = TAIL
    t = _out(grid(44))[:, None]
    w = np.linspace(-1, 1, grid(110))[None]
    lean = np.pi / 2 * w
    edge_s, edge_y = at + .075 + (back - .075) * np.cos(lean) ** .80, tall * np.sign(w) * np.abs(np.sin(lean)) ** .90
    q = t * R.edge("tail", t, w * .5 + .5)
    ms, my = at + (edge_s - at) * q, half * w * (1 - q) + edge_y * q + .012 * w * np.sin(np.pi * q)      # its upper and lower edges bow out
    # at its root the fin is as thick as the stalk it leaves and has the stalk's section, and thins out over its first half: no step, no line
    n_end = float(form.square(END))
    stalk = float(form.wide(END)) * np.maximum(1 - np.abs(w) ** n_end, 0) ** (1 / n_end) * step(.60, .03, t) ** 1.3
    thick = np.maximum(np.maximum(.0070 * (1 - t) ** .9 * (1 - .5 * np.abs(w)), stalk) * np.ones_like(ms), 2.0e-4)
    sheet(np.stack([0 * ms, my + float(form.mid(END)), ms - PIVOT], -1), np.array([1.0, 0, 0]), thick, "tail", t, w * .5 + .5)
    # the side fins, as they are held at rest (REST): the blade's axes carry the fan. Cupped to its hind face
    for side, part, name in ((1, 1, "right"), (-1, 2, "left")):
        le, lc, cup, u, v = _fan(PECT, name, grid(36), grid(112))
        e0, c0, n0 = REST[side]
        away = -np.sign(n0[2]) if abs(n0[2]) > .1 else -1.0
        p = fin_base(side) + le[..., None] * e0 + lc[..., None] * c0 - (away * cup)[..., None] * n0
        thick = np.maximum((.0034 * (1 - .94 * u) + .0115 * step(.38, 0, u) ** 1.4) * (1 - .75 * np.abs(1 - 2 * v) ** 4), 1.8e-4)      # a fleshy root
        sheet(p, n0, thick, name, u, v, part)
    # the belly fins: under the body behind the side fins' roots, trailing back and down; they do not move by themselves
    for side, name in ((1, "belly right"), (-1, "belly left")):
        le, lc, cup, u, v = _fan(PELVIC, name, grid(26), grid(46))
        at, up, out = PELVIC["base"]
        y0 = float(form.mid(at) + up * form.high(at))
        b = np.array([side * float(form.out(y0, at)) * out, y0, at - PIVOT])
        e0 = np.array([side * PELVIC["out"], -PELVIC["down"], 1.0])
        e0 /= np.linalg.norm(e0)
        c0 = np.cross(e0, [0, 1.0, 0])
        c0 = c0 / np.linalg.norm(c0) * side                              # outward, level
        flat = np.cross(e0, c0) * -side                                  # off its face when it lies flat: up
        c0 = np.cos(PELVIC["turn"]) * c0 - np.sin(PELVIC["turn"]) * flat
        n0 = np.cross(e0, c0)
        sheet(b + le[..., None] * e0 + lc[..., None] * c0 + (.5 * cup)[..., None] * n0, n0,
              np.maximum((.0030 * (1 - .93 * u) + .0070 * step(.38, 0, u) ** 1.4) * (1 - .75 * np.abs(1 - 2 * v) ** 4), 1.8e-4), name, u, v, sway=side, soft=u ** 1.4)
    _eyes(parts, form)
    keys = ("points", "faces", "colours", "flat", "skin", "hint", "part", "fu", "jaw", "soft", "sway", "which", "fin")
    out, count = {q: [] for q in keys}, 0
    for d in parts:
        p = d["p"].reshape(-1, 3)
        k = len(p)
        out["points"].append(p)
        out["faces"].append(d["f"] + count)
        out["colours"].append(np.zeros((k, 3)) if "c" not in d else np.clip(d["c"].reshape(-1, 3), 0, 1))
        out["flat"].append(np.zeros((k, 2)) if "flat" not in d else d["flat"].reshape(-1, 2))
        out["skin"].append(np.full(k, d["skin"]))
        out["hint"].append(np.zeros((k, 3)) if "away" not in d else d["away"].reshape(-1, 3))
        out["part"].append(np.full(k, d.get("part", 0)))
        out["fu"].append(np.zeros(k) if "fu" not in d else d["fu"].reshape(-1))
        out["soft"].append(np.zeros(k) if "soft" not in d else d["soft"].reshape(-1))
        out["which"].append(np.full(k, float(d.get("which", 0))))
        out["fin"].append(np.full(k, d.get("fin", -1)))
        out["sway"].append(np.full(k, float(d.get("sway", 0))))
        out["jaw"].append(np.zeros(k) if "jaw" not in d else d["jaw"].reshape(-1))
        count += k
    out = {q: np.concatenate(v) for q, v in out.items()}
    out["faces"] = out["faces"].astype(np.int32)
    return out


def eye_frame(form, side=1):
    """Where an eyeball sits: (its middle, outward, tailward, up), rest frame: on the head's own slope there (it faces out, up and a little ahead)."""
    at, up, _ = EYE
    f = lambda y, s: np.array([float(form.out(y, s)), y, s - PIVOT])       # noqa: E731
    c, e = f(up, at), .010
    along, high = f(up, at + e) - f(up, at - e), f(up + e / 2, at) - f(up - e / 2, at)
    n = np.cross(high, along)                                             # outward on the right side
    n *= np.sign(n[0]) / np.linalg.norm(n)
    n = n * [1, .55, .8]                                                  # the eyes look out sideways more than the skin they sit in slopes
    n /= np.linalg.norm(n)
    t = np.array([0, 0, 1.0]) - n[2] * n
    t /= np.linalg.norm(t)
    u = np.cross(t, n)
    u *= np.sign(u[1])
    flip = np.array([side, 1, 1])
    return c * flip, n * flip, t * flip, u * flip


def _eyes(parts, form):
    """An eyeball each side, sunk in its turret: mostly pupil. Its colours here are for the processor's films; Unreal's shader draws the eye from
    the point's own place on it (bigtank_grouper_skin.hlsl)."""
    r = EYE[2]
    q, a = np.meshgrid(np.linspace(0, 1, 26), np.linspace(0, 2 * np.pi, 48), indexing="ij")
    b, c = q * np.cos(a), q * np.sin(a)                                # along (tailward) and up, in radii
    col = np.array([.20, .14, .05]) * (1 - .50 * step(.62, .95, q))[..., None]
    col = col * (1 - .97 * step(.62, .54, q))[..., None] + .008
    col = col + .6 * step(1.0, .5, np.hypot(b + .22, c - .36) / .10)[..., None]
    for side in (1, -1):
        mid, n, t, u = eye_frame(form, side)
        out = TURRET[0] - .30 * r + r * .62 * np.sqrt(np.maximum(1 - q ** 2 * .96, 0))
        parts.append(dict(p=mid + out[..., None] * n + (b * r)[..., None] * t + (c * r)[..., None] * u, f=_grid(26, 48, side > 0), skin=-1, c=col,
                          away=n * np.ones(q.shape + (3,)), part=3, flat=np.stack([b, c], -1)))


def coarse(n=700):
    """A thin copy of the mesh for the world's outline of it: the same keys, about `n` points."""
    m = shape(70, 6, .5)
    pick = np.arange(0, len(m["points"]), max(len(m["points"]) // n, 1))
    return {k: (v[pick] if k != "faces" else v) for k, v in m.items()}


class GrouperSkin:
    """What bigtank_film.picture draws a grouper from (bigtank_film.Skin says what each part means)."""
    half, length, across = HALF, LENGTH, np.array([1, 0, 0, 1])

    def __init__(self, px=2048):
        from aquarium.tools import bigtank_grouper_skin as skin
        from aquarium.tools.bigtank_film import kept
        self.mesh = shape(fine=2.6, solid=True)
        m = kept(f"grouper-{px}", lambda: dict(zip(("maps", "relief"), skin.maps(px))), skin.__file__, __file__)
        self.maps, self.relief = m["maps"], m["relief"]
