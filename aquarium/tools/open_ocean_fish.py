"""The open ocean's sardine: the cheapest fish that still flashes. Its shape in three levels, its look by the shader's own formula on the processor,
and the files Unreal imports. What a world sends and how to use it: aquarium/handover/platform/open-ocean-draw.md.

    PY="aquarium/tools/builder_cpu.sh python -m aquarium.tools.open_ocean_fish"
    $PY export                   # <workspace>/assets/open-ocean/: the meshes and open-ocean-fish.json
    $PY check                    # the two shaders compiled as C++ beside the formulas here: they must agree
    $PY patch OUT.png            # three hundred fish in patches, beside the owner's picture and a photograph
    $PY ball OUT.png [open-ocean] # ten thousand, in a lobed cloud; in a scene's own water

The look: a sardine's flank is a flat mirror hung upright. It shows the water's light from wherever it faces, so the brightness of a fish is a
function of where it heads and how it banks, and nothing is stored or painted. Beside photographs (Wikimedia Commons, School of sardines at the
Monterey Bay Aquarium (12056); Sardines, CC BY 2.0): one light streak along the upper flank under a dark back, the flank the water's own colour,
and against the light surface the whole fish black.

World frame: x right, y up, the view along -z, metres. ``axes`` are n x 3 x 3: rows nose, right, back.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field

import numpy as np
from numba import njit

PIVOT, BEND, A = 0.42, 1.3, (0.018, -0.085, 0.168)      # where it turns about; rad from snout to tail at 1; half the beat's travel along the body (tip 0.10)
WAVE = 1.0
MOVE = {"OF_PIVOT": PIVOT, "OF_BEND": BEND, "OF_A0": A[0], "OF_A1": A[1], "OF_A2": A[2], "OF_WAVE": WAVE}

# The skin. CURVE: how much the mirror follows the body's roundness (0 a flat sheet); TILT: how differently two fish hold themselves
SKIN = {"OF_CURVE": 0.30, "OF_TILT": 0.24, "OF_SILVER": 0.62, "OF_EDGE": 0.60, "OF_BACK": (0.030, 0.085, 0.105), "OF_BELLY": (0.55, 0.62, 0.62),
        "OF_SHARE": 0.42, "OF_RIPPLE": 0.35, "OF_DARK": 0.8, "OF_WHITE": 0.7, "OF_RIM": 0.75, "OF_LOBE": 0.0, "OF_OVER": 0.0}      # in a scene's own water: how much a flank gives back of what is not the water's own glow; how much the moving light plays on it; how much of its light from the sides the school keeps off it; how far a flash goes from the water's colour to silver


# More fish than the world has (open_ocean_fish_follow.hlsl), in body lengths: how long after its leader a follower swims, from and to, and how far beside it
DRAWN = 45000                    # sardines in the picture, all together: chosen by eye (engine.md, 24 Dec), whatever the world can afford to think for
FOLLOW = {"OF_BACK0": 0.0, "OF_BACK1": 0.2, "OF_BESIDE0": 0.6, "OF_BESIDE1": 1.8}


def many_for(count: int) -> int:
    """How many Unreal draws for each of the world's (aq_open_ocean.many_for)."""
    return max(1, min(5, int(DRAWN / count + .5)))


def _unit(v):
    v = np.asarray(v, float)
    return tuple(float(x) for x in v / np.linalg.norm(v))


@dataclass
class Light:
    """The water's light by direction, in the picture's own light (1 is white). Read off the owner's picture: beside the school .20 .28 green and
    blue, above it .8, below it .06, the bright flanks .15 .57 .56. ``sun``: towards it, in Unreal's axes (into the scene, right, up)."""
    level: tuple = (0.003, 0.145, 0.170)
    up: float = 2.2                         # how fast it brightens upwards as a flank blurs it, and as the eye sees it (``seen``)
    seen: float = 6.0
    side: float = 0.30
    sun: tuple = field(default_factory=lambda: _unit((-0.22, 0.18, 0.95)))
    sky: tuple = (0.62, 0.92, 0.78)
    sunlight: tuple = (1.45, 1.35, 1.05)
    spread: float = 9.0                     # of the sun's glint: half as bright 22 degrees off, so a rolling flank keeps it a tenth of a second or more
    below: tuple = (0.002, 0.030, 0.038)
    above: tuple = (0.30, 0.95, 1.00)
    loss: tuple = (0.17, 0.060, 0.055)      # per metre
    haze: float = 0.030

    def tokens(self) -> dict:
        s = np.array(self.sun)
        flat = s[:2] / max(np.linalg.norm(s[:2]), 1e-6)
        return {"OO_LEVEL": self.level, "OO_UP": self.up, "OO_SEEN": self.seen, "OO_SIDE": self.side, "OO_SUN": self.sun, "OO_SUNWARD": tuple(flat), "OO_SKY": self.sky,
                "OO_SUNLIGHT": self.sunlight, "OO_SPREAD": self.spread, "OO_BELOW": self.below, "OO_ABOVE": self.above, "OO_LOSS": self.loss,
                "OO_HAZE": self.haze}

    # the formulas of Shaders/open_ocean_light.hlsl; d: n x 3 in Unreal's axes
    def water(self, d):
        flat = np.array(self.tokens()["OO_SUNWARD"])
        return np.exp(self.up * np.minimum(d[:, 2], .6) + self.side * (d[:, :2] @ flat))[:, None] * np.array(self.level)

    def sea(self, d):
        flat = np.array(self.tokens()["OO_SUNWARD"])
        return np.exp(self.seen * np.clip(d[:, 2], -.45, .30) + self.side * (d[:, :2] @ flat))[:, None] * np.array(self.level)

    def room(self, d):
        s = np.clip(d @ np.array(self.sun), 0, 1)
        return self.water(d) + step(0.25, 0.90, d[:, 2])[:, None] * np.array(self.sky) + (s ** self.spread)[:, None] * np.array(self.sunlight)

    def falls(self, d):
        t = ((0.5 + 0.5 * d[:, 2]) ** 2)[:, None]
        return (1 - t) * np.array(self.below) + t * np.array(self.above)

    def lost(self, m):
        return np.exp(-np.array(self.loss) * np.asarray(m)[:, None])

    def veil(self, d, m):
        return self.sea(d) * (1 - np.exp(-self.haze * np.asarray(m)))[:, None]


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------------------------------------------------ shape

