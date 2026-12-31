"""The big tank's fusilier: a yellowback fusilier (Caesio xanthonota, 0.26 m), and on the same body the blue-and-gold fusilier's colours
(Caesio caerulaurea). One very light mesh (it is seen in hundreds), swimming by the sharks' closed form with the trevally's travel along the
body, so the sharks' vertex shader moves it with its own numbers. Laid out as bigtank_jack.py is; what is generic there is read from it.

Lengths are in body lengths, snout to the tail's tips; nose -Z, back +Y, right +X; height 0 is the line from the snout's tip to the middle of
the tail's stalk. The outline is measured off photographs, side on: iNaturalist 348932364 (C. caerulaurea on a board, fins spread: the outline,
the fins' places, the eye, the lateral line, the stripe), 262140489 and 40342549 (C. xanthonota swimming: how far down the yellow comes, the
folded dorsal, the pectoral's black root), 321915103 (a school of it).

Second round (24 Dec): the body, the head and the eye are traced again from 262140489, the one clean side-on picture of a swimming yellowback
(a grid of 0.02 of its length laid over the head; the back's outline from the picture's own edge, the belly's by eye because a silver belly
is the water's colour). The first round's outline came off the fish on the board, another species with its belly slack, and was too slim and
upside down: a swimming yellowback is 0.26 of its length deep at 0.40, with the BACK the more arched (0.143 above the line from the snout's tip
to the stalk's middle, 0.117 below). The head is blunt: 0.056 above that line at 0.06 of the length. The eye is 0.052 of the length across
(third round: 0.045 to 0.050 on the grown fish of 40342549 and 10910118; the 0.082 taken first off 262140489 is a small young fish's, and its
socket's, and was a doll's eye). Widths: a tall oval, 0.44 of the depth (GUESS to a tenth: no
picture from above). The dorsal and anal fins are as a swimming fusilier carries them: laid back, low.

Swimming: bigtank_jack's (Hunter and Zweifel 1971, the jack mackerel: the tail's sweep 0.23 of the length at every speed, speed set by the
beat alone). Their fish were 4.5 to 28 cm, so a fusilier is inside what they measured: 3.8 beats a second at 0.6 m/s for 26 cm. A fusilier's
own tail beat has not been measured that I could find (GUESS that a caesionid swims as a carangid of its size does).
"""
from __future__ import annotations

import sys
from importlib import import_module

import numpy as np
from scipy.interpolate import PchipInterpolator

from aquarium.tools import bigtank_jack as J
from aquarium.tools import bigtank_shark as SH
from aquarium.tools.bigtank_jack import Kind, _along, hertz
from aquarium.tools.bigtank_shark import _grid, _sheet, step

HALF, LENGTH, PIVOT = 0.150, 1.0, 0.38        # the maps' reach across and along; what the animal turns about, aft of the snout (the trevally's: the school's code reads one)
# Half the sideways travel along the body: Hunter and Zweifel's, as the trevally was first drawn (0.020 at the snout, 0.008 at a quarter, 0.116 at
# the tail's tips: a sweep of 0.23 of the length). Its own numbers since 24 Dec: that day the trevally's were made 1.4 times as large for a body
# that swims by its own stroke, and a fusilier, which the school's code moves, would have been drawn with a sweep nobody measured (and
# bigtank_jack_check `wave` fails at that size: the tail's tips reach 0.83 of the travel asked, under its 0.88).
AMP = (0.020, -0.0983, 0.1943)
END = 0.800                                   # where the body ends and the tail fin begins

KINDS = {
    "yellowback": Kind(
        .26, .60, hertz(.60, .26), 1.0,
        (0, .004, .012, .030, .060, .100, .150, .200, .250, .300, .350, .400, .450, .500, .550, .600, .650, .700, .750, .785, .800, .820, 1),
        (.006, .020, .029, .041, .058, .080, .101, .116, .128, .137, .142, .143, .139, .131, .121, .109, .094, .075, .054, .033, .031, .004, .002),
        (.003, .005, .010, .021, .040, .064, .085, .099, .108, .113, .116, .117, .117, .114, .108, .098, .085, .066, .046, .031, .029, .004, .002),
        (.005, .010, .014, .021, .031, .041, .049, .053, .056, .057, .057, .055, .052, .048, .043, .037, .031, .024, .017, .012, .011, .002, .001),
        (.092, .010, .026), (.262, .20, .28), (.272, -.045, .0085), ((.003, .006), (.036, -.018)),
        ((.230, .300, .400, .500, .600, .700, .785), (.066, .067, .066, .055, .038, .016, .000)), 9.0),
}

