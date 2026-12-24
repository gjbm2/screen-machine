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
HEFT_AT = .435                                 # of the chord: where a section's own mass centres (its volume's centre; the drawn mesh's is the same)
SHARE = ((FELT_AT - MASS_AT[1]) / (MASS_AT[0] - MASS_AT[1]), (MASS_AT[0] - FELT_AT) / (MASS_AT[0] - MASS_AT[1]))      # of a force felt there, to the two pieces
HEAVY = .02                                    # weight in water as a share of weight in air. GUESS: heavier than water, amount not found (big-tank-propulsion.md 5.3)
METACENTRE = .005                              # body lengths: the buoyancy above the weight. GUESS, and it decides how far it can roll: at .02 it stops near
                                               # 45 degrees, at .005 it goes on to its side, as the animals in the film do (they also swim on their backs)
SEPARATES = (np.radians(20), np.radians(40))   # between these angles to its way a section's ideal turning couple goes (the stall is at 18)
FAST = 1.3                                     # how much faster than its present speed's own rate it may beat
AMP_LEAST = .73                                # of the drawn stroke: the shallowest it beats in open water. The drawn travel is the measured mean,
                                               # 0.824 +- 0.225 lengths (Fish 2016), which did not change with speed: this is one deviation under it
AMP_POWER = .4                                 # how the way made in a beat falls with a shallower stroke (checks/lag.py: 2.19 lengths at 1, 1.96 at .75)
SPIN = (.45, .30)                              # the turn on the spot: the stroke's size (one wing then sweeps .75, the other .15) and its rate, Hz
STALL = np.radians(18)
DRAG = .020          # at no lift, on the wing's area: a smooth body of this shape is about .012, and the mouth, gills, head fins and tail add to it.
                     # With it the animal goes 2.2 lengths a beat at every speed, which meets the measured line (Fish 2016: 0.189 + 0.223 x
                     # lengths a second, a loose fit) at 0.8 lengths a second; at 0.5 it beats 0.23 Hz where the line says 0.30