# along, up, down, wide (body lengths): the big tank's traced outline (bigtank_sardine.py says from which plate), read at the places that a few rings need
AT = np.array([0, .012, .040, .090, .160, .250, .350, .450, .550, .650, .730, .790])
UP = np.array([.004, .021, .035, .052, .069, .082, .085, .077, .066, .054, .042, .031])
DOWN = np.array([.004, .017, .035, .053, .068, .081, .085, .083, .073, .061, .046, .033])
WIDE = np.array([.003, .012, .022, .032, .041, .047, .048, .045, .039, .030, .020, .011])
LEVELS = {"near": (AT, 10), "middle": (np.array([0, .045, .250, .520, .790]), 6), "far": (np.array([0, .270, .790]), 4)}


def mesh(level: str = "near", many: int = 1) -> dict:
    """many: so many fish one inside the other, told apart by uv1's second number (+ 2 each); the shader gives each its place (followers()).
    points (metres, 1 m from snout to tail; nose -z, right +x, back +y, the origin at PIVOT), faces, uv0 (along, height), uv1 (across, fin)."""
    at, n = LEVELS[level]
    up, down, wide = (np.interp(at, AT, q) for q in (UP, DOWN, WIDE))
    if level != "near":                         # fewer corners cut less off
        up, down, wide = up * 1.04, down * 1.04, wide * 1.04
    P, UV, F = [], [], []

    def add(s, y, x, h, c, fin):
        P.append((x, y, s - PIVOT)), UV.append((s, h * .5 + .5, c * .5 + .5, fin))
        return len(P) - 1

    nose = add(0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    rings = []
    for s, u, d, w in zip(at[1:], up[1:], down[1:], wide[1:]):
        ring = []
        for j in range(n):
            t = 2 * np.pi * j / n
            h, c = np.cos(t), np.sin(t)          # from the back, round by the right
            ring.append(add(s, h * (u if h > 0 else d), c * w, h, c, 0.0))
        rings.append(ring)
    F += [(nose, rings[0][j], rings[0][(j + 1) % n]) for j in range(n)]
    for a, b in zip(rings, rings[1:]):
        for j in range(n):
            k = (j + 1) % n
            F += [(a[j], b[j], b[k]), (a[j], b[k], a[k])]

    def sheet(points, tris):
        i = [add(s, y, 0.0, h, 0.0, 1.0) for s, y, h in points]
        F.extend(tuple(i[k] for k in t) for t in tris)

    if level == "far":                           # one kite for the tail
        sheet([(.76, .0, .0), (1.0, .092, .6), (.90, .0, .0), (1.0, -.092, -.6)], [(0, 1, 2), (0, 2, 3)])
    else:
        sheet([(.775, .030, .2), (.875, .055, .4), (1.0, .100, .8), (.885, .0, .0), (1.0, -.100, -.8), (.875, -.055, -.4), (.775, -.030, -.2)],
              [(0, 1, 3), (1, 2, 3), (0, 3, 6), (3, 4, 5), (3, 5, 6)])
        sheet([(.385, .080, .9), (.430, .128, 1.0), (.515, .076, .9)], [(0, 1, 2)])
    if level == "near":
        sheet([(.690, -.052, -.9), (.720, -.066, -1.0), (.785, -.034, -.9)], [(0, 1, 2)])
        for x in (-1, 1):                        # pectorals and pelvics, laid back
            for s, y, w, l, dy, o in ((.210, -.052, .034, .105, -.020, .026), (.430, -.078, .016, .055, -.014, .012)):
                i = [add(*q) for q in ((s, y, x * w, -.6, x * .6, 1.), (s + l, y + dy, x * (w + o), -.7, x * .8, 1.), (s + l * .35, y - .012, x * w * .8, -.8, x * .5, 1.))]
                F.append(tuple(i) if x > 0 else (i[0], i[2], i[1]))
    P, UV, F = np.array(P, float), np.array(UV, float), np.array(F, np.int64)
    body = UV[:, 3][F].max(1) == 0               # the body's faces look outwards
    out = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    mid = P[F].mean(1) * np.array([1, 1, 0])
    turn = body & ((out * mid).sum(1) < 0)
    F[turn] = F[turn][:, ::-1]
    if many > 1:
        F = np.concatenate([F + len(P) * k for k in range(many)])
        P, UV = np.tile(P, (many, 1)), np.concatenate([UV + [0, 0, 0, 2 * k] for k in range(many)])
    return {"points": P, "faces": F, "uv0": UV[:, :2], "uv1": UV[:, 2:]}


# ------------------------------------------------------------------------------------------------------------ movement and turning

def moved(P, phase, amp, bend):
    """Shaders/open_ocean_fish_move.hlsl: one mesh's points (nose -z, right x) under n fishes' beats -> n x m x 3, and each slice's turn."""
    s = np.clip(P[:, 2] + PIVOT, 0, 1)[None]
    phase, amp, bend = (np.asarray(q, float).reshape(-1, 1) for q in (phase, amp, bend))
    u = s - PIVOT
    a = bend * BEND * u
    along, across = u * (1 - a ** 2 / 6), u * a * .5 * (1 - a ** 2 / 12)
    env, rise, beat = amp * (A[0] + s * (A[1] + s * A[2])), amp * (A[1] + 2 * s * A[2]), 2 * np.pi * (phase - s * WAVE)
    across = across + env * np.sin(beat)
    turn = a + rise * np.sin(beat) - 2 * np.pi * WAVE * env * np.cos(beat)
    st, ct = np.sin(turn), np.cos(turn)
    x = P[:, 0][None]
    return np.stack([across + ct * x, np.broadcast_to(P[:, 1][None], x.shape + ()) + 0 * across, along - st * x], -1), turn


def axes(yaw, pitch, roll):
    """protocol.py's angles (yaw 0 into the scene, + to the right; pitch + nose up; roll + right side down) -> n x 3 x 3 rows nose, right, back."""
    yaw, pitch, roll = (np.atleast_1d(np.asarray(q, float)) for q in (yaw, pitch, roll))
    nose = np.stack([np.sin(yaw) * np.cos(pitch), np.sin(pitch), -np.cos(yaw) * np.cos(pitch)], -1)
    level = np.stack([np.cos(yaw), 0 * yaw, np.sin(yaw)], -1)
    top = np.cross(level, nose)
    c, s = np.cos(roll)[:, None], np.sin(roll)[:, None]
    right = level * c - top * s
    return np.stack([nose, right, np.cross(right, nose)], 1)


def followers(p, ax, size, seed, bend, time, many, phase=None, place=None, alone=None, **own):
    """Shaders/open_ocean_fish_follow.hlsl: every fish and its many - 1 followers -> the same things, many times as long. seed as Unreal has it (0..1).
    place: n x 3 metres, the world's free place beside each fish: the second fish is there (0 0 0: none named).
    alone: the record's shade as it is sent: where it is next to nothing the fish is a stray, and its followers shrink away."""
    out = [(p, ax, size, seed, phase)]
    seed, bend, frac = np.asarray(seed, float), np.asarray(bend, float), lambda x: x - np.floor(x)
    for k in range(1, many):
        q = k * .6180340
        ha = [frac(seed * m + q * j) for m, j in ((7.31, 1), (13.73, 3), (29.17, 5), (41.93, 7))]
        hb = [frac(seed * m + q * j) for m, j in ((53.9, 2), (61.7, 4), (71.3, 6), (83.9, 8))]
        back = FOLLOW["OF_BACK0"] + (FOLLOW["OF_BACK1"] - FOLLOW["OF_BACK0"]) * frac(q + ha[0])
        a = np.clip(bend * 1.3333 * back, -1.4, 1.4)
        a = np.where(np.abs(a) < 1e-6, 1e-6, a)
        at = p + (size * back)[:, None] * (ax[:, 1] * ((1 - np.cos(a)) / a)[:, None] - ax[:, 0] * (np.sin(a) / a)[:, None])
        w0, w1 = (2 * np.pi * (.006 + .012 * ha[j]) * np.where(hb[0] < .5, -1, 1) * time + 2 * np.pi * hb[j] for j in (1, 2))
        w1 = .9 * np.sin(w1)
        d = size * (FOLLOW["OF_BESIDE0"] + (FOLLOW["OF_BESIDE1"] - FOLLOW["OF_BESIDE0"]) * np.sqrt(ha[3]))
        at = at + d[:, None] * np.stack([np.sin(w0) * np.cos(w1), np.sin(w1), -np.cos(w0) * np.cos(w1)], -1)       # Unreal's axes in ours: into the scene -z, right x, up y
        hc = [frac(seed * m + q * j) for m, j in ((17.9, 3), (23.3, 1), (37.7, 7), (47.1, 5))]
        turn = np.clip(bend * 1.3333 * (.1 + .6 * hc[0]), -.35, .35) + .07 * np.sin(2 * np.pi * ((.05 + .10 * hc[1]) * time + hc[2]))
        lift = .06 * np.sin(2 * np.pi * ((.05 + .10 * hc[2]) * time + hc[3]))
        c, s, cp, sp = (f(x)[:, None] for x in (turn, lift) for f in (np.cos, np.sin))
        nose = ax[:, 0] * c - ax[:, 1] * s
        turned = np.stack([nose * cp + ax[:, 2] * sp, ax[:, 1] * c + ax[:, 0] * s, ax[:, 2] * cp - nose * sp], 1)
        long = size * (.92 + .16 * hb[3])
        if k == 1 and place is not None:
            named = np.abs(place).sum(1) > .02 * .16
            at, turned, long = np.where(named[:, None], p + place, at), turned, np.where(named, size * (.93 + .10 * frac(seed * 83.9)), long)
        if alone is not None:
            long = long * step(.01 + .02 * k, .07 + .025 * k, np.asarray(alone, float))
        out.append((at, turned, long, frac(seed + q), None if phase is None else frac(phase + frac(seed * 97.3 + q))))
    p, ax, size, seed, phase = (None if x[0] is None else np.concatenate(x) for x in zip(*out))
    return dict(p=p, ax=ax, size=size, seed=seed, bend=np.tile(bend, many), **({} if phase is None else {"phase": phase}), **{k: np.tile(v, many) for k, v in own.items()})


def to_unreal(v):
    return np.stack([-v[..., 2], v[..., 0], v[..., 1]], -1)


# ------------------------------------------------------------------------------------------------------------ look

def skin(V, path, up, side, sk, seed, shade, light: Light):
    """Shaders/open_ocean_fish_skin.hlsl for n points; directions in Unreal's axes."""
    h, across, own = sk[:, 1] * 2 - 1, sk[:, 2] * 2 - 1, (seed * 7.31) % 1 - .5
    unit = lambda q: q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-9)      # noqa: E731
    plane = unit(side * np.where(across < 0, -1., 1.)[:, None] + up * (h * SKIN["OF_CURVE"] + own * SKIN["OF_TILT"])[:, None])
    round_ = unit(side * (across * 1.8)[:, None] + up * (h * (1 - SKIN["OF_LOBE"] * sk[:, 3]))[:, None] + V * .001
                  + side * (SKIN["OF_LOBE"] * sk[:, 3] * np.where((V * side).sum(1) < 0, -1., 1.))[:, None])
    r = -V - 2 * (-V * plane).sum(1)[:, None] * plane
    end = (1 - np.abs((V * plane).sum(1))) ** 3
    keeps = shade * (1 + (step(.25, .85, shade) - 1) * end)
    below = 1 - keeps * step(-.9, .5, r[:, 2])
    gives = SKIN["OF_SILVER"] * (.85 + .30 * seed)
    silver = light.room(r) * (below * (gives + (.95 - gives) * end))[:, None]
    white = (SKIN["OF_WHITE"] * step(.20, .75, r[:, 2]))[:, None]
    silver = silver * (1 - white) + (silver @ np.array([.2126, .7152, .0722]))[:, None] * np.array([1.10, .98, .92]) * white
    dull = light.falls(round_) * (1 - shade * (.55 + .45 * round_[:, 2]))[:, None]
    e = SKIN["OF_EDGE"]
    back = step(e - .10, e + .14, h + .5 * np.clip(.10 - sk[:, 0], 0, 1) * 4)[:, None]
    belly = (1 - step(-.95, -.62, h))[:, None] * .7
    c = silver * (1 - belly) + dull * np.array(SKIN["OF_BELLY"]) * belly
    c = c * (1 - back) + dull * np.array(SKIN["OF_BACK"]) * back
    fin, down = sk[:, 3:4], lambda b, a, x: 1 - step(a, b, x)       # HLSL's smoothstep(b, a, x) with b > a
    close, eye = down(4.5, 2.0, path) * (1 - fin[:, 0]), np.hypot(sk[:, 0] - .062, (h - .22) * .045)
    k = (close * .8 * down(.025, .021, eye))[:, None]
    c = c * (1 - k) + dull * .75 * k
    c = c * (1 - (.6 + .32 * close) * down(.0165, .0125, eye))[:, None]
    c = c * (1 - .55 * close * down(.011, .004, np.abs(sk[:, 0] - .178 - .034 * (1 - h * h))) * down(.75, .5, h))[:, None]
    spot = (sk[:, 0] - .25) / .058
    nth = np.floor(spot)
    dark = (nth * .754878 + seed * 9.7) % 1
    c = c * (1 - close * (nth >= 0) * (nth <= 8) * np.clip(1.3 * dark - .1, 0, 1) * .7 * down(.011, .006, np.hypot((spot - nth - .5) * .058, (h - .36 - .08 * dark) * .045)))[:, None]
    c = c * (1 - fin) + (light.water(-V) * .26 + dull * np.array([.07, .13, .14])) * ((1 - .6 * shade) * (.86 + .14 * np.sin(h * 38)))[:, None] * fin
    return c * light.lost(path) + light.veil(-V, path)