# The fins that stand in the body's middle plane, each a sheet between its root and its free edge: (along the root, along the edge, the edge's height
# off the body), at the same places from its front to its back. One long dorsal, highest a little behind its front, and a short anal: both laid back.
MEDIAN = {
    "dorsal": (1, (.300, .330, .370, .420, .500, .600, .720), (.310, .362, .410, .462, .536, .640, .752), (.000, .011, .014, .013, .012, .011, .010)),     # its hind end a small free tip, as every picture has it
    "anal": (-1, (.600, .620, .645, .680, .740), (.606, .648, .676, .708, .752), (.000, .012, .013, .009, .003)),
}
# The tail, deeply forked, the lobes long and pointed: each lobe between its outer edge and its inner one (the middle line as far as the fork,
# then the hind edge), from the stalk to its tip
# (262140489: the fork's notch at 0.86 of the length, the tips 0.18 off the middle line, each lobe no wider than 0.04)
TAIL = (((.785, .031), (.825, .045), (.865, .070), (.910, .108), (.955, .146), (1.000, .178)),
        ((.800, .000), (.830, .000), (.858, .000), (.897, .060), (.944, .118), (.994, .172)))
# The paired fins lie flat here: (back along the body, out from it) for the front edge and the hind one, from the root to the tip; then where the
# root is (along, up as a share of the body's height there, out as a share of its width) and which way "out" points (right, up)
PAIRED = {
    # (second round: the pectoral is small, 0.14 of the length, and its root is where the picture's black spot is)
    # (third round: folded back along the flank, as nearly every swimming one has it: spread, it was a white stick)
    "pectoral": (((.000, .000), (.033, .010), (.066, .016), (.100, .019), (.126, .019), (.140, .018)),
                 ((.018, -.008), (.046, -.006), (.074, -.001), (.100, .006), (.122, .012), (.139, .017)), (.274, -.46, 1.0), (.12, -.993)),
    "pelvic": (((.000, .000), (.030, .010), (.060, .018), (.085, .022)), ((.026, -.002), (.046, .003), (.066, .011), (.085, .019)), (.335, -.93, .35), (.25, -.968)),
}


class Form(J.Form):
    """The body's surface, before any fin: where it is at a place along it (bigtank_jack.Form on the fusilier's own tables)."""

    def __init__(self, kind: str = "yellowback"):
        k = self.k = KINDS[kind]
        self.up, self.down = PchipInterpolator(k.at, k.up), PchipInterpolator(k.at, k.down)
        self.wide = PchipInterpolator(k.at, k.wide)
        self.mid = lambda s: (self.up(s) - self.down(s)) / 2
        self.high = lambda s: np.maximum((self.up(s) + self.down(s)) / 2, 4e-4)

    @staticmethod
    def square(s):
        """How boxy the section is: a tall oval all the way along, the blunt head a little fuller."""
        return 2.0 + .4 * np.exp(-((s - .04) / .07) ** 2)


# ------------------------------------------------------------------------------------------------------------ swimming

S = np.linspace(0, 1, 65)


def swim(P, phase, amp=1.0, bend=0.0, wave=1.0):
    """bigtank_shark.swim with the fusilier's travel along the body: rest points -> points now. `phase` in tail beats; `amp` 1 the full beat;
    `bend`: radians between snout and tail tips, positive in a turn to the right."""
    old = SH.AMP, SH.S, SH.PIVOT
    SH.AMP, SH.S, SH.PIVOT = AMP, S, PIVOT
    try:
        return SH.swim(P, phase, amp, bend, wave)
    finally:
        SH.AMP, SH.S, SH.PIVOT = old


