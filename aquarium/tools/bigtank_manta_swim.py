"""The big tank's mantas as bodies that swim by their own wings (aquarium/service/world/swim.py: nothing sets a position or a speed).

The wings are cut into strips across the span, each a flat plate from the leading edge to the trailing edge of the DRAWN wing at that phase
(bigtank_manta.stroke: the very function the shader repeats), so each plate's heave, its twist and its lag down the span are the drawing's own.
A plate gives the water three things:
- its own mass and the water it must move with it across its face (two pieces a strip, in the core: this is what makes the body heave against
  the wings, with no rule for it);
- lift, at right angles to the way the plate goes through the water, and drag along it (here, each step, from the plate's speed at three
  quarters of its chord, put on at the MIDDLE of the chord; the core cannot take a force that is read at one place and felt at another, so
  these go in as its `push`). Attached below about 18 degrees, a stalled flat plate beyond. Why the middle and not the quarter chord of the
  textbook: the core's moved water already gives a plate at an angle its turning couple (Munk's), and lift at the middle plus that couple IS
  lift at the quarter chord; with the reading at three quarters the sum is thin-wing theory's whole force and moment for a plate that heaves
  and pitches (Theodorsen's, taken slowly). Put on at the quarter, the couple is counted twice and a glide pitches itself apart (it did).
The body disc is the innermost strip each side: rigid, and a lifting plate like the rest.

Thrust is not written anywhere: a wing going down with its leading edge turned down meets the water at a small angle from below, and its lift
leans forward. If the drawn twist or lag were wrong the animal would not swim; it does, as drawn (aquarium/handover/wip/manta-swim/: the
checks that say how fast, and RESUME.md with what they found).

It steers itself (WingMotor) with what the drawing gives it: the beat's rate, a pause at the top of the stroke, one wing sweeping wider than
the other (which turns it, and banks it into the turn), and two steady twists of the wings added to stroke(): both trailing edges up (the nose
comes up) and one up, one down (a weak roll). Sliding sideways costs it almost nothing, as it would a real one: it has no fin.

Lengths in body lengths (snout to tail root) until multiplied by `metres`; nose -Z, back +Y, right wing +X, as bigtank_manta.
"""
from __future__ import annotations

import numpy as np

from aquarium.service.world import swim as W
from aquarium.tools import bigtank_manta as M

STRIPS = 8                                     # across each wing, beside the body's half
AXIS = .35                                     # of the chord: where stroke() twists a section about
MASS_AT = (.5 - .177, .5 + .177)               # two pieces a strip whose spread gives a plate's added inertia in pitch
FELT_AT, READ_AT = .5, .75
SHARE = ((FELT_AT - MASS_AT[1]) / (MASS_AT[0] - MASS_AT[1]), (MASS_AT[0] - FELT_AT) / (MASS_AT[0] - MASS_AT[1]))      # of a force felt there, to the two pieces
HEAVY = .02                                    # weight in water as a share of weight in air. GUESS: heavier than water, amount not found (big-tank-propulsion.md 5.3)
METACENTRE = .02                               # body lengths: the buoyancy above the weight
STALL = np.radians(18)
DRAG = .020          # at no lift, on the wing's area. A smooth body of this shape is about .012; .020 (mouth, gills, head fins, tail) puts the
                     # speed that emerges on the measured beat-against-speed line (Fish 2016) at .6 lengths a second, and within 13% from .37 to .75
SIDE = .055          # sliding sideways, on the same area. GUESS: the side-on body (a lens .15 by 1 lengths) at .4, and the skin
PLATE = .85                                    # a plate this short across has this much of the long plate's added mass
_V = np.linspace(0, 1, 201)
FOIL = float(np.mean(1.04 * np.maximum(_V, 0) ** .5 * np.maximum(1 - _V, 0) ** .95 / .447))      # a section's area over chord times THICK


def edges(strips=STRIPS):
    return np.concatenate([[0.0], np.linspace(M.ROOT * M.HALF, M.HALF, strips + 1)])