def still(text):
    """Off the card no pixel knows its neighbours: the softened last pixel of a flank is Unreal's alone."""
    return text.replace("fwidth(rim)", "0.0f").replace("fwidth(h)", "0.0f")


class Sea:
    """A scene's own water in place of Light: `picture(..., light=Sea("open-ocean"))`. The same shader text as in Unreal, compiled here, and the fog that the
    engine lays over it. scene: a view's name, its file or its `water` block (aquarium/handover/platform/open-water.md)."""

    def __init__(self, scene="open-ocean"):
        from aquarium.tools import open_water as W
        from aquarium.tools.shader_run import compiled
        aq, w = W._aq(), W.block(scene)
        text = aq.Water(None, w).code("open_ocean_fish_pixel", "open_ocean_fish_water", "open_ocean_fish_skin", **MOVE, **SKIN, OF_NET="1.0")      # still, even light: the waves' maps are the plug-in's
        text = text.replace("ow.tint(path))", "ow.tint(path) * exp(-Fog * path) + ow.veil(d) * (1 - exp(-Fog * path)))")
        text = text.replace("return dot(c, float3(0.2126, 0.7152, 0.0722)).xxx;", "return float3(dot(c, float3(0.2126, 0.7152, 0.0722)));")      # C++ has no .xxx of a number
        self._f = compiled(still(text), {"WP": 3, "Cam": 3, "Fwd": 3, "Near": 1, "UpW": 3, "SideW": 3, "U0": 2, "U1": 2, "More": 2, "Sun": 4, "Sky": 4, "Clock": 1, "Fog": 1}, {})
        self._more = dict(Fwd=[1., 0., 0.], Near=0., Sun=[*aq.to_sun(w["sun"]), 1.], Sky=[1.] * 4, Clock=0., Fog=float(min(w["loss"])))
        self.sea = lambda d: W.veil(w, d)

    def skin(self, V, path, up, side, sk, seed, shade, at):
        """``at``: n x 3, metres, Unreal's axes."""
        one = lambda q: np.asarray(q, float)[:, None]      # noqa: E731
        return self._f(WP=at * 100, Cam=(at + V * one(path)) * 100, UpW=up, SideW=side, U0=sk[:, :2], U1=sk[:, 2:], More=np.c_[seed, shade], **self._more)["return"]


