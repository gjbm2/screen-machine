"""The inside of a tank whose front glass is the TV: its settings and its water, for worlds, films and the Unreal export alike
(aquarium/handover/tank-shell.md, "For the views").

    from aquarium.service.world import tank_shell as TS
    panes = TS.panes()                                   # every TV's pane, seen by somebody standing in front of it
    s = TS.fit(TS.Shell(depth=0.60), panes["south-screen"])      # the front glass is that pane, corner to corner; TS.terrarium() has air above its water
    origin = TS.place(panes["south-screen"])             # the shell's origin in the world's frame
    lo, hi = TS.room_for_animals(s)                      # the box a world keeps its animals in (shell frame)
    rip = TS.Ripple(s)                                   # the one small ripple field of this enclosure
    rip.height(x, z, t); rip.slope(x, z, t)              # numpy arrays in, arrays out

**The screen is the front glass** (owner, 24 Dec 2026). The front pane and the TV's picture are one rectangle in one plane; the shell is what is
behind it: two end walls that start at the picture's edges, the back wall, the bed, the water's surface from below along the top, the lamps' light.
Nothing in front of or around the glass exists here, and a lamp is only its light.

**The shell's frame** (metres, life size): the origin is the middle of the picture's bottom edge, on the inside of the glass. x to the viewer's right,
y up, z towards the viewer; the inside is x -width/2 .. width/2, y 0 .. height, z -depth .. 0. The water's level is ``s.level``: a tank's is the
picture's top edge (the line where the water meets the glass dips into the picture as it moves); a terrarium's is lower.

**What is drawn is not where things are.** Seen through the front glass, everything under the water looks nearer the glass by 1 / K
(K = 1.36: research_notes/Aquarium views/gaps-and-answers.md, section 2). A world works in true places; the picture squashes (``squash``),
the shell's own parts in its export and a view's things in their materials.

**The ripple field** is a handful of capillary-gravity waves (4 to 30 cm long, each at the frequency water gives it) that run from the filter's
return across the tank and come back off the glass, livelier near the return, plus the rings of drops where the settings name a dripper. The
mirror under the surface, the line at the glass and the lamp's net on the bed all read this one field: the same table is compiled into the shaders.

Nothing here imports Unreal, a tracer or a scene. numpy only.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

SCENE = Path(__file__).resolve().parents[2] / "scene" / "tank-shell.json"
N_WATER = 1.333
K = 1.36                                # the depth squash under the water
G, SURFACE_TENSION = 9.81, 7.2e-5       # m/s2; water's surface tension over its density, m3/s2
SCREENS = ("south-screen", "north-screen")              # the left TV, the right TV
TOP = 0.0005                            # a full tank's level under the picture's top edge, in the world
OVER = 0.0045                           # a full tank's water as DRAWN stands this much over that: 4 mm over the picture's top edge, as a real one stands behind its rim.
                                        # At 0.5 mm under it the engine's jitter looked into the air above in some frames, a black row along the top that came and went
                                        # (25 Dec). Only the drawing moves (`Shell.drawn`, tank_shell_export.py): no view's world changes
DIP = 0.012                             # how far a full tank's ripples may stand over or under their level where the surface is seen from below
END_TINT = (0.84, 0.94, 0.91)           # what an end pane's mirror gives back: the light goes through the pane, off its outer face and through it again, aslant


@dataclass(frozen=True)
class Lamp:
    """A light above the picture's top edge. It is never seen: only what it does to the water, the bed and the walls."""
    x: float = 0.0                      # its middle, from the tank's middle
    z: float | None = None              # behind the front glass (a negative number); None: half way back
    above: float = 0.20                 # above the water
    length: float | None = None         # what glows, along the tank; None: 0.8 of the width (a bar). A long lamp makes no net of light, a small one does
    width: float = 0.03                 # what glows, front to back
    cone: float = 80.0                  # half the angle of its beam in the air, degrees: a spot's 30 to 45 makes pools and shafts, 80 is an open bar of LEDs, 60 a bar deep in its reflector
    colour: tuple = (1.0, 1.0, 1.0)
    power: float = 3.2                  # a white card a metre under it in the air reads 0.3 for power 1