SIDE = .055          # sliding sideways, on the same area. GUESS: the side-on body (a lens .15 by 1 lengths) at .4, and the skin
WEIGHED = (73.0, 2.30, 2.87)   # kg at metres across, and the power it grows by: three of 2.23 to 2.37 m weighed 71 to 75 kg, and an unborn one
                               # of 1.33 m 15.1 kg (Marshall, Pierce & Bennett 2008, Zootaxa 1717: 24-30, east coast of southern Africa). So 157 kg
                               # at 3.0 m. The drawn body's own volume gives 130 kg there (its disc is thinner than the animal's), and the strips'
                               # sum, which leaves out the belly's barrel and the ridge, 119: the drawing shares the mass out, the scales say how much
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
        mass = W.RHO * FOIL * thick * chord * width * L ** 3
        mass *= (density * WEIGHED[0] * (2 * M.HALF * self.L / WEIGHED[1]) ** WEIGHED[2] / mass.sum(1))[:, None]
        added = PLATE * W.RHO * np.pi / 4 * chord ** 2 * width * L ** 3
        self.mass = mass.sum(1)
        self.added = added                                                              # (n, 2 ns) kg of water a section moves with it, flat on
        self.area_all = self.area.sum(1)
        self.chord = self.area_all / (2 * M.HALF * self.L)                             # the mean chord, metres
        p = pieces
        back = (HEFT_AT - MASS_AT[0]) / (MASS_AT[1] - MASS_AT[0])                       # the body's mass sits ahead of the middle of the chord; the water's does not
        p.mu[at] = (mass[..., None] * np.array([1 - back, back])).reshape(n, -1).ravel()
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
        ends = []
        for t in np.linspace(0, 1, 48, endpoint=False):                                 # how far the full stroke carries a wing's end above and below
            self.phase[:] = t                                                           # ... where it lies in a glide, in lengths
            ends.append(self.drawn()[0, -1, 3, 1])
        self.held[:] = 1
        flat = self.drawn()[0, -1, 3, 1]
        self.reach = (max(ends) - flat, flat - min(ends), flat)
        self.phase[:], self.held[:] = 0, 0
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
        self.tip = outer[:, [ns - 1, 2 * ns - 1]]                                       # (n, 2, 3): each wing's very end, left then right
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
        # PAST THE STALL the flow has left the section, and with it goes the ideal couple that swings a plate broadside to its motion. The
        # core's added mass gives that couple at every angle (P x v, P = the section's water times its speed flat on): at 30 degrees it is
        # ten times the stalled plate's own restoring moment about the body's middle, and a manta that had slowed nose up under the surface
        # (or nose down on the sand) was held there for minutes whatever its wings did. So the couple is taken out again as the angle goes
        # from SEPARATES[0] to SEPARATES[1], as a pair of forces on the section's two pieces
        gone = np.clip((np.abs(alpha) - SEPARATES[0]) / (SEPARATES[1] - SEPARATES[0]), 0, 1)
        if gone.any():
            flat = np.einsum("fsi,fsi->fs", v, self.n)
            couple = -(gone * self.added * flat)[..., None] * np.cross(self.n, v)
            r = self.p.r[self.at].reshape(*alpha.shape, 2, 3)
            d = r[..., 1, :] - r[..., 0, :]
            pair = np.einsum("fij,fsj->fsi", R, np.cross(couple, d) / np.einsum("fsi,fsi->fs", d, d)[..., None])
            out[self.at] += np.stack([-pair, pair], 2).reshape(-1, 3)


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
        self.u, self.fwd, self.trim, self.hold = np.zeros(f), None, np.full(f, -.12), np.zeros(f)
        self.slip, self.banked, self.level, self.lean, self.hands = np.zeros(f), np.zeros(f), np.zeros(f), np.zeros(f), None
        self.push, self.even1, self.even2 = np.zeros(f), np.zeros((f, 3)), np.zeros((f, 3))
        # gains (measured: aquarium/handover/wip/manta-swim/RESUME.md)
        self.k_roll, self.k_pitch, self.k_yaw, self.k_climb = (1.5, .3), (1.6, .5), (.5, 0.0), 1.2
        self.roll_rate, self.lean_most, self.pull_most, self.yaw_gain = .35, .30, (.45, .45), 1.0
        self.mix, self.pitch_gain = (.30, .30, .06), .47        # the bank at a give of 1: sweep, twist, and the most pull a turn may add to it; rad/s of pitching for
        self.pull_rest, self.pull_turn = -.10, .25                # the pull of a level cruise (checks/combo.py prints it); the most a turn is given
        self.k_give, self.give, self.hand = (2.0, .5), np.zeros(f), np.zeros(f)    # ... a radian of pull. The dial: per radian still to roll, and per radian second
        self.down_only, self.quick, self.hurry = True, 1.0, np.ones(f)
        self.turn_bank, self.k_in, self.in_most = .6, 0.0, .30                     # the bank of its hardest turn, rad; twist per radian still to roll; the most
        self.amp, self.room, self.spin = np.ones(f), np.ones(f), np.zeros(f)       # the stroke's size; the most the walls leave it; +-1: turn on the spot
        self.amp_least, self.push, self.uq = AMP_LEAST, np.full(f, -.15), self.u0.copy()

    def sense(self, swim: W.Swim, who, dt):
        R, xi = swim.R[who], swim.xi[who]
        fwd = -R[:, :, 2]
        k = np.clip(dt * self.hz, 0, 1)[:, None]                                         # about one beat: the body pitches and heaves within it
        self.fwd = fwd.copy() if self.fwd is None else self.fwd + (fwd - self.fwd) * k
        self.fwd /= np.linalg.norm(self.fwd, axis=1)[:, None]
        ahead = np.einsum("fi,fi->f", xi[:, :3], fwd)
        self.u += (ahead - self.u) * k[:, 0]
        self.uq += (ahead - self.uq) * min(dt / 1.5, 1.0)
        self.pitch = np.arcsin(np.clip(self.fwd[:, 1], -1, 1))
        self.roll = np.arctan2(-R[:, 1, 0], R[:, 1, 1])                                  # right wing down
        self.level = np.arcsin(np.clip(-R[:, 1, 0], -1, 1)) * np.where(R[:, 1, 1] < 0, -1, 1)    # the same, and it means something upside down
        self.slip += (np.einsum("fi,fi->f", xi[:, :3], R[:, :, 0]) - self.slip) * np.clip(4 * k[:, 0], 0, 1)     # to its own right, m/s
        rates = np.einsum("fji,fj->fi", R, xi[:, 3:])                                    # about the body's own right, up and tail
        self.rates = rates if getattr(self, "rates", None) is None else self.rates + (rates - self.rates) * np.clip(4 * k, 0, 1)
        # for its nose, the same with the beat's own nod taken out (two halves of a beat): a reflex that chased the nod made it twice as big
        half = np.clip(2 * k, 0, 1)
        self.even1 += (rates - self.even1) * half
        self.even2 += (self.even1 - self.even2) * half

    def act(self, dt):
        s = self.s
        want = np.maximum(self.speed, 0)
        # THE GAIT. At its cruise and faster the stroke is the whole drawn one and the rate does the work (Fish 2016: the stroke's height did
        # not change with speed). Slower, the rate falls first, to .7 of the measured line's for that speed (0.189 + 0.223 lengths a second),
        # then the stroke shallows to the least the animals were seen to use, then the rate again; slower still it rests at the top of a
        # stroke, as they do ("a gliding phase at the top of the stroke particularly at slow swimming speed"). It judges its speed over a
        # second and a half: judged over a whole slow beat, it beat and rested in turns between nothing and twice what was asked
        self.push = np.clip(self.push + .12 * (want - self.uq) / self.u0 * dt, -.5, .3)   # it learns what this speed takes
        effort = np.clip(1 + self.push + np.where(want > self.uq, 1.2, .6) * (want - self.uq) / self.u0, .35, 1.8)
        rate = np.clip(effort, .7, 1.8)
        amp = np.minimum(np.clip((effort / rate) ** (1 / AMP_POWER), self.amp_least, 1.0), self.room)     # (and never more than the walls leave room for)
        amp = np.where(np.isnan(self.fixed), amp, 1.0)                                   # (the checks' fixed rate is of the whole stroke)
        hz = M.beat_hz(want / s.L) * rate * np.clip(effort / rate / amp ** AMP_POWER, .55 / .7, 1.0)
        # ... but no faster than the water it is moving through lets its wings grip. A slow manta that beat at nearly twice its rate stalled
        # its wings and was pitched up by its own stroke beyond what the pull could answer (rates.py: the slower for its beat, the more
        # nose-down pull it takes), and hung nose up under the surface for a minute. At FAST times the rate its present speed goes with it
        # still gains speed from rest. (With its nose below where it is asked the stroke's own lift is wanted: a steep climb beats as it likes)
        low = np.clip((self.climb - self.pitch) / .2, 0, 1)
        hz = np.minimum(hz, (FAST + (1.8 - FAST) * low) * M.beat_hz(np.maximum(self.uq, 0) / s.L))
        spinning = self.spin != 0
        amp, hz = np.where(spinning, np.minimum(SPIN[0], self.room), amp), np.where(spinning, SPIN[1], hz)
        self.amp += np.clip(amp - self.amp, -.5 * dt, .5 * dt)
        self.hz += (np.where(np.isnan(self.fixed), hz, self.fixed) - self.hz) * np.clip(dt / 1.5, 0, 1)
        # a glide begins and ends at the top of a stroke
        top = np.minimum(s.phase % 1, 1 - s.phase % 1) < .03
        wish = (self.glide | ((self.uq > 1.4 * want + .05) & np.isnan(self.fixed))) & ~spinning
        self.hold = np.where(wish & (top | (self.hold > 0)), 1.0, np.where(wish, self.hold, 0.0))
        s.held += (self.hold - s.held) * np.clip(dt / .55, 0, 1)
        U = np.maximum(self.u, .3)
        roll_rate, pitch_rate, yaw_rate = -self.rates[:, 2], self.even2[:, 0], -self.rates[:, 1]       # right wing down, nose up, nose right
        looping = self.loop != 0
        slew = lambda now, to, rate: now + np.clip(to - now, -rate * dt, rate * dt)       # a wing cannot jump to a new shape
        sr, cr = np.sin(self.roll), np.cos(self.roll)
        lift = self.k_climb * (self.climb - self.pitch)
        # THE TURN IS MADE BY UNEQUAL WINGS, as the animal's is (Fish 2018: the outer wing sweeps 1.7 times the inner). Measured here
        # (RESUME.md): it turns away from the wing that sweeps wider at about 1 rad/s for each unit of `lean`, and banks a little by itself
        yaw = np.where(looping, 0, self.turn * cr)             # (its nose is kept by the pull alone: sharing that with the sweep set a turn rocking)
        # THE BANK IS MADE BY TWO THINGS TOGETHER (checks/combo.py, its no-reflex rows): the wings twisted against each other, and the wing on
        # the high side sweeping wider. The twist alone slides the body sideways until the roll is undone, and yaws it the wrong way; the wider
        # sweep takes that yaw out. Held steady with the cruise's own pull they roll it over and it goes on straight: sweep .30 with twist .20
        # settles near 47 degrees, with twist .30 it goes on through 70 to upright (about 5 degrees a second). So the motor has ONE dial for
        # the two, `give` (0 none .. 1 all), turned by how far the roll is from the one asked. While the dial is up the nose's reflex stands
        # back and what the pull had learnt is kept: a tenth of a radian more pull rolls it past upright and dives it, a tenth less and the
        # roll falls. On its side it slides down along its own span (0.1 m/s at 45 degrees, 0.3 at 70): nothing of its own holds it up there
        want = np.where(looping, 0, np.clip(np.nan_to_num(self.bank), -self.bank_most, self.bank_most))
        self.banked = slew(self.banked, want, self.roll_rate)
        side = np.where(np.abs(self.banked) > .03, np.sign(self.banked), 0.0)
        short = side * ((self.banked - self.roll + np.pi) % (2 * np.pi) - np.pi)             # how far it still has to roll, the asked way
        self.hand = np.where(side == 0, 0.0, np.clip(self.hand + self.k_give[1] * short * dt, 0, 1))
        self.give = give = slew(self.give, np.where(side == 0, 0.0, np.clip(self.hand + self.k_give[0] * short, 0, 1)), .7)
        level = np.clip(-self.k_roll[0] * self.level - self.k_roll[1] * roll_rate, -self.twist_most, self.twist_most)    # over the top of a loop: wings level
        # far over, and well beyond any bank asked (thrown there by a wall, or left there by a slow roll out), the same two bring it back
        back = -np.sign(self.roll) * np.clip((np.abs(self.roll) - np.maximum(.9, np.abs(self.banked) + .5)) / .4, 0, 1)
        # A TURN IS FLOWN BANKED, and the bank is most of the turn: flat, the unequal wings turn it 7 degrees a second; at 30 to 40 degrees
        # of bank, 17. Left to come by itself the bank took ten seconds, or two if the wings happened to go unequal in a downstroke
        # (checks/turnout.py at three places in the beat: 2.7 m or 7.0 m of water to turn from head on). So it rolls itself into the turn
        # with the twist, and level again out of it; the nose keeps its reflex meanwhile (this is not the dial)
        lay = np.clip(self.turn / .33, -1, 1) * self.turn_bank
        into = np.clip(self.k_in * ((lay - self.roll + np.pi) % (2 * np.pi) - np.pi), -self.in_most, self.in_most)
        into = np.where((side == 0) & (np.abs(lay - self.roll) > .06), into, 0.0)
        s.roll_trim = slew(s.roll_trim, np.where(spinning, 0, np.where(looping, level, (side * give + back) * self.mix[1] + into)), 1.0)
        calm = 1 - give
        lean = (yaw / self.yaw_gain + self.k_yaw[0] * (yaw - yaw_rate) + self.k_yaw[1] * self.slip / U) * calm + (side * give + back) * self.mix[0]
        # STOPPED AGAINST A WALL it turns where it is by one wing: that wing beats and the other all but rests (they turn within their own
        # length so). No roll, no pull: the body swings round its still wing
        lean = np.where(spinning, self.spin * self.lean_most, lean)
        most = np.minimum(self.lean_most, self.amp - .1)                                 # the narrower wing still beats a little
        # (a wing takes up a wider sweep in a downstroke, when `down_only`: see the turn, below)
        to = np.clip(lean, -most, most)
        beat = s.phase % 1
        wait = self.down_only & (np.abs(to) > np.abs(self.lean) + .02) & ~((beat > .02) & (beat < .36)) & (side == 0) & ~spinning
        self.lean = np.where(wait, self.lean, slew(self.lean, to, np.where(self.down_only, 1.2, .5)))
        self.hurry = np.where(wait, self.quick, 1.0)                                    # ... and it does not dawdle over the upstroke before it
        s.left, s.right = self.amp + self.lean, self.amp - self.lean
        # the nose: its height is held by pitching, and once banked the turn is pulled round by pitching too
        ask = np.where(looping, self.loop, lift * cr + self.turn * sr)
        self.trim = np.clip(self.trim + self.k_pitch[1] * (ask - pitch_rate) * calm * dt, -.3, .12)
        # a banked turn's own pull is given at once (left to be learnt it wound the pull up, and the body shot upwards as the turn ended);
        # under the dial the pull is the cruise's and no more than a little for a turn, whatever it had been doing as the roll began
        round_ = np.clip(self.turn * sr / self.pitch_gain, 0, None) * np.clip(1 + lift / .15, 0, 1)      # (wanted lower, a banked turn's nose falls by itself)
        pull = (self.k_pitch[0] * (ask - pitch_rate) + self.trim + np.minimum(round_, self.pull_turn)) * calm + give * (self.pull_rest + np.minimum(round_, self.mix[2]))
        s.pitch_trim = slew(s.pitch_trim, np.where(spinning, 0, np.clip(pull, -self.pull_most[0], self.pull_most[1])), 1.5)
        if self.hands is not None:
            self.hands(self)
        s.beat(self.hz * (1 - self.hold) * self.hurry, dt)