def flank(p, ax, eye, seed=None, shade=None, light: Light | None = None, height=0.15, glass=2.0):
    """How bright each fish's side looks from the eye: n x 3, linear. ``height``: where on the side, 0 the middle, 1 the back."""
    light, n = light or Light(), len(p)
    v = np.asarray(eye, float) - p
    far = np.linalg.norm(v, axis=1)
    V, up, side = to_unreal(v / far[:, None]), to_unreal(ax[:, 2]), to_unreal(ax[:, 1])
    facing = np.where((V * side).sum(1) < 0, 0.05, 0.95)
    sk = np.stack([np.full(n, .4), np.full(n, .5 + .5 * height), facing, np.zeros(n)], -1)
    return skin(V, np.maximum(far - glass, 0), up, side, sk, np.full(n, .5) if seed is None else seed, np.zeros(n) if shade is None else shade, light)


@njit(cache=True)
def _overhead(p, area, cell, reach, gx, gy, gz, x0, y0, z0, out):
    """How many fish-areas stand over each fish, in columns along y: the share of the light from above that they take."""
    grid = np.zeros((gx, gz, gy + 1))
    n = len(p)
    for i in range(n):
        fx, fz, fy = (p[i, 0] - x0) / cell - .5, (p[i, 2] - z0) / cell - .5, (p[i, 1] - y0) / cell
        ix, iz, iy = int(np.floor(fx)), int(np.floor(fz)), min(int(fy), gy - 1)
        for a in range(2):
            for b in range(2):
                u, w = ix + a, iz + b
                if 0 <= u < gx and 0 <= w < gz:
                    grid[u, w, iy] += (a * (fx - ix) + (1 - a) * (1 - fx + ix)) * (b * (fz - iz) + (1 - b) * (1 - fz + iz)) * area[i]
    for u in range(gx):
        for w in range(gz):
            for y in range(gy - 1, -1, -1):
                grid[u, w, y] += grid[u, w, y + 1]
    for i in range(n):
        fx, fz, fy = (p[i, 0] - x0) / cell - .5, (p[i, 2] - z0) / cell - .5, (p[i, 1] - y0) / cell
        ix, iz, iy = int(np.floor(fx)), int(np.floor(fz)), min(int(fy), gy - 1)
        q = 0.0
        for a in range(2):
            for b in range(2):
                u, w = min(max(ix + a, 0), gx - 1), min(max(iz + b, 0), gz - 1)
                g = grid[u, w, iy + 1] + (grid[u, w, iy] - grid[u, w, iy + 1]) * (1 - (fy - iy))
                q += (a * (fx - ix) + (1 - a) * (1 - fx + ix)) * (b * (fz - iz) + (1 - b) * (1 - fz + iz)) * g
        out[i] = 1 - np.exp(-reach * q / (cell * cell))