def _step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def wake(k):
    """How much of the steady lift a wing that beats keeps (the size of Theodorsen's function, by R T Jones's fit): its own shed wake works against
    it. `k`: pi times the beat rate times the chord over the speed; 1 for a glide, about 0.6 for a cruising manta."""
    k = np.maximum(k, 1e-6)
    c = 1 - .165 / (1 - .0455j / k) - .335 / (1 - .3j / k)
    return np.abs(c)


def lift_drag(alpha, slope, aspect, drag=DRAG):
    """Coefficients of a plate at an angle to its way through the water: attached with full leading-edge suction, a stalled flat plate beyond."""
    stalled = _step(STALL - np.radians(4), STALL + np.radians(12), np.abs(alpha))
    s, c = np.sin(alpha), np.cos(alpha)
    attached = slope * s * c
    cl = (1 - stalled) * attached + stalled * 1.0 * 2 * s * c
    cd = drag + (1 - stalled) * attached ** 2 / (np.pi * aspect * .9) + stalled * 2.0 * s * s
    return cl, cd


class Wings:
    """`n` mantas in a slice `at` of the pieces. What the animal does with itself: `phase` (turns, 0 the top of the stroke), `left` and `right`
    (each wing's share of the full stroke), `held` (0 beating .. 1 gliding), `pitch_trim` and `roll_trim` (radians of steady twist at three
    quarters of the span: both trailing edges up lifts the nose; the right one up and the left down rolls to the right)."""

    def __init__(self, pieces: W.Pieces, at: slice, n, metres, strips=STRIPS, density=1.0, drag=DRAG):
        self.p, self.at, self.f, self.drag, self.rate = pieces, at, n, drag, np.zeros(n)
        self.L = np.broadcast_to(np.asarray(metres, float), (n,)).copy()
        e = edges(strips)
        mid, wide = (e[1:] + e[:-1]) / 2, np.diff(e)
        self.ns = ns = len(mid)
        self.per = 4 * ns
        lead, trail = M.LEAD(mid) - M.CENTRE, M.TRAIL(mid) - M.CENTRE
        ax = lambda q: M.LEAD(q) * (1 - AXIS) + M.TRAIL(q) * AXIS - M.CENTRE
        zero = np.zeros(ns)
        rest = []
        for side in (-1.0, 1.0):
            rest.append(np.stack([np.stack([side * mid, zero, lead], 1), np.stack([side * mid, zero, trail], 1),
                                  np.stack([side * e[:-1], zero, ax(e[:-1])], 1), np.stack([side * e[1:], zero, ax(e[1:])], 1)], 1))
        self.rest = np.concatenate(rest).reshape(-1, 3)                                 # (2 ns 4, 3): side, strip, (lead, trail, inner, outer)
        self.side = np.repeat([-1.0, 1.0], ns)
        # the same stroke as M.stroke(), for just these points and all the mantas at once (checked against it below)
        q = np.clip((M.R - M.ROOT) / (1 - M.ROOT), 0, 1)
        self._bend, self._twist, self._q2 = M._bend(M.R), np.minimum(q / .72, 1.25) ** 1.3, q * q
        self._glide = np.radians(16) * self._bend * (1 - .55 * M.R ** 3)
        at_r = np.stack([mid, mid, e[:-1], e[1:]], 1) / M.HALF / M.R[1]                 # (ns, 4) places on the span, in steps of M.R
        self._i = np.minimum(at_r.astype(int), len(M.R) - 2)
        self._w = at_r - self._i
        self._axis = np.stack([ax(mid), ax(mid), ax(e[:-1]), ax(e[1:])], 1)             # (ns, 4)
        self._dz = np.stack([lead, trail, ax(e[:-1]), ax(e[1:])], 1) - self._axis
        chord = np.tile(trail - lead, 2)
        width = np.tile(wide, 2)
        thick = np.tile(M.THICK(mid), 2)
        area_bl = float((chord * width).sum())
        self.aspect = (2 * M.HALF) ** 2 / area_bl
        taper = np.tile(np.sqrt(np.maximum(1 - (mid / M.HALF) ** 2, 0)), 2)
        taper *= area_bl / (taper * chord * width).sum()                                # the wing's whole lift is the plain strip sum; less at the tips
        self.slope = 2 * np.pi * self.aspect / (self.aspect + 2) * taper
        L = self.L[:, None]
        self.area = chord * width * L ** 2                                             # (n, 2 ns) square metres
        mass = W.RHO * density * FOIL * thick * chord * width * L ** 3
        added = PLATE * W.RHO * np.pi / 4 * chord ** 2 * width * L ** 3
        self.mass = mass.sum(1)
        self.area_all = self.area.sum(1)
        self.chord = self.area_all / (2 * M.HALF * self.L)                             # the mean chord, metres
        p = pieces
        p.mu[at] = np.repeat(mass / 2, 2, 1).ravel()
        p.mn[at] = np.repeat(added / 2, 2, 1).ravel()
        self.phase, self.left, self.right, self.held = np.zeros(n), np.ones(n), np.ones(n), np.zeros(n)
        self.pitch_trim, self.roll_trim = np.zeros(n), np.zeros(n)
        self.read = self.read_was = None
        self.thrust, self.lift = np.zeros(n), np.zeros(n)
        rng = np.random.default_rng(3)
        for _ in range(4):                                                              # the quick stroke here IS the drawn one, or nothing starts
            self.phase[:], self.left[:], self.right[:] = rng.uniform(0, 1), rng.uniform(.5, 1.3), rng.uniform(.5, 1.3)
            self.held[:], self.pitch_trim[:], self.roll_trim[:] = rng.uniform(0, 1), rng.uniform(-.4, .4), rng.uniform(-.4, .4)
            slow = M.stroke(self.rest, self.phase[0], self.left[0], self.right[0], self.held[0], pitch_trim=self.pitch_trim[0], roll_trim=self.roll_trim[0])
            assert np.abs(self.drawn()[0].reshape(-1, 3) - slow).max() < 1e-9, "bigtank_manta_swim's stroke has left bigtank_manta.stroke()"
        self.phase[:], self.left[:], self.right[:], self.held[:], self.pitch_trim[:], self.roll_trim[:] = 0, 1, 1, 0, 0, 0
        self.shape()

    def drawn(self):
        """M.stroke() of the rest points for every manta: (n, 2 ns, 4, 3) body lengths."""
        f, ns = self.f, self.ns
        side = np.array([-1.0, 1.0])[None, :, None]
        amp = np.stack([self.left, self.right], 1)[:, :, None] * (1 - self.held)[:, None, None]      # (f, 2, 1)
        a = 2 * np.pi * (self.phase[:, None] - M.LAG * M.R)
        a = (a + M.SKEW * (1 - np.cos(a)))[:, None]                                                    # (f, 1, 97)
        w, down = np.cos(a), np.sin(a)
        th = (M.K[0] * self._bend * w + M.K[1] * self._bend) * amp + self._glide * self.held[:, None, None]
        tau = self._twist * (M.TWIST * down * amp + self.pitch_trim[:, None, None] + side * self.roll_trim[:, None, None])
        fore = -.05 * self._q2 * down * amp
        d = M.R[1] * M.HALF
        mid = (th[..., 1:] + th[..., :-1]) / 2
        zero = np.zeros((f, 2, 1))
        X = np.concatenate([zero, np.cumsum(np.cos(mid), 2)], 2) * d
        Y = np.concatenate([zero, np.cumsum(np.sin(mid), 2)], 2) * d
        i, wt = self._i, self._w
        at = lambda c: c[:, :, i] * (1 - wt) + c[:, :, i + 1] * wt                                     # (f, 2, ns, 4)
        x, y, t, u, fr = at(X), at(Y), at(th), at(tau), at(fore)
        y2, z2 = self._dz * np.sin(u), self._dz * np.cos(u)
        out = np.stack([side[..., None] * (x - np.sin(t) * y2), y + np.cos(t) * y2, self._axis + z2 + fr], -1)
        return out.reshape(f, 2 * ns, 4, 3)

    def shape(self):
        """Write this step's pieces from the drawn stroke."""
        ns = self.ns
        Q = self.drawn() * self.L[:, None, None, None]
        lead, trail, inner, outer = (Q[:, :, k] for k in range(4))
        chord = trail - lead
        t = chord / np.linalg.norm(chord, axis=2, keepdims=True)
        b = (outer - inner) * self.side[None, :, None]                                  # across the span, toward the animal's right
        b -= np.einsum("fsi,fsi->fs", b, t)[..., None] * t
        b /= np.linalg.norm(b, axis=2, keepdims=True)
        nrm = np.cross(t, b)
        self.t, self.n, self.b = t, nrm, b
        self.lead, self.trail = lead, trail                                             # for whoever draws it
        self.read_was, self.read = self.read, lead + READ_AT * chord
        p, at = self.p, self.at
        p.r[at] = np.stack([lead + f * chord for f in MASS_AT], 2).reshape(-1, 3)
        for name, v in (("t", t), ("n", nrm), ("b", b)):
            getattr(p, name)[at] = np.repeat(v, 2, 1).reshape(-1, 3)

    def beat(self, hertz, dt):
        self.rate = np.broadcast_to(np.asarray(hertz, float), (self.f,)) * (1 - self.held)
        self.phase += np.asarray(hertz) * dt
        self.shape()

    def loads(self, swim: W.Swim, who, dt, out, water=None):
        """Add this step's lift and drag, newtons in the world, to `out` (E, 3): the core's `push`. `who`: these mantas' bodies in the swim."""
        R, xi = swim.R[who], swim.xi[who]
        vb, wb = np.einsum("fji,fj->fi", R, xi[:, :3]), np.einsum("fji,fj->fi", R, xi[:, 3:])
        own = 0.0 if self.read_was is None else (self.read - self.read_was) / dt
        v = vb[:, None] + np.cross(wb[:, None], self.read) + own
        if water is not None:
            at = swim.X[who][:, None] + np.einsum("fij,fsj->fsi", R, self.read)
            v = v - np.einsum("fji,fsj->fsi", R, water(at.reshape(-1, 3)).reshape(at.shape))
        along = np.einsum("fsi,fsi->fs", v, self.b)
        v = v - along[..., None] * self.b                                               # along the span the water slides by: only skin and bulk resist
        q = np.linalg.norm(v, axis=2)
        way = v / np.maximum(q, 1e-9)[..., None]
        alpha = np.arctan2(-np.einsum("fsi,fsi->fs", v, self.n), -np.einsum("fsi,fsi->fs", v, self.t))
        speed = np.maximum(np.linalg.norm(vb, axis=1), .15)
        kept = wake(np.pi * self.rate * self.chord / speed)[:, None]
        cl, cd = lift_drag(alpha, self.slope[None] * kept, self.aspect, self.drag)
        up = self.n - np.einsum("fsi,fsi->fs", self.n, way)[..., None] * way
        up /= np.maximum(np.linalg.norm(up, axis=2, keepdims=True), 1e-9)
        f = (.5 * W.RHO * self.area * q * q)[..., None] * (cl[..., None] * up - cd[..., None] * way)
        f -= (.5 * W.RHO * SIDE * self.area * np.abs(along) * along)[..., None] * self.b
        self.thrust, self.lift, self.alpha = -f[..., 2].sum(1), f[..., 1].sum(1), alpha
        fw = np.einsum("fij,fsj->fsi", R, f)
        out[self.at] += np.stack([fw * SHARE[0], fw * SHARE[1]], 2).reshape(-1, 3)