def envelope(s):
    """Half the sideways travel of the body's middle line at a place along it (0 the snout .. 1 the tail's tips), in body lengths, at amp 1."""
    return AMP[0] + AMP[1] * s + AMP[2] * s * s


def mass(metres: float) -> float:
    """Kilograms at a total length. W = 0.0148 L^3.07 (g, cm): FishBase's estimate for the genus as I remember it (GUESS: check before a body
    that swims by this number is tuned on it). 0.33 kg at 26 cm."""
    return float(.0148 * (metres * 100) ** 3.07 / 1000)


# What the shader draws, as bigtank_jack.DRAWN says it for the trevally (the same closed form; read the notes there)
DRAWN = {"metres": KINDS["yellowback"].metres, "wave": KINDS["yellowback"].wave, "envelope": AMP, "pivot": PIVOT, "bend_rad": 1.3,
         "tail": {"from": TAIL[0][0][0], "fork": TAIL[1][2][0], "height": TAIL[0][-1][1] * 2, "stalk": 2 * TAIL[0][0][1]},
         "depth": .260, "width": .114, "body_end": END, "speed": KINDS["yellowback"].speed, "hertz": KINDS["yellowback"].hertz,
         "mass_kg": mass(KINDS["yellowback"].metres)}


# --------------------------------------------------------------------------------------------------------------- shape