def alone(metres=1.59, cruise=.78, n=1, **kw):
    """Mantas by themselves in open water, for the checks: (pieces, wings, swim, motor)."""
    per = 4 * (kw.get("strips", STRIPS) + 1)
    p = W.Pieces(np.repeat(np.arange(n), per))
    wings = Wings(p, slice(0, n * per), n, metres, **kw)
    X = np.zeros((n, 3))
    X[:, 0] = 8.0 * np.arange(n)
    swim = W.Swim(p, X, np.tile(np.eye(3), (n, 1, 1)), sink=wings.mass * W.G * HEAVY, righting=wings.mass * W.G * METACENTRE * wings.L)
    return p, wings, swim, WingMotor(wings, cruise)


# ------------------------------------------------------------------------------------------------------ in the tank

from aquarium.tools import bigtank_behave as B                    # noqa: E402  (the behaviour: what a manta wants)

# What turning away from a wall takes this body, measured from a cruise (checks/turnout.py: the hardest turn asked; the least kind start of three
# places in the beat): for a wall it is heading at by each angle, how much further towards it its middle goes before it is going away
OUT_ANGLE = np.radians([0, 15, 30, 45, 60, 75, 90])
OUT_NEED = np.array([.30, .57, 1.49, 2.56, 3.52, 4.29, 4.94])      # metres at OUT_SPEED
OUT_SPEED = .79
UP_ANGLE, UP_NEED = np.radians([0, 12, 23, 35, 50]), np.array([0, .05, .30, .70, 1.6])       # a dive pulled out: degrees below level, metres more down
DOWN_ANGLE, DOWN_NEED = np.radians([0, 9, 21, 28, 45]), np.array([0, .18, .41, .95, 1.8])     # a climb put over: degrees above level, metres more up
EARLY = 1.2                                    # it begins with this many times the water the turn needs
TURN_MOST = .33                                # rad/s: the hardest turn it asks of itself
SINK_ROOM = 1.0                                # metres higher than it means to pass that it comes in for a sweep: on its side it slides down
SWEEP_FROM = (8.0, -5.0)                       # where a sweep starts its run in: metres up the glass from the middle (beyond both ends of it), and out
TRIM_FULL = .5                                 # radians of pitch twist that fill the record's third slow value
SWEEP_FULL = .3                                # how much wider one wing sweeps than the other at the record's full `bend` (the move shader's own .3)
LAPS = (0.0, -8.0, 7.0, 5.5)                   # its round: middle x and z, half axes. The old motion's (bigtank_behave.RING) turns in 1.5 m at its ends;
                                               # this body's circle is 2.4 to 4 m, so its round is rounder: 4.3 m at the ends
