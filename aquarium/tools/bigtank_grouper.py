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
UP = (.004, .018, .030, .044, .066, .090, .112, .129, .142, .150, .149, .141, .127, .109, .089, .071, .059, .056)
DOWN = (.010, .026, .038, .052, .074, .098, .121, .138, .149, .154, .152, .144, .129, .108, .083, .064, .054, .052)
WIDE = (.008, .024, .036, .048, .064, .078, .087, .091, .092, .089, .082, .072, .060, .047, .035, .026, .020, .017)
EYE = (.090, .064, .0135)                     # along, up, radius: small, high on the head, standing proud of it
MOUTH = ((.000, -.006), (.135, -.060))        # the gape: from the snout's tip back and down to its corner, under and behind the eye
HINGE = (.150, -.066)                         # the jaw's joint: along, up
GAPE = 0.70                                   # radians the lower jaw drops in a full yawn
COVER = (.345, 7.0, .010)                     # the gill cover's hind edge: furthest back, how fast it leans forward above and below, at which height

# The fins that stand in the body's middle plane: (which way, along the root, along the free edge, the edge's height off the body), front to back.
# The dorsal is one fin: eleven spines, low and notched, then the soft rays, higher and rounded.
MEDIAN = {
    "dorsal": (1, (.335, .370, .420, .470, .520, .570, .600, .640, .690, .740, .790, .805), (.345, .385, .435, .485, .535, .580, .612, .665, .725, .785, .825, .830),
               (.000, .040, .050, .050, .046, .040, .044, .075, .088, .080, .045, .000)),
    "anal": (-1, (.600, .630, .670, .710, .750, .775), (.605, .655, .705, .745, .785, .795), (.000, .055, .075, .070, .040, .000)),
}
SPINES = (.335, .600, 11)                     # the dorsal's spines: from, to along its root, and how many
TAIL = (.815, .052, .185, .126)               # the tail fin, rounded: its root along and half as high; how far it reaches back; half its height

# The side fins: broad rounded fans. `base`: where the root's middle is (along, up as a share of the body's half height there, out as a share of its
# width at that height); `long`: its longest ray; `root`: half the root's height; `fan`: how far the outer rays lean from the middle one.
PECT = {"base": (.335, -.42, .96), "long": .170, "root": .030, "fan": .62}
PELVIC = {"base": (.350, -.90, .45), "long": .110, "root": .014, "fan": .40, "out": .30, "down": .55}
# How the side fins are held and moved (radians). `hover`, `fold`: the fin's (angle out from the flank, angle up) when it sculls and when it is
# swept back flat for travelling, a plane to steer its height with (`plane`: how far that plane tilts either way); `swing`: the stroke's half sweep at full strength; `lag`: how many beats the tip is behind the root; `feather`: how far
# the blade turns either way from 45 degrees; `flutter`: the rays' own ripple when it does nothing.
RIDGE = .0009                                 # how high a fin's rays stand from its membrane, body lengths (1.4 mm on this fish)
SCULL = {"hover": (.73, -.17), "fold": (.55, -.12), "swing": .55, "lag": .10, "feather": .70, "flutter": .12, "plane": .80}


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
        return b0 + (b1 - b0) * np.clip((s - a0) / (a1 - a0), 0, 1) ** 1.25


def jaw_weight(y, s):
    """How much of the lower jaw's swing a point of the head takes (0..1), from where it is at rest: all of it below the mouth's line in front
    of the joint, none above the line, behind the joint or deep in the throat (whose skin stretches)."""
    d = y - Form.gape(s)
    return step(.004, -.004, d) * step(HINGE[0], HINGE[0] - .05, s) * step(HINGE[1] - .075, HINGE[1] - .020, y)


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


def fin_base(side):
    """Where a side fin is hinged (its root's middle), in the body's rest frame."""
    form = Form()
    at, up, out = PECT["base"]
    y = float(form.mid(at) + up * form.high(at))
    return np.array([side * float(form.out(y, at)) * out, y, at - PIVOT])