def shape(kind="yellowback", ns=54, na=4, look="yellowback", body=None):
    """{points, faces, colours, flat, skin, hint}: skin 0 the flanks (flat: up, along), 1 the belly and 2 the back (flat: right, along), -1 a fin
    with its own colour (as `look` has it, four numbers: the fourth is how solid the fin is there, 1 opaque; flat: its own place plus one, root to
    tip and front edge to hind edge). hint: on a fin, which way its face looks.
    body: the module whose tables these are (this one; bigtank_sardine.py), its colours in the module of that name with `_skin` after it."""
    T = body or sys.modules["aquarium.tools.bigtank_fusilier"]
    fin_colour = import_module(T.__name__ + "_skin").fin_colour
    form, k, parts, END, PIVOT = T.Form(kind), T.KINDS[kind], [], T.END, T.PIVOT
    # rows close together on the snout (blunt: it rounds off inside 0.03 of the length), on the head and where the tail's stalk bends
    # (the head still of the second round: with the second row a hundredth back and drawn in, the snout was a cone. The mouth is the front
    # of this fish: its lips stand 0.02 of the length high at 0.003 behind the lower jaw's tip)
    s = np.interp(np.linspace(0, 1, ns), [0, 1 / (ns - 1), 2 / (ns - 1), .10, .26, .55, 1], [.0005, .003, .012, .030, .14, .56, END])[:, None]
    wide, mid, high, n = form.wide(s), form.mid(s), form.high(s), form.square(s)
    close = np.concatenate([[.01], np.ones(ns - 1)])[:, None]                         # the snout's tip is shut
    wide, high = wide * close, high * close
    for a0, a1, skin, count in ((-62, 62, 0, 2 * na + 1), (118, 242, 0, 2 * na + 1), (242, 298, 1, na), (62, 118, 2, na)):
        a = np.radians(np.linspace(a0, a1, count))[None]
        c, e = np.cos(a), np.sin(a)
        x, y = wide * np.sign(c) * np.abs(c) ** (2 / n), mid + high * np.sign(e) * np.abs(e) ** (2 / n)
        flat = np.stack([y if skin == 0 else x, s * np.ones_like(a)], -1)
        # the eye stands a little proud; the gill cover's hind edge lies over the body behind it
        ex, ey, er = k.eye
        # (second round: the cover's edge was a hard line down the head; in the pictures it is no more than a soft change of slope)
        x = x * (1 + .09 * np.exp(-(np.hypot(s - ex, y - ey) / (er * .85)) ** 2))
        d = s - form.cover(y)
        x = x * (1 + .012 * np.where(d < 0, np.exp(d / .03), np.exp(-d / .014)) * step(-.090, -.060, y) * step(.062, .035, y))
        parts.append((np.stack([x, y, s - PIVOT + 0 * x], -1), _grid(ns, count, True), None, flat, skin))

    def paint(name, u, v):
        return lambda side: fin_colour(look, name, u, v, side)

    v = np.linspace(0, 1, 4)[None]
    for name, (way, root, edge, tall) in T.MEDIAN.items():
        t, rs = _along(root, 2 * len(root) - 3, 1.4)
        es, eh = (_along(q, 2 * len(root) - 3, 1.4)[1] for q in (edge, tall))
        line = lambda q: form.up(q) if way > 0 else -form.down(q)                     # noqa: E731
        r = np.stack([rs, line(rs) * .93], -1)[:, None]
        e = np.stack([es, line(np.minimum(es, END)) * .93 + way * eh], -1)[:, None]
        m = r + (e - r) * v[..., None]
        thick = np.maximum(.0030 * (1 - .8 * v) * np.sin(np.pi * np.clip(t, .04, .96))[:, None] ** .5, 2e-4)
        uu, vv = v * np.ones_like(m[..., 0]), t[:, None] * np.ones_like(v)
        _sheet(parts, np.stack([0 * m[..., 0], m[..., 1], m[..., 0] - PIVOT], -1), np.array([1.0, 0, 0]), thick, paint(name, uu, vv), uu, vv)
    for lobe in (1, -1):
        t, outer = _along(T.TAIL[0], 10)
        inner = _along(T.TAIL[1], 10)[1]
        m = outer[:, None] + (inner - outer)[:, None] * v[..., None]
        m = m * [1, lobe]
        thick = np.maximum(.0034 * (1 - t[:, None]) ** .7 * (1 - .6 * np.abs(2 * v - 1)), 2e-4)
        uu, vv = t[:, None] * np.ones_like(v), v * np.ones_like(t[:, None])
        _sheet(parts, np.stack([0 * m[..., 0], m[..., 1], m[..., 0] - PIVOT], -1), np.array([1.0, 0, 0]), thick, paint("tail", uu, vv), uu, vv)
    for name, (lead, trail, (at, up, out), way) in T.PAIRED.items():
        t, a = _along(lead, 2 * len(lead) - 3)
        b = _along(trail, 2 * len(lead) - 3)[1]
        m = a[:, None] + (b - a)[:, None] * v[..., None]                              # (back along the body, out from it)
        y0 = form.mid(at) + up * form.high(at)
        x0 = float(form.out(y0, at)) * out
        thick = np.maximum(.0020 * (1 - .8 * t[:, None]) * np.ones_like(v), 2e-4)
        uu, vv = t[:, None] * np.ones_like(v), v * np.ones_like(t[:, None])
        for side in (1, -1):
            p = np.stack([side * (x0 + m[..., 1] * way[0]), y0 + m[..., 1] * way[1], at + m[..., 0] - PIVOT], -1)
            normal = np.array([side * -way[1], way[0], 0.0])                          # the upper face's
            _sheet(parts, p, normal, thick, paint(name, uu, vv), uu, vv)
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
        out["colours"].append(np.concatenate([np.zeros((len(p), 3)), np.ones((len(p), 1))], 1) if c is None else np.clip(c.reshape(-1, 4), 0, 1))
        out["flat"].append(np.zeros((len(p), 2)) if flat is None else flat.reshape(-1, 2))
        out["skin"].append(np.full(len(p), skin))
        out["hint"].append(hint)
        count += len(p)
    out = {q: np.concatenate(v) for q, v in out.items()}
    out["faces"] = out["faces"].astype(np.int32)
    return out


class FusilierSkin:
    """What bigtank_film.picture draws a fusilier from (bigtank_film.Skin says what each part means)."""
    half, length, across = HALF, LENGTH, np.array([1, 0, 0])

    def __init__(self, look="yellowback", px=512):
        from aquarium.tools import bigtank_fusilier_skin as skin
        from aquarium.tools.bigtank_film import kept
        self.mesh = shape("yellowback", look=look)
        self.mesh["colours"] = self.mesh["colours"][:, :3]                           # the film's own renderer has no see-through fins
        m = kept(f"fusilier-{look}-{px}", lambda: dict(zip(("maps", "relief", "silver"), skin.maps(look, px))), skin.__file__, __file__)
        self.maps, self.relief = m["maps"], m["relief"]