BERTH = 1.2                                    # metres between skins at which it starts to get clear of another animal
BUMP = .25                                     # metres between skins inside which two bodies press each other apart
CLEAR_FULL = 1.2                               # the world's wish (m/s) at which its lap is forgotten


def _inward(yaw):
    """How far a heading points in at the glass, radians: 0 along it, negative away."""
    return float(np.arcsin(np.clip(-np.cos(yaw), -1, 1)))


class SwimManta(B.Manta):
    """A manta of the tank that moves only by its wings. Its behaviour (bigtank_behave.Manta.think) decides what it wants: a heading, a climb, a
    roll towards the glass, a glide. Each step that becomes a turn, a speed, a climb and a bank for its motor; where it then is, is the water's
    answer (Water.step). It cannot loop: asked to, it climbs as steeply as it can and then goes back to its laps.

    BEFORE EVERY WISH COME THE WALLS. This body turns slowly (15 to 19 degrees a second, a circle 2.4 m in radius, and only while it beats),
    so it knows what a turn away takes it (OUT_NEED, measured) and never has less water than that between it and the glass for the way it
    is heading; the same for the sand under a dive and the surface over a climb. If it is stopped against a wall all the same, it turns
    where it is by one wing."""

    in_water = True
    heave = 0.0                                    # the body heaves by itself now: nothing is added to where it is
    berth = BERTH
    ESCAPE = "spin"

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.A = B.turn(self.yaw, 0.0, 0.0)
        # turn (rad/s, to its right), speed, climb (rad), bank beyond the turn's own, glide, the most stroke the walls leave room for, the
        # turn on the spot (+-1)
        self.want = (0.0, self.base, 0.0, 0.0, False, 1.0, 0.0)
        self.urge, self.left, self.right, self.pitch_trim, self.roll_trim = np.zeros(3), 1.0, 1.0, 0.0, 0.0
        self.up, self.top, self.low, self.glass = 0.0, 9.0, -9.0, -.10
        self.near, self.lined, self.spent, self.deep = False, False, False, False     # a sweep: on its run in; along the glass; its roll given up; out in the tank
        self.out = 0.0                                 # seconds it has been getting itself off a wall
        self.rise, self.pressed, self.stuck, self.spin, self.span_up = 0.0, 0.0, 0.0, 0.0, (.33, .31)
        self.clear, self.met, self.walled = np.zeros(3), None, 0.0

    def nudge(self, v):
        """The world's last resort (two skins too near): a wish to go that way, not a push."""
        self.urge = np.asarray(v, float)

    def _lap(self):
        cx, cz, a, b = LAPS
        cx, cz, a, b = cx + self.shift, cz - self.back, a * self.ring, b * self.ring
        s = np.arctan2((self.pos[2] - cz) / b, (self.pos[0] - cx) / a) + self.sense * .55
        head, _ = self._to(cx + a * np.cos(s), self.level, cz + b * np.sin(s))
        return head, np.clip(.5 * (self.level - self.pos[1]), -.3, .3)

    def bump(self, way, gap):
        """The nearest other skin: `gap` metres off, `way` pointing from it to this one. Inside BUMP the bodies press apart (Water.step)."""
        self.met = (np.asarray(way, float), float(gap))

    def _room(self):
        """The most of its stroke that the sand and the glass leave room for: a wing's end swings `span_up` lengths above and below where
        it lies in a glide, and near a wall it beats shallower, as they do over the bottom."""
        A, most = self.A, 1.0
        for c0, n in ((self.pos[1] - self.low, A[1]), (self.glass - self.pos[2], -A[2])):       # the wall's distance; its inward normal in the body's axes
            travel = (self.span_up[1] if n[1] > 0 else self.span_up[0]) * self.bl * abs(n[1])   # belly to the wall: the downstroke goes at it
            if travel < 1e-3:
                continue
            for side in (-1, 1):
                most = min(most, (c0 + side * .5 * self.span * n[0] - .12) / travel)
        return float(np.clip(most, .3, 1.0))

    def step(self, dt):
        self.t += dt
        self.since += dt
        head, climb, roll, glide, loop = self.think()
        x, y, z = self.pos
        bl, span = self.bl, self.span
        if self.do == "climb" and self.stage == 1 and z > -(3.4 + .6 * bl):
            self.stage = 2                                           # it needs more room to bring its nose up than the old motion's loop took
        if loop or (self.do == "climb" and self.stage == 2):         # the climb up the glass: as steep as the body goes, for as long as there is water
            self.up += dt
            head, climb, roll, glide = self.yaw, 1.0, 0.0, False     # (the rule below turns it along the glass as it nears)
            if self.up > 8 or y > self.top - 1.1 * bl:
                self.do, self.up = "lap", 0.0
        else:
            self.up = 0.0
        if self.do == "sweep" and self.stage == 0:
            # THE SWEEP ALONG THE GLASS, BELLY TO IT. This body rolls over slowly (ten seconds to sixty degrees) and, rolled, hardly turns:
            # so it does what an animal that knows its tank does. It goes out and up the tank first, beyond the end of the glass it will pass
            # (`SWEEP_FROM`); comes in on a slant and turns along the glass, its nearer wing's reach and a little off it; and rolls as that
            # turn ends, the turn's own bank being the first of the roll. On its side it slides down, so it comes in high
            s = self.arg
            tilt = max(abs(self.bank) - .25, 0.0)                    # (the beat rocks it a quarter of a radian either way)
            line = self.glass - (.5 * span * np.cos(tilt) + .30 * bl * np.sin(tilt) + .30)
            y_pass = max(-.12, self.low + .5 * span * np.sin(1.15) + .6)
            y_in = min(y_pass + SINK_ROOM, self.top - .25 * span - .3)
            if not self.near:
                # (deep first, so that it comes to the start of its slant already heading for the glass and along it: turning round
                # there, close in, took it through a heading straight at the glass)
                if not self.deep:
                    px, pz = -s * (SWEEP_FROM[0] + 1.0), SWEEP_FROM[1] - 4.5
                    self.deep = bool(np.hypot(x - px, z - pz) < 2.5)
                else:
                    px, pz = -s * SWEEP_FROM[0], SWEEP_FROM[1]
                    self.near = bool(np.hypot(x - px, z - pz) < 2.2 or z > pz)
                head, _ = self._to(px, y_in, pz)
                roll, glide = 0.0, False
            else:
                head = s * (np.pi / 2 + np.clip(.35 * (line - z), -.4, .7))
                self.lined = self.lined or (abs(B.wrap(self.yaw - s * np.pi / 2)) < .5 and z > line - 2.5)
                roll, glide = (-s * 1.2 if self.lined and not self.spent else 0.0), False
            climb = float(np.clip(.5 * ((y_pass if roll else y_in) - y), -.3, .3))
        else:
            self.near = self.lined = self.spent = self.deep = False
            roll = 0.0 if self.do == "sweep" else roll               # leaving, the turn's own bank shows its belly
        if abs(roll) < .5:
            roll = 0.0                                               # a turn banks it 25 to 35 degrees by itself; asked for both it dives
        if roll:
            glide = False                                            # ... and a wing that is not beating cannot hold it there
        reach = .5 * span * (.45 + .55 * abs(np.sin(self.bank)))     # how far below (or above) its middle a wing goes: its stroke, its roll
        under, over = y - self.low - reach, self.top - y - reach
        if under < .5:
            roll, self.spent = 0.0, True                             # it gives the roll up before its lower wing reaches the sand
        # another animal at its flank: it gets clear, mostly over or under (it turns slowly), and that comes before its lap
        self.clear += (self.urge - self.clear) * min(dt / (.6 if self.urge.any() else .3), 1.0)
        near = float(np.clip(np.linalg.norm(self.clear) / CLEAR_FULL, 0, 1))
        turn_clear = 0.0
        if near > .02:
            way = self.clear / max(np.linalg.norm(self.clear), 1e-6)
            if (way[1] < 0 and under < .6) or (way[1] > 0 and over < .4):
                way = way * [1, 0, 1]
            turn_clear = near * float(np.clip(1.6 * (way @ self.A[:, 0]), -1, 1)) * TURN_MOST
            climb += near * (float(np.clip(1.6 * way[1], -1, 1)) * .4 - climb)
            if near > .3:
                roll, glide = 0.0, False
        # the nearer the sand or the surface, the flatter, then away from it
        climb = float(np.clip(climb, -.5 * (under - .3), .3 * (over - .4)))
        if self.speed < .6 * self.base or abs(self.pitch) > .45:
            roll, self.lined = 0.0, False                            # ... and it rolls over only while it is flying well
        # THE GLASS. The heading it asks for never points further in than it could still turn out of from here ...
        k = max(self.speed, .4) / OUT_SPEED
        fin = .5 * span * abs(np.cos(self.bank))
        need = EARLY * OUT_NEED * k + np.sin(OUT_ANGLE) * .62 * bl + np.cos(OUT_ANGLE) * fin + .25
        room = self.glass - z
        most_in = float(np.interp(room, need, OUT_ANGLE)) if room > need[0] else -float(np.clip((need[0] - room) / 1.0, 0, .5))
        if _inward(head) > most_in:
            head = (1 if np.sin(head) >= 0 else -1) * (np.pi / 2 + most_in)
        most = .15 if roll else TURN_MOST                            # rolled over it holds its line: a turn pulled round there drops its nose
        err = float(B.wrap(head - self.yaw))
        if abs(err) > .5:                                            # the short way round may go through a heading at the glass: then the long way
            through = max(_inward(self.yaw + f * err) for f in (.2, .4, .6, .8))
            if through > most_in + .05 and max(_inward(self.yaw + f * (err - np.sign(err) * 2 * np.pi)) for f in (.2, .4, .6, .8)) < through:
                err -= float(np.sign(err)) * 2 * np.pi
        turn = float(np.clip(1.1 * err + turn_clear, -most, most))
        if abs(turn) > .12 or self.speed < .8 * self.base:
            glide = False                                            # it turns by beating, and does not rest while it is slow
        # ... and if its nose points further in than that all the same (another animal turned it, a slow roll out carried it, a glide), the
        # turn along the glass, the way it already leans, comes before everything. A turn is made by beating: it never slows or rests for one
        wall = float(np.clip((_inward(self.yaw) - most_in) / .12, 0, 1))
        self.walled = wall
        if wall > 0:
            along = (1 if np.sin(self.yaw) >= 0 else -1) * (np.pi / 2 + min(most_in, 0.0))
            turn += wall * (float(np.sign(B.wrap(along - self.yaw))) * TURN_MOST - turn)
            glide = False
            if wall > .4:
                roll = 0.0
        # THE SAND AND THE SURFACE, the same: where it is going (its nose, or its path if that is steeper), and what bringing that level takes
        slope = max(abs(self.pitch), abs(float(np.arctan2(self.rise, max(self.speed, .2))))) * (1 if self.pitch + .5 * self.rise > 0 else -1)
        if slope < 0:
            need_v = EARLY * float(np.interp(-slope, UP_ANGLE, UP_NEED)) * k
            sand = float(np.clip((need_v - (under - .15)) / (.4 * need_v + .15), 0, 1))
            if sand > 0:
                climb, glide = max(climb, sand * .5), False
                if sand > .3:
                    roll = 0.0
        else:
            need_v = EARLY * float(np.interp(slope, DOWN_ANGLE, DOWN_NEED)) * k
            lid = float(np.clip((need_v - (over - .1)) / (.4 * need_v + .15), 0, 1))
            if lid > 0:
                climb = min(climb, -lid * .3)
        # STOPPED AGAINST A WALL (it should not come to this): it turns where it is, by the wing on the wall's side, until it points away
        nose_on = _inward(self.yaw) > .25 and room < .62 * bl + .5
        self.stuck = self.stuck + dt if self.speed < .15 and (self.pressed > 5 or nose_on) else max(self.stuck - 2 * dt, 0.0)
        if not self.spin and not self.out and self.stuck > 1.0:
            if self.ESCAPE == "spin":
                self.spin = float(np.sign(B.wrap((1 if np.sin(self.yaw) >= 0 else -1) * np.pi / 2 - self.yaw)) or 1.0)
            else:
                self.out = dt
        elif self.spin and (_inward(self.yaw) < -.2 or self.stuck <= 0):
            self.spin, self.stuck = 0.0, 0.0
        if self.spin:
            roll, glide = 0.0, False
        if self.out:
            self.out += dt
            if self.ESCAPE == "climb":                               # nose up along the wall: its wings then lie along the glass, and it goes up it
                turn, climb, roll, glide = 0.0, 1.1, 0.0, False
                if self.out > 14 or y > self.top - 1.2 * bl or (self.speed > .5 and room > 2.0):
                    self.out, self.stuck = 0.0, 0.0
            else:                                                    # "rest": wings held until the wall has pushed it off, then the turn on one wing
                glide, roll = self.out < 3.0, 0.0
                if self.out >= 3.0:
                    self.spin = float(np.sign(B.wrap((1 if np.sin(self.yaw) >= 0 else -1) * np.pi / 2 - self.yaw)) or 1.0)
                    if _inward(self.yaw) < -.2 or self.out > 25:
                        self.out, self.spin, self.stuck = 0.0, 0.0, 0.0
        self.want = (turn, float(self.base), float(np.clip(climb, -.5, 1.2)), float(roll), bool(glide), self._room(), self.spin)
        self.urge = np.zeros(3)

    def after(self):
        """Once the water has answered: the tail lies along where its root has been."""
        self.trail.append(self.pos + self.A[:, 2] * (B.ROOT_Z * self.bl))
        if len(self.trail) > 420:
            del self.trail[:60]
        if len(self.trail) % 4 == 0:
            self.tail_k = self._towed()

    def record(self) -> dict:
        """As Manta.record, with the two steering twists: `pect` carries the roll twist in radians as turns (so 0 is none, and the old motion's
        records mean none), the third slow value the pitch twist, 1 = TRIM_FULL."""
        return {"phase": self.phase, "amp": .5 * (self.left + self.right) / 1.3, "bend": np.clip(.5 * (self.left - self.right) / SWEEP_FULL, -1, 1),
                "pamp": self.held, "pect": self.roll_trim % 1.0, "k": (self.tail_k[0], self.tail_k[1], float(np.clip(self.pitch_trim / TRIM_FULL, -1, 1)))}

    def body(self, P):
        lean = float(np.clip(.5 * (self.left - self.right), -SWEEP_FULL, SWEEP_FULL))      # as the record can say it, so films and Unreal agree
        mid = .5 * (self.left + self.right)
        Q = M.tail(M.stroke(P, self.phase, mid + lean, mid - lean, self.held, pitch_trim=self.pitch_trim, roll_trim=self.roll_trim), P, self.tail_k)
        return Q * self.bl @ self.A.T + self.pos