@dataclass(frozen=True)
class Shell:
    """What a view gives the shell. Lengths in metres. ``width`` and ``height`` are the TV's pane's own (``fit``), never a choice."""
    width: float = 1.65
    height: float = 0.928125
    depth: float = 0.60
    water: float | None = None          # the level above the picture's bottom edge; None: full, to the picture's top edge
    up: float = 0.45                    # an enclosure with air in it: how far its walls go on above the picture's top edge
    ruffle: float = 0.045               # the surface's slope (root mean square, radians): 0 is a perfect mirror
    lively: float = 0.45                # how much of that more at the filter's end, and less at the other
    meniscus: float = 0.003             # the line where the water climbs the glass
    stain: float = 0.0                  # the mineral band on the glass above the waterline, where there is air above it
    lamps: tuple = (Lamp(),)
    back: str = "painted"               # painted | black | lit (a lit panel) | none (the view draws its own)
    ends: tuple = ("glass", "glass")    # left, right: glass (from in front an end pane is a full mirror), painted, black or none
    paint: tuple = (0.17, 0.21, 0.26)   # of a painted wall
    seam: tuple = (0.007, 0.34)         # the silicone in the two back corners: its width, how light it is (0.03: black silicone)
    sand: tuple = (0.42, 0.385, 0.325)  # the plain bed's colour
    substrate: tuple = (0.014, 0.070)   # the bed's depth at the front glass and at the back; (0, 0) is a bare floor
    mist: tuple | None = None           # a dripper over the water at (x, z)
    drip: float = 0.0                   # seconds between its drops (0: none). A dripper's own rate, not a schedule
    loss: tuple = (0.30, 0.10, 0.16)    # what a metre of this water takes of red, green, blue (clear tap water in a tank: a faint green)
    veil: tuple = (0.05, 0.06, 0.06)    # the light a metre of it throws towards the eye where the lamps' light on a white card reads 1: haze, and the shafts under spots
    flow: float = -1.0                  # which end the filter's return is at: -1 the left, 1 the right. The ripples run away from it
    steps: int = 56                     # how many steps the mirrors follow a thrown-back line through the picture: the mirror's cost. 56 for glass ends; with painted ends
                                        # and stones close under the surface fewer will do (aquarium/handover/wip/tank-shell/engine.md, "The mirror's steps")
    pebbles: float = 0.30               # the share of the bed's 11 mm cells that hold a pebble of 4 to 10 mm among its grains (gravel, as in B11); 0: an even fine bed (sand, soil)
    patina: float = 0.5                 # how far a painted or black wall shows its weeks in water: soft mottling, algae dots where the light falls, mulm along the bed. 0: pristine
    heaps: float = 1.0                  # how high the bed's top lies in heaps over the plane `bed` (1: up to HEAP, 2.6 cm; 0: a flat bed). Only ever over it: a thing set on the plane sits in the gravel

    @property
    def level(self) -> float:
        return self.height - TOP if self.water is None else self.water

    @property
    def drawn(self) -> float:
        """The water's level as Unreal draws it: a full tank's OVER higher than its world's (TOP, OVER)."""
        return self.level if self.water is not None else self.level + OVER

    @property
    def air(self) -> bool:
        """Whether there is air in the picture above the water."""
        return self.water is not None

    @property
    def wall_top(self) -> float:
        return self.height + self.up if self.air else self.level


def terrarium(**kw) -> Shell:
    """The terrarium's variant: the same box with its water a third of the way up, painted walls that go on up out of the picture, lamps above
    it and a dripper. From a standing eye the pool is seen from above at a very low angle: a strip about 3 cm high in the picture."""
    base = dict(depth=0.80, water=0.30, ruffle=0.012, stain=0.008, ends=("painted", "painted"), back="painted", paint=(0.17, 0.165, 0.13), sand=(0.17, 0.145, 0.105), substrate=(0.02, 0.05),
                lamps=(Lamp(x=0.35, z=-0.35, above=0.95, length=0.06, width=0.06, cone=70, power=3.4), Lamp(x=-0.45, z=-0.45, above=0.95, length=0.06, width=0.06, cone=70, power=2.6)),
                mist=(-0.1, -0.25), drip=2.3, loss=(0.60, 0.26, 0.55), veil=(0.05, 0.075, 0.04))
    base.update(kw)
    return Shell(**base)


