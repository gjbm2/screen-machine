"""The big tank's trevally: a bigeye trevally (Caranx sexfasciatus, 0.55 m), and on the same body the golden trevally's colours (Gnathanodon
speciosus). One light mesh (it is seen in numbers), swimming by the sharks' closed form with its own travel along the body, so the sharks'
vertex shader moves it with other numbers.

Lengths are in body lengths, snout to tail tip; nose -Z, back +Y, right +X; height 0 is the line from the snout's tip to the middle of the tail's
stalk. The outline is measured off photographs, side on: iNaturalist 260269653 (the outline, the fins, the eye), 332382508 (a school: the back's
colour, the dark scutes, the spot on the gill cover) and 186731002; the golden's colours from 69794675 and 395049653. Widths are a carangid's
usual two fifths of the depth (GUESS to a tenth).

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
AMP = (0.028, -0.13762, 0.27202)              # (24 Dec: 1.4 times what was drawn, the shape the same: a fish moved by its own body recoils against its tail)  # half the sideways travel along the body: 0.020 at the snout, 0.008 at a quarter, 0.116 at the tail's tip
END = 0.835                                   # where the body ends and the tail fin begins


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


KINDS = {
    "bigeye": Kind(
        .55, .50, hertz(.50, .55), 1.0,
        (0, .004, .012, .041, .099, .156, .212, .268, .322, .375, .428, .490, .538, .600, .655, .705, .755, .800, .835, .860, 1),
        # (24 Dec, re-cut beside photographs of schools: the forehead steep and blunt, the belly's line flatter than the back's: with the two
        # alike it read as a toy tuna. The stalk, the tail and the width are as they were)
        (.003, .014, .030, .074, .106, .130, .147, .157, .161, .161, .159, .147, .133, .105, .075, .053, .034, .019, .018, .004, .002),
        (.004, .020, .028, .046, .072, .088, .100, .108, .114, .119, .123, .126, .126, .104, .080, .058, .036, .019, .018, .004, .002),
        (.003, .010, .015, .025, .036, .045, .052, .057, .060, .060, .058, .053, .047, .038, .030, .023, .016, .011, .010, .002, .001),
        (.084, .022, .026), (.228, .22, .30), (.212, .056, .011), ((.008, -.008), (.052, -.031)),
        ((.212, .300, .340, .400, .460, .490, .650, .800, .835), (.053, .075, .081, .061, .020, .015, .009, .000, .000)), .47),
}

# The fins that stand in the body's middle plane, each a sheet between its root and its free edge: (along the root, along the edge, the edge's height
# off the body), at the same places from its front to its back. The second dorsal and the anal: a sickle lobe in front, then low to the tail's stalk.
MEDIAN = {
    "dorsal1": (1, (.340, .365, .395, .440), (.345, .388, .418, .442), (.000, .022, .015, .002)),
    "dorsal": (1, (.454, .478, .505, .532, .565, .660, .800), (.454, .545, .622, .600, .606, .700, .806), (.000, .052, .088, .040, .020, .012, .005)),
    "anal": (-1, (.538, .555, .575, .597, .622, .700, .800), (.538, .592, .642, .624, .634, .715, .806), (.000, .040, .076, .036, .019, .011, .005)),
}
# The tail: each lobe between its outer edge and its inner one (the middle line as far as the fork, then the hind edge), from the stalk to its tip
TAIL = (((.800, .019), (.840, .038), (.880, .068), (.920, .103), (.960, .138), (1.000, .168)),
        ((.815, .000), (.860, .000), (.905, .000), (.930, .042), (.960, .095), (.993, .158)))
# The paired fins lie flat here: (back along the body, out from it) for the front edge and the hind one, from the root to the tip; then where the
# root is (along, up as a share of the body's height there, out as a share of its width) and which way "out" points (right, up)
PAIRED = {
    "pectoral": (((.000, .000), (.057, .030), (.120, .052), (.182, .066), (.234, .074), (.280, .078)),
                 ((.040, -.004), (.080, .008), (.125, .022), (.177, .040), (.228, .058), (.277, .074)), (.257, -.22, .97), (.28, -.96)),
    "pelvic": (((.000, .000), (.035, .012), (.070, .022), (.100, .028)), ((.030, -.002), (.055, .004), (.080, .014), (.100, .024)), (.262, -.93, .35), (.25, -.968)),
}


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
        """How boxy the section is: a rounder head, a lens of a body."""
        return 1.9 + .3 * np.exp(-((s - .05) / .08) ** 2)

    def out(self, y, s):
        """Half the width at a height."""
        n = self.square(s)
        return self.wide(s) * np.maximum(1 - np.abs((y - self.mid(s)) / self.high(s)) ** n, 0) ** (1 / n)

    def height(self, x, s, side):
        """The skin's height at a place across: side 1 the back, -1 the belly."""
        n = self.square(s)
        return self.mid(s) + side * self.high(s) * np.maximum(1 - np.abs(x / self.wide(s)) ** n, 0) ** (1 / n)

    def cover(self, y):
        """Where the gill cover's hind edge is at a height."""
        at, above, below = self.k.cover
        return at - np.where(y > 0, above, below) * y ** 2 / .1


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
    The snout is not held: it swings 0.020 either way, the body is quietest a quarter of the way along (0.008), the tail's tip goes 0.116."""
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
    alone (it ends at END; the tail's stalk is 0.036 deep); gap: the height that is open water inside the outline (the tail's fork, from 0.905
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
#   It is drawn through its slope, so the line keeps its length, and that costs the tail a little of its sweep as the beat grows: in front of
#   three quarters of the way along the travel is amp * envelope(s) within 3 % at every amp; the tail's tip makes 99 % of it at amp 0.25, 97 % at
#   0.5, 94 % at 0.75 and 90 % at 1 (0.105 either way: a sweep of 0.21 of the length; bigtank_jack_check `wave`). midline() is the line itself.
#   amp 0: straight but for the bend. bend: the line's angle gains bend_rad * (s - pivot), a circular arc that the beat does not change.
#   Nothing is pinned: the instance's origin is the point `pivot` of the animal at rest; with the beat that point itself swings envelope(pivot).
DRAWN = {"metres": KINDS["bigeye"].metres, "wave": KINDS["bigeye"].wave, "envelope": AMP, "pivot": PIVOT, "bend_rad": 1.3,
         "tail": {"from": TAIL[0][0][0], "fork": TAIL[1][2][0], "height": TAIL[0][-1][1] * 1.97, "stalk": 2 * TAIL[0][0][1]},
         "depth": .30, "width": .12, "body_end": END, "speed": KINDS["bigeye"].speed, "hertz": KINDS["bigeye"].hertz, "mass_kg": mass(KINDS["bigeye"].metres)}


# --------------------------------------------------------------------------------------------------------------- shape

def _along(q, n, front=1.0):
    """n places from 0 to 1, closer together at the front the larger `front` is, and the table q read there."""
    t = np.linspace(0, 1, n) ** front
    k = np.linspace(0, 1, len(q))
    return t, PchipInterpolator(k, np.asarray(q, float))(t)


def shape(kind="bigeye", ns=52, na=5, look="bigeye"):
    """{points, faces, colours, flat, skin, hint}: skin 0 the flanks (flat: up, along), 1 the belly and 2 the back (flat: right, along), -1 a plain
    part with its own colour (the fins, coloured as `look` has them). hint: on a plain part, which way its face looks."""
    from aquarium.tools.bigtank_jack_skin import fin_colour
    form, k, parts = Form(kind), KINDS[kind], []
    # rows close together on the head and where the tail's stalk bends
    s = np.interp(np.linspace(0, 1, ns), [0, .20, .52, 1], [.0005, .13, .58, END])[:, None]
    wide, mid, high, n = form.wide(s), form.mid(s), form.high(s), form.square(s)
    close = np.concatenate([[.01, .6], np.ones(ns - 2)])[:, None]                     # the snout's tip is shut
    wide, high = wide * close, high * close
    for a0, a1, skin, count in ((-62, 62, 0, 2 * na + 1), (118, 242, 0, 2 * na + 1), (242, 298, 1, na), (62, 118, 2, na)):
        a = np.radians(np.linspace(a0, a1, count))[None]
        c, e = np.cos(a), np.sin(a)
        x, y = wide * np.sign(c) * np.abs(c) ** (2 / n), mid + high * np.sign(e) * np.abs(e) ** (2 / n)
        flat = np.stack([y if skin == 0 else x, s * np.ones_like(a)], -1)
        # the eye stands a little proud; the gill cover's hind edge lies over the body behind it
        ex, ey, er = k.eye
        x = x * (1 + .10 * np.exp(-(np.hypot(s - ex, y - ey) / (er * .9)) ** 2))
        d = s - form.cover(y)
        x = x * (1 + .05 * np.where(d < 0, np.exp(d / .02), np.exp(-d / .004)) * step(-.105, -.08, y) * step(.070, .045, y))
        parts.append((np.stack([x, y, s - PIVOT + 0 * x], -1), _grid(ns, count, True), None, flat, skin))

    def paint(name, u, v):
        return lambda side: fin_colour(look, name, u, v, side)

    v = np.linspace(0, 1, 5)[None]
    for name, (way, root, edge, tall) in MEDIAN.items():
        t, rs = _along(root, 2 * len(root), 1.4)
        es, eh = (_along(q, 2 * len(root), 1.4)[1] for q in (edge, tall))
        line = lambda q: form.up(q) if way > 0 else -form.down(q)                     # noqa: E731
        r = np.stack([rs, line(rs) * .93], -1)[:, None]
        e = np.stack([es, line(np.minimum(es, END)) * .93 + way * eh], -1)[:, None]
        m = r + (e - r) * v[..., None]
        thick = np.maximum(.0035 * (1 - .8 * v) * np.sin(np.pi * np.clip(t, .04, .96))[:, None] ** .5, 2e-4)
        _sheet(parts, np.stack([0 * m[..., 0], m[..., 1], m[..., 0] - PIVOT], -1), np.array([1.0, 0, 0]), thick, paint(name, v * np.ones_like(m[..., 0]), t[:, None] * np.ones_like(v)))
    for lobe, low in ((1, 1.0), (-1, .97)):
        t, outer = _along(TAIL[0], 12)
        inner = _along(TAIL[1], 12)[1]
        m = outer[:, None] + (inner - outer)[:, None] * v[..., None]
        m = m * [1, lobe * low]
        thick = np.maximum(.0040 * (1 - t[:, None]) ** .7 * (1 - .6 * np.abs(2 * v - 1)), 2e-4)
        _sheet(parts, np.stack([0 * m[..., 0], m[..., 1], m[..., 0] - PIVOT], -1), np.array([1.0, 0, 0]), thick,
               paint("tail", t[:, None] * np.ones_like(v), v * np.ones_like(t[:, None])))
    for name, (lead, trail, (at, up, out), way) in PAIRED.items():
        t, a = _along(lead, 2 * len(lead) - 2)
        b = _along(trail, 2 * len(lead) - 2)[1]
        m = a[:, None] + (b - a)[:, None] * v[..., None]                              # (back along the body, out from it)
        y0 = form.mid(at) + up * form.high(at)
        x0 = float(form.out(y0, at)) * out
        thick = np.maximum(.0022 * (1 - .8 * t[:, None]) * np.ones_like(v), 2e-4)
        for side in (1, -1):
            p = np.stack([side * (x0 + m[..., 1] * way[0]), y0 + m[..., 1] * way[1], at + m[..., 0] - PIVOT], -1)
            normal = np.array([side * -way[1], way[0], 0.0])                          # the upper face's
            _sheet(parts, p, normal, thick, paint(name, t[:, None] * np.ones_like(v), v * np.ones_like(t[:, None])))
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