class Water:
    """All the swimming mantas of a tank as one set of bodies, stepped together once a tick. The glass and the sand are what a wing meets if
    the steering failed: a springy wall on its edges and its end, never a move."""

    GLASS, WALL, EDGE, SKIN = -.10, 10.0, .05, .12             # metres: where the glass begins to press; how stiff a wall is (rad/s); a wing's own half thickness

    def __init__(self, mantas, tank, seed=0):
        n, per = len(mantas), 4 * (STRIPS + 1)
        self.mantas, self.per = mantas, per
        self.p = W.Pieces(np.repeat(np.arange(n), per))
        self.wings = Wings(self.p, slice(0, n * per), n, [m.bl for m in mantas])
        self.wings.phase[:] = np.random.default_rng([seed, 11]).uniform(0, 1, n)
        self.wings.shape()
        self.swim = W.Swim(self.p, [m.pos for m in mantas], [m.A for m in mantas], sink=self.wings.mass * W.G * HEAVY,
                           righting=self.wings.mass * W.G * METACENTRE * self.wings.L)
        self.swim.start(np.array([-m.A[:, 2] * m.speed for m in mantas]))
        self.motor = WingMotor(self.wings, [m.base for m in mantas])
        self.who = np.arange(n)
        felt = np.repeat(self.wings.mass + .25 * self.p.mn[: n * per].reshape(n, -1).sum(1), per)      # a wing meets a wall flat on: with much of its water
        self.stiff, self.damp = felt * self.WALL ** 2 / 4, felt * 2 * self.WALL / 4      # ... nose on, with about four of its edge points
        # what meets a wall is a section's leading or trailing edge, or the wing's very end, and the pieces that carry its mass sit well
        # inside those (0.4 m behind the nose): each one's press is shared between the section's two pieces so that it acts where it is
        # along the chord (the far piece is pulled)
        c0, c1 = MASS_AT
        share = lambda c: ((c1 - c) / (c1 - c0), (c - c0) / (c1 - c0))                   # of the fore, aft piece, for a place on the chord
        self.edges = np.array([share(0.0), share(1.0)])
        self.at_tip = np.array(share(AXIS))
        ns = self.wings.ns
        self.tip_piece = np.array([[j * per + 2 * (ns - 1), j * per + 2 * (2 * ns - 1)] for j in range(n)])      # each wing's last section's fore piece
        self.floor, self.top = tank["floor"] + .06, tank["surface"]
        for m in mantas:
            m.top, m.low, m.glass, m.span_up = tank["surface"], tank["floor"], self.GLASS, self.wings.reach[:2]
        # the outer half of a wing bends: the sand presses it half as hard as the body. (Pressed as hard, the tips, which lie behind the
        # body's middle, kicked the tail up on every downstroke and held the nose in the sand.) The glass does not give
        out = np.abs(self.p.r[: n * per, 0]).reshape(n, per)
        self.soft = (1 - .5 * np.clip((out / out.max(1, keepdims=True) - .3) / .4, 0, 1)).ravel()[0::2]
        self.pressed, self.press = 0.0, np.zeros(n)            # for the checks: the hardest any wall pressed last step, newtons; and on each manta
        self.rise = np.zeros(n)

    def step(self, dt):
        sw, p, mo, wg = self.swim, self.p, self.motor, self.wings
        for j, m in enumerate(self.mantas):
            mo.turn[j], mo.speed[j], mo.climb[j], mo.bank[j], mo.glide[j], mo.room[j], mo.spin[j] = m.want
        mo.sense(sw, self.who, dt)
        mo.act(dt)
        push = np.zeros((len(p.owner), 3))
        wg.loads(sw, self.who, dt, push)
        o = p.owner
        at = sw.X[o] + np.einsum("eij,ej->ei", sw.R[o], p.r)
        v = sw.xi[o, :3] + np.cross(sw.xi[o, 3:], at - sw.X[o])
        wall = np.zeros_like(at)
        stiff, damp = self.stiff[0::2], self.damp[0::2]

        def press(e, ev, stiff, damp, soft):
            f = np.zeros_like(e)
            for axis, way, past, give in ((2, -1.0, e[:, 2] + self.EDGE - self.GLASS, 1.0), (1, 1.0, self.floor - (e[:, 1] - self.EDGE), soft)):
                f[:, axis] += way * give * np.where(past > 0, np.maximum(stiff * past - damp * way * ev[:, axis], 0), 0)
            return f

        for share in self.edges:
            f = press(share[0] * at[0::2] + share[1] * at[1::2], share[0] * v[0::2] + share[1] * v[1::2], stiff, damp, self.soft)
            wall[0::2] += share[0] * f
            wall[1::2] += share[1] * f
        # ... and each wing's end, which reaches further down (and out) than any section's middle
        tp = self.tip_piece.ravel()
        own = o[tp]
        tip = sw.X[own] + np.einsum("eij,ej->ei", sw.R[own], wg.tip.reshape(-1, 3))
        f = press(tip, sw.xi[own, :3] + np.cross(sw.xi[own, 3:], tip - sw.X[own]), self.stiff[tp], self.damp[tp], .5)
        wall[tp] += self.at_tip[0] * f
        wall[tp + 1] += self.at_tip[1] * f
        self.press = np.abs(wall).reshape(len(self.mantas), -1, 3).sum(1).max(1)
        self.pressed = float(self.press.max())
        # the surface is no wall: what is lifted out of the water weighs what it weighs. (As a lid it pressed the upstroke's tips down, which
        # lie behind the body's middle, and the nose with them up: a manta sat wedged under it at 35 degrees for minutes.) A wing tip breaks
        # the surface freely, as theirs do; the body cannot follow it out
        wall[:, 1] -= p.mu[: len(at)] * W.G * np.clip((at[:, 1] - self.top) / self.SKIN, 0, 1)
        for j, m in enumerate(self.mantas):                     # another animal's skin within BUMP: pressed apart, the whole body alike
            if m.met is not None and m.met[1] < BUMP:
                way, gap = m.met
                e = slice(j * self.per, (j + 1) * self.per)
                closing = min(float(sw.xi[j, :3] @ way), 0.0)
                wall[e] += way * (self.stiff[e] * 4 / self.per * (BUMP - gap) - self.damp[e] * 4 / self.per * closing)[:, None]
            m.met = None
        sw.step(dt, push=push + wall)
        self.rise += (sw.xi[:, 1] - self.rise) * np.clip(dt * mo.hz * 2, 0, 1)      # over half a beat: the stroke's own heave is not where it is going
        for j, m in enumerate(self.mantas):
            m.pos, m.A = sw.X[j].copy(), sw.R[j].copy()
            fwd = mo.fwd[j]                         # where it is heading, the beat's nod evened out: what it steers by
            m.yaw, m.pitch, m.bank, m.w = float(np.arctan2(fwd[0], -fwd[2])), float(mo.pitch[j]), float(mo.roll[j]), float(-mo.even2[j, 1])
            m.speed, m.phase, m.held, m.hold = float(max(mo.uq[j], .05)), float(wg.phase[j]), float(wg.held[j]), float(mo.hold[j])
            m.left, m.right, m.pitch_trim, m.roll_trim = float(wg.left[j]), float(wg.right[j]), float(wg.pitch_trim[j]), float(wg.roll_trim[j])
            m.rise, m.pressed = float(self.rise[j]), float(self.press[j])
            m.after()


SwimManta.Water = Water