def overhead(p, size, cell=0.4, reach=0.5):
    """0..1 for every fish: how much of the light from above its school keeps off it. Smooth in place and time; 10,000 fish in 1.5 ms.
    ``reach``: a fish's shadow counts so much (light also comes from the sides)."""
    p, size = np.ascontiguousarray(p, float), np.asarray(size, float) * np.ones(len(p))
    lo, hi = p.min(0) - cell, p.max(0) + cell
    g = np.maximum(np.ceil((hi - lo) / cell).astype(int), 1)
    out = np.empty(len(p))
    _overhead(p, 0.075 * size ** 2, cell, reach, g[0], g[1], g[2], lo[0], lo[1], lo[2], out)
    return out


@njit(cache=True)
def _raster(xy, z, F, uv, W, H, zb, who, sk):
    """Triangles of every fish into a depth picture: which fish, and where on its skin."""
    for i in range(xy.shape[0]):
        for f in range(F.shape[0]):
            a, b, c = F[f]
            if z[i, a] <= .05 or z[i, b] <= .05 or z[i, c] <= .05:
                continue
            ax, ay, bx, by, cx, cy = xy[i, a, 0], xy[i, a, 1], xy[i, b, 0], xy[i, b, 1], xy[i, c, 0], xy[i, c, 1]
            d = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
            if abs(d) < 1e-9:
                continue
            x0, x1 = max(int(np.ceil(min(ax, bx, cx) - .5)), 0), min(int(np.floor(max(ax, bx, cx) - .5)), W - 1)
            y0, y1 = max(int(np.ceil(min(ay, by, cy) - .5)), 0), min(int(np.floor(max(ay, by, cy) - .5)), H - 1)
            for y in range(y0, y1 + 1):
                for x in range(x0, x1 + 1):
                    px, py = x + .5, y + .5
                    v = ((px - ax) * (cy - ay) - (py - ay) * (cx - ax)) / d
                    w = ((bx - ax) * (py - ay) - (by - ay) * (px - ax)) / d
                    if v < 0 or w < 0 or v + w > 1:
                        continue
                    u = 1 - v - w
                    q = u * z[i, a] + v * z[i, b] + w * z[i, c]
                    if q < zb[y, x]:
                        zb[y, x], who[y, x] = q, i
                        for k in range(4):
                            sk[y, x, k] = u * uv[a, k] + v * uv[b, k] + w * uv[c, k]


