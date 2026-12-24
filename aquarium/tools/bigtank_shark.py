"""The big tank's sharks: a sand tiger (2.3 m) and a blacktip reef shark (1.4 m), one body builder, and their swimming as a closed form that a
vertex shader can repeat.

Lengths are in body lengths, snout to tail tip; nose -Z, back +Y, right +X. Outlines are measured off photographs, side on: iNaturalist 234346103
(sand tiger) and 335229677 (blacktip); heads and undersides from 7335551, 144571849, 18322591, 69565528 and Commons "Carcharhinus melanopterus Luc
Viatour". Widths are read off the front views and are rougher (GUESS to a tenth).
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
    fins: dict                                # name -> (base from, base to, tip, free rear tip, height, hollow of the hind edge)
    pect: tuple                               # paired fins' droop in radians: pectoral, pelvic
    tail_top: tuple                           # (along, up) points of the tail's upper edge ...
    tail_low: tuple                           # ... and of its lower one, round the lower lobe and the fork
    mouth: tuple                              # middle of the lip, corner, half width, how far it stands open
    eye: tuple                                # along, up, radius
    gills: tuple                              # along, for the five
    gill_y: tuple                             # their lower and upper ends
    nostril: tuple                            # along, out


TS = (0, .12, .25, .38, .50, .65, .80, .92, 1)
KINDS = {
    "sandtiger": Kind(
        2.3, .65, 1 / 2.72, 1.13,
        (0, .006, .015, .03, .065, .10, .15, .25, .35, .45, .50, .55, .62, .70, .78, .86, .94, 1),
        (.001, .006, .0095, .0135, .022, .033, .051, .070, .089, .100, .090, .072, .058, .046, .025, .058, .098, .131),
        (.002, .006, .0085, .0120, .024, .041, .052, .058, .057, .052, .049, .045, .037, .032, .022, -.040, -.088, -.1295),
        (.003, .013, .0190, .0270, .038, .048, .057, .064, .067, .062, .057, .045, .032, .0215, .0125, .006, .003, .001),
        {"dorsal": (.465, .545, .552, .018, .072, .012), "dorsal2": (.680, .738, .746, .014, .056, .010),
         "anal": (.712, .775, .782, .012, .056, .008), "pectoral": (.272, .372, .400, .016, .125, .010), "pelvic": (.540, .612, .606, .030, .062, .004)},
        (.55, .75),      # (fourth round) the pectorals held lower, as in the photographs: at 0.40 they were nearly edge-on from the side and read as rods
        ((.785, .024), (.80, .028), (.82, .034), (.838, .042), (.855, .052), (.90, .077), (.95, .104), (.985, .125), (1.0, .133)),
        ((.79, -.022), (.845, -.052), (.890, -.068), (.880, -.035), (.882, -.005), (.915, .028), (.955, .062), (.975, .092), (1.0, .130)),
        (.046, .104, .041, .0165), (.066, .0115, .0052), (.214, .226, .238, .250, .262), (-.046, .020), (.026, .020)),
    "blacktip": Kind(
        1.4, .85, .86, 1.1,
        (0, .006, .015, .03, .05, .10, .15, .25, .35, .45, .55, .65, .75, .785, .86, .94, 1),
        (.001, .008, .0130, .0180, .0245, .040, .055, .081, .099, .080, .062, .040, .016, .009, .034, .070, .099),
        (.002, .007, .0110, .0150, .0215, .037, .043, .048, .050, .047, .040, .035, .030, .026, -.018, -.061, -.0975),
        (.003, .018, .0270, .0360, .0430, .053, .060, .066, .067, .059, .042, .0265, .0142, .0102, .0055, .003, .001),
        {"dorsal": (.340, .428, .444, .030, .098, .016), "dorsal2": (.660, .712, .722, .016, .032, .006),
         "anal": (.660, .706, .722, .014, .042, .010), "pectoral": (.240, .335, .388, .014, .158, .022), "pelvic": (.512, .560, .572, .016, .044, .006)},
        (.58, .80),
        ((.780, .008), (.80, .009), (.815, .012), (.83, .019), (.845, .028), (.885, .046), (.935, .070), (.978, .090), (1.0, .100)),
        ((.780, -.026), (.84, -.082), (.904, -.132), (.876, -.075), (.868, -.038), (.900, .000), (.945, .042), (.975, .068), (1.0, .098)),
        (.060, .099, .040, .0042), (.076, .0035, .0092), (.208, .220, .232, .244, .256), (-.036, .012), (.030, .027)),
}


class Form:
    """The body's surface, before any fin: where it is at a place along it."""

    def __init__(self, kind: str):
        k = self.k = KINDS[kind]
        up, down = PchipInterpolator(k.at, k.up), PchipInterpolator(k.at, k.down)
        self.wide = PchipInterpolator(k.at, k.wide)
        self.mid = lambda s: (up(s) - down(s)) / 2
        self.high = lambda s: np.maximum((up(s) + down(s)) / 2, 4e-4)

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
        return s - (a + (b - a) * q ** 2.0), step(1.06, .90, q)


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