class WingMotor:
    """What a manta does with its wings to get what it wants.

    Wants in, one of each for every manta, set whenever its mind changes:
        turn   radians a second, positive to its right. It gets up to about .31 (18 degrees a second: a circle 2.3 m in radius at cruise)
        speed  m/s. The beat's rate follows; above what is asked it pauses at the top of a stroke
        climb  radians, the nose's angle above level. Held to within a few degrees from -.5 to 1.2
        glide  True: wings held from the top of the next stroke
        bank   radians, right wing down, WITHOUT a turn (nan: leave the bank to the turn). The body barely does this: see below
        loop   radians a second of pitching instead of holding a climb. The body cannot loop: it reaches about 65 degrees nose up and climbs
    Out, written to the wings each step: the beat's rate, the pause, each wing's sweep (`left`, `right`), `pitch_trim`, `roll_trim`.
    Read back by whoever draws it: wings.phase, .left, .right, .held, .pitch_trim, .roll_trim (the stroke's own arguments).

    The turn is made by unequal wings, as the animal's is: the outer wing sweeps wider, and the bank comes by itself (8 to 13 degrees). Twisting
    the wings against each other, which would roll an aeroplane, rolls this body only for a moment: it has nothing to stop it sliding sideways,
    and the slide undoes the roll. Height is held by the twist of both wings together.
    """

    def __init__(self, wings: Wings, cruise, bank_most=1.3, twist_most=.3):
        self.s, self.u0, self.bank_most, self.twist_most = wings, np.broadcast_to(np.asarray(cruise, float), (wings.f,)).copy(), bank_most, twist_most
        f = wings.f
        self.turn, self.speed, self.climb = np.zeros(f), self.u0.copy(), np.zeros(f)
        self.bank, self.loop, self.glide = np.full(f, np.nan), np.zeros(f), np.zeros(f, bool)
        self.hz = M.beat_hz(self.u0 / wings.L)
        self.fixed = np.full(f, np.nan)            # for the checks: a beat rate that is held whatever the speed
        self.u, self.fwd, self.trim, self.hold = np.zeros(f), None, np.zeros(f), np.zeros(f)
        self.slip, self.banked, self.level, self.lean, self.hands = np.zeros(f), np.zeros(f), np.zeros(f), np.zeros(f), None
        self.push = np.zeros(f)
        # gains (measured: aquarium/handover/wip/manta-swim/RESUME.md)
        self.k_roll, self.k_pitch, self.k_yaw, self.k_climb = (1.5, .3), (1.6, .5), (.5, 0.0), 1.2
        self.roll_rate, self.lean_most, self.pull_most, self.yaw_gain = .35, .4, .45, .75

    def sense(self, swim: W.Swim, who, dt):
        R, xi = swim.R[who], swim.xi[who]
        fwd = -R[:, :, 2]
        k = np.clip(dt * self.hz, 0, 1)[:, None]                                         # about one beat: the body pitches and heaves within it
        self.fwd = fwd.copy() if self.fwd is None else self.fwd + (fwd - self.fwd) * k
        self.fwd /= np.linalg.norm(self.fwd, axis=1)[:, None]
        self.u += (np.einsum("fi,fi->f", xi[:, :3], fwd) - self.u) * k[:, 0]
        self.pitch = np.arcsin(np.clip(self.fwd[:, 1], -1, 1))
        self.roll = np.arctan2(-R[:, 1, 0], R[:, 1, 1])                                  # right wing down
        self.level = np.arcsin(np.clip(-R[:, 1, 0], -1, 1)) * np.where(R[:, 1, 1] < 0, -1, 1)    # the same, and it means something upside down
        self.slip += (np.einsum("fi,fi->f", xi[:, :3], R[:, :, 0]) - self.slip) * np.clip(4 * k[:, 0], 0, 1)     # to its own right, m/s
        rates = np.einsum("fji,fj->fi", R, xi[:, 3:])                                    # about the body's own right, up and tail
        self.rates = rates if getattr(self, "rates", None) is None else self.rates + (rates - self.rates) * np.clip(4 * k, 0, 1)

    def act(self, dt):
        s = self.s
        want = np.maximum(self.speed, 0)
        self.push = np.clip(self.push + .12 * (want - self.u) / self.u0 * dt, -.3, .3)   # it learns what this speed takes
        hz = M.beat_hz(want / s.L) * np.clip(1 + self.push + 1.2 * (want - self.u) / self.u0, .5, 1.8)
        self.hz += (np.where(np.isnan(self.fixed), hz, self.fixed) - self.hz) * np.clip(dt / 1.5, 0, 1)
        # a glide begins and ends at the top of a stroke
        top = np.minimum(s.phase % 1, 1 - s.phase % 1) < .03
        wish = self.glide | ((self.u > 1.25 * want) & np.isnan(self.fixed))
        self.hold = np.where(wish & (top | (self.hold > 0)), 1.0, np.where(wish, self.hold, 0.0))
        s.held += (self.hold - s.held) * np.clip(dt / .55, 0, 1)
        U = np.maximum(self.u, .3)
        roll_rate, pitch_rate, yaw_rate = -self.rates[:, 2], self.rates[:, 0], -self.rates[:, 1]       # right wing down, nose up, nose right
        looping = self.loop != 0
        slew = lambda now, to, rate: now + np.clip(to - now, -rate * dt, rate * dt)       # a wing cannot jump to a new shape
        sr, cr = np.sin(self.roll), np.cos(self.roll)
        lift = self.k_climb * (self.climb - self.pitch)
        # THE TURN IS MADE BY UNEQUAL WINGS, as the animal's is (Fish 2018: the outer wing sweeps 1.7 times the inner). Measured here
        # (RESUME.md): it turns away from the wing that sweeps wider at about .75 rad/s for each unit of `lean`, and banks into the turn by itself
        yaw = np.where(looping, 0, -lift * sr + self.turn * cr)
        lean = yaw / self.yaw_gain + self.k_yaw[0] * (yaw - yaw_rate) + self.k_yaw[1] * self.slip / U
        # a bank asked for by itself: the wings twisted against each other. It is a weak control (the animal slides sideways until the roll is
        # undone) and it yaws the wrong way, which the unequal sweep takes out. Without an ask the bank is left to come with the turn
        asked = ~np.isnan(self.bank) & ~looping
        self.banked = slew(self.banked, np.where(asked, np.nan_to_num(self.bank), self.roll), self.roll_rate)
        twist = np.where(asked, np.clip(self.k_roll[0] * (self.banked - self.roll) - self.k_roll[1] * roll_rate, -self.twist_most, self.twist_most), 0.0)
        twist = np.where(looping, np.clip(-self.k_roll[0] * self.level - self.k_roll[1] * roll_rate, -self.twist_most, self.twist_most), twist)   # over the top: wings level
        s.roll_trim = slew(s.roll_trim, twist, 1.0)
        self.lean = slew(self.lean, np.clip(lean + s.roll_trim, -self.lean_most, self.lean_most), .5)
        s.left, s.right = 1 + self.lean, 1 - self.lean
        # the nose: its height is held by pitching, and once banked the turn is pulled round by pitching too
        ask = np.where(looping, self.loop, lift * cr + self.turn * sr)
        self.trim = np.clip(self.trim + self.k_pitch[1] * (ask - pitch_rate) * dt, -.3, .3)
        s.pitch_trim = slew(s.pitch_trim, np.clip(self.k_pitch[0] * (ask - pitch_rate) + self.trim, -self.pull_most, self.pull_most), 1.5)
        if self.hands is not None:
            self.hands(self)
        s.beat(self.hz * (1 - self.hold), dt)


def alone(metres=1.59, cruise=.78, n=1, **kw):
    """Mantas by themselves in open water, for the checks: (pieces, wings, swim, motor)."""
    per = 4 * (kw.get("strips", STRIPS) + 1)
    p = W.Pieces(np.repeat(np.arange(n), per))
    wings = Wings(p, slice(0, n * per), n, metres, **kw)
    X = np.zeros((n, 3))
    X[:, 0] = 8.0 * np.arange(n)
    swim = W.Swim(p, X, np.tile(np.eye(3), (n, 1, 1)), sink=wings.mass * W.G * HEAVY, righting=wings.mass * W.G * METACENTRE * wings.L)
    return p, wings, swim, WingMotor(wings, cruise)