def read(d: dict, make=Shell) -> Shell:
    """A shell from a scene file's plain numbers."""
    d = {k: tuple(v) if isinstance(v, list) else v for k, v in d.items()}
    if "lamps" in d:
        d["lamps"] = tuple(Lamp(**{k: tuple(v) if isinstance(v, list) else v for k, v in lamp.items()}) for lamp in d["lamps"])
    return make(**d)


def with_(s: Shell, **kw) -> Shell:
    return replace(s, **kw)


# ---------------------------------------------------------------- where it stands, and who looks

def eye() -> dict:
    """scale, eye_back, eye_drop, strength: how every tank view is seen (aquarium/scene/tank-shell.json, the one place it is written)."""
    return dict(json.loads(SCENE.read_text())["eye"])


def panes() -> dict[str, dict]:
    """Every screen's pane at life size, seen by somebody standing in front of it (aquarium/service/panes.py)."""
    from aquarium.service import panes as P
    return P.panes(**eye())


def fit(s: Shell, pane: dict) -> Shell:
    """The shell with this pane for its front glass, corner to corner."""
    return replace(s, width=float(pane["width"]), height=float(pane["height"]))


def place(pane: dict) -> np.ndarray:
    """Where the shell's origin stands in the world's frame: the middle of the pane's bottom edge. (The walls run straight back from the
    glass, so the pane has to face along the world's z, as every TV of this room does.)"""
    ll, lr = np.asarray(pane["ll"], float), np.asarray(pane["lr"], float)
    if abs(ll[2] - lr[2]) > 1e-6:
        raise ValueError("the tank shell needs a pane that faces along the world's z")
    return (ll + lr) / 2


def lamp_at(lamp: Lamp, s: Shell) -> np.ndarray:
    """A lamp's place in the shell's frame."""
    return np.array([lamp.x, s.level + lamp.above, -s.depth / 2 if lamp.z is None else lamp.z])


def glows(lamp: Lamp, s: Shell) -> tuple[float, float]:
    """What glows in a lamp: along the tank, and front to back."""
    return (0.8 * s.width if lamp.length is None else lamp.length), lamp.width


def flux(s: Shell) -> tuple[float, float]:
    """How much light the lamps put into the air above, and how much of it falls on the water, in open bars of power 1: what is thrown about with
    no direction goes by these. A spot lights a card as brightly as a bar of its power, but only in its cone; a high lamp's beam mostly misses."""
    air = water = 0.0
    for lamp in s.lamps:
        f = lamp.power * min((1 - math.cos(math.radians(lamp.cone))) / (1 - math.cos(math.radians(80.0))), 1.0)
        r = max(lamp.above, 0.03) * math.tan(math.radians(min(lamp.cone, 80.0)))
        air += f
        water += f * min(s.width * s.depth / (math.pi * r * r + 2 * r * glows(lamp, s)[0]), 1.0)
    return air, water


def bed(s: Shell, z):
    """The top of the shell's plain bed of substrate at depth z (shell frame)."""
    return s.substrate[0] + (s.substrate[1] - s.substrate[0]) * np.clip(-np.asarray(z, float) / s.depth, 0, 1)


# The bed's top in low heaps, as gravel that fish dig and water stirs lies (the film's; 25 Dec, run 6): over the plane `bed`, never under it, so that a thing a view stands
# on the plane sits a little in the gravel, as a real one does, and no gap shows under it. Height, length (m), its way across (radians from x towards z), phase; the same
# table is in aquarium/unreal/Shaders/tank_shell_bed.hlsl, which draws it (the slopes 0.07 each, at most about 0.27)
HEAPS = ((0.0055, 0.47, 0.94, 1.3), (0.0040, 0.33, -0.96, 4.1), (0.0022, 0.21, 1.31, 2.2), (0.0011, 0.12, -0.26, 5.0))
HEAP = 2.0 * sum(h[0] for h in HEAPS)                               # the highest a heap can stand over the plane, m