def _fin(spec, blunt, nu=72, nv=34, own=0):
    """A fin lying flat: (along, out 0..height, half thickness), grid nu out by nv from the front edge to the back. `blunt`: a paddle, not a
    blade. `own`: another number, another hind edge (the left fin's is not the right one's)."""
    a, b, tip, rear, high, hollow = spec
    q = [0, .10, .30, .60, .85, 1]
    lead = PchipInterpolator([0, .3, .6, .85, .96, 1], [a, a + .36 * (tip - a), a + .66 * (tip - a), a + .87 * (tip - a), a + .965 * (tip - a), tip])
    full = (.84, .66, .44) if blunt else (.74, .47, .25)               # how much of the base's length is left at three heights
    chord = PchipInterpolator(q, [b - a, b - a + .35 * rear, (b - a) * full[0] - .4 * hollow, (b - a) * full[1] - .6 * hollow, (b - a) * full[2] - .2 * hollow, .003])
    u = np.sin(np.linspace(0, np.pi / 2, nu))[:, None]
    v = (1 - np.cos(np.linspace(0, np.pi, nv)))[None] / 2
    nick = frayed(u, np.random.default_rng([int(abs(a) * 1e4) + int(high * 1e4) + 3, own]))      # the outline's numbers are not changed
    s0, s1 = lead(u), lead(u) + np.maximum(chord(u) * (1 - nick), .002)
    s = s0 + (s1 - s0) * v
    thick = .0062 * (1 - .82 * u) * (np.sqrt(v) * (1 - v) ** .9) / .43 * (b - a) / .075
    return s, u * high * np.ones_like(v), thick * np.ones_like(s), u * np.ones_like(v), v * np.ones_like(u)


def _sheet(parts, at, normal, thick, colour, u=None, v=None):
    """Both faces of a thin fin. `u`, `v`: its own place (root to tip, front edge to hind edge); kept as `flat` plus one, so that a fin's points
    can be told from the other plain parts (teeth, eyes), whose flat is nought: the skin's shader draws the fin's rays from it."""
    for side in (1, -1):
        flat = None if u is None else np.stack([u + 1, v + 1], -1) * np.ones(thick.shape + (1,))
        parts.append((at + side * thick[..., None] * normal, _grid(*thick.shape, side < 0), colour(side), flat, -1))


