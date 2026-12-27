"""The Humboldt penguin as a mesh, cut where aquarium/tools/penguins_motion.py hinges it, and posed by that file's own functions.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_bird export      # meshes and maps into <workspace>/assets/penguins/
    (pictures of it: aquarium/tools/penguins_look.py; its maps: aquarium/tools/penguins_bird_skin.py)

Outline and markings were measured on two photographs straightened along the bird's spine ("DSC 0672-Humboldt-Pinguin", Luna Moonshine, CC BY-SA 4.0;
"Schwimmender-Pinguin", Wilfried Wittkowsky, CC BY-SA 3.0) and on the London film's frames at 0:50.0, 0:56.5 and 0:56.9; the wing's outline on
"Yumemigasaki Zoo 8a" (mdid, CC BY 2.0) and the second of those two; the bill and face on "Zoo Antwerpen upper body-8 (2)" (Simon, CC BY 2.0).

How it moves is aquarium/service/world/penguins_body.py (its `to_record` says what Unreal is sent). Metres. The body's axes are swim.py's: x right, y up, z to the tail; the bill points to -z. The origin is the motion model's pivot. The mesh lies
straight, wings half out and swept (REST), legs trailing, webs open. Five parts, each moved by one rule (`Bird.posed` is the reference for the shader):

- body (with bill, eyes and tail feathers): a point at (x, y, z) has s = z / LEN + PIVOT and goes to P(s) + N(s) x + B(s) y, P, T, N, B being
  penguins_body.middle() (the neck's look, the curl, the arch).
- wing, one a side: a point at (e along the span 0..1, c back from the twist line, h up from the blade) goes to
  HINGE + (the sum of span from 0 to e) REACH + chord(e) c + face(e) h, the axes being penguins_body.blade() of that moment's flap, sweep and twist at e. The record
  has the flap at root and tip, straight between them, and one sweep: so the sum has a closed form (shapes.md).
  Its first tenth is skin: it is blended from where the resting body has it (weight `hold`, 1 at the root).
- foot, one a side: a point at (l along from the hip, a across, h) goes to HIP + d l + x a + y h, with d and y turned by the leg's swing. The toes close
  by the web's number: (l, a) goes from its folded place to its open one. The first third of the leg is blended with the body, as the wing's root is.
"""
from __future__ import annotations

import functools
import sys
from types import SimpleNamespace

import numpy as np
from scipy.ndimage import gaussian_filter1d

from aquarium.tools import penguins_joints as J
from aquarium.tools import penguins_motion as M

LEN, PIVOT = M.LEN, M.PIVOT
REACH = M.SPAN + .012                         # hinge to wing tip
REST = np.radians([-22.0, 44.0, 0.0])         # flap, sweep, twist of the wing in the file
HEAD_ENDS = .22                               # the head is stiff to here

# along (0 bill tip .. 1 tail tip), height, width, middle above the axis (before the motion model's sag), how square: upper half, lower half; in lengths
SECTIONS = np.array([
    (.000, .006, .005, -.0235, 2.0, 2.0), (.004, .0155, .010, -.0205, 2.0, 2.0), (.012, .0275, .0155, -.0152, 2.0, 2.1), (.028, .0410, .0205, -.0085, 1.9, 2.4),
    (.050, .0495, .0250, -.0045, 1.85, 2.5), (.075, .0570, .032, -.0045, 1.9, 2.5), (.092, .0650, .040, -.0038, 2.0, 2.4), (.103, .0785, .055, -.0010, 2.05, 2.25),
    (.115, .1010, .076, .0050, 2.1, 2.15), (.130, .1240, .094, .0092, 2.15, 2.1), (.150, .1440, .110, .0108, 2.15, 2.1), (.175, .1530, .120, .0080, 2.15, 2.1),
    (.200, .1545, .125, .0030, 2.1, 2.1), (.225, .1550, .129, -.0015, 2.05, 2.05), (.255, .1625, .138, -.0035, 2.0, 2.0), (.290, .1815, .155, -.0030, 2.0, 2.0),
    (.330, .204, .176, -.003, 2.0, 2.05), (.380, .229, .204, .000, 2.05, 2.1), (.440, .253, .231, .000, 2.1, 2.1), (.510, .268, .246, .000, 2.1, 2.1),
    (.580, .272, .250, .000, 2.1, 2.1), (.650, .263, .243, .000, 2.1, 2.1), (.720, .243, .228, .000, 2.1, 2.1), (.780, .218, .208, .001, 2.1, 2.1),
    (.830, .189, .184, .005, 2.1, 2.1), (.870, .157, .157, .011, 2.1, 2.1), (.895, .129, .136, .0165, 2.1, 2.1), (.915, .102, .118, .0225, 2.1, 2.1),
    (.932, .074, .100, .0300, 2.1, 2.1), (.946, .048, .084, .0370, 2.1, 2.1), (.956, .026, .068, .0420, 2.0, 2.0), (.961, .008, .046, .0450, 2.0, 2.0)])
END = float(SECTIONS[-1, 0])
GIRTH = 2048, 4096                            # the body map, across and along

EYE = SimpleNamespace(s=.1655, y=.0185, r=.0066, out=.0020)      # along, above the head's middle (lengths); radius and bulge (metres)