def picture(p, ax, size, eye, frame, tan_half=0.413, shift=(0., 0.), phase=None, amp=0.6, bend=None, seed=None, shade=None, light: Light | None = None, level="auto",
            glass=2.0, over=2, back=True):
    """The school as the shader draws it, linear h x w x 3. The eye looks along -z; ``tan_half``: half the picture's width at one metre; ``shift``: the
    middle of the picture off the axis, in the same measure (a TV seen from the side: panes.py). ``shade`` None: worked out (overhead)."""
    light, n, (w, h) = light or Light(), len(p), frame
    rng = np.random.default_rng(3)
    size, seed = np.asarray(size, float) * np.ones(n), rng.random(n) if seed is None else seed
    phase, bend, amp = rng.random(n) if phase is None else phase, np.zeros(n) if bend is None else bend, np.asarray(amp, float) * np.ones(n)
    shade = overhead(p, size) if shade is None else shade
    W, H, eye = w * over, h * over, np.asarray(eye, float)
    zb, who, sk = np.full((H, W), 1e9), np.full((H, W), -1, np.int64), np.zeros((H, W, 4))
    far = np.linalg.norm(p - eye, axis=1)
    pick = {k: np.flatnonzero(m) for k, m in (("near", far < 5), ("middle", (far >= 5) & (far < 9)), ("far", far >= 9))} if level == "auto" else {level: np.arange(n)}
    side_of = np.zeros((n, 3))
    for name, i in pick.items():
        if not len(i):
            continue
        m = mesh(name)
        q, _ = moved(m["points"], phase[i], amp[i], bend[i])
        q = p[i][:, None] + size[i][:, None, None] * (q[..., 0:1] * ax[i][:, None, 1] + q[..., 1:2] * ax[i][:, None, 2] - q[..., 2:3] * ax[i][:, None, 0])
        d = q - eye
        z = -d[..., 2]
        s = W / 2 / tan_half / np.maximum(z, .05)
        xy = np.stack([W / 2 + d[..., 0] * s - shift[0] * W / 2 / tan_half, H / 2 - d[..., 1] * s + shift[1] * W / 2 / tan_half], -1)
        got = np.full((H, W), -1, np.int64)
        _raster(xy, z, m["faces"], np.hstack([m["uv0"], m["uv1"]]), W, H, zb, got, sk)
        who[got >= 0] = i[got[got >= 0]]
    # shade every point of the picture once
    yy, xx = np.mgrid[0:H, 0:W]
    ray = np.stack([(xx + .5 - W / 2) * tan_half * 2 / W + shift[0], (H / 2 - yy - .5) * tan_half * 2 / W + shift[1], -np.ones((H, W))], -1).reshape(-1, 3)
    ray /= np.linalg.norm(ray, axis=1, keepdims=True)
    out = light.sea(to_unreal(ray)) if back else np.zeros((H * W, 3))
    hit = np.flatnonzero(who.ravel() >= 0)
    i, sk = who.ravel()[hit], sk.reshape(-1, 4)[hit]
    # the slice's own right, turned by the beat and the bend there
    s = sk[:, 0]
    k = 2 * np.pi * (phase[i] - s * WAVE)
    t = bend[i] * BEND * (s - PIVOT) + amp[i] * ((A[1] + 2 * s * A[2]) * np.sin(k) - 2 * np.pi * WAVE * (A[0] + s * (A[1] + s * A[2])) * np.cos(k))
    side = ax[i, 1] * np.cos(t)[:, None] + ax[i, 0] * np.sin(t)[:, None]
    path = np.maximum(zb.ravel()[hit] / -ray[hit, 2] - glass, 0)
    seen = (to_unreal(-ray[hit]), path, to_unreal(ax[i, 2]), to_unreal(side), sk, seed[i], shade[i])
    if len(hit):                                                        # the school may be wholly out of this window
        out[hit] = light.skin(*seen, to_unreal(eye + ray[hit] * (zb.ravel()[hit] / -ray[hit, 2])[:, None])) if isinstance(light, Sea) else skin(*seen, light)
    return out.reshape(h, over, w, over, 3).mean((1, 3))


def srgb(x):
    """As it leaves Unreal: through the film curve."""
    from aquarium.tools.open_water import developed
    return developed(np.maximum(x, 0))


# ------------------------------------------------------------------------------------------------------------ stand-in schools, for the look and the cost only

def smooth(p, scale, seed, k=24):
    """A smooth random number at each place, about -1..1, that changes over ``scale`` metres."""
    rng = np.random.default_rng(seed)
    f = rng.normal(size=(k, 3)) / scale * 1.2
    return (np.sin(p @ f.T + rng.uniform(0, 6.283, k))).sum(1) / np.sqrt(k / 2)


def cloud(n=10000, at=(-5.4, 0.40, -7.5), half=(3.5, 1.95, 1.9), seed=1, length=.18):
    """NOT a school: a lobed mass with patches of common heading, to draw and to time before the real one is there. -> p, axes, size, more."""
    rng = np.random.default_rng(seed)
    lobes = np.array([[-.45, .15, 0, .62], [.42, .20, -.1, .66], [.05, -.25, .15, .62], [.55, -.35, .1, .42], [-.6, -.25, 0, .45]])
    p = np.empty((0, 3))
    while len(p) < n:
        q = rng.uniform(-1.15, 1.15, (n * 4, 3))
        d = np.min(np.linalg.norm(q[:, None] - lobes[:, :3], axis=2) / lobes[:, 3], axis=1) + .10 * smooth(q, .5, seed + 9)
        hole = np.linalg.norm((q - np.array([-.18, -.62, .5])) * np.array([1.3, 1.0, .5]), axis=1) < .36
        p = np.vstack([p, q[(rng.random(len(q)) < 1 / (1 + np.exp((d - 1) * 48))) & ~hole]])
    p = p[:n] * np.array(half) + np.array(at)
    c = p - np.array(at)
    yaw = np.arctan2(-c[:, 2], c[:, 0] + .3) + 1.2 * smooth(p, 2.2, seed + 1) + rng.normal(0, .16, n)
    pitch = .45 * smooth(p, 1.8, seed + 2) + rng.normal(0, .10, n)
    roll = .30 * smooth(p, 1.1, seed + 3) + rng.normal(0, .07, n)
    return p, axes(yaw, pitch, roll), length * rng.uniform(.90, 1.10, n), dict(yaw=yaw, pitch=pitch, roll=roll, phase=rng.random(n), bend=.35 * smooth(p, 1.0, seed + 4),
                                                                              amp=rng.uniform(.45, .8, n), seed=rng.random(n))


EYE = (-1.085, -0.11, 1.998)                    # the left TV's, and its middle off that axis (panes.py: south-screen)
SHIFT = (-0.453, 0.055)