def shape(kind="sandtiger", ns=320, na=26):
    """{points, faces, colours, flat, skin}: skin 0 the flanks (flat: up, along), 1 the belly and 2 the back (flat: right, along)."""
    from aquarium.tools.bigtank_shark_skin import fin_colour
    form, k, parts = Form(kind), KINDS[kind], []
    # rows close together on the head, where the mouth, eye and gills are
    s = np.interp(np.linspace(0, 1, ns), [0, .05, .50, .66, 1], [.0005, .008, .125, .29, .985])[:, None]
    wide, mid, high, n = form.wide(s), form.mid(s), form.high(s), form.square(s)
    close = np.concatenate([[.01, .55, .85], np.ones(ns - 3)])[:, None]              # the snout's tip is shut
    wide, high = wide * close, high * close
    for a0, a1, skin in ((-42, 42, 0), (138, 222, 0), (222, 318, 1), (42, 138, 2)):
        a = np.radians(np.linspace(a0, a1, na * (3 if skin == 1 else 1)))[None]
        c, e = np.cos(a), np.sin(a)
        x, y = wide * np.sign(c) * np.abs(c) ** (2 / n), mid + high * np.sign(e) * np.abs(e) ** (2 / n)
        flat = np.stack([y if skin == 0 else x, s * np.ones_like(a)], -1)
        # the mouth: a trench across the underside, steep under the upper lip and easing out over the lower jaw
        d, on = form.lip(x, s)
        gap = k.mouth[3]
        on = on * step(-.05, -.25, (y - mid) / high)
        cut = np.where(d < 0, np.exp(-(np.abs(d) / (gap * .62 + .0008)) ** 3), np.exp(-(np.abs(d) / (gap * 1.05 + .0030)) ** 2)) * on
        x = x * (1 - 10 * gap * cut)
        y = y + 1.1 * gap * cut
        # the gills: each slit's hind edge lies over the next
        if skin < 2:
            for i, g in enumerate(k.gills):
                on, aft = gill(k, i, y)
                g = g + aft
                x = x * (1 + (.010 * np.exp(-((s - g + .004) / .004) ** 2) - .022 * np.exp(-((s - g - .0012) / .0016) ** 2)) * on)
        parts.append((np.stack([x, y, s - PIVOT + 0 * x], -1), _grid(ns, a.shape[1], True), None, flat, skin))

    def paint(name, u, v):
        return lambda side: fin_colour(kind, name, u, v, side)

    for name in ("dorsal", "dorsal2", "anal"):
        z, out, thick, u, v = _fin(k.fins[name], kind == "sandtiger")
        way = -1 if name == "anal" else 1
        root = form.mid(np.minimum(z, .78)) + way * form.high(np.minimum(z, .78)) * .90
        root = root[:1] * np.ones_like(u)                              # the base follows the body, the rest of the fin with it
        at = np.stack([0 * z, root + way * out * 1.05, z - PIVOT], -1)
        _sheet(parts, at, np.array([1.0, 0, 0]), thick, paint(name, u, v), u, v)
    for name, droop in zip(("pectoral", "pelvic"), k.pect):
        for side in (1, -1):
            z, out, thick, u, v = _fin(k.fins[name], kind == "sandtiger", 90 if name == "pectoral" else 60, 40, own=side + 1)
            base = np.clip(z[:1], 0, .78)
            x0, y0 = form.wide(base) * (.80 if name == "pectoral" else .52), form.mid(base) - form.high(base) * (.52 if name == "pectoral" else .80)
            sag = droop + .13 * u ** 2                                     # the outer half bends down a little under its load (GUESS)
            at = np.stack([side * (x0 + out * np.cos(sag)), y0 - out * np.sin(sag) - .16 * (z - z[:, :1]), z - PIVOT], -1)
            normal = np.stack([side * np.sin(sag), np.cos(sag), 0 * sag], -1)
            _sheet(parts, at, normal, thick, paint(name, u, v), u, v)
    t = np.linspace(0, 1, 110)[:, None]
    v = np.linspace(0, 1, 40)[None]
    top, low = (np.stack([PchipInterpolator(TS, np.array(q)[:, i])(t) for i in (0, 1)], -1) for q in (k.tail_top, k.tail_low))
    m = top + (low - top) * (v * (1 - frayed(t, np.random.default_rng([int(k.metres * 100), 9])) * step(.5, 1, v)))[..., None]
    thick = np.maximum(.0058 * (1 - t) ** .6 * np.sqrt(v) * (1 - v) ** 1.1 * 2.2, 1e-4)
    _sheet(parts, np.stack([0 * m[..., 0], m[..., 1], m[..., 0] - PIVOT], -1), np.array([1.0, 0, 0]), thick, paint("tail", t * np.ones_like(v), v * np.ones_like(t)),
           t * np.ones_like(v), v * np.ones_like(t))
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
    if kind == "sandtiger":                                            # small, pale, a pinprick of a pupil
        iris, pupil = np.array([.42, .40, .27]), np.hypot(b / .24, c / .34)
    else:                                                              # a ringed eye with an upright slit
        iris, pupil = np.array([.36, .33, .22]), np.hypot(b / .40, c / .70)
    col = iris * (1 - .35 * step(.45, .80, q))[..., None]
    col = col * (1 - .97 * step(1.12, .88, pupil))[..., None]
    col = col * (1 - (.60 if kind == "sandtiger" else .90) * step(.80, .90, q))[..., None] + .015
    col = col + .75 * step(1.0, .5, np.hypot(b + .22, c - .36) / .13)[..., None]        # the lamp's glint, painted: it can't move
    x0 = form.out(up, at)
    lean = np.gradient(form.out(up, np.array([at - .012, at, at + .012])), .012)[1]     # the head narrows forward: the eye looks a little ahead
    for side in (1, -1):
        x = form.out(up + c * r, at + b * r) * .5 + (x0 + lean * b * r) * .5 + r * (.34 * np.sqrt(np.maximum(1 - q ** 2, 0)) + .02)
        parts.append((np.stack([side * x, up + c * r, at + b * r - PIVOT], -1), _grid(26, 48, side > 0), col, None, -1))