def fin_frame(side, u, pect, row, heave, fold):
    """A side fin's own axes where it is `u` of the way from root to tip: (e along its rays, c across the blade, n the blade's face), each (..., 3),
    body frame. `pect`: the sculling beat, in turns; `row`: this fin's rowing, -1..1 (forward thrust positive); `heave`: both fins' flapping, -1..1
    (lifting positive; travelling, the tilt of the fins as planes: up positive); `fold`: 0 held out to scull .. 1 swept back flat for travelling
    (the tail's beat, `amp`).
    The fin sweeps (forward and out, or up) by a sine, as far as it is asked to work whichever way; its blade stands 45 degrees between broadside
    and edge on, and turns toward broadside on the half of the sweep that pushes the wanted way and toward edge on for the other half: which half
    is which is the sign of what is asked. Asked nothing, it does not sweep."""
    u, k = np.asarray(u, float), SCULL
    ph = 2 * np.pi * (pect - k["lag"] * u)
    held = 1 - fold
    reach = (.55 + .45 * u) * k["swing"] * held
    phi = k["hover"][0] + (k["fold"][0] - k["hover"][0]) * fold + reach * np.abs(row) * np.sin(ph)
    th = k["hover"][1] + (k["fold"][1] - k["hover"][1]) * fold + reach * np.abs(heave) * np.sin(ph)
    twist = k["plane"] * heave * fold + side * (np.pi / 4 * held + np.pi / 2 * fold        # swept back, both tilt the same way: lift, not a roll
                    + (k["feather"] * np.clip(row - heave, -1, 1) * np.tanh(3 * np.cos(ph)) + k["flutter"] * u * np.sin(2 * ph + 1.3)) * held)
    sp, cp, st, ct = np.sin(phi), np.cos(phi), np.sin(th), np.cos(th)
    e = np.stack([side * sp * ct, st, cp * ct], -1)
    f = np.stack([side * cp, 0 * sp, -sp], -1)                         # the way the tip goes when the fin sweeps forward
    g = np.stack([-side * sp * st, ct, -cp * st], -1)                  # and when it lifts
    cn, sn = np.cos(twist)[..., None], np.sin(twist)[..., None]
    return e, -sn * f + cn * g, cn * f + sn * g


REST = {side: fin_frame(side, 0.0, 0.0, 0.0, 0.0, 0.0) for side in (1, -1)}     # as the mesh holds them: out to scull, the blade at 45 degrees


def pose(m, phase=0.0, amp=0.0, bend=0.0, pect=0.0, rows=(0.0, 0.0), heave=0.0, yawn=0.0):
    """A mesh's points (`shape()`, or any part of it with the same keys) as the animal holds itself now: the jaw, the side fins, then the spine.
    `rows`: (the left fin's rowing, the right's). Body lengths, the body's own frame."""
    P = m["points"].copy()
    w = m["jaw"] * yawn
    if np.any(w > 0):                                                   # the lower jaw swings down about its joint; the throat fills
        a = w * GAPE
        y, z = P[:, 1] - HINGE[1], P[:, 2] - (HINGE[0] - PIVOT)
        P[:, 1], P[:, 2] = HINGE[1] + y * np.cos(a) + z * np.sin(a), HINGE[0] - PIVOT + z * np.cos(a) - y * np.sin(a)
    if yawn:                                                            # the gill covers flare and the throat drops as the mouth fills
        s, body = P[:, 2] + PIVOT, m["part"] == 0
        swell = yawn * np.exp(-((s - .22) / .09) ** 2) * body
        P[:, 0] *= 1 + .10 * swell
        P[:, 1] -= .012 * swell * step(.02, -.06, P[:, 1])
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
    return swim(P, phase, amp, bend)


def reach() -> float:
    """The furthest any point moves from rest, in body lengths: every beat of tail and fin, the hardest turn, the fins folded and rowing, a yawn."""
    m = shape(90, 8)
    far = 0.0
    for amp, row, heave, yawn in ((1, 0, 0, 0), (0, 1, 0, 0), (0, -1, 0, 1), (0, 0, 1, 0), (0, 0, -1, 1), (.5, 1, 0, 0)):
        for q in np.linspace(0, 1, 12, False):
            for b in (-BEND, 0, BEND):
                far = max(far, float(np.linalg.norm(pose(m, q, amp, b, q, (row, -row), heave, yawn) - m["points"], axis=1).max()))
    return far