def heap(s: Shell, x, z):
    """How far the bed's top stands over ``bed(s, z)`` at (x, z), shell frame, true places: 0 .. HEAP * s.heaps. A thing that rests on the bed
    or digs in it may read ``bed(s, z) + heap(s, x, z)``; one set on the plane is in the gravel by this much."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    out = np.zeros(np.broadcast(x, z).shape)
    for a, length, way, ph in HEAPS:
        k = 2.0 * math.pi / length
        out = out + a * (1.0 + np.sin(k * (math.cos(way) * x + math.sin(way) * z) + ph))
    return out * (min(max(s.heaps, 0.0), 1.0) if max(s.substrate) > 0 else 0.0)


def room_for_animals(s: Shell, margin: float = 0.02) -> tuple[np.ndarray, np.ndarray]:
    """The box a world keeps its swimmers in, shell frame: off the glass, under the water, above the floor (the bed's slope is ``bed``)."""
    return (np.array([-s.width / 2 + margin, min(s.substrate), -s.depth + margin]),
            np.array([s.width / 2 - margin, s.level - margin, -margin]))


def squash(p, s: Shell):
    """Where a point of the shell's frame is drawn: under the water and behind the glass, nearer the glass by 1 / K."""
    p = np.array(p, float)
    p[..., 2] = np.where((p[..., 1] < s.level) & (p[..., 2] < 0), p[..., 2] / K, p[..., 2])
    return p


# ---------------------------------------------------------------- the water's surface

def omega(k, depth: float):
    """A wave's angular frequency on water this deep: gravity and surface tension together."""
    k = np.asarray(k, float)
    return np.sqrt((G * k + SURFACE_TENSION * k ** 3) * np.tanh(k * depth))


def _golden(n):
    """A number 0..1 for the n-th drop, the same in single precision in a shader."""
    return np.mod(np.asarray(n, float) * 0.6180339887, 1.0)


# The waves of every tank, for a surface of slope 1 fed from its left end: (kx, kz, amplitude, omega at 0.4 m of water, phase). One table,
# made once from a fixed seed, so that the films, the worlds and the shaders (which get it as text) hold the same water. A shell scales it by
# its ``ruffle`` and turns it by its ``flow``. Eleven waves run away from the return; each comes back once off the far end and once off the
# front or back glass, weaker.
def _table(n: int = 11, seed: int = 20261224) -> np.ndarray:
    rng = np.random.default_rng(seed)
    rows = []
    lam = np.exp(np.linspace(np.log(0.04), np.log(0.30), n)) * rng.uniform(0.94, 1.06, n)      # 4 to 30 cm (2.6 to 16 until 25 Dec: small even blobs beside B1's long crests)
    for i, L in enumerate(lam):
        k = 2 * np.pi / L
        th = np.radians(rng.uniform(-62, 62))
        kx, kz, ph = k * np.cos(th), k * np.sin(th), rng.uniform(0, 2 * np.pi)
        slope = (L / 0.09) ** 0.35 if L > 0.04 else 0.75 * (L / 0.04)       # the longer waves lean a little more; the shortest die young
        w = float(omega(k, 0.4))
        rows.append((kx, kz, slope / k, w, ph))
        rows.append((-kx, kz, 0.55 * slope / k, w, rng.uniform(0, 2 * np.pi)))          # back off the far end
        th2 = -th if abs(th) > np.radians(12) else -math.copysign(np.radians(18), th)        # and off the front or the back glass
        rows.append((k * np.cos(th2), k * np.sin(th2), 0.45 * slope / k, w, rng.uniform(0, 2 * np.pi)))
    t = np.array(rows)
    kk = np.hypot(t[:, 0], t[:, 1])
    t[:, 3] = omega(kk, 0.4)                                        # each at its own wavelength's rate, the turned ones too
    t[:, 2] /= np.sqrt(((t[:, 2] * kk) ** 2).sum() / 2)             # root mean square slope 1
    return t


WAVES = _table()
RING_SPEED, RING_PHASE, RING_K, RING_LIFE, DROPS = 0.22, 0.26, 2 * math.pi / 0.032, 1.7, 4      # a drop's rings: m/s of the packet and of its crests, its crests' wavenumber, seconds, how many are followed
DROP_HEIGHT = 0.0016                                                # m: a drop's first ring, a hand from where it fell


class Ripple:
    """One enclosure's surface: ``height`` (m), ``slope`` (its two slopes) and ``bend`` (its three second slopes) at x, z of the shell's frame and time t."""

    def __init__(self, s: Shell):
        self.s = s
        w = WAVES.copy()
        w[:, 0] *= -s.flow                                           # the table runs from the left end (flow -1) towards +x
        w[:, 2] *= s.ruffle
        self.w = w
        self.tilt = s.lively * s.flow / (s.width / 2)                # the waves' height runs from 1 + lively at the return's end to 1 - lively at the other
        self.nozzle = None if not (s.mist and s.drip > 0) else (float(s.mist[0]), float(s.mist[1]))

    # the waves --------------------------------------------------------
    def _sums(self, x, z, t, fade=None):
        """height, slopes (x, z), second slopes (xx, xz, zz) of the waves alone, with the end-to-end change of their height in."""
        x, z = np.asarray(x, float), np.asarray(z, float)
        a = self.w[:, 2] if fade is None else self.w[:, 2] * fade
        kx, kz = self.w[:, 0], self.w[:, 1]
        p = kx * x[..., None] + kz * z[..., None] - self.w[:, 3] * t + self.w[:, 4]
        c, n = np.cos(p) * a, np.sin(p) * a
        h, gx, gz = c.sum(-1), -(n * kx).sum(-1), -(n * kz).sum(-1)
        e, d = 1 + self.tilt * x, self.tilt
        return (e * h, e * gx + d * h, e * gz, -e * (c * kx * kx).sum(-1) + 2 * d * gx, -e * (c * kx * kz).sum(-1) + d * gz, -e * (c * kz * kz).sum(-1))

    # the drops --------------------------------------------------------
    def drops(self, t: float) -> list[tuple[float, float, float]]:
        """(x, z, age) of the drops whose rings are still on the water at time t. The n-th falls at (n + 0.5 g(n)) times the dripper's period,
        within a centimetre of the nozzle."""
        if self.nozzle is None:
            return []
        P, out = self.s.drip, []
        n0 = math.floor(t / P)
        for n in range(n0, n0 - DROPS, -1):
            age = t - (n + 0.5 * float(_golden(n))) * P
            if age > 0:
                out.append((self.nozzle[0] + 0.02 * (float(_golden(n * 7 + 3)) - 0.5), self.nozzle[1] + 0.02 * (float(_golden(n * 13 + 5)) - 0.5), age))
        return out

    def _ring(self, r, age):
        """A drop's rings at distance r, ``age`` seconds on: (height, its slope along r). A packet of short crests that runs out at the group's
        speed, spreads as it goes and dies in a couple of seconds; the crests run through it a little faster."""
        R, w = RING_SPEED * age, 0.022 + 0.20 * RING_SPEED * age
        amp = DROP_HEIGHT * math.exp(-age / RING_LIFE) * min(age / 0.08, 1.0) * np.sqrt(0.10 / (r + 0.10))
        env = np.exp(-((r - R) / w) ** 2)
        ph = RING_K * (r - RING_PHASE * age)
        h = amp * env * np.cos(ph)
        dh = amp * env * (-RING_K * np.sin(ph) - 2 * (r - R) / w ** 2 * np.cos(ph)) - 0.5 * h / (r + 0.10)
        return h, dh

    def _drops(self, x, z, t):
        """(height, slope x, slope z) of all the rings; each also comes back off the front glass."""
        x, z = np.asarray(x, float), np.asarray(z, float)
        h, sx, sz = np.zeros(x.shape), np.zeros(x.shape), np.zeros(x.shape)
        for dx, dz, age in self.drops(float(t)):
            for zz, k in ((dz, 1.0), (-dz, 0.6)):
                ex, ez = x - dx, z - zz
                r = np.hypot(ex, ez)
                a, da = self._ring(r, age)
                rr = np.maximum(r, 1e-4)
                h, sx, sz = h + k * a, sx + k * da * ex / rr, sz + k * da * ez / rr
        return h, sx, sz

    # together ---------------------------------------------------------
    def height(self, x, z, t):
        h = self._sums(x, z, t)[0]
        return h + self._drops(x, z, t)[0] if self.nozzle else h

    def slope(self, x, z, t):
        sx, sz = self._sums(x, z, t)[1:3]
        if self.nozzle:
            _, dx, dz = self._drops(x, z, t)
            sx, sz = sx + dx, sz + dz
        return sx, sz

    def bend(self, x, z, t, fade=None, e: float = 0.004):
        """The second slopes (xx, xz, zz). The drops' share is taken by small steps."""
        hxx, hxz, hzz = self._sums(x, z, t, fade)[3:]
        if self.nozzle:
            x, z = np.asarray(x, float), np.asarray(z, float)
            ax, az = self._drops(x + e, z, t)[1:], self._drops(x - e, z, t)[1:]
            bx, bz = self._drops(x, z + e, t)[1:], self._drops(x, z - e, t)[1:]
            hxx, hzz, hxz = hxx + (ax[0] - az[0]) / (2 * e), hzz + (bx[1] - bz[1]) / (2 * e), hxz + (bx[0] - bz[0]) / (2 * e)
        return hxx, hxz, hzz

    # the lamp's net of light -----------------------------------------
    def fade(self, lamp: Lamp, depth):
        """How much of each wave a lamp's net keeps ``depth`` under the water: what glows has a size, and its net at that depth is the sharp
        one smeared by that size times depth / (1.333 times the lamp's height). ``depth`` may be an array: the answer has one more axis."""
        sx, sz = glows(lamp, self.s)
        d = np.asarray(depth, float)[..., None] / (N_WATER * max(lamp.above, 0.03))
        return np.exp(-((self.w[:, 0] * sx * d) ** 2 + (self.w[:, 1] * sz * d) ** 2) / 24.0)

    def makes_net(self, lamp: Lamp) -> bool:
        return self.s.ruffle > 0 and float(self.fade(lamp, 0.3 * self.s.level).max()) > 0.02

    def caustic(self, lamp: Lamp, x, y, z, t):
        """The lamp's light on a point under water, as a share of what a still surface would give it (mean about 1). The light that lands at a
        point came through the surface at q; where the surface leans, the light lands aside, uphill, by ``lean`` times the slope
        (p = q + lean * slope), and how thick it lands is one over how much that map stretches."""
        s = self.s
        x, y, z = (np.asarray(v, float) for v in (x, y, z))
        depth = np.maximum(s.level - y, 0.0)
        at = lamp_at(lamp, s)
        up = N_WATER * max(lamp.above, 0.03)                         # the lamp as it stands seen from under water
        share = depth / (depth + up)
        qx, qz = x + (at[0] - x) * share, z + (at[2] - z) * share    # where the straight ray came through
        lean = depth * (1 - 1 / N_WATER) * (1 - share)
        f = self.fade(lamp, depth)
        _, gx, gz = self._sums(qx, qz, t, f)[:3]
        if self.nozzle:
            _, dx, dz = self._drops(qx, qz, t)
            gx, gz = gx + dx, gz + dz
        qx, qz = qx - lean * gx, qz - lean * gz
        hxx, hxz, hzz = self.bend(qx, qz, t, f)
        det = (1 + lean * hxx) * (1 + lean * hzz) - (lean * hxz) ** 2
        return 1.0 / np.sqrt(det * det + 0.06)

    def numbers(self) -> dict:
        """What the shaders are given as text."""
        return {"waves": [[float("%.6g" % v) for v in row] for row in WAVES.tolist()],
                "ring": [RING_SPEED, RING_PHASE, RING_K, RING_LIFE], "drops": DROPS}