def _teeth(parts, form, kind):
    """The sand tiger's: long awls in both jaws, uneven, seen with the mouth shut. The blacktip's stay behind its lip and are left out."""
    if kind != "sandtiger":
        return
    a, b, wide, gap = form.k.mouth
    rng = np.random.default_rng(7)
    count, long, rows = 30, .0140, (-1, -.72, 1, .72)                       # 3.2 cm awls at the longest (24 Dec: at 2 cm they were white ticks at the glass)
    ring = np.linspace(0, 2 * np.pi, 7)
    for row in rows:
        for q in np.linspace(-.93, .93, count) + rng.normal(0, .010, count):
            x = q * wide
            s = a + (b - a) * q ** 2 + np.sign(row) * gap * .66 * abs(row)
            y = form.height(x, s, -1) + (.0030 if row < 0 else .0012)
            size = long * rng.uniform(.42, 1.15) * (1 - .45 * abs(q) ** 3) * (.75 if abs(row) < 1 else 1)
            # out of the upper gum down and back; the lower ones up over it
            way = np.array([.10 * q, -.60, .62]) if row < 0 else np.array([.10 * q, .16, -.95])
            way = way + rng.normal(0, .18, 3)                          # ragged: no two lean alike
            r = size * .19
            u = np.linspace(0, 1, 6)[:, None]
            taper = r * (1 - u) ** .8 * (1 + 1.3 * np.exp(-u * 9))
            p = np.array([x, y, s - PIVOT]) + u[..., None] * way * size + np.stack([np.cos(ring) * taper, 0 * ring * taper, np.sin(ring) * taper], -1)
            c = np.array([.74, .71, .58]) * (1 - .50 * np.exp(-u * 7)) * (1 - .10 * u)        # ivory, stained at the gum
            parts.append((p, _grid(6, 7), np.repeat(c[:, None], 7, 1), None, -1))


class SharkSkin:
    """What bigtank_film.picture draws a shark from (bigtank_film.Skin says what each part means)."""
    half, length, across = HALF, LENGTH, np.array([1, 0, 0])

    def __init__(self, kind="sandtiger", px=2048):
        from aquarium.tools import bigtank_shark_skin as skin
        from aquarium.tools.bigtank_film import kept
        self.mesh = shape(kind)
        m = kept(f"shark-{kind}-{px}", lambda: dict(zip(("maps", "relief"), skin.maps(kind, px))), skin.__file__, __file__)
        self.maps, self.relief = m["maps"], m["relief"]