# --------------------------------------------------------------------------------------------------------------- shape

def _along(q, n):
    t = np.linspace(0, 1, n)
    return t, PchipInterpolator(np.linspace(0, 1, len(q)), np.asarray(q, float))(t)


def _fan(spec, nu, nv):
    """A side fin lying in its own plane: (along its middle ray, across) for a grid nu from root to tip by nv from its upper edge to its lower one,
    and u, v themselves. The rays fan out from the root; the middle ones are the longest; the edge is rounded and a little ragged."""
    u = np.linspace(0, 1, nu)[:, None]
    v = np.linspace(0, 1, nv)[None]
    lean = spec["fan"] * (1 - 2 * v)
    rng = np.random.default_rng(int(spec["long"] * 1e4))
    ragged = 1 + .035 * np.interp(v[0], np.linspace(0, 1, 23), rng.uniform(-1, 1, 23))[None]
    long = spec["long"] * (1 - .30 * np.abs(1 - 2 * v) ** 2.2) * ragged
    root = spec["root"] * (1 - 2 * v)
    return u * long * np.cos(lean), root * (1 - .6 * u) + u * long * np.sin(lean), u * np.ones_like(v), v * np.ones_like(u)


def shape(ns=300, na=22):
    """{points, faces, colours, flat, skin, hint, part, fu, jaw}: skin 0 the flanks (flat: up, along), 1 the belly and 2 the back (flat: right,
    along), -1 a plain part with its own colour (the fins, the eyes; a fin's flat is its own place plus one: root to edge, front to back).
    part: 1 the right side fin, 2 the left, 3 an eyeball (its flat: its own place, towards the tail and up, 1 at its rim), else 0; fu: on a side fin, how far from its root (0..1); jaw: bigtank_grouper.jaw_weight;
    hint: on a plain part, which way its face looks."""
    from aquarium.tools.bigtank_grouper_skin import fin_colour
    form, parts = Form(), []
    # rows close together on the head, where the mouth, the eye and the gill cover are
    s = np.interp(np.linspace(0, 1, ns), [0, .10, .46, .62, 1], [.0005, .012, .17, .36, END])[:, None]
    wide, mid, high, n = form.wide(s), form.mid(s), form.high(s), form.square(s)
    close = np.concatenate([[.01, .5, .85], np.ones(ns - 3)])[:, None]              # the snout's tip is shut
    wide, high = wide * close, high * close
    (a0, b0), (a1, b1) = MOUTH
    ex, ey, er = EYE
    for q0, q1, skin, count in ((-58, 58, 0, 3 * na), (122, 238, 0, 3 * na), (238, 302, 1, na), (58, 122, 2, na)):
        a = np.radians(np.linspace(q0, q1, count))[None]
        c, e = np.cos(a), np.sin(a)
        x, y = wide * np.sign(c) * np.abs(c) ** (2 / n), mid + high * np.sign(e) * np.abs(e) ** (2 / n)
        z = s * np.ones_like(a)
        flat = np.stack([y if skin == 0 else x, z], -1)
        jaw = jaw_weight(y, z)
        # the mouth: a deep cleft from the snout's tip to its corner, thick lips above and below it, the lower jaw standing out beyond the upper
        d = y - form.gape(z)
        on = step(a1 + .004, a1 - .014, z)
        cut = np.exp(-(d / .0042) ** 2) * on
        lips = (np.exp(-((d - .0125) / .0085) ** 2) + 1.15 * np.exp(-((d + .0120) / .0085) ** 2)) * on
        front = np.exp(-z / .022)
        x = x * (1 - .30 * cut + .085 * lips * (1 - cut))
        z = z + .024 * cut * front - .010 * step(0, -.012, d) * front * on - .004 * lips * front
        # the upper jaw's plate behind the lip, ending under the eye; the eye's socket stands proud; the gill cover lies over the body behind it
        plate = step(.006, .020, d) * step(.050, .030, d) * step(.045, .060, z) * step(a1 + .020, a1 + .008, z)
        x = x * (1 + .030 * plate)
        x = x * (1 + .13 * np.exp(-(np.hypot(z - ex, y - ey) / (1.7 * er)) ** 2))
        dc = z - form.cover(y)
        x = x * (1 + .050 * np.where(dc < 0, np.exp(dc / .030), np.exp(-dc / .004)) * step(-.150, -.120, y) * step(.105, .080, y))
        dp = z - (form.cover(y) - .085 - 1.5 * (y + .02) ** 2)             # the cheek's plate, a fainter step in front of it
        x = x * (1 + .018 * np.where(dp < 0, np.exp(dp / .020), np.exp(-dp / .004)) * step(-.130, -.100, y) * step(.070, .050, y))
        parts.append(dict(p=np.stack([x, y, z - PIVOT], -1), f=_grid(ns, count, True), flat=flat, skin=skin, jaw=jaw))

    def sheet(at, normal, thick, name, u, v, part=0, rays=1):
        """Both faces of a thin fin (bigtank_shark._sheet, with the grouper's own marks on each point). Its rays stand as low ridges of the
        membrane, one to four points of the grid; `rays`: which way they are counted (1: along the grid's second direction, 0: its first)."""
        ridge = RIDGE * np.sin(2 * np.pi * thick.shape[rays] / 4 * v) * np.clip(u * 4, 0, 1) * np.ones(thick.shape)      # v runs across the rays, u out along them
        for side in (1, -1):
            parts.append(dict(p=at + (side * thick + ridge)[..., None] * normal, f=_grid(*thick.shape, side < 0), flat=np.stack([u + 1, v + 1], -1) * np.ones(thick.shape + (1,)),
                              skin=-1, c=fin_colour(name, u, v, side), part=part, fu=u * np.ones(thick.shape), away=side * normal * np.ones(at.shape)))

    v = np.linspace(0, 1, 14)[None]
    for name, (way, root, edge, tall) in MEDIAN.items():
        t, rs = _along(root, 96)
        es, eh = (_along(q, 96)[1] for q in (edge, tall))
        if name == "dorsal":                                           # the spines: the skin between them hangs in notches
            a, b, count = SPINES
            k = np.clip((rs - a) / (b - a), 0, 1) * count
            eh = eh * (1 - .30 * np.abs(np.sin(np.pi * k)) ** .7 * step(b + .01, b - .02, rs))
        line = lambda q: form.up(q) if way > 0 else -form.down(q)                     # noqa: E731
        r = np.stack([rs, line(rs) * .93], -1)[:, None]
        e = np.stack([es, line(np.minimum(es, END)) * .93 + way * eh], -1)[:, None]
        m = r + (e - r) * v[..., None]
        thick = np.maximum(.0050 * (1 - .75 * v) * np.sin(np.pi * np.clip(t, .03, .97))[:, None] ** .5, 2.5e-4)
        sheet(np.stack([0 * m[..., 0], m[..., 1], m[..., 0] - PIVOT], -1), np.array([1.0, 0, 0]), thick, name, v * np.ones_like(m[..., 0]), t[:, None] * np.ones_like(v), rays=0)
    # the tail: a rounded fan from the stalk
    at, half, back, tall = TAIL
    t = np.linspace(0, 1, 40)[:, None]
    w = np.linspace(-1, 1, 44)[None]
    lean = np.radians(66) * w
    edge_s, edge_y = at + back * np.cos(lean) ** .75 * (1 + .012 * np.sin(23 * w)), tall * np.sin(lean) / np.sin(np.radians(66))
    ms, my = at + (edge_s - at) * t, half * w * (1 - t) + edge_y * t
    # at its root the fin is as thick as the stalk it leaves and has the stalk's section, and thins out over its first third: no step, no line
    n_end = float(form.square(END))
    stalk = float(form.wide(END)) * np.maximum(1 - np.abs(w) ** n_end, 0) ** (1 / n_end) * step(.42, .05, t) ** 1.5
    thick = np.maximum(np.maximum(.0060 * (1 - t) ** .7 * (1 - .5 * np.abs(w)), stalk) * np.ones_like(ms), 2.5e-4)
    sheet(np.stack([0 * ms, my + float(form.mid(END)), ms - PIVOT], -1), np.array([1.0, 0, 0]), thick, "tail", t * np.ones_like(w), (w * .5 + .5) * np.ones_like(t))
    # the side fins, as they are held to scull (REST): the blade's axes carry the fan
    for side, part in ((1, 1), (-1, 2)):
        le, lc, u, vv = _fan(PECT, 34, 30)
        e0, c0, n0 = REST[side]
        p = fin_base(side) + le[..., None] * e0 + lc[..., None] * c0
        thick = np.maximum(.0042 * (1 - .8 * u), 2.5e-4)
        sheet(p, n0, thick, "pectoral", u, vv, part)
    # the belly fins: small, under the body behind the side fins' roots, trailing back and down; they do not move by themselves
    for side in (1, -1):
        le, lc, u, vv = _fan(PELVIC, 20, 16)
        at, up, out = PELVIC["base"]
        y0 = float(form.mid(at) + up * form.high(at))
        b = np.array([side * float(form.out(y0, at)) * out, y0, at - PIVOT])
        e0 = np.array([side * PELVIC["out"], -PELVIC["down"], 1.0])
        e0 /= np.linalg.norm(e0)
        c0 = np.cross(e0, [0, 1.0, 0])
        c0 = c0 / np.linalg.norm(c0) * side
        n0 = np.cross(e0, c0)
        sheet(b + le[..., None] * e0 + lc[..., None] * c0, n0, np.maximum(.0036 * (1 - .8 * u), 2.5e-4), "pelvic", u, vv)
    _eyes(parts, form)
    keys = ("points", "faces", "colours", "flat", "skin", "hint", "part", "fu", "jaw")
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
        out["jaw"].append(np.zeros(k) if "jaw" not in d else d["jaw"].reshape(-1))
        count += k
    out = {q: np.concatenate(v) for q, v in out.items()}
    out["faces"] = out["faces"].astype(np.int32)
    return out