def _reference(name):
    from aquarium.tools.common import workspace
    from PIL import Image
    return Image.open(workspace() / "assets" / "open-ocean" / "references" / name).convert("RGB")


def patch(out, light=None):
    """Three hundred fish, 5 to 6 m off, in patches, and as many again twice behind them; beside the owner's picture and the Monterey photograph at a like size."""
    from PIL import Image
    rng = np.random.default_rng(5)
    n, w, h = 900, 640, 440
    eye = np.array([0., 0., 0.])
    p = np.stack([rng.uniform(-1.25, 1.25, n), rng.uniform(-.85, .85, n), -np.r_[rng.uniform(5.2, 6., 300), rng.uniform(6., 7.8, 600)]], -1)
    yaw = 1.45 + .75 * smooth(p, 1.5, 11) + rng.normal(0, .10, n)
    pitch, roll = .35 * smooth(p, 1.4, 12) + rng.normal(0, .08, n), .42 * smooth(p, .9, 13) + rng.normal(0, .07, n)
    pic = picture(p, axes(yaw, pitch, roll), .18 * rng.uniform(.9, 1.1, n), eye, (w, h), tan_half=.185, bend=.3 * smooth(p, 1, 14), light=light)
    own = _reference("owner-bait-ball.png")
    sheet = Image.new("RGB", (w * 3, h))
    sheet.paste(Image.fromarray(srgb(pic)), (0, 0))
    sheet.paste(own.crop((265, 120, 265 + 218, 270)).resize((w, h), Image.LANCZOS), (w, 0))
    m = _reference("photos/019.jpg")
    sheet.paste(m.crop((500, 110, 500 + 320, 330)).resize((w, h), Image.LANCZOS), (w * 2, 0))
    sheet.save(out)
    print(out, "brightness of ours: middle %.3f, brightest 10 per cent from %.3f, darkest from %.3f" % tuple(np.percentile(pic @ [.2126, .7152, .0722], (50, 90, 10))))


def ball(out, n=10000, light=None, size=(1280, 720)):
    """The stand-in cloud through the left TV, over the owner's picture."""
    import time
    from PIL import Image
    p, ax, L, more = cloud(n)
    picture(p[:9], ax[:9], L[:9], EYE, (64, 36))                       # the compiler's own time is not the drawing's
    t = time.time()
    pic = picture(p, ax, L, EYE, size, shift=SHIFT, light=light, over=1 if size[0] > 1300 else 2, **{k: more[k] for k in ("phase", "bend", "amp", "seed")})
    print("%d fish drawn in %.1f s" % (n, time.time() - t))
    own = _reference("owner-bait-ball.png")
    own = own.resize((round(own.width * size[1] / own.height), size[1]), Image.LANCZOS)
    sheet = Image.new("RGB", (size[0] + own.width, size[1]))
    sheet.paste(Image.fromarray(srgb(pic)), (0, 0)), sheet.paste(own, (size[0], 0))
    sheet.save(out)


def numbers(light=None):
    return {**MOVE, **SKIN, **FOLLOW, **(light or Light()).tokens()}


def export():
    """The meshes (each level a file: Unreal joins them), the shader's numbers, the two TVs' cameras and the trial's 20,000 fish."""
    import hashlib
    import json
    from aquarium.service import panes, protocol
    from aquarium.tools import scene_glb as G
    from aquarium.tools.common import win
    out, rows = G.folder("open-ocean"), {}
    tail = lambda first: {"lods": [first + "Middle", first + "Far"], "screen": [1.0, SCREEN / 5.0, SCREEN / 9.0]}      # noqa: E731
    ONE, TRUE = "SM_OpenOcean_Sardine", "SM_OpenOcean_Sardine18"
    shoals = [(f"SM_OpenOcean_Shoal{k}" + part, level, TRUE_SIZE, tail(f"SM_OpenOcean_Shoal{k}") if level == "near" else {}, k)
              for k in (2, 3, 4, 5) for part, level in (("", "near"), ("Middle", "middle"), ("Far", "far"))]
    for name, level, size, more, *many in (*shoals, (TRUE, "near", TRUE_SIZE, tail(TRUE)), (TRUE + "Middle", "middle", TRUE_SIZE, {}), (TRUE + "Far", "far", TRUE_SIZE, {}),
                                    (ONE, "near", 1., tail(ONE)), (ONE + "Middle", "middle", 1., {}), (ONE + "Far", "far", 1., {}),
                                    (ONE + "Near", "near", 1., {}), (ONE + "Nanite", "near", 1., {"nanite": True})):
        m, f = mesh(level, *many), out / (name + ".glb")
        G.glb(f, name, m["points"] * size, m["faces"], G.smooth(m["points"], m["faces"]), [m["uv0"], m["uv1"]], np.ones((len(m["points"]), 4)))
        rows[name] = {"folder": "OpenOcean", "file": win(f), "stamp": hashlib.sha1(f.read_bytes()).hexdigest()[:12], "nanite": False, "size": size, **more}
    n = 20000
    p, ax, L, more = cloud(n)
    shade = overhead(p[:10000], L[:10000])
    shade = np.r_[shade, overhead(p, L)[10000:]]
    d = np.zeros((n, 13), "<f4")
    d[:, :3], d[:, 3:7] = protocol.unreal_pos(p), protocol.unreal_quat(more["yaw"], more["pitch"], more["roll"])
    for i, q in enumerate((L, more["phase"], more["amp"], more["bend"], more["seed"], shade)):
        d[:, 7 + i] = q
    (out / "open-ocean-fish.bin").write_bytes(d.tobytes())
    cameras = {}
    for s, w in panes.panes(scale=1.0).items():
        eye, near = w["eye"], float(w["eye"][2] - w["mid"][2])
        off = w["mid"] - eye
        cameras[s] = {"loc": [float(x) for x in protocol.unreal_pos(eye)], "rot": [0, 0, 0], "sensor": [w["width"] * 10, w["height"] * 10],
                      "shift": [float(off[0] / w["width"] * 2), float(off[1] / w["height"] * 2)], "focal": near * 10, "near": near * 100}
    (out / "open-ocean-fish.json").write_text(json.dumps({"meshes": rows, "numbers": numbers(), "drawn": DRAWN, "cameras": cameras, "school": {"count": n, "wide": 13}}, indent=1))
    print("the trial's fish: shade from %.2f to %.2f, middle %.2f; cameras %s" % (shade.min(), shade.max(), np.median(shade), sorted(cameras)))