# the wing: along the span, leading edge ahead of the twist line, trailing edge behind it, thickness
WING = np.array([
    (.000, .0060, .0070, .0100), (.022, .0125, .0130, .0215), (.050, .0160, .0170, .0245), (.110, .0212, .0300, .0185), (.180, .0252, .0392, .0142), (.260, .0280, .0465, .0112), (.350, .0285, .0490, .0098),
    (.460, .0270, .0475, .0088), (.580, .0238, .0450, .0078), (.700, .0188, .0435, .0068), (.800, .0120, .0420, .0058), (.880, .0036, .0405, .0048), (.930, -.0036, .0385, .0040),
    (.965, -.0105, .0355, .0030), (.988, -.0175, .0312, .0018), (1.000, -.0240, .0258, .0008)])
CHORD_MAP = .042, .056                        # the wing map's reach ahead of and behind the twist line
FOOT_MAP = .064, .150                         # the foot map's half width, and its length from the hip

BODY, WING_L, WING_R, FOOT_L, FOOT_R = range(5)


def ss(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


_s = np.linspace(0, END, 3921)


def _drawn(k):
    """One column of SECTIONS without the kinks a curve through measured points has: they show as pale lines across a wet back."""
    v = M._smooth(SECTIONS[:, 0], SECTIONS[:, k], _s)
    out, keep = v, 0
    for width, a, b in ((.004, .012, .030), (.009, .110, .150), (.016, .20, .26)):
        n = int(width / _s[1])
        w = ss(a, b, _s) * ss(END - .004, END - .05, _s)
        out = out * (1 - w) + gaussian_filter1d(v, n, mode="nearest") * w
    return out


_table = [_drawn(k) for k in range(1, 6)]


def section(s):
    """At `s`: (half height, half width, middle's height above the axis) in metres, and the two squarenesses."""
    s = np.asarray(s, float)
    tall, wide, mid, up, low = (np.interp(np.clip(s, 0, END), _s, _table[k]) for k in range(5))
    return tall * LEN / 2, wide * LEN / 2, mid * LEN + M.SAG(tall) - HOOK.drop * hook(s) ** HOOK.bend, up, low


# the bill's hook (keeper, 24 Dec: "the bill lacks its hooked, ridged look close to"; the dry close-up, Simon, CC BY 2.0): over its last few millimetres
# the upper half curves down past the lower, whose tip ends a little behind it (the gape runs off the bottom edge there); a low ridge along the top
HOOK = SimpleNamespace(over=.022, drop=.0042, bend=1.6, ends=(.002, .014), least=.35, gape=.85, ridge=.00045)


def hook(s):
    """1 at the bill's tip, 0 from `HOOK.over` back."""
    return ss(HOOK.over, 0.0, s)


def lower(s):
    """How deep the lower half is, of its depth without the hook: it ends a few millimetres behind the upper's tip."""
    return HOOK.least + (1 - HOOK.least) * ss(*HOOK.ends, s)


def ring(s, a):
    """The skin at `s` and `a` (radians round it: 0 the belly's middle, + to the right, pi the back's): (x, y) in metres."""
    h, w, m, up, low = section(s)
    c, d = np.sin(a), -np.cos(a)
    n = 2 / np.where(d > 0, up, low)
    x = w * np.sign(c) * np.abs(c) ** n
    y = h * np.sign(d) * np.abs(d) ** n
    y = np.where(d < 0, y * lower(s), y)                                                                   # the lower half ends behind the hook
    side, over = np.abs(x) / np.maximum(w, 1e-6), y / np.maximum(h, 1e-6)
    grow = .0035 * np.exp(-((s - .415) / .045) ** 2) * np.exp(-((over - .12) / .5) ** 2) * ss(.5, .9, side)                  # the shoulder
    grow = grow + .0080 * np.exp(-((s - .868) / .040) ** 2) * np.exp(-((over + .55) / .38) ** 2) * np.exp(-((side - .60) / .34) ** 2)      # the thigh
    grow = grow - .0050 * np.exp(-((s - .885) / .05) ** 2) * ss(-.55, -1, over) * np.exp(-(side / .3) ** 2)                 # and the hollow between the two
    brow = np.exp(-((s - .160) / .022) ** 2) * np.exp(-((over - .52) / .22) ** 2) * ss(.3, .7, side)                         # a low brow over the eye
    lore = np.exp(-((s - .128) / .014) ** 2) * np.exp(-((over - .10) / .35) ** 2) * ss(.4, .9, side)                         # and the flat before it
    cheek = np.exp(-((s - .200) / .030) ** 2) * np.exp(-((over + .35) / .40) ** 2) * ss(.3, .8, side)
    nare = np.exp(-((s - .066) / .020) ** 2) * np.exp(-((over - .25) / .3) ** 2) * ss(.4, .9, side)                          # the bill's side is dished
    ridge = np.exp(-(np.abs(x) / np.maximum(w, 1e-6) / .22) ** 2) * ss(.6, .95, over) * ss(.004, .016, s) * ss(.095, .070, s)     # the culmen
    grow = grow + .0016 * brow - .0018 * lore + .0016 * cheek - .0009 * nare + HOOK.ridge * ridge
    gape = np.exp(-((y - gape_height(s)) / .0008) ** 2) * (s < .140) * (s > .004) * ss(.2, .6, side)
    grow = grow - .0007 * gape
    r = np.hypot(x / np.maximum(w, 1e-6), y / np.maximum(h, 1e-6))
    nx, ny = x / np.maximum(w, 1e-6) ** 2, y / np.maximum(h, 1e-6) ** 2
    k = np.maximum(np.hypot(nx, ny), 1e-9)
    return x + grow * nx / k * (r > 0), y + m + grow * ny / k


def gape_height(s):
    """Where the two halves of the bill meet: height above the ring's middle, metres."""
    h = section(s)[0]
    return -(.16 + HOOK.gape * hook(s)) * h - .004 * ss(.085, .140, s)


# -- where the body's skin lies on its map: the head has more of it than its size
_g = np.linspace(-.02, 1.04, 2121)
_d = 1.95 + (.80 - 1.95) * ss(.20, .30, _g)
_v = np.concatenate([[0], np.cumsum((_d[1:] + _d[:-1]) / 2)])
_v = (_v - np.interp(0, _g, _v)) / (np.interp(END, _g, _v) - np.interp(0, _g, _v)) * .992 + .004


def along(s):
    return np.interp(s, _g, _v)


def along_back(v):
    return np.interp(v, _v, _g)


def _grid(nr, na, first=0, closed=True, flip=False):
    i, j = np.meshgrid(np.arange(nr - 1), np.arange(na if closed else na - 1), indexing="ij")
    k = (j + 1) % na if closed else j + 1
    a, b, c, d = (first + q for q in (i * na + j, i * na + k, (i + 1) * na + j, (i + 1) * na + k))
    f = np.concatenate([np.stack([a, b, d], -1), np.stack([a, d, c], -1)]).reshape(-1, 3)
    return f[:, ::-1] if flip else f


# atlas of the limbs: (u0, v0, u1, v1) of 2048 x 2048
ATLAS = {"wing_top": (0, 0, .25, .75), "wing_under": (.25, 0, .5, .75), "foot_top": (.5, 0, .75, .5), "foot_sole": (.75, 0, 1, .5), "tail": (.5, .5, .75, .75),
         "eye": (.75, .5, .875, .625), "leg": (.5, .75, 1, 1), "band": (0, .78, .25, .84)}


def _uv(name, u, v):
    a = ATLAS[name]
    pad = 3 / 2048
    return np.stack([a[0] + pad + (a[2] - a[0] - 2 * pad) * np.clip(u, 0, 1), a[1] + pad + (a[3] - a[1] - 2 * pad) * np.clip(v, 0, 1)], -1)


DETAIL = {0: dict(rings=(26, 44, 62), around=64, wing=26, across=13, toe=7, tails=16, eye=3, loft=9), 1: dict(rings=(10, 17, 26), around=28, wing=12, across=6, toe=4, tails=9, eye=1, loft=5),
          2: dict(rings=(4, 7, 12), around=12, wing=6, across=4, toe=2, tails=1, eye=0, loft=3), 3: dict(rings=(7, 12, 19), around=20, wing=9, across=5, toe=3, tails=5, eye=1, loft=4)}
# the scene's files and the level each is made at. 27 Dec, the bubble's wide camera: the plug-in draws every bird at the mesh's first level whatever its size on the
# screen (a cost run with r.ForceLOD=1 cost 3.9 ms less on the P4000 and looked the same, the nearest birds too), so the first is level 1; 3 lies between 1 and 2.
# Level 0 stays the skin's maps' measure (penguins_bird_skin) and the move check's.
FILES = {"SM_Penguins_Humboldt": 1, "SM_Penguins_Humboldt_L1": 3, "SM_Penguins_Humboldt_L2": 2}


along_ = along
LEG_MAP = .002, .056                          # the leg map's reach, metres from the hip
# the leg and the instep: along from the hip, half as wide, half as thick, its middle above the leg's line
INSTEP = np.array([(.006, .0140, .0136, .0), (.014, .0124, .0118, .0), (.022, .0116, .0096, .0), (.030, .0140, .0086, .0), (.036, .0168, .0074, .0002), (.042, .0190, .0058, .0004),
                   (.048, .0200, .0038, .0006), (.054, .0204, .0014, .0006)])


def across(na):
    """The places across a blade: from the leading edge (0) to the trailing (1), closer at the edges."""
    t = np.linspace(0, 1, na)
    return (1 - np.cos(t * np.pi)) / 2 * .6 + t * .4


def thickness(t):
    """A round leading edge, a thin trailing one."""
    t = np.clip(t, 0, 1)
    return np.sqrt(t) * (1 - t) ** .75 * 2.02 + .10 * (t * (1 - t)) ** .5


def on_wing(q, sign, f0, f1, S, t0, t7):
    """Points of a wing (e, c, h) for its angles: flap at the shoulder and the tip, sweep, twist at the shoulder and at .7 of the span. As the shader has it: inside the shoulder (e < 0) the
    blade goes straight on."""
    e = q[:, 0]
    u = np.clip(e, 0, 1)
    f = f0 + (f1 - f0) * u
    m, d = (f0 + f) / 2, (f - f0) / 2
    k = e * np.sinc(d / np.pi)
    line = M.HINGE * [sign, 1, 1] + REACH * np.stack([sign * np.cos(S) * np.cos(m) * k, np.cos(S) * np.sin(m) * k, np.sin(S) * e], 1)
    _, chord, nor = M.blade(sign, f, np.full(len(e), S), t0 + (t7 - t0) * np.minimum(u / .7, 1.15))
    return line + chord * q[:, 1:2] + nor * q[:, 2:3]


def wing_place(P):
    """The place (e, c, h, 0) on the right wing at rest of points of the right side."""
    span, chord, nor = (v[0] for v in M.blade(1.0, *(np.full(1, a) for a in REST)))
    d = P - M.HINGE
    return np.stack([d @ span / REACH, d @ chord, d @ nor, 0 * d[:, 0]], 1)


@functools.lru_cache(None)
def _maps():
    import sys as _s
    me = _s.modules[__name__]
    shoulder = J.Map(me, M.HINGE, lambda x, y, a: (y - M.HINGE[1]) + 10 * (a < .9) + 10 * (a > 2.6))
    thigh = J.Map(me, M.HIP, lambda x, y, a: (x - J.THIGH.x) + 10 * (a > 1.45))
    return {"wing": shoulder, "leg": thigh}


def joint(kind, d):
    """The right side's shoulder or thigh: (its numbers, its flat map, the turn round the hole, the limb's first ring, the way it leads out)."""
    m = _maps()[kind]
    if kind == "wing":
        na, e = d["across"], J.SHOULDER.starts
        lead, trail, thick = (M._smooth(WING[:, 0], WING[:, k], np.array([e]))[0] for k in (1, 2, 3))
        t, top = np.concatenate([across(na), across(na)[-2:0:-1]]), np.arange(2 * na - 2) < na
        turn = np.pi * np.arange(2 * na - 2) / (na - 1)
        h = .5 * thick * thickness(t) * np.where(top, 1.0, -.9)
        q = np.stack([0 * t + e, -lead + (lead + trail) * t, h], 1)
        span, chord, nor = M.blade(1.0, *(np.full(1, a) for a in REST))
        return J.SHOULDER, m, turn, M.HINGE + span * (q[:, 0] * REACH)[:, None] + chord * q[:, 1:2] + nor * q[:, 2:3], span
    n = 8 + 2 * d["toe"]
    turn = 2 * np.pi * np.arange(n) / n
    l, ra, rb, drop = INSTEP[0]
    return J.THIGH, m, turn, M.HIP + np.stack([ra * np.sin(turn), -rb * np.cos(turn) + drop, 0 * turn + l], 1), np.array([[0, 0, 1.0]])


class Bird:
    """The mesh at rest and every point's place on its part."""

    def __init__(self, level=0):
        self.level, d = level, DETAIL[level]
        self.P, self.uv, self.sheet, self.part, self.q, self.hold, self.shade, self.faces, self.n = [], [], [], [], [], [], [], [], 0
        self._body(d)
        self.joints = {}
        for side in (0, 1):
            self._joint(d, "wing", side)
            self._joint(d, "leg", side)
        self._eyes(d)
        self._tail(d)
        for side in (0, 1):
            self._wing(d, side)
        for side in (0, 1):
            self._foot(d, side)
        first = self.n
        self._band(d)
        self.band = np.arange(self.n) >= first
        for k in ("P", "uv", "sheet", "part", "q", "hold", "shade", "faces"):
            setattr(self, k, np.concatenate(getattr(self, k)))
        use, f = np.unique(self.faces, return_inverse=True)                    # the points that were under a shoulder or a thigh are nobody's now
        self.faces, self.n = f.reshape(-1, 3), len(use)
        for k in ("P", "uv", "sheet", "part", "q", "hold", "shade", "band"):
            setattr(self, k, getattr(self, k)[use])

    def add(self, P, uv, sheet, part, q, faces, hold=0.0, shade=1.0):
        n = len(P)
        for k, v in (("P", P), ("uv", uv), ("sheet", np.full(n, sheet)), ("part", np.full(n, part)), ("q", q), ("hold", np.broadcast_to(np.asarray(hold, float), (n,)).copy()),
                     ("shade", np.broadcast_to(np.asarray(shade, float), (n,)).copy()), ("faces", np.asarray(faces) + self.n)):
            getattr(self, k).append(v)
        self.n += n

    def _body(self, d):
        a, b, c = d["rings"]
        s = np.unique(np.concatenate([.110 * np.linspace(0, 1, a) ** 1.7, np.linspace(.110, .33, b), .33 + (END - .33) * np.sin(np.linspace(0, 1, c) * np.pi / 2) ** .92]))
        na = d["around"]
        u = np.linspace(0, 1, na + 1)                                          # the seam is along the back's middle: u 0 and 1; .5 is the belly's
        ang = (u - .5) * 2 * np.pi
        S, A = np.meshgrid(s, ang, indexing="ij")
        x, y = ring(S.ravel(), A.ravel())
        P = np.stack([x, y, (S.ravel() - PIVOT) * LEN], 1)
        uv = np.stack([np.tile(u, len(s)), along(S.ravel())], 1)
        q = np.stack([S.ravel(), x, y, 0 * x], 1)
        self.add(P, uv, 0, BODY, q, _grid(len(s), na + 1, closed=False))
        self.skin_sa = S.ravel(), A.ravel()
        for i, z in ((0, s[0] - .0012), (len(s) - 1, END + .002)):              # its two ends closed
            m = section(s[i])[2]
            f = np.array([[0, k + 1, k + 2] if i else [0, k + 2, k + 1] for k in range(na)])
            r = np.arange(i * (na + 1), (i + 1) * (na + 1))
            self.add(np.concatenate([[[0, m, (z - PIVOT) * LEN]], P[r]]), np.concatenate([[[.5, along(z)]], uv[r]]), 0, BODY,
                     np.concatenate([[[z, 0, m, 0]], q[r]]), f)

    def _joint(self, d, kind, side):
        """The shoulder or the thigh: the body's skin opened round the joint and led out into the limb (penguins_joints.py). The flesh near by goes a little way with the limb."""
        sign, wing = (-1.0, 1.0)[side], kind == "wing"
        spec, m, turn, ring, along = joint(kind, d)
        part = (WING_L if wing else FOOT_L) + side
        flip = np.array([sign, 1, 1])
        own = (lambda P: wing_place(P * flip)) if wing else (lambda P: np.stack([P[:, 2] - M.HIP[2], P[:, 0] - M.HIP[0] * sign, P[:, 1] - M.HIP[1], P[:, 0] - M.HIP[0] * sign], 1))
        rows, places, t = J.loft(m, spec, turn, ring, along, d["loft"])
        n = len(turn)
        # the flesh of the body
        S, A = self.skin_sa
        z, q = m.flat(S, sign * A)
        near = (np.abs(z) < .2) & (np.abs(q) < .2)
        k = np.where(near & (sign * A > 0), J.flesh(spec, z, q), 0.0)
        body = self.P[0]
        soft = k > .002
        self.part[0][soft], self.hold[0][soft] = part, 1 - k[soft]
        self.q[0][soft] = own(body[soft])
        # the skin of the joint
        P = rows.reshape(-1, 3) * flip
        s, a, _ = m.skin(places[..., 0].ravel(), places[..., 1].ravel())
        uv = np.stack([.5 + sign * a / (2 * np.pi), along_(s)], 1)
        pull = J.flesh(spec, *J.edge(spec, turn))
        hold = (1 - pull)[None] * J.held(spec, spec.begins + t * (spec.starts - spec.begins))[:, None]
        g = _grid(len(t), n, closed=True)
        fn = np.cross(P[g[0, 1]] - P[g[0, 0]], P[g[0, 2]] - P[g[0, 0]])
        z0, q0 = J.edge(spec, turn[:1])
        if fn @ (m.out(z0, q0)[0] * flip) < 0:
            g = g[:, ::-1]
        first = self.n
        self.add(P, uv, 0, part, own(P), g, hold=hold.ravel(), shade=(1 - .22 * np.sin(np.pi * np.repeat(t, n)) ** 2))
        if d["loft"] > 3:                                                      # (far off, the coarse mesh lets the edge lie on the body)
            flat = np.full((self.n, 2), np.nan)
            flat[:len(z)][near] = np.stack([z, q], 1)[near]
            zq = np.stack(J.edge(spec, turn), 1)
            f = self.faces[0]
            self.faces[0] = J.stitch(f, flat, first + np.arange(n), zq, sign)
        self.joints[kind] = pull

    def _eyes(self, d):
        n, na = d["eye"], 20 if d["eye"] > 1 else 10
        if not n:
            return
        for sign in (-1.0, 1.0):
            m = section(EYE.s)[2]
            tr = np.linspace(.4 * np.pi, .8 * np.pi, 200)                       # round the ring to the eye's height
            x, y = ring(np.full(200, EYE.s), tr)
            k = np.argmin(np.abs(y - m - EYE.y * LEN))
            c = np.array([x[k] * sign, y[k], (EYE.s - PIVOT) * LEN])
            nor = M._unit(np.array([sign, .10, -.16]))                          # it looks out, a little forward and up
            t1 = M._unit(np.cross([0, 1.0, 0], nor))
            t2 = np.cross(nor, t1)
            r = np.linspace(0, 1.35, n * 3 + 1)
            R, A = np.meshgrid(r[1:], np.arange(na) / na * 2 * np.pi, indexing="ij")
            R, A = np.concatenate([[0], R.ravel()]), np.concatenate([[0], A.ravel()])
            lift = EYE.out * (1 - R ** 2) + np.where(R > 1, -.0012 * (R - 1) / .35, 0) + .0003
            P = c + EYE.r * R[:, None] * (np.cos(A)[:, None] * t1 + np.sin(A)[:, None] * t2) + lift[:, None] * nor
            uv = _uv("eye", .5 + .5 * R / 1.4 * np.cos(A), .5 + .5 * R / 1.4 * np.sin(A))
            f = np.concatenate([[[0, 1 + j, 1 + (j + 1) % na] for j in range(na)], _grid(len(r) - 1, na, 1)[:, ::-1]])
            self.add(P, uv, 1, BODY, np.stack([P[:, 2] / LEN + PIVOT, P[:, 0], P[:, 1], 0 * R], 1), f)

    def _tail(self, d):
        n = d["tails"]
        if n == 1:
            f = np.array([[0, 1, 3], [0, 3, 2]])
            z, x = np.array([.93, .93, .999, .999]), np.array([-.026, .026, -.030, .030])
            P = np.stack([x, np.where(z < .95, .040, .024), (z - PIVOT) * LEN], 1)
            return self.add(P, _uv("tail", x * 16 + .5, (z - .93) / .07), 1, BODY, np.stack([z, P[:, 0], P[:, 1], 0 * z], 1), f)
        rng = np.random.default_rng(5)
        top = lambda s: section(s)[2] + section(s)[0]                          # the fan goes on in the line of the back
        z0, m = .922, float(top(.922)) - .0060
        fall = (float(top(.950)) - .0030 - m) / (.028 * LEN)
        for k in np.argsort(-np.abs(np.arange(n) - (n - 1) / 2), kind="stable"):                        # outer feathers under, the middle ones on top
            t = (k - (n - 1) / 2) / ((n - 1) / 2)                              # -1..1 across the fan
            long = (.0600 - .025 * t ** 2 + rng.uniform(-.0022, .0022))
            v = np.array([0, .3, .6, .82, .94, 1.0]) if n > 9 else np.array([0, .5, 1.0])
            half = .0064 * np.interp(v, [0, .3, .82, .94, 1], [.8, 1, .95, .78, .34])
            out = np.radians(25) * t
            base = np.array([.0165 * t, m - .0062 * t ** 2 - .0010, (z0 - PIVOT) * LEN])
            sag = -.0030 * abs(t) - .0010 * (k % 2)
            line = base + (long * v)[:, None] * np.array([np.sin(out), 0, np.cos(out)]) + np.stack([0 * v, sag * v + long * v * fall * (1 - .30 * v), 0 * v], 1)
            cross = np.array([np.cos(out), -.32 * t, -np.sin(out)])
            P = np.concatenate([line - half[:, None] * cross + [0, -.0007, 0], line + [0, .0005, 0], line + half[:, None] * cross + [0, -.0007, 0]])
            nv = len(v)
            f = np.concatenate([_grid(3, nv, closed=False), ])
            uv = _uv("tail", np.repeat([0.02, .5, .98], nv) / 4 + (k % 4) / 4, np.tile(v, 3))
            self.add(P, uv, 1, BODY, np.stack([P[:, 2] / LEN + PIVOT, P[:, 0], P[:, 1], 0 * P[:, 0]], 1), f)

    def _wing(self, d, side):
        sign = (-1.0, 1.0)[side]
        ne, na = d["wing"], d["across"]
        e0, pull = J.SHOULDER.starts, self.joints["wing"]                      # its first tenth is the shoulder's
        e = e0 + (1 - e0) * np.sin(np.linspace(0, 1, ne) * np.pi / 2) ** 1.10
        lead, trail, thick = (M._smooth(WING[:, 0], WING[:, k], e) for k in (1, 2, 3))
        t = across(na)
        for face in (1.0, -1.0):
            E, T = np.meshgrid(e, t, indexing="ij")
            c = (-lead[:, None] + (lead + trail)[:, None] * T).ravel()
            h = (face * .5 * thick[:, None] * thickness(T) * np.where(face > 0, 1.0, .9)).ravel()
            h = h - .0022 * ss(.2, 1.0, E.ravel()) * (2 * T.ravel() - 1) ** 2   # the blade is a little cupped, hollow below
            mine = pull[:na] if face > 0 else np.concatenate([pull[:1], pull[:na - 1:-1], pull[na - 1:na]])
            hold = ((1 - mine)[None] * J.held(J.SHOULDER, E)).ravel()
            q = np.stack([E.ravel(), c, h, 0 * c], 1)
            uv = _uv("wing_top" if face > 0 else "wing_under", (c + CHORD_MAP[0]) / sum(CHORD_MAP), E.ravel())
            f = _grid(len(e), na, closed=False, flip=(face * sign) < 0)
            self.add(self._wing_rest(q, side), uv, 1, WING_L + side, q, f, hold=hold)

    def _band(self, d):
        """The keepers' band: a loose loop of plastic round the root of the left wing, 7 mm wide, its colour the bird's own."""
        na = {26: 30, 12: 14, 9: 10, 6: 7}[d["wing"]]
        a = np.linspace(0, 2 * np.pi, na + 1)
        cs = lambda x, n: np.sign(x) * np.abs(x) ** n
        c, h = .0060 + .0318 * cs(np.cos(a), .9), .0102 * cs(np.sin(a), .8) - .0010
        prof = np.array([(-.0034, .0), (-.0031, .0006), (.0031, .0006), (.0034, .0), (.0031, -.0003), (-.0031, -.0003), (-.0034, .0)])     # across the strip: along the span, and out
        mid = .150 * REACH + .0050 * np.cos(a)                                  # it hangs a little askew
        L = np.hypot(c / .0318 ** 2, h / .0110 ** 2)
        A, K = np.meshgrid(np.arange(na + 1), np.arange(len(prof)), indexing="ij")
        A, K = A.ravel(), K.ravel()
        q = np.stack([(mid[A] + prof[K, 0]) / REACH, c[A] + prof[K, 1] * (c / .0318 ** 2 / L)[A], h[A] + prof[K, 1] * (h / .0098 ** 2 / L)[A], 0.0 * A], 1)
        self.add(self._wing_rest(q, 0), _uv("band", A / na, K / (len(prof) - 1)), 1, WING_L, q, _grid(na + 1, len(prof), closed=False, flip=True), hold=.80 * J.held(J.SHOULDER, q[:, 0]))

    def _wing_rest(self, q, side):
        sign = (-1.0, 1.0)[side]
        span, chord, nor = M.blade(sign, *(np.full(1, a) for a in REST))
        return M.HINGE * [sign, 1, 1] + span * (q[:, 0] * REACH)[:, None] + chord * q[:, 1:2] + nor * q[:, 2:3]

    def _foot(self, d, side):
        """The leg from inside the thigh to the ankle, three webbed toes with claws and a small hind one; l along from the hip, a across, h to the sole's side."""
        sign, n = (-1.0, 1.0)[side], d["toe"]
        rest = lambda q: M.HIP * [sign, 1, 1] + np.stack([q[:, 1], q[:, 2], q[:, 0]], 1)
        # the leg from below the thigh, and the instep it spreads into: that sinks into the toes' roots
        turn, pull = joint("leg", d)[2], self.joints["leg"]
        l = np.concatenate([np.linspace(J.THIGH.starts, .030, 2 + n), np.linspace(.030, INSTEP[-1, 0], 2 + n)[1:]])
        ra, rb, drop = (np.interp(l, INSTEP[:, 0], INSTEP[:, k]) for k in (1, 2, 3))
        th = np.append(turn, 2 * np.pi)
        L, A = np.meshgrid(l, th, indexing="ij")
        a = ra[:, None] * np.sin(A) * sign
        q = np.stack([L.ravel(), a.ravel(), (-rb[:, None] * np.cos(A) + drop[:, None]).ravel(), (a * (1 - .30 * ss(.026, .046, L))).ravel()], 1)
        hold = ((1 - np.append(pull, pull[0]))[None] * J.held(J.THIGH, L)).ravel()
        self.add(rest(q), _uv("leg", np.tile(th / (2 * np.pi), len(l)), (L.ravel() - LEG_MAP[0]) / (LEG_MAP[1] - LEG_MAP[0])), 1, FOOT_L + side, q,
                 _grid(len(l), len(th), closed=False, flip=sign < 0), hold=hold)
        # the toes, open: (angle out of the leg's line, length with the claw, start across); folded they lie side by side
        toes = ((-.42, .060, -.0078), (.02, .075, .0), (.44, .063, .0078))
        root = .026
        lines = []
        for k, (ang, long, across) in enumerate(toes):
            v = np.linspace(0, 1, 4 + 2 * n)
            closed = ang * .22
            opened = np.stack([root + long * v * np.cos(ang), across + long * v * np.sin(ang)], 1)
            folded = np.stack([root + long * v * np.cos(closed), across * .85 + long * v * np.sin(closed)], 1)
            lines.append((v, opened, folded, long, ang))
            rad = np.interp(v, [0, .12, .30, .45, .58, .70, .80, .86, .93, 1.0], [.0030, .0072, .0082, .0088, .0076, .0080, .0066, .0046, .0026, .0004])
            bend = np.interp(v, [0, .8, 1.0], [0, 0, .0052]) - .0012 * np.sin(np.pi * v)                    # the claw curves to the sole's side
            na = 4 + 2 * n
            V, B = np.meshgrid(v, np.linspace(0, 2 * np.pi, na + 1), indexing="ij")
            i = np.repeat(np.arange(len(v)), na + 1)
            cross = np.stack([-np.sin(ang) * np.ones(len(i)), np.cos(ang) * np.ones(len(i))], 1)
            off = (1.12 * rad[i] * np.cos(B.ravel()))[:, None] * cross
            h = rad[i] * .66 * np.sin(B.ravel()) + bend[i]
            open_, fold = opened[i] + off, folded[i] + off * [1, .82]
            q = np.stack([open_[:, 0], open_[:, 1], h], 1)
            uv = np.where((h > bend[i])[:, None], _uv("foot_sole", .5 + open_[:, 1] / FOOT_MAP[0] / 2, open_[:, 0] / FOOT_MAP[1]),
                          _uv("foot_top", .5 + open_[:, 1] / FOOT_MAP[0] / 2, open_[:, 0] / FOOT_MAP[1]))
            f = _grid(len(v), na + 1, closed=False)
            same = (h[f] > bend[i][f]).sum(1)
            self._toe(q, fold, uv, f, same, open_, side, rest, bend[i])
        # the webs: between neighbouring toes, their edge drawn in, thin, with a slack fold in the middle
        for (v, o0, f0, l0, a0), (_, o1, f1, l1, a1) in zip(lines[:-1], lines[1:]):
            vv, w = np.linspace(0, .87, 2 + 2 * n), np.linspace(0, 1, 3 + n)
            V, Wd = np.meshgrid(vv, w, indexing="ij")
            pull = 1 - .10 * (1 - (2 * Wd - 1) ** 2)                            # its free edge is scalloped
            V = V * pull
            at = lambda line, v_: np.stack([np.interp(v_.ravel(), v, line[:, k]) for k in (0, 1)], 1)
            mix = Wd.ravel()[:, None]
            open_ = at(o0, V) * (1 - mix) + at(o1, V) * mix
            fold = at(f0, V) * (1 - mix) + at(f1, V) * mix
            slack = -.0016 * np.sin(np.pi * mix[:, 0]) * V.ravel()
            for face in (1.0, -1.0):
                h = slack + face * .0007
                name = "foot_sole" if face > 0 else "foot_top"
                q = np.stack([open_[:, 0], open_[:, 1], h], 1)
                uv = _uv(name, .5 + open_[:, 1] / FOOT_MAP[0] / 2, open_[:, 0] / FOOT_MAP[1])
                self.add(rest(q), uv, 1, FOOT_L + side, np.concatenate([q, fold[:, 1:2]], 1), _grid(len(vv), len(w), closed=False, flip=face > 0), shade=.9)

    def _toe(self, q, fold, uv, f, same, open_, side, rest, mid):
        """A toe's faces are split between the upper side's map and the sole's; points on the edge between them are doubled."""
        for name, pick in (("foot_sole", same >= 2), ("foot_top", same < 2)):
            use, g = np.unique(f[pick], return_inverse=True)
            a = _uv(name, .5 + open_[use, 1] / FOOT_MAP[0] / 2, open_[use, 0] / FOOT_MAP[1])
            self.add(rest(q[use]), a, 1, FOOT_L + side, np.concatenate([q[use], fold[use, 1:2]], 1), g.reshape(-1, 3))

    # -- moving it
    def posed(self, pose: dict, i=0, gains=None):
        """Its points in the body's axes: from a pose (penguins_body.Birds.pose(); `i`: which bird), or from penguins_motion.angles() or .sent() (the numbers Unreal
        gets). The reference for the shader: every point has a place on the body, and those of a limb and of the flesh round its joint one on the limb too."""
        a = pose if "wing" in pose else M.angles(pose, i)
        g = gains or M.GAINS
        s = self.P[:, 2] / LEN + PIVOT
        P, T, N, U = M.BODY.middle(s, a["side"], a["up"], a["curl"], a["arch"], g)
        P = P + T * ((s - np.clip(s, 0, 1)) * LEN)[:, None]                    # past either end the line goes straight on (the tail feathers' tips)
        on_body = P + N * self.P[:, :1] + U * self.P[:, 1:2]
        out = on_body.copy()
        for side, sign in ((0, -1.0), (1, 1.0)):
            on = self.part == WING_L + side
            q, w = self.q[on], a["wing"][side]
            at = lambda k, e: float(np.interp(e, M.EDGE, w[:, k]))
            f0, f1, S, t0, t7 = at(0, 0), at(0, 1), at(1, .5), at(2, 0), at(2, .7)
            P = on_wing(q, sign, f0, f1, S, t0, t7)
            k = self.hold[on][:, None]
            out[on] = P * (1 - k) + on_body[on] * k
            on = self.part == FOOT_L + side
            q, t, web = self.q[on], float(a["leg"][side]), float(np.clip(a["web"][side], 0, 1))
            dn, up = np.array([0, -np.sin(t), np.cos(t)]), np.array([0, np.cos(t), np.sin(t)])
            x = np.where(q[:, 0] < .0261, q[:, 1], q[:, 1] * web + q[:, 3] * (1 - web))
            P = M.HIP * [sign, 1, 1] + q[:, :1] * dn + up * q[:, 2:3] + x[:, None] * np.array([1.0, 0, 0])
            k = self.hold[on][:, None]
            out[on] = P * (1 - k) + on_body[on] * k
        return out

    def data(self):
        """What the shader needs of each point, as mesh channels: ([uv0, uv1, uv2], colours). uv1 and uv2 hold the point's place on its part, in metres and
        shares: body (s, x) (y, 0); wing (e, c) (h, hold); foot (l, a) (h, folded a). Colour: red the part (0, .25, .5, .75, 1), green `hold`,
        blue which map (0 body, .5 limbs, 1 the band: the limbs' map times the bird's band colour), alpha the soft shade where a limb joins. A point of the body's own
        skin near a joint has its limb's part, the limb's place and a high `hold`; its place on the body is its own position in the mesh, as every point's is."""
        q = self.q.copy()
        wing = np.isin(self.part, (WING_L, WING_R))
        q[wing, 3] = self.hold[wing]
        col = np.stack([self.part / 4, self.hold, self.sheet * .5 + self.band * .5, self.shade], 1)
        return [self.uv, q[:, :2], q[:, 2:]], col


def held(**k) -> dict:
    """One bird's pose by hand: look, curl, arch, wings=((flap, sweep), (flap, sweep)) in degrees, twist in degrees, leg, web; or phase=, big= for a beating one."""
    p = {"phase": 0.0, "mix": (0.0, 0.0), "power": (1.0, 1.0), "big": 0.0, "feather": np.radians([31.0, 11.0]), "reach": 0.0, "held": np.radians([[-28.0, 46.0], [-28.0, 46.0]]),
         "twist": (0.0, 0.0), "look": (0.0, 0.0), "curl": 0.0, "arch": 0.0, "leg": (0.0, 0.0), "web": (.4, .4)}
    if "wings" in k:
        p["held"] = np.radians(np.asarray(k.pop("wings"), float))
    if "twist" in k:
        p["twist"] = np.radians(np.asarray(k.pop("twist"), float))
    if "phase" in k:
        p["mix"] = (1.0, 1.0)
    p["droop"] = 0.0
    p.update(k)
    return {n: np.asarray(v, float)[None] for n, v in p.items()}


def export():
    from aquarium.tools import penguins_bird_skin as K
    from aquarium.tools import scene_glb as G
    out = G.folder("penguins")
    for name, level in FILES.items():
        b = Bird(level)
        uvs, col = b.data()
        G.glb(out / f"{name}.glb", name, b.P, b.faces, G.smooth(b.P, b.faces), uvs, col)
        print("   size", np.round(np.ptp(b.P, axis=0), 3))
    K.export(out)


if __name__ == "__main__":
    if sys.argv[1:] != ["export"]:
        raise SystemExit(__doc__)
    export()