def _eyes(parts, form):
    """An eyeball each side: small, golden brown, a round dark pupil. Its colours here are for the processor's films; Unreal's shader draws the eye
    from the point's own place on it (bigtank_grouper_skin.hlsl)."""
    at, up, r = EYE
    q, a = np.meshgrid(np.linspace(0, 1, 26), np.linspace(0, 2 * np.pi, 48), indexing="ij")
    b, c = q * np.cos(a), q * np.sin(a)                                # along (tailward) and up, in radii
    col = np.array([.30, .21, .07]) * (1 - .40 * step(.50, .95, q))[..., None]
    col = col * (1 - .97 * step(.46, .36, q))[..., None] + .012
    col = col + .6 * step(1.0, .5, np.hypot(b + .22, c - .36) / .12)[..., None]
    x0 = form.out(up, at) * 1.13
    for side in (1, -1):
        x = x0 + r * (.55 * np.sqrt(np.maximum(1 - q ** 2, 0)) - .10)
        parts.append(dict(p=np.stack([side * x, up + c * r, at + b * r - PIVOT], -1), f=_grid(26, 48, side > 0), skin=-1, c=col,
                          away=np.array([side, 0.0, 0.0]) * np.ones(q.shape + (3,)), part=3,
                          flat=np.stack([b, c], -1)))


def coarse(n=700):
    """A thin copy of the mesh for the world's outline of it: the same keys, about `n` points."""
    m = shape(70, 6)
    pick = np.arange(0, len(m["points"]), max(len(m["points"]) // n, 1))
    return {k: (v[pick] if k != "faces" else v) for k, v in m.items()}


class GrouperSkin:
    """What bigtank_film.picture draws a grouper from (bigtank_film.Skin says what each part means)."""
    half, length, across = HALF, LENGTH, np.array([1, 0, 0])

    def __init__(self, px=2048):
        from aquarium.tools import bigtank_grouper_skin as skin
        from aquarium.tools.bigtank_film import kept
        self.mesh = shape()
        m = kept(f"grouper-{px}", lambda: dict(zip(("maps", "relief"), skin.maps(px))), skin.__file__, __file__)
        self.maps, self.relief = m["maps"], m["relief"]