def check() -> bool:
    """The shaders' own text, compiled as C++, beside moved() and skin(): millimetres on a fish of 18 cm, and brightness."""
    from aquarium.tools.shader_run import compiled, text
    rng, good = np.random.default_rng(2), True
    P = mesh("near")["points"]
    f = compiled(text("open_ocean_fish_move", **MOVE), {"LP": 3, "S": 1, "Phase": 1, "Amp": 1, "Bend": 1}, {"Turn": 1})
    worst, furthest = 0, 0
    for _ in range(40):
        ph, amp, bend = rng.random(), rng.random(), rng.uniform(-1, 1)
        got = f(LP=to_unreal(P) * 100, S=np.clip(P[:, 2] + PIVOT, 0, 1), Phase=ph, Amp=amp, Bend=bend)
        now, turn = moved(P, [ph], [amp], [bend])
        off = to_unreal(now[0] - P) * 100
        worst = max(worst, np.abs(got["return"] - off).max() * 1.8, np.abs(got["Turn"][:, 0] - turn[0]).max())
        furthest = max(furthest, np.linalg.norm(off, axis=1).max())
    print("move: the shader and moved() differ by %.4f mm at most on a fish of 18 cm; a point goes %.1f cm on the metre mesh, %.1f on a fish of 20 cm" % (worst, furthest, furthest * .2))
    good &= worst < .02
    n, w = 60, rng.uniform
    sd, bd, tm, sz = rng.random(n), w(-1, 1, n), 37.0, np.full(n, .18)
    pp, axx = np.zeros((n, 3)), axes(w(-3, 3, n), w(-.6, .6, n), w(-.6, .6, n))
    g = compiled(text("open_ocean_fish_follow", **MOVE, **FOLLOW), {"D": 3, "Turn": 1, "LP": 3, "S": 1, "Copy": 1, "Seed": 1, "Bend": 1, "Time": 1, "K": 3, "Shade": 1}, {"Turned": 1, "Apart": 3})
    one, worst = mesh("near", 3), 0
    few = rng.random(n) * .2
    want, U = followers(pp, axx, sz, sd, bd, tm, 3, alone=few), to_unreal(one["points"]) * 18
    for i in range(n):
        got = g(D=(0., 0., 0.), Turn=0., LP=U, S=one["uv0"][:, 0], Copy=one["uv1"][:, 1], Seed=sd[i], Bend=bd[i], Time=tm, K=(0., 0., 0.), Shade=few[i])
        here = got["return"] + U
        there = here[:, :1] * to_unreal(axx[i, 0]) + here[:, 1:2] * to_unreal(axx[i, 1]) + here[:, 2:] * to_unreal(axx[i, 2]) + got["Apart"]
        for k in range(3):
            j, part = i + k * n, slice(k * len(U) // 3, (k + 1) * len(U) // 3)
            u = one["points"][part] * want["size"][j] * 100
            his = want["p"][j] * 100 - u[:, 2:] * want["ax"][j, 0] + u[:, :1] * want["ax"][j, 1] + u[:, 1:2] * want["ax"][j, 2]
            worst = max(worst, np.abs(there[part] - to_unreal(his)).max() * 10)
    print("follow: the shader and followers() differ by %.3f mm at most" % worst)
    good &= worst < .5
    n, L = 4000, Light()
    unit = lambda q: q / np.linalg.norm(q, axis=1, keepdims=True)      # noqa: E731
    V, up = unit(rng.normal(size=(n, 3))), unit(rng.normal(size=(n, 3)))
    side = unit(np.cross(up, rng.normal(size=(n, 3))))
    sk = np.c_[rng.random((n, 3)), rng.random(n) < .2].astype(float)
    path, seed, shade = rng.uniform(0, 12, n), rng.random(n), rng.random(n)
    f = compiled(still(text("open_ocean_light", "open_ocean_fish_skin", **SKIN, **L.tokens())), {"V": 3, "Path": 1, "Up": 3, "Side": 3, "Skin": 4, "Seed": 1, "Shade": 1}, {})
    got = f(V=V, Path=path, Up=up, Side=side, Skin=sk, Seed=seed, Shade=shade)["return"]
    off = np.abs(got - skin(V, path, up, side, sk, seed, shade, L))
    print("skin: the shader and skin() differ by %.5f at most, of a white card's 1" % off.max())
    return bool(good & (off.max() < .002))


TRUE_SIZE = 0.18                                # m: the mesh to use. The engine offers a school only the levels that a fish of scale 1 would need: a metre mesh made small is never simplified
SCREEN = .387                                   # a fish of 18 cm at one metre, as the engine measures a screen size (its sphere against the window's height)


def main(argv=None):
    a = sys.argv[1:] if argv is None else argv
    what = a[0] if a else "check"
    {"patch": lambda: patch(*a[1:2]), "ball": lambda: ball(a[1], light=Sea(a[2]) if a[2:] else None), "check": check, "export": export}[what]()


if __name__ == "__main__":
    main()
