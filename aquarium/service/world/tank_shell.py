"""The tank shell's settings and its water, for worlds, films and the Unreal export alike (aquarium/handover/tank-shell.md, "For the views").

    from aquarium.service.world import tank_shell as TS
    shell = TS.Shell.outside(1.56, 0.72, 0.574)          # the brief tank; TS.terrarium() is the variant with air above the water
    panes = TS.panes()                                   # both TVs at life size with the room's own eye
    origin = TS.place(shell, panes["south-screen"])      # the shell's origin in the world's frame
    lo, hi = TS.room_for_animals(shell)                  # the box a world keeps its animals in (shell frame)
    rip = TS.Ripple(shell)                               # the one small ripple field of this enclosure
    rip.height(x, z, t); rip.slope(x, z, t)              # numpy arrays in, arrays out

**The shell's frame** (metres, life size): the origin is the middle of the inside of the front glass, on the tank's inside floor. x to the viewer's
right, y up, z towards the viewer; the inside is x -width/2 .. width/2, y 0 .. height, z -depth .. 0. Water stands from the floor to ``water``.

**What is drawn is not where things are.** Seen through the front glass, everything under the waterline looks nearer the glass by 1 / K
(K = 1.36: research_notes/Aquarium views/gaps-and-answers.md, section 2). The eye stays the room's real eye, because air is in the picture too.
A world works in true places; the picture squashes (``squash``), the shell's own parts in its export and a view's things in their materials.

**The ripple field** is a handful of capillary-gravity waves (2 pi / k of 5 to 16 cm, each at the frequency water gives it) that run from the
filter's return across the tank and come back off the glass, plus the rings of drops where the settings name a dripper. The mirror under the
surface, the bright line at the glass and the lamp's net on the sand all read this one field: the same table is compiled into the shaders.

Nothing here imports Unreal, a tracer or a scene. numpy only.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

N_WATER = 1.333
K = 1.36                                # the depth squash under the waterline
G, SURFACE_TENSION = 9.81, 7.2e-5       # m/s2; water's surface tension over its density, m3/s2
SCREENS = ("south-screen", "north-screen")              # the left TV, the right TV


@dataclass(frozen=True)
class Lamp:
    kind: str = "bar"                   # bar: on brackets across the rim. pendant: hung on wires. hood: hidden in a closed lid. dome: a reptile lamp hung inside
    x: float = 0.0                      # its middle, from the tank's middle
    z: float | None = None              # behind the inside of the front glass (a negative number); None: half way back
    above: float = 0.12                 # its underside above the water
    length: float | None = None         # along the tank; None: 0.8 of the inside width
    width: float = 0.12
    colour: tuple = (1.0, 1.0, 1.0)
    power: float = 1.0
    source: tuple | None = None         # the size of what glows, along the tank and across it (m): it decides the shimmer. None: by kind


@dataclass(frozen=True)
class Shell:
    """What a view gives the shell. Lengths in metres."""
    width: float = 1.536                # the inside, side to side
    height: float = 0.708               # the inside, floor to the top of the glass
    depth: float = 0.55                 # the inside, front to back
    glass: float = 0.012                # thickness of every pane
    rim: str = "none"                   # none: rimless, the glass's own edge. trim: a black frame top and bottom. brace: glass strips inside the top
    rim_top: float = 0.035
    rim_bottom: float = 0.030
    water: float = 0.683                # the level above the inside floor
    ruffle: float = 0.035               # the surface's slope (root mean square, radians): 0 is a perfect mirror
    stain: float = 0.008                # the mineral band on the glass above the waterline
    meniscus: float = 0.003             # the bright line where the water climbs the glass
    lamps: tuple = (Lamp(),)
    back: str = "painted"               # glass (the room's wall shows through) | black | painted | lit | mirror
    ends: tuple = ("glass", "glass")    # left, right: glass is a mirror from inside, as in a real tank; or black | painted | lit | mirror
    paint: tuple = (0.17, 0.21, 0.26)   # of a painted wall
    substrate: tuple = (0.04, 0.09)     # its depth at the front glass and at the back; (0, 0) is a bare floor
    sill: float = 0.04                  # the stand's top above the bottom edge of the TV's pane
    set_back: float = 0.03              # the front glass behind the TV's plane
    offset: float = 0.0                 # the tank's middle to the right of the pane's middle
    wall_gap: float = 0.08              # from the back glass to the room's wall
    wall: float = 0.60                  # how light the room's wall is, 0 to 1
    room: float = 0.035                 # the room's own light on everything, beside the lamp's
    mist: tuple | None = None           # the terrarium: a pipe under the ceiling with a nozzle at (x, z)
    # the water, as each view sets it (Run 2)
    loss: tuple = (0.30, 0.10, 0.16)    # what a metre of this water takes of red, green, blue (clear tap water in a tank: a faint green)
    veil: tuple = (0.05, 0.09, 0.08)    # the colour the lost light is replaced by: the water's own, lit
    flow: float = -1.0                  # which end the filter's return is at: -1 the left, 1 the right. The ripples run away from it
    drip: float = 0.0                   # seconds between drops from the mist nozzle onto the water (0: none). A dripper's own rate, not a schedule

    @classmethod
    def outside(cls, width: float, height: float, depth: float, glass: float = 0.012, **kw) -> "Shell":
        """A tank given by its outside, as a shop lists it. The water stands 25 mm under the top unless said."""
        kw.setdefault("water", height - glass - 0.025)
        return cls(width=width - 2 * glass, height=height - glass, depth=depth - 2 * glass, glass=glass, **kw)


def terrarium(**kw) -> Shell:
    """The terrarium's variant: an enclosure bigger than the pane, plain walls, a pool over the bottom third, air above it, lamp rims and a mist
    nozzle that drips. From the room's own eye the pool is a strip 2 cm high; the terrarium's builder raised the eye by 0.20 m
    (``panes(rise=0.20)``; aquarium/handover/terrarium.md), which makes it a surface. Standing it lower (sill -0.30, height 1.50) does the same."""
    base = dict(width=2.0, height=1.30, depth=0.80, glass=0.015, rim="none", water=0.36, ruffle=0.012, ends=("painted", "painted"), back="painted",
                substrate=(0.03, 0.30), sill=-0.06, set_back=0.0, wall_gap=0.3, lamps=(Lamp(kind="dome", x=0.35, z=-0.35, above=0.62, power=0.9),
                                                                                      Lamp(kind="dome", x=-0.45, z=-0.5, above=0.70, power=0.5)),
                mist=(-0.1, -0.25), drip=2.3, paint=(0.30, 0.27, 0.22), loss=(0.45, 0.22, 0.40), veil=(0.07, 0.085, 0.05))
    base.update(kw)
    return Shell(**base)


def source(lamp: Lamp, s: Shell) -> tuple[float, float]:
    """The size of what glows in a lamp, along the tank and across it. A long bar or a tube blurs the net of light along its length and keeps
    lines across it; a small source keeps both (research_notes/Aquarium views/engine-and-tank-optics.md, A3)."""
    if lamp.source is not None:
        return tuple(float(v) for v in lamp.source)
    L = lamp.length if lamp.length is not None else 0.8 * s.width
    return {"bar": (L, 0.03), "pendant": (L, 0.06), "hood": (0.9 * s.width, 0.026), "dome": (0.06, 0.06)}[lamp.kind]


def lamp_at(lamp: Lamp, s: Shell) -> np.ndarray:
    """The middle of a lamp's underside in the shell's frame."""
    y = s.height + 0.02 if lamp.kind == "hood" else s.water + lamp.above
    return np.array([lamp.x, y, -s.depth / 2 if lamp.z is None else lamp.z])


def eye() -> tuple[float, float]:
    """(metres back from the glass, metres below the pane's middle): the room's own viewpoint, read from the room, never typed. A scene's record
    names this as ``eye: aquarium.service.world.tank_shell:eye``."""
    from aquarium.service import views
    w = views.windows(scale=1.0, strength=1.0)
    s = next((k for k in SCREENS if k in w), next(iter(w)))
    e, ll, ul = (np.array(w[s][k], float) for k in ("eye", "ll", "ul"))
    return float(e[2] - ll[2]), float((ll[1] + ul[1]) / 2 - e[1])


def panes(strength: float = 0.5, rise: float = 0.0) -> dict[str, dict]:
    """Every screen's window at life size (aquarium/service/panes.py), with the room's eye distance and height. ``strength``: how far the eye
    stands from the TV's own middle towards the room's viewpoint, sideways (0.5 is the service's; 0 is straight in front of each TV).
    ``rise``: a view's own eye this much higher than the room's (the terrarium's 0.20)."""
    from aquarium.service import panes as P
    back, drop = eye()
    return P.panes(scale=1.0, eye_back=back, eye_drop=drop - rise, strength=strength)


def place(s: Shell, pane: dict) -> np.ndarray:
    """Where the shell's origin stands in the world's frame, behind this pane."""
    ll, lr = np.asarray(pane["ll"], float), np.asarray(pane["lr"], float)
    return np.array([(ll[0] + lr[0]) / 2 + s.offset, ll[1] + s.sill + s.glass, ll[2] - (s.set_back + s.glass)])


def bed(s: Shell, z):
    """The top of the shell's plain bed of substrate at depth z (shell frame)."""
    return s.substrate[0] + (s.substrate[1] - s.substrate[0]) * np.clip(-np.asarray(z, float) / s.depth, 0, 1)


def room_for_animals(s: Shell, margin: float = 0.02) -> tuple[np.ndarray, np.ndarray]:
    """The box a world keeps its swimmers in, shell frame: off the glass, under the water, above the floor (the bed's slope is ``bed``)."""
    return (np.array([-s.width / 2 + margin, min(s.substrate), -s.depth + margin]),
            np.array([s.width / 2 - margin, s.water - margin, -margin]))


def seam(s: Shell) -> tuple[float, float]:
    """The silicone bead in each inside corner: (its width, how light it is). A rimless tank is glued with clear silicone, a pale line that
    is hardly there; a framed or braced one with black."""
    return (0.004, 0.30) if s.rim == "none" else (0.006, 0.03)


EDGE = (0.55, 0.85, 0.74)               # light that has run a long way inside float glass: the green of a pane looked at along its length
EDGE_GAIN, EDGE_FLOOR = 0.126, 0.05     # so the cut top edge of the brief tank reads 0.85 right under its bar; and what a pane carries far from any lamp
STAND = 0.16                            # how light the cabinet is that the tank stands on: dark, as the film's
SPILL = 0.25                            # the lit tank seen through its front glass, as a lit wall, for a lamp of power 1


def edge_light(s: Shell, p):
    """How bright a cut edge of the glass is at p (shell frame), times ``EDGE`` and the lamps' level. The front pane itself is all but
    invisible; its glass shows where it is looked through lengthwise (the top rim, the corners where an end pane's edge stands behind the
    front pane) and there it carries the lamps' light: bright under a lamp, fading along the rim and down the corners, almost gone at the
    foot (the keeper's note 1; the film at 3:18, 4:28 and 6:32). Each lamp is its row of five points, as the shaders have it."""
    p = np.asarray(p, float)
    e = np.zeros(p.shape[:-1])
    for lamp in s.lamps:
        at = lamp_at(lamp, s)
        half = 0.0 if lamp.kind == "dome" else (lamp.length if lamp.length is not None else 0.8 * s.width) / 2
        for i in range(5):
            q = at + np.array([half * (0.4 * i - 0.8), 0.0, 0.0])
            e = e + lamp.power / 5 / np.maximum(((p - q) ** 2).sum(-1), 0.02)
    return np.minimum(EDGE_FLOOR * min(sum(lamp.power for lamp in s.lamps), 1.5) + EDGE_GAIN * e, 1.2)


def floor_edge(s: Shell) -> float:
    """How much of that the floor pane's front edge shows: it lies under the bed, and only what gets through the bed at the front glass
    reaches it. Bare glass shows it whole (the film at 4:48, over thin white sand: a clear line); 4 cm of sand all but hides it."""
    return float(np.exp(-s.substrate[0] / 0.03))


def spill(s: Shell, p, n):
    """The lit tank's light, out of its front glass, on a dry point in front of it that faces up: the stand's top, which is what shows that
    the tank stands on something. The lit glass as a lit wall, seen from its foot (the share of the sky a wall takes for a floor at its
    foot). The lamp's own light does not reach there: seen from inside the water the front glass is a mirror for light that steep."""
    p, n = np.asarray(p, float), np.asarray(n, float)
    dz = np.maximum(p[..., 2] - s.glass, 0.001)
    a, b = np.maximum(-p[..., 1], 0.0), s.water - p[..., 1]
    f = 0.5 * (dz / np.sqrt(dz * dz + a * a) - dz / np.sqrt(dz * dz + b * b))
    side = np.clip(0.5 + 0.5 * (s.width / 2 - np.abs(p[..., 0])) / (dz + 0.02), 0, 1)
    on = (p[..., 2] > 0) & (n[..., 1] > 0.5) & (b > 0)
    return np.where(on, SPILL * f * side * sum(lamp.power for lamp in s.lamps), 0.0)


def squash(p, s: Shell):
    """Where a point of the shell's frame is drawn: under the waterline and inside the tank, nearer the front glass by 1 / K."""
    p = np.array(p, float)
    wet = (p[..., 1] < s.water) & (p[..., 2] < 0) & (p[..., 2] > -s.depth - s.glass - 1e-9) & (np.abs(p[..., 0]) < s.width / 2 + s.glass + 1e-9)
    p[..., 2] = np.where(wet, p[..., 2] / K, p[..., 2])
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
# its ``ruffle`` and turns it by its ``flow``. Eight waves run away from the return; each comes back once off the far end and once off the
# front or back glass, weaker.
def _table(n: int = 8, seed: int = 20261224) -> np.ndarray:
    rng = np.random.default_rng(seed)
    rows = []
    lam = np.exp(np.linspace(np.log(0.050), np.log(0.16), n)) * rng.uniform(0.94, 1.06, n)
    for i, L in enumerate(lam):
        k = 2 * np.pi / L
        th = np.radians(rng.uniform(-62, 62))
        kx, kz, ph = k * np.cos(th), k * np.sin(th), rng.uniform(0, 2 * np.pi)
        slope = (L / 0.09) ** 0.35                                  # the longer waves lean a little more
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


class Ripple:
    """One enclosure's surface: ``height`` (m), ``slope`` (its two slopes) and ``bend`` (its three second slopes) at x, z of the shell's frame and time t."""

    def __init__(self, s: Shell):
        self.s = s
        w = WAVES.copy()
        w[:, 0] *= -s.flow                                           # the table runs from the left end (flow -1) towards +x
        w[:, 2] *= s.ruffle
        self.w = w
        self.nozzle = None if not (s.mist and s.drip > 0) else (float(s.mist[0]), float(s.mist[1]))
        self.drop_height = 0.0016                                    # m: a drop's first ring, a hand from where it fell

    # the plain waves ------------------------------------------------
    def _phase(self, x, z, t):
        x, z = np.asarray(x, float)[..., None], np.asarray(z, float)[..., None]
        return self.w[:, 0] * x + self.w[:, 1] * z - self.w[:, 3] * t + self.w[:, 4]

    def waves_slope(self, x, z, t, fade=None):
        """The waves' two slopes; ``fade`` (one number a wave, 0..1): how much of each wave is left, for a lamp that blurs them."""
        a = self.w[:, 2] if fade is None else self.w[:, 2] * fade
        s = -np.sin(self._phase(x, z, t)) * a
        return (s * self.w[:, 0]).sum(-1), (s * self.w[:, 1]).sum(-1)

    def waves_bend(self, x, z, t, fade=None):
        a = self.w[:, 2] if fade is None else self.w[:, 2] * fade
        c = -np.cos(self._phase(x, z, t)) * a
        return (c * self.w[:, 0] ** 2).sum(-1), (c * self.w[:, 0] * self.w[:, 1]).sum(-1), (c * self.w[:, 1] ** 2).sum(-1)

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
        amp = self.drop_height * math.exp(-age / RING_LIFE) * min(age / 0.08, 1.0) * np.sqrt(0.10 / (r + 0.10))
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
        h = (np.cos(self._phase(x, z, t)) * self.w[:, 2]).sum(-1)
        return h + self._drops(x, z, t)[0] if self.nozzle else h

    def slope(self, x, z, t):
        sx, sz = self.waves_slope(x, z, t)
        if self.nozzle:
            _, dx, dz = self._drops(x, z, t)
            sx, sz = sx + dx, sz + dz
        return sx, sz

    def bend(self, x, z, t, fade=None, e: float = 0.004):
        """The second slopes (xx, xz, zz). The drops' share is taken by small steps."""
        hxx, hxz, hzz = self.waves_bend(x, z, t, fade)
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
        sx, sz = source(lamp, self.s)
        d = np.asarray(depth, float)[..., None] / (N_WATER * max(float(lamp_at(lamp, self.s)[1]) - self.s.water, 0.03))
        return np.exp(-((self.w[:, 0] * sx * d) ** 2 + (self.w[:, 1] * sz * d) ** 2) / 24.0)

    def caustic(self, lamp: Lamp, x, y, z, t):
        """The lamp's light on a point under water, as a share of what a still surface would give it (mean about 1). The light that lands at a
        point came through the surface at q; where the surface leans, the light lands aside, uphill, by ``lean`` times the slope
        (p = q + lean * slope), and how thick it lands is one over how much that map stretches."""
        s = self.s
        x, y, z = (np.asarray(v, float) for v in (x, y, z))
        depth = np.maximum(s.water - y, 0.0)
        at = lamp_at(lamp, s)
        up = N_WATER * max(at[1] - s.water, 0.03)                    # the lamp as it stands seen from under water
        share = depth / (depth + up)
        qx, qz = x + (at[0] - x) * share, z + (at[2] - z) * share    # where the straight ray came through
        lean = depth * (1 - 1 / N_WATER) * (1 - share)
        f = self.fade(lamp, depth)
        gx, gz = self.waves_slope(qx, qz, t, f)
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


def with_(s: Shell, **kw) -> Shell:
    return replace(s, **kw)
