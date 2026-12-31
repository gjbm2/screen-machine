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
comes up) and one up, one down (a weak roll). What keeps it from sliding
sideways is its trunk, an eighth of its span deep, and the fin on its tail's root (KEEL, FIN): without them it had no hold on the water that way,
swapped ends in a gentle turn and slid along at half a metre a second.

Lengths in body lengths (snout to tail root) until multiplied by `metres`; nose -Z, back +Y, right wing +X, as bigtank_manta.
"""
from __future__ import annotations

import numpy as np
from numba import njit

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
EASE = .45                                      # seconds, each of two lags: how the beat dies away into a rest and comes back
EASE_BACK = .8                                   # ... and how it comes back (at .45 its wing's end was jerked half as hard again as in a plain stroke)
FAST = 1.3                                     # how much faster than its present speed's own rate it may beat
GAIT = ((.28, .50), (.38, .68), (.49, .80), (.63, .95), (.75, 1.0))      # lengths a second it means to go: the size of its stroke. (The travel
                                               # drawn is the measured mean, .824 lengths, +- .225: Fish 2016)
SLOWEST = .27                                  # Hz
SPIN = .7, .45                                  # the turn on the spot: the middle size of the two strokes, and the beat, Hz. The inner wing all but still, the
#                                               outer at 1.3: from rest 69 degrees in 3 s and 121 in 5, within 1.2 m (checks/fromrest.py)
STALL = np.radians(18)
DRAG = .020          # at no lift, on the wing's area: a smooth body of this shape is about .012, and the mouth, gills, head fins and tail add to it.
                     # With it the animal goes 2.2 lengths a beat at every speed, which meets the measured line (Fish 2016: 0.189 + 0.223 x
                     # lengths a second, a loose fit) at 0.8 lengths a second; at 0.5 it beats 0.23 Hz where the line says 0.30
SIDE = .010          # sliding along its own span, a wing: its skin only (the trunk is KEEL)
KEEL = ((-.34, .035), (-.12, .055), (.12, .045), (.34, .020))      # the trunk side on: (lengths behind its middle, area in lengths squared) (checks/side.py)
KEEL_DRAG = .8                                 # of a trunk that broad, side on (a round one is 1.1, a lens .4)
FIN = (.50, .20)                               # where the dorsal fin and the tail's root are, lengths behind the middle, and how high they stand together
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


@njit(cache=True)
def _stroke(phase, left, right, held, pull, roll, L, C, bend, tw, q2, glide, ii, ww, axis, dz, b0, was, Q, read, pr, pt, pn, pb, out_t, out_n, out_b, tip):
    """The drawn stroke (bigtank_manta.stroke) at the wings' section points for every manta, and each section's two pieces written from it.
    `C`: ROOT.. the drawing's constants (Wings.C). Plain loops, compiled; Wings.__init__ checks it against the drawing before anything swims."""
    n, ns, nr = len(phase), axis.shape[0], len(bend)
    LAG_, SKEW_, K0, K1, TWIST_, FEATHER_, HALF_, m0, m1, read_at, corner = C
    d = HALF_ / (nr - 1)
    th, X, Y, down = np.empty(nr), np.empty(nr), np.empty(nr), np.empty(nr)
    t, b, nn, chord = np.empty(3), np.empty(3), np.empty(3), np.empty(3)
    for f in range(n):
        for w in range(2):
            side = -1.0 if w == 0 else 1.0
            amp = (left[f] if w == 0 else right[f]) * (1 - held[f])
            feather = TWIST_ * amp * (1 + FEATHER_ * .5 * (1 - amp + np.sqrt((1 - amp) ** 2 + corner ** 2)))
            trim = pull[f] + side * roll[f]
            for i in range(nr):
                a = 2 * np.pi * (phase[f] - LAG_ * i / (nr - 1))
                a += SKEW_ * (1 - np.cos(a))
                down[i] = np.sin(a)
                th[i] = (K0 * bend[i] * np.cos(a) + K1 * bend[i]) * amp + glide[i] * held[f]
            X[0] = Y[0] = 0.0
            for i in range(1, nr):
                m = .5 * (th[i] + th[i - 1])
                X[i], Y[i] = X[i - 1] + d * np.cos(m), Y[i - 1] + d * np.sin(m)
            for s in range(ns):
                e = w * ns + s
                for k in range(4):
                    i, g = ii[s, k], ww[s, k]
                    h = 1 - g
                    x, y, tt = X[i] * h + X[i + 1] * g, Y[i] * h + Y[i + 1] * g, th[i] * h + th[i + 1] * g
                    u = (tw[i] * (feather * down[i] + trim)) * h + (tw[i + 1] * (feather * down[i + 1] + trim)) * g
                    fore = -.05 * amp * (q2[i] * down[i] * h + q2[i + 1] * down[i + 1] * g)
                    y2, z2 = dz[s, k] * np.sin(u), dz[s, k] * np.cos(u)
                    Q[f, e, k, 0] = side * (x - np.sin(tt) * y2)
                    Q[f, e, k, 1] = y + np.cos(tt) * y2
                    Q[f, e, k, 2] = axis[s, k] + z2 + fore
                sq = 0.0
                for c in range(3):
                    chord[c] = (Q[f, e, 1, c] - Q[f, e, 0, c]) * L[f]
                    sq += chord[c] ** 2
                sq = np.sqrt(sq)
                dot = 0.0
                for c in range(3):
                    t[c] = chord[c] / sq
                    b[c] = (Q[f, e, 3, c] - Q[f, e, 2, c]) * side
                    dot += b[c] * t[c]
                bb = 0.0
                for c in range(3):
                    b[c] -= dot * t[c]
                    bb += b[c] ** 2
                bb = np.sqrt(bb)
                for c in range(3):
                    b[c] /= bb
                nn[0], nn[1], nn[2] = t[1] * b[2] - t[2] * b[1], t[2] * b[0] - t[0] * b[2], t[0] * b[1] - t[1] * b[0]
                j = b0 + 2 * (f * 2 * ns + e)
                for c in range(3):
                    lead = Q[f, e, 0, c] * L[f]
                    was[f, e, c] = read[f, e, c]
                    read[f, e, c] = lead + read_at * chord[c]
                    pr[j, c], pr[j + 1, c] = lead + m0 * chord[c], lead + m1 * chord[c]
                    pt[j, c] = pt[j + 1, c] = out_t[f, e, c] = t[c]
                    pn[j, c] = pn[j + 1, c] = out_n[f, e, c] = nn[c]
                    pb[j, c] = pb[j + 1, c] = out_b[f, e, c] = b[c]
            for c in range(3):
                tip[f, w, c] = Q[f, w * ns + ns - 1, 3, c] * L[f]


@njit(cache=True)
def _loads(R, xi, read, was, moved, dt, t, n, b, area, chord, rate, slope, aspect, drag, side_drag, rho, flow, has_flow, share0, share1, added, pr, b0, stall, sep0, sep1,
           out, alpha, thrust, lift, metres, keel, keel_drag, fin):
    """Lift, drag, the trunk's and the fin's hold sideways and the stalled sections' lost couple, as Wings.loads says, added to `out` (E, 3), newtons in the world."""
    nf, ns2 = read.shape[0], read.shape[1]
    vb, wb, v, way = np.empty(3), np.empty(3), np.empty(3), np.empty(3)
    up, f3, cp, dd = np.empty(3), np.empty(3), np.empty(3), np.empty(3)
    for f in range(nf):
        for i in range(3):
            vb[i] = R[f, 0, i] * xi[f, 0] + R[f, 1, i] * xi[f, 1] + R[f, 2, i] * xi[f, 2]
            wb[i] = R[f, 0, i] * xi[f, 3] + R[f, 1, i] * xi[f, 4] + R[f, 2, i] * xi[f, 5]
        speed = max(np.sqrt(vb[0] ** 2 + vb[1] ** 2 + vb[2] ** 2), .15)
        k = max(np.pi * abs(rate[f]) * chord[f] / speed, 1e-6)
        kept = abs(1 - .165 / (1 - .0455j / k) - .335 / (1 - .3j / k))
        thrust[f] = lift[f] = 0.0
        # the trunk side on, by cross-flow, and the fin at its end, by its lift (a low one: half of pi times its height squared, Jones). Felt by the
        # two middle sections' pieces, shared so that it acts where it is along the body
        L = metres[f]
        for q in range(len(keel) + 1):
            z = (keel[q, 0] if q < len(keel) else fin[0]) * L
            aside = vb[0] + wb[1] * z
            if q < len(keel):
                y = -.5 * rho * keel_drag * keel[q, 1] * L * L * abs(aside) * aside
            else:
                y = -.5 * rho * np.pi / 2 * (fin[1] * L) ** 2 * speed * aside / max(1.0, 2.5 * abs(aside) / speed)
            for e in (0, ns2 // 2):
                j = b0 + 2 * (f * ns2 + e)
                far = (z - pr[j, 2]) / (pr[j + 1, 2] - pr[j, 2])
                for i in range(3):
                    out[j, i] += .5 * y * (1 - far) * R[f, i, 0]
                    out[j + 1, i] += .5 * y * far * R[f, i, 0]
        for e in range(ns2):
            r = read[f, e]
            v[0] = vb[0] + wb[1] * r[2] - wb[2] * r[1]
            v[1] = vb[1] + wb[2] * r[0] - wb[0] * r[2]
            v[2] = vb[2] + wb[0] * r[1] - wb[1] * r[0]
            if moved:
                for i in range(3):
                    v[i] += (r[i] - was[f, e, i]) / dt
            if has_flow:
                for i in range(3):
                    v[i] -= R[f, 0, i] * flow[f, e, 0] + R[f, 1, i] * flow[f, e, 1] + R[f, 2, i] * flow[f, e, 2]
            along = v[0] * b[f, e, 0] + v[1] * b[f, e, 1] + v[2] * b[f, e, 2]
            for i in range(3):
                v[i] -= along * b[f, e, i]
            q = np.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2)
            flat = v[0] * n[f, e, 0] + v[1] * n[f, e, 1] + v[2] * n[f, e, 2]
            a = np.arctan2(-flat, -(v[0] * t[f, e, 0] + v[1] * t[f, e, 1] + v[2] * t[f, e, 2]))
            alpha[f, e] = a
            x = min(max((abs(a) - (stall - .06981317)) / .27925268, 0.0), 1.0)
            st = x * x * (3 - 2 * x)
            sa, ca = np.sin(a), np.cos(a)
            att = slope[e] * kept * sa * ca
            cl = (1 - st) * att + st * 2 * sa * ca
            cd = drag + (1 - st) * att * att / (np.pi * aspect * .9) + st * 2 * sa * sa
            nw = 0.0
            for i in range(3):
                way[i] = v[i] / max(q, 1e-9)
                nw += n[f, e, i] * way[i]
            ul = 0.0
            for i in range(3):
                up[i] = n[f, e, i] - nw * way[i]
                ul += up[i] ** 2
            ul = max(np.sqrt(ul), 1e-9)
            p = .5 * rho * area[f, e] * q * q
            s = .5 * rho * side_drag * area[f, e] * abs(along) * along
            for i in range(3):
                f3[i] = p * (cl * up[i] / ul - cd * way[i]) - s * b[f, e, i]
            thrust[f] -= f3[2]
            lift[f] += f3[1]
            j = b0 + 2 * (f * ns2 + e)
            gone = min(max((abs(a) - sep0) / (sep1 - sep0), 0.0), 1.0)
            if gone > 0:
                m = -gone * added[f, e] * flat
                cp[0] = m * (n[f, e, 1] * v[2] - n[f, e, 2] * v[1])
                cp[1] = m * (n[f, e, 2] * v[0] - n[f, e, 0] * v[2])
                cp[2] = m * (n[f, e, 0] * v[1] - n[f, e, 1] * v[0])
                dl = 0.0
                for i in range(3):
                    dd[i] = pr[j + 1, i] - pr[j, i]
                    dl += dd[i] ** 2
                way[0] = (cp[1] * dd[2] - cp[2] * dd[1]) / dl
                way[1] = (cp[2] * dd[0] - cp[0] * dd[2]) / dl
                way[2] = (cp[0] * dd[1] - cp[1] * dd[0]) / dl
            else:
                way[0] = way[1] = way[2] = 0.0
            for i in range(3):
                g = R[f, i, 0] * f3[0] + R[f, i, 1] * f3[1] + R[f, i, 2] * f3[2]
                h = R[f, i, 0] * way[0] + R[f, i, 1] * way[1] + R[f, i, 2] * way[2]
                out[j, i] += g * share0 - h
                out[j + 1, i] += g * share1 + h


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
        self.keel, self.fin = np.array(KEEL), np.array(FIN)
        self.phase, self.left, self.right, self.held = np.zeros(n), np.ones(n), np.ones(n), np.zeros(n)
        self.pitch_trim, self.roll_trim = np.zeros(n), np.zeros(n)
        self.C = lambda: (float(M.LAG), float(M.SKEW), float(M.K[0]), float(M.K[1]), float(M.TWIST), float(M.FEATHER), float(M.HALF), *MASS_AT, READ_AT, float(getattr(M, "CORNER", 0.0)))
        self._ii, self._dzc = np.ascontiguousarray(self._i, np.int64), np.ascontiguousarray(self._dz)
        self.Q, self.steps = np.zeros((n, 2 * ns, 4, 3)), 0
        self.read, self.read_was, self.t, self.n, self.b = (np.zeros((n, 2 * ns, 3)) for _ in range(5))
        self.tip, self.alpha = np.zeros((n, 2, 3)), np.zeros((n, 2 * ns))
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
        self.steps = 1                                                                  # (what it was before that is not how it moved)

    def drawn(self):
        """M.stroke() of the rest points for every manta: (n, 2 ns, 4, 3) body lengths."""
        self.shape()
        return self.Q.copy()

    def shape(self):
        """Write this step's pieces from the drawn stroke."""
        p = self.p
        _stroke(self.phase, self.left, self.right, self.held, self.pitch_trim, self.roll_trim, self.L, self.C(), self._bend, self._twist, self._q2, self._glide,
                self._ii, self._w, self._axis, self._dzc, self.at.start or 0, self.read_was, self.Q, self.read, p.r, p.t, p.n, p.b, self.t, self.n, self.b, self.tip)
        self.steps += 1

    def beat(self, hertz, dt):
        self.rate = np.broadcast_to(np.asarray(hertz, float), (self.f,)) * (1 - self.held)
        self.phase += np.asarray(hertz) * dt
        self.shape()

    def loads(self, swim: W.Swim, who, dt, out, water=None):
        """Add this step's lift and drag, newtons in the world, to `out` (E, 3): the core's `push`. `who`: these mantas' bodies in the swim.

        PAST THE STALL the flow has left the section, and with it goes the ideal couple that swings a plate broadside to its motion. The core's
        added mass gives that couple at every angle (P x v, P = the section's water times its speed flat on): at 30 degrees it is several times
        a stalled plate's (checks/stall_couple.py), and a manta that had slowed nose up under the surface, or nose down on the sand, was held
        there for minutes whatever its wings did. So the couple is taken out again as the angle goes from SEPARATES[0] to SEPARATES[1], as a
        pair of forces on the section's two pieces."""
        R, xi = np.ascontiguousarray(swim.R[who]), np.ascontiguousarray(swim.xi[who])
        flow = _NO_FLOW
        if water is not None:
            at = swim.X[who][:, None] + np.einsum("fij,fsj->fsi", R, self.read)
            flow = np.ascontiguousarray(water(at.reshape(-1, 3)), float).reshape(at.shape)
        _loads(R, xi, self.read, self.read_was, self.steps > 1, dt, self.t, self.n, self.b, self.area, self.chord, np.ascontiguousarray(self.rate, float), self.slope, self.aspect,
               self.drag, SIDE, W.RHO, flow, water is not None, *SHARE, self.added, self.p.r, self.at.start or 0, STALL, *SEPARATES, out, self.alpha, self.thrust, self.lift,
               self.L, self.keel, KEEL_DRAG, self.fin)


_NO_FLOW = np.zeros((1, 1, 3))


# what a motor holds for each manta: what is wanted of it, its gains, what it senses, what it is doing
_WANTS = ("turn", "speed", "climb", "bank", "loop", "glide", "room", "spin", "back", "fixed", "fixed_amp")
_GAINS = {"roll_first": 0.0, "round_hard": 2.0, "due_lag": 2.0,  "bank_most": 1.5, "turn_bank": 0.55, "hard_bank": 0.43, "hard_pull": 1.0, "roll_rate": 1.35, "k_roll": 2.42, "k_p": 0.35, "k_ri": 0.09, "twist_most": 0.8, "twist_hold": 0.4,
          "k_tn": 0.26, "amp_bank": 0.7, "k_pitch": 2.92, "k_trim": 0.51, "k_climb": 0.8, "pull_most": 0.8, "round": 1.2, "k_yaw": 0.92,
          "yaw_gain": 1.42, "k_slip": 1.53, "slip_bank": 0.19, "ease_off": 0.8, "pull_least": 0.71, "both": 1.8, "both_slow": 0.25, "pull_slow": 0.4, "pull_high": 0.4, "swift_at": 0.7, "slow": 0.3, "no_push": 0.93,
          "k_drag": 0.04, "k_lean": 0.12, "nose_yaw": 1.22, "lean_most": 0.49, "lean_rate": 0.59, "learn": 0.12, "far_at": 0.06, "turn_rate": 0.3, "over": 2.5, "lean_by": 1.0, "pace": 1.0, "k_hill": 1.8, "k_up": 1.6, "k_down": 0.6}      # found by checks/tune.py
_STATE = ("u0", "L", "hz", "u", "uq", "trim", "hold", "slip", "roll", "level", "pitch", "banked", "hand", "lean", "side", "bend", "amp", "size", "swing", "ease", "run", "push", "started", "v_amp", "v_bend", "v_banked", "v_pull", "v_roll", "v_lean", "v_held", "due",
          "f0", "f1", "f2", "r0", "r1", "r2", "a0", "a1", "a2", "e0", "e1", "e2")
_MOTOR = np.dtype([(k, "f8") for k in (*_WANTS, *_GAINS, *_STATE)])


@njit(cache=True)
def _slew(now, to, most):
    return now + min(max(to - now, -most), most)


@njit(cache=True)
def _clip(v, lo, hi):
    return min(max(v, lo), hi)


@njit(cache=True)
def _follow(now, pace, to, most, soon, dt):
    """(now, pace) a step later: it goes to `to` as a muscle moves a limb, by a push. Its pace is never set, only pushed: towards one that takes it there in
    about `soon` seconds, that nears `most` a second for a long way and never meets it, and that dies away as it arrives, so that it does not go past.
    (At a fixed rate it started and stopped dead: "abrupt", owner, 24 Dec, of the sharks.)"""
    pace += (most * np.tanh((to - now) / (soon * most)) - pace) * (1 - np.exp(-dt / (.25 * soon)))
    return now + pace * dt, pace


@njit(cache=True)
def _sense(S, R, xi, dt):
    for f in range(len(S)):
        s = S[f]
        w0, w1, w2 = -R[f, 0, 2], -R[f, 1, 2], -R[f, 2, 2]
        k = _clip(dt * s.hz, 0.0, 1.0)                                                   # about one beat: the body pitches and heaves within it
        if s.started == 0:
            s.f0, s.f1, s.f2 = w0, w1, w2
        s.f0, s.f1, s.f2 = s.f0 + (w0 - s.f0) * k, s.f1 + (w1 - s.f1) * k, s.f2 + (w2 - s.f2) * k
        q = np.sqrt(s.f0 ** 2 + s.f1 ** 2 + s.f2 ** 2)
        s.f0, s.f1, s.f2 = s.f0 / q, s.f1 / q, s.f2 / q
        ahead = xi[f, 0] * w0 + xi[f, 1] * w1 + xi[f, 2] * w2
        s.u += (ahead - s.u) * k
        s.uq += (ahead - s.uq) * min(dt / 1.5, 1.0)
        s.pitch = np.arcsin(_clip(s.f1, -1.0, 1.0))
        s.roll = np.arctan2(-R[f, 1, 0], R[f, 1, 1])                                     # right wing down
        s.level = np.arcsin(_clip(-R[f, 1, 0], -1.0, 1.0)) * (-1.0 if R[f, 1, 1] < 0 else 1.0)      # the same, and it means something upside down
        s.slip += (xi[f, 0] * R[f, 0, 0] + xi[f, 1] * R[f, 1, 0] + xi[f, 2] * R[f, 2, 0] - s.slip) * _clip(4 * k, 0.0, 1.0)     # to its own right, m/s
        a0 = R[f, 0, 0] * xi[f, 3] + R[f, 1, 0] * xi[f, 4] + R[f, 2, 0] * xi[f, 5]        # turning rates about its own right, up and tail
        a1 = R[f, 0, 1] * xi[f, 3] + R[f, 1, 1] * xi[f, 4] + R[f, 2, 1] * xi[f, 5]
        a2 = R[f, 0, 2] * xi[f, 3] + R[f, 1, 2] * xi[f, 4] + R[f, 2, 2] * xi[f, 5]
        g = 1.0 if s.started == 0 else _clip(4 * k, 0.0, 1.0)
        s.r0, s.r1, s.r2 = s.r0 + (a0 - s.r0) * g, s.r1 + (a1 - s.r1) * g, s.r2 + (a2 - s.r2) * g
        # for its nose, the same with the beat's own nod taken out (two halves of a beat): a reflex that chased the nod made it twice as big
        h = _clip(2 * k, 0.0, 1.0)
        s.a0, s.a1, s.a2 = s.a0 + (a0 - s.a0) * h, s.a1 + (a1 - s.a1) * h, s.a2 + (a2 - s.a2) * h
        s.e0, s.e1, s.e2 = s.e0 + (s.a0 - s.e0) * h, s.e1 + (s.a1 - s.e1) * h, s.e2 + (s.a2 - s.e2) * h
        s.started = 1.0


@njit(cache=True)
def _act(S, phase, left, right, held, pull_, roll_, dt):
    for f in range(len(S)):
        s = S[f]
        want, spinning, looping = max(s.speed, 0.0), s.spin != 0, s.loop != 0
        # THE GAIT. The slower it means to go, the shallower the stroke (the whole drawn one from .75 lengths a second, eight tenths at its
        # cruise, half at .28) with the feathering kept (bigtank_manta.FEATHER), so that it goes on beating evenly (checks/gaitmap.py: so it
        # nods 2 to 4 degrees at a cruise, where the full stroke at that speed nods 7). The rate is the measured line's for that speed
        # (Fish 2016: 0.189 + 0.223 lengths a second), times what it has learnt this speed takes, and never under SLOWEST: slower than that
        # its wings stall and it stops. Slower still it rests at the top of a stroke, as they do
        s.push = _clip(s.push + s.learn * (1 - held[f]) * (want - s.uq) / s.u0 * dt, -.5, .5)      # (it learns nothing about its beat while it rests)
        far = _clip((want - s.uq - s.far_at) / .25, 0.0, 1.0)                                 # far below the speed it wants: getting going, not cruising
        effort = _clip(1 + s.push + s.k_hill * _clip(s.climb - .03, 0.0, .4) + (.35 + (s.k_up - .35) * far if want > s.uq else s.k_down) * (want - s.uq) / s.u0, .5, 1.8)
        v, amp = want / s.L, 1.0
        for i in range(len(GAIT) - 1):
            if v < GAIT[i + 1][0]:
                amp = GAIT[i][1] + (GAIT[i + 1][1] - GAIT[i][1]) * max((v - GAIT[i][0]) / (GAIT[i + 1][0] - GAIT[i][0]), 0.0)
                break
        over = min(abs(s.banked) / 1.0, 1.0) if s.bank == s.bank and s.bank != 0 else 0.0
        amp += (1 - amp) * s.amp_bank * over                                             # held on its side it needs the whole stroke
        amp += (1 - amp) * _clip((s.climb - .08) / .2, 0.0, 1.0)              # and uphill, where it lifts its weight in water: on a cruise's stroke it stopped
        # (uphill as asked, not as its nose happens to point: beating harder because its nose was too high stood it up further, and slow under the
        # surface it hung there nose up: seeds 11, 26; checks/pullslow.py)
        if want > s.uq + .30:
            amp = max(amp, min(amp + 1.5 * (want - s.uq - .30), 1.0))               # getting up to speed from nearly nothing takes the whole stroke
        amp = min(amp * s.pace ** -.8, 1.0)
        amp = min(amp, max(s.room, .8) if abs(s.roll) > 2.0 else s.room)                                                           # and never more than the walls leave room for
        # (one manta beats a little quicker and shallower than the next at the same speed)
        hz = max((.189 + .223 * v) * effort * s.pace, SLOWEST)
        # ... but no faster than the water it is moving through lets its wings grip. A slow manta that beat at nearly twice its rate stalled
        # its wings and was pitched up by its own stroke beyond what the pull could answer. At FAST times the rate its present speed goes with
        # it still gains speed from rest. (With its nose below where it is asked the stroke's own lift is wanted: a steep climb beats as it likes)
        # (and nose well up as well: slow under the surface it had not the grip to bring it down: checks/fromrest.py)
        low = _clip(max(s.climb - s.pitch, s.pitch - s.climb - .12) / .2, 0.0, 1.0)
        hz = min(hz, (FAST + (1.8 - FAST) * low) * s.pace * (.189 + .223 * max(s.uq, 0.0) / s.L))
        if spinning:
            amp, hz = SPIN[0], SPIN[1]
        if s.fixed == s.fixed:
            hz = s.fixed
        if s.fixed_amp == s.fixed_amp:
            amp = s.fixed_amp
        s.amp, s.v_amp = _follow(s.amp, s.v_amp, amp, .6, .35, dt)
        s.hz += (hz - s.hz) * _clip(dt / 1.5, 0.0, 1.0)
        # a rest: from the end of an upstroke the beat slows as it grows shallow, both through two lags, and comes back the same way (the beat
        # used to stop within one frame: owner, 24 Dec). It runs on about a third of a stroke meanwhile and lies still near the top
        beat = phase[f] % 1
        top = .72 < beat < .90
        rest = (s.glide != 0 or (s.uq > 1.3 * want + .06 and s.fixed != s.fixed)) and not spinning
        s.hold = 1.0 if rest and (top or s.hold > 0) else 0.0
        lag = EASE if s.hold > 0 else EASE_BACK
        s.ease += (s.hold - s.ease) * dt / .1
        s.v_held += ((s.ease - held[f]) / lag - 2 * s.v_held) * dt / lag                  # (the two lags as one push: a rest cut short changed its pace in one step, for they differ)
        held[f] = _clip(held[f] + s.v_held * dt, 0.0, 1.0)
        s.run = 1 - held[f]
        roll_rate, pitch_rate, yaw_rate = -s.r2, s.e0, -s.r1                             # right wing down, nose up, nose right
        sr, cr = np.sin(s.roll), np.cos(s.roll)
        # IT STEERS AS A WING THAT BANKS DOES: three ways to turn its body, each with a control of its own, and what is wanted of the nose shared
        # between two of them by how far over it lies. Level, the pull lifts the nose and the unequal sweep turns it; on its side the pull
        # turns it along the horizon and it is the sweep that holds the nose up (without that a bank past 45 degrees dived it, 0.6 to 1 m/s,
        # whatever the pull did)
        # 1. THE ROLL, by twisting the wings against each other. A turn is flown banked, and the bank is most of the turn: flat, the unequal
        # wings turn it 7 degrees a second; at 30 to 40 degrees of bank, 17. Left to come (or go) by itself the bank took up to ten seconds,
        # and a manta asked to turn from the glass went on into it
        ask = 0.0 if s.bank != s.bank else s.bank
        # (Turning hard with the nose falling it went into a spiral dive, 25 degrees a second and 40 down, sliding half a metre a second: so as the
        # nose drops below where it is wanted, or the body slides, the turn is eased until it is flying again)
        fall = _clip((s.climb - s.pitch - .10) / .25, 0.0, 1.0) + _clip((abs(s.slip) / max(s.uq, .3) - .22) / .25, 0.0, 1.0)
        # (The hardest turns are for something close: there the pull comes at once and little is eased. Come slow and nose up out of a climb it had turned
        # 20 degrees after six seconds, now 70: checks/noseturn.py. A gentle one builds up, and does not go past what was asked)
        hard = _clip((abs(s.turn) - .23) / .04, 0.0, 1.0)
        due_lag, rounded = s.due_lag + (.5 - s.due_lag) * hard, s.round + (s.round_hard - s.round) * hard
        s.bend, s.v_bend = _follow(s.bend, s.v_bend, s.turn * (1 - (s.ease_off + (.4 - s.ease_off) * hard) * min(fall, .85)), 1.5 * s.turn_rate, .12, dt)
        undoing = s.turn * s.due < 0 or abs(s.turn) < abs(s.due)                                  # (it lets go of a turn at once: only building one up takes its time)
        s.due += (s.turn - s.due) * min(dt / (.25 if undoing else due_lag), 1.0)                              # the turn it can have by now: it is this that what it feels is held against, not the turn it is still coming to
        # (and with the nose above where it is wanted it lies further over, so that the same pull lifts it less)
        lay = 0.0 if looping or spinning else _clip(ask + np.sign(s.bend) * min(abs(s.bend) / .23, 1.0) ** s.lean_by * (s.turn_bank + s.hard_bank * _clip((abs(s.bend) - .20) / .06, 0.0, 1.0)) * (1 - min(abs(ask) / .5, 1.0)) + s.over * _clip((s.uq / s.u0 - .6) / .2, 0.0, 1.0) * np.sign(s.bend) * _clip((abs(s.bend) - .19) / .06, 0.0, 1.0) * _clip(s.pitch - s.climb - .08, 0.0, .5) - s.slip_bank * _clip(s.slip / max(s.uq, .3), -.5, .5), -s.bank_most, s.bank_most)
        s.banked, s.v_banked = _follow(s.banked, s.v_banked, lay, s.roll_rate, .12, dt)
        off = (s.banked - s.roll + np.pi) % (2 * np.pi) - np.pi
        if looping:
            off = -s.level
        over_back = _clip((abs(s.roll) - 1.8) / .5, 0.0, 1.0)                           # on its back: it rolls on the way it is rolling, with all it has
        if over_back > 0 and abs(off) > 2.2 and roll_rate * off < 0 and abs(roll_rate) > .05:
            off = -off
        s.hand = _clip(s.hand + s.k_ri * off * dt, -.4, .4) if abs(s.banked) > .03 else s.hand * (1 - min(dt / .7, 1.0))
        # (Twist also drags the raised wing back, which on its side lifts the nose: held strongly it stood the body up, slowed it, and the roll
        # was lost with the speed. So the strong twist is for rolling, a lesser one for holding, and less still while the nose is high)
        most = s.twist_hold + max(s.twist_most - s.twist_hold, 0.0) * _clip((abs(off) - .2) / .3, 0.0, 1.0)
        twist = _clip(s.k_roll * off - s.k_p * roll_rate + s.hand, -most, most) - s.k_tn * _clip(s.pitch - s.climb, -.5, .5) * sr * abs(sr)
        # (and a slow one swims first and steers after: with every control hard over its wings give no thrust, and it never got going again)
        grip = 1.0 if spinning else 1 - s.slow * _clip(1.3 - s.uq / (.6 * s.u0), 0.0, 1.0)
        # 2. THE PITCH, by twisting them together. A banked turn's own pull is given at once (left to be learnt it wound the pull up, and the
        # body shot upwards as the turn ended)
        # (lying over, a push on the nose is a push out of its own turn: a manta told to turn and to go down did neither. It goes down after)
        # (but not for ever: with its nose 7 degrees too high it begins to push all the same, or a long turn stood it up under the surface)
        # (nor in its hardest turn: there a push swung its nose the wrong way for five seconds, into the glass. It lies over and pulls; the height can wait)
        hard = _clip((abs(s.turn) - .19) / .06, 0.0, 1.0)
        lift = _clip(s.k_climb * (s.climb - s.pitch), -.5 * (1 - s.no_push * min(abs(sr) / .35, 1.0) * (1 - (1 - hard) * _clip((s.pitch - s.climb - .12) / .2, 0.0, 1.0))), .5)
        if hard > 0 and lift < 0:
            lift *= 1 - s.hard_pull * hard * min(abs(sr) / .25, 1.0)
        # (a banked turn's pull comes on with the turn. While the turn is eased for a falling nose it stays: gone as well, the nose went on falling. With the
        # nose up it goes with the turn: left on, it stood the body up at the wall)
        eased = _clip(s.bend, min(s.due, 0.0), max(s.due, 0.0))
        pitching = s.loop if looping else lift * cr + (eased + (s.due - eased) * _clip((s.climb - s.pitch) / .10, 0.0, 1.0)) * sr
        s.trim = _clip(s.trim + s.k_trim * (pitching - pitch_rate) * dt, -min(.3, s.pull_slow + .3 * _clip((s.uq / s.u0 - s.swift_at) / .35, 0.0, 1.0)), .15)
        pull = s.k_pitch * (pitching - pitch_rate) + s.trim + rounded * max(s.bend * sr, 0.0) * _clip(1 + lift / .15, 0.0, 1.0)
        # (A wing twisted by both at once stalls, and the slower it goes the sooner: at 0.4 m/s, nose pushed down and rolled at full strength, one
        # wing let go, the roll went the wrong way and its drag kept it slow. So what the two may come to together shrinks with its speed)
        swift = _clip((s.uq / s.u0 - s.swift_at) / .35, 0.0, 1.0)
        both, down = s.both_slow + (s.both - s.both_slow) * swift, s.pull_slow + (s.pull_least - s.pull_slow) * swift
        both += (1.0 - min(both, 1.0)) * over_back
        # (stopped, it is the stroke alone that moves water over its wings, and lying over or nose down it needs all it has to right itself)
        fallen = _clip((.45 - s.uq / s.u0) / .15, 0.0, 1.0) * max(_clip((abs(s.roll) - .45) / .3, 0.0, 1.0), _clip((-.15 - s.pitch) / .15, 0.0, 1.0))
        both += max(.95 - both, 0.0) * fallen
        # (but with its nose well up a slow one must bring it down before anything: left there it hung under the surface at 0.2 m/s for minutes)
        high = _clip((s.pitch - max(s.climb, -.1) - .1) / .3, 0.0, 1.0) * (1 - hard * min(abs(sr) / .25, 1.0))
        # (But the roll into a hard turn comes before the nose: come slow and nose up over a ledge, all its twist went on bringing the nose down, and
        # asked to turn from a wall it lay level for four seconds)
        first = s.roll_first * hard * _clip((abs(off) - .2) / .3, 0.0, 1.0)
        # (and lying further over than it wants, righting itself comes before the pull. On its side the pull only turns it, so the turn was
        # had without the bank, and the twist got what the pull left: at half a metre a second, a tenth. Seed 8: asked for 20 degrees of bank
        # it lay at 75 to 100 along the wall, sinking, for ten seconds, and stalled)
        first = max(first, _clip((abs(off) - .3) / .3, 0.0, 1.0) * (abs(s.roll) > abs(s.banked)))
        down = max(down, s.pull_high * high) * (1 - first)
        # (and the same the other way up: nose down in the sand it had a third of the pull it needed, and ploughed along there for minutes)
        sunk = max(_clip((min(s.climb, .1) - s.pitch - .15) / .3, 0.0, 1.0), s.back * _clip((s.climb - s.pitch) / .2, 0.0, 1.0))
        pull_[f], s.v_pull = _follow(pull_[f], s.v_pull, _clip(pull, -min(down, max(.6 * both, s.pull_high * high) * (1 - first)), max(min(s.pull_most * grip, .6 * both) * (1 - first), (.55 + .25 * s.back) * sunk)), 2.0, .12, dt)
        most = max(min(s.twist_most, max(both - abs(pull_[f]), .05)) * grip, .5 * s.back)                # (a wing twisted by both at once stalls, and drags its side back)
        roll_[f], s.v_roll = _follow(roll_[f], s.v_roll, _clip(twist, -.4, .4) * _clip((abs(s.roll) - .25) / .35, 0.0, 1.0) if spinning else _clip(twist, -most, most), 2.0, .12, dt)      # (turning on the spot it only rolls itself level)
        # 3. THE YAW, by one wing sweeping wider than the other (Fish 2018: the outer wing sweeps 1.7 times the inner)
        # (and its nose follows the way it is really going: a body with no keel that yawed faster than its path bent slid along sideways)
        yawing = 0.0 if looping else s.bend * cr - s.nose_yaw * lift * sr * abs(sr) + s.k_slip * _clip(s.slip / max(s.uq, .3), -.5, .5)
        felt = yawing if looping else yawing + (eased - s.bend) * cr
        s.side = _clip(s.side + s.k_lean * (felt - yaw_rate) * dt, -.2, .2) if abs(sr) > .35 else s.side * (1 - min(dt / 1.5, 1.0))
        lean = yawing / s.yaw_gain + s.k_yaw * (felt - yaw_rate) + s.side + s.k_drag * roll_[f]      # (the twist that rolls it drags the raised wing back)
        if spinning:
            lean = s.spin * SPIN[0]
        wide = s.amp - .1 if spinning else min(s.lean_most * grip, s.amp - .1)                                              # the narrower wing still beats a little
        s.lean, s.v_lean = _follow(s.lean, s.v_lean, _clip(lean, -wide, wide), 1.5 * s.lean_rate, .2, dt)
        s.size += (s.amp - s.size) * dt / .35                                            # and the size of its stroke changes without a corner
        s.swing += (s.lean - s.swing) * dt / .2
        left[f], right[f] = s.size + s.swing, s.size - s.swing


class WingMotor:
    """What a manta does with its wings to get what it wants.

    Wants in, one of each for every manta, set whenever its mind changes:
        turn   radians a second, positive to its right. It gets up to about .31 (18 degrees a second: a circle 2.3 m in radius at cruise)
        speed  m/s. The stroke's size and rate follow; well above what is asked it pauses at the top of a stroke
        climb  radians, the nose's angle above level. Held to within a few degrees from -.5 to 1.2
        glide  True: wings held from the top of the next stroke
        bank   radians, right wing down, beyond the turn's own (nan or 0: leave the bank to the turn)
        loop   radians a second of pitching instead of holding a climb. The body cannot loop: it reaches about 65 degrees nose up and climbs
        room   the most of its stroke that the walls leave it; spin  +-1: get off a wall: swim hard, turning that way
    Out, written to the wings each step: the beat's rate, the pause, each wing's sweep (`left`, `right`), `pitch_trim`, `roll_trim`.
    Read back by whoever draws it: wings.phase, .left, .right, .held, .pitch_trim, .roll_trim (the stroke's own arguments).

    Everything it holds is one table, a row a manta (`S`): its wants, its gains (_GAINS: one of each for every manta, so that a check can try
    many at once) and its state; each column is an attribute here (motor.turn, motor.roll ...). The work is two compiled loops over the rows.
    Gains measured: aquarium/handover/wip/manta-swim/."""

    def __init__(self, wings: Wings, cruise):
        self.s, n = wings, wings.f
        self.S = np.zeros(n, _MOTOR)
        for k in _MOTOR.names:
            setattr(self, k, self.S[k])
        for k, v in _GAINS.items():
            self.S[k] = v
        self.u0[:], self.L[:] = cruise, wings.L
        self.speed[:] = self.uq[:] = self.u0
        self.hz[:] = M.beat_hz(self.u0 / wings.L)
        self.bank[:] = self.fixed[:] = self.fixed_amp[:] = np.nan      # `fixed`: for the checks, a beat rate (and size) held whatever the speed
        self.room[:] = self.amp[:] = self.size[:] = self.run[:] = 1.0
        self.trim[:], self.S["push"] = -.10, .04                       # what they come to at a cruise
        self.hands = None                                              # for the checks: called last, to set the wings by hand

    @property
    def fwd(self):
        """Where each is heading, the beat's nod evened out."""
        return np.stack([self.f0, self.f1, self.f2], 1)

    @property
    def rates(self):
        return np.stack([self.r0, self.r1, self.r2], 1)

    def sense(self, swim: W.Swim, who, dt):
        _sense(self.S, np.ascontiguousarray(swim.R[who]), np.ascontiguousarray(swim.xi[who]), dt)

    def act(self, dt):
        s = self.s
        _act(self.S, s.phase, s.left, s.right, s.held, s.pitch_trim, s.roll_trim, dt)
        if self.hands is not None:
            self.hands(self)
        s.beat(self.hz * self.run, dt)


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

from aquarium.tools import bigtank_ahead as A_, bigtank_behave as B, bigtank_open as O                    # noqa: E402  (the behaviour: what a manta wants)
from aquarium.tools.bigtank_shark_swim import current                                 # noqa: E402
from aquarium.tools.bigtank_tail import Towed, wire                                     # noqa: E402

# What turning away from a wall takes this body, measured from a cruise (checks/turns.py: the hardest turn asked; the least kind of four places
# in the beat, from level and from a bank the other way): for a wall it is heading at by each angle, how much further in its middle goes
OUT_ANGLE = np.radians([0, 15, 30, 45, 60, 75, 90])
OUT_NEED = np.array([.20, .49, 1.70, 2.34, 2.91, 3.39, 3.86])      # metres at OUT_SPEED, from level
OUT_BACK = np.array([4.0, 5.34, 6.63, 6.73, 6.56, 6.03, 5.21])     # ... and from the hardest turn the other way
OUT_SPEED = .79
UP_ANGLE, UP_NEED = np.radians([0, 12, 22, 35, 50]), np.array([0, .29, .46, 1.13, 2.0])        # a dive pulled out: degrees below level, metres more down
DOWN_ANGLE, DOWN_NEED = np.radians([0, 11, 21, 29, 45]), np.array([0, .24, .44, .55, 1.6])      # a climb put over: degrees above level, metres more up
EARLY = 1.2                                    # it begins with this many times the water the turn needs
TURN_MOST = .28                                # rad/s: the hardest turn it asks of itself
LAPS = (0.0, -8.0, 5.0, 3.0)                   # where it is put when the world begins (bigtank._on_ring), and nothing else: it follows no round
CROSS, CROSS_EVERY = .22, 70.0                 # rad/s and seconds: now and then it goes across the tank and round the other way (bigtank_open.Mind)
CRUISE_TURN, SIGHT, KEEN, WANDER = .14, 24.0, .1, .3       # its way through open water (bigtank_open.Mind): the hardest turn it cruises with, how many
                                               # seconds ahead it sees a wall, how strongly it likes the lit front water, how much its heading wanders
FOLDS, TIP_BEARS = (.08, .2), .2               # a wing folds against a wall from this share of its length on; and how hard its end bears on the sand
TIP_GIVE = .03                                  # how hard a wall presses a wing's outer half and its end, against the body: they bend
ANSWER_LAG = 2.6                               # and how many seconds it takes to answer, at its cruise
TURNS = np.array([0, .046, .076, .103, .138, .22, .35]), np.array([0, .06, .10, .14, .18, .23, .28])       # rad/s: a turn it makes, and what must be
#                                                asked for it (checks/leanturn.py, hardturn.py). A cruise's leans it 25 degrees at the most, the hardest 45
SPARE = .45                                    # metres it counts itself larger to the look ahead: an oval round a body leaves out the beat and the swing of a
#                                                tail, and two that expected 13 to 32 cm between them came within 2 to 7 (checks/nearpass.py)
HARD_LAG, UNDO = 1.7, .08                       # a hard turn: the seconds it takes to come, and how fast a turn the other way is undone first, rad/s each second (checks/undo3.py. The
#                                                old .03 gave up the good side after one second's dodge, and took it round by the glass)
SURE, SURE_CALM, LATE = .26, .30, .35           # rad/s, and seconds: the turn it counts on for when it must turn away, dodging or on its own way, and how late it begins
HARD = .24                                     # rad/s: the hardest it counts on
NOSE_UP = 8.0                                  # seconds more to answer for each radian its nose is up over .1: slow and nose up it needs 5 to 11 m to
#                                                turn away (2.6 to 4.5 since it pulls and never pushes in a hard turn) where a cruise needs 2 to 4 (checks/hardturn.py), so it does not climb steeply out of the way
BACK_TO, BACK_FOR, NOSE_BACK = .25, 24.0, .5    # off a wall it is stopped at: how much further than a wing's length it sinks back, for how long at most (s), and its nose's height for it (rad)
NOSE_ROLL, ROLL_OFF = .30, 1.0
STOP = .03                                      # metres: no part of the drawn body comes nearer to the glass (Water._hard)
CARRIES = 3.0                                   # seconds of its climb it goes on for once it means to stop climbing
RISES = .75                                     # the share of its steepest climb it likes best in a hard turn from a wall
MIRROR = 0.0                                    # how much of the mirror of its own way round it counts on the other making (1: each takes half)
PASS = .3                                       # what turning left of its wish costs, for each unit of a meeting with one that weighs it back: the tie-break
DEEP = 2.0                                      # a meeting it cannot quite avoid goes on costing more the deeper it is, for one it gives way to (6.0 made it worse on
                                                # seeds 8, 11, 22, 25, 26 than the 1.4 to 2.2 m a name clash in bigtank_ahead._weigh gave it by mistake)
STEADY = 2.5                                    # how much more than the others it keeps to a dodge once chosen: two mantas swapped sides five times in six seconds, and met
ROOMY, ROOMED = 2.0, .25                        # metres of water past a hard turn from a wall it likes to keep, and what a metre less costs as a share of SHORT
SHORT, CHANGE = 40.0, 8.0                       # what a metre too little before a wall costs on the way out from it, in the look ahead's units, and changing sides: a wall is
                                                # certain, a meeting eight seconds off is not (at 6 it swam at a wall it was turning away from, for an animal it might have met)
LEANS = 1.0                                     # radians it leans in the hardest turn it makes: what it needs of water over the sand and the ledges for one
OVER_ROCK = 1.0                                 # metres more it keeps over a rock than over the sand: room for a hard turn there, its lower wing down
HOLD, SPARED = 2.0, .25                         # seconds of a turn it means to make that it must still be able to get out of, and the metres of water left then
PACE = .10                                     # how much quicker and shallower the smaller beats than the larger, each side of the middle
NEARING_TURN = .12                              # rad/s: it comes round for the glass no harder than this
FAR_FROM_GLASS = 8.0                            # metres: further off than this an urge for the glass first brings it nearer
EAGER, PATIENCE = 6.0, 100.0                    # with an urge for the glass it likes the front this much more; and for so long, then it forgets it
REST_EVERY = 9.0                              # seconds between its rests on a stroke, about
UNDOES = 2.0                                    # seconds that a turn goes on, in all, while it is being undone
ALONG_IN = .05                                  # radians that it heads in at the glass meanwhile: lying over it slides down and off a little
BELLY = .85                                      # radians it lies over there
NEAR_GLASS, ROLL_FOR = 1.3, 5.0                 # it does it only with its nearer wing's end this near, metres; and for so long, seconds
TRIM_FULL = 1.0                                # radians of pitch twist that fill the record's third slow value (the motor uses up to .8 of either twist)
SWEEP_FULL = .3                                # how much wider one wing sweeps than the other at the record's full `bend` (the move shader's own .3)
BERTH = 1.2                                    # metres between skins at which it starts to get clear of another animal
SOFT = .8                                      # m/s2: the most that a touch may do to a body. It leans it away; it never throws it
BUMP = .25                                     # metres between skins inside which two bodies press each other apart
CLEAR_FULL = 1.2                               # the world's wish (m/s) at which its lap is forgotten
LOOK = 8.0                                     # seconds it looks ahead for another animal on its way
AIR = .45                                      # metres of water over or under another animal that it wants beyond both their thicknesses
TIP_UP = .35                                   # radians it rolls to lift a wing off an animal that lies under it
BOXED = .8                                     # metres of water beyond another animal, to the sand, the glass or the air, under which it cannot give way itself
LIGHTLY = .6                                   # how much of that it does for an animal smaller than itself


def _inward(yaw):
    """How far a heading points in at the glass, radians: 0 along it, negative away."""
    return float(np.arcsin(np.clip(-np.cos(yaw), -1, 1)))


def _out(yaw, bank, side):
    """How much further in at the glass it goes, metres at OUT_SPEED, if it turns out now to its right (+1) or left (-1)."""
    go = float(-yaw - np.pi / 2 if side > 0 else yaw - np.pi / 2) % (2 * np.pi)      # radians still to turn before it runs along the glass
    if go > 1.5 * np.pi:                                                               # it points away already, on that side
        return 0.0
    back = float(np.clip(-side * bank / .6, 0, 1))
    at = lambda table: float(np.interp(go, OUT_ANGLE, table)) if go < np.pi / 2 else float(table[-1]) * (1 - np.cos(go))
    return at(OUT_NEED) + back * (at(OUT_BACK) - at(OUT_NEED))


@njit(cache=True)
def _meeting(x, y, z, yaw, pitch, speed, w, ox, oy, oz, oyaw, opitch, ospeed, ow, wide, tall, look):
    """How near two animals come in the next `look` seconds if each keeps its speed, its climb and its turning: (the least distance between
    them as a share of `wide` across and `tall` up, when, and the gap then: x, y, z from the first to the second)."""
    best = (9.0, 0.0, 0.0, 0.0, 0.0)
    t = 0.0
    while t <= look:
        a, b = yaw + .5 * w * t, oyaw + .5 * ow * t                                      # the chord of each arc (near enough for eight seconds)
        ca, cb = speed * np.cos(pitch) * t * np.sinc(.5 * w * t / np.pi), ospeed * np.cos(opitch) * t * np.sinc(.5 * ow * t / np.pi)
        gx = ox + cb * np.sin(b) - x - ca * np.sin(a)
        gz = oz - cb * np.cos(b) - z + ca * np.cos(a)
        gy = oy + ospeed * np.sin(opitch) * t - y - speed * np.sin(pitch) * t
        d = np.sqrt((gx * gx + gz * gz) / (wide * wide) + gy * gy / (tall * tall))
        if d < best[0]:
            best = (d, t, gx, gy, gz)
        t += .4
    return best


def _asks(turn):
    """What to ask of the body for this turn, rad/s."""
    return float(np.sign(turn) * np.interp(abs(turn), *TURNS))


def _makes(asked):
    return float(np.sign(asked) * np.interp(abs(asked), TURNS[1], TURNS[0]))


@njit(cache=True)
def _best_out(pos, yaw, pitch, w, speed, lag, size, over, hard, steepest, short0, short1, side, was, climbed, tracks, sizes, sand, air, rocks, shares, mutual, pass_right):
    best, take, best_climb = 1e18, side, 0.0
    mine, base = np.empty((A_.TRACK, 4)), np.empty((A_.TRACK, 4))
    A_._track(pos, yaw, pitch, w, speed, w, pitch, lag, 8.0, base)              # as it is going: the other meets its way round from that (A_._weigh)
    for s in (-1.0, 1.0):
        short = short0 if s < 0 else short1
        for c in A_.CLIMBS:
            climb = c * steepest
            total = SHORT * short + (CHANGE if was != 0 and s != was else 0.0) + (.2 if s != side else 0.0) + 1.5 * (c - RISES * min(max((air - pos[1] - over[1] - 1.0) / 1.0, 0.0), 1.0)) ** 2 + .2 * ((climb - climbed) / steepest) ** 2 + (4.0 if climb < -.01 else 0.0)
            A_._track(pos, yaw, pitch, w, speed, s * hard, climb, lag + max(-s * w, 0.0) / UNDO, 8.0, mine)      # (against the turn it is in, that turn is undone first: weighed as
                                                                                                 # coming in HARD_LAG, the other side won, and it hung banked the old way for 5 s: seed 21)
            meet = 0.0
            for j in range(len(tracks)):
                worst = 0.0
                for k in range(A_.TRACK):
                    ox, oy, oz = tracks[j, k, 0], tracks[j, k, 1], tracks[j, k, 2]
                    if mutual[j] > 0:
                        ox, oy, oz = ox - mutual[j] * (mine[k, 0] - base[k, 0]), oy - mutual[j] * (mine[k, 1] - base[k, 1]), oz - mutual[j] * (mine[k, 2] - base[k, 2])
                    dx, dy, dz = mine[k, 0] - ox, mine[k, 1] - oy, mine[k, 2] - oz
                    far = np.sqrt(dx * dx + dy * dy + dz * dz) + 1e-9
                    if far > 7.0:
                        continue
                    gap = far - A_._reach(size, mine[k, 3], dx / far, dy / far, dz / far) - A_._reach(sizes[j], tracks[j, k, 3], dx / far, dy / far, dz / far)
                    want = A_.WATER + A_.UNSURE * k * A_.STEP
                    if gap < want:
                        much = (want - gap) / want
                        worst = max(worst, (min(much, 3.0) ** 2 + (DEEP if shares[j] >= 1.0 else 0.0) * max(much - 3.0, 0.0)) * np.exp(-k * A_.STEP / 6.0))
                total += A_.YIELD * shares[j] * worst
                if mutual[j] >= 0:
                    meet = max(meet, worst)
            total += pass_right * meet * (1.0 if s < 0 else 0.0)                 # (to its right, as in the look ahead)
            for k in range(A_.TRACK):
                bad = max(sand + A_.SAND + over[1] - mine[k, 1], 0.0) + max(mine[k, 1] + over[1] + A_.SAND - air, 0.0)
                if len(rocks):
                    bad += A_._into(mine[k, 0], mine[k, 1], mine[k, 2], mine[k, 3], over, rocks)
                total += 2.0 * bad * np.exp(-k * A_.STEP / 3.0) * A_.STEP
            if total < best:
                best, take, best_climb = total, s, climb
    return take, best_climb


class SwimManta(B.Manta):
    """A manta of the tank that moves only by its wings. What it wants is as its kind's (bigtank_behave.Manta: its laps, and by its own chance a
    sweep along the glass, a climb beside it, a turn in front of it), done the way this body can. Each step that becomes a turn, a speed, a
    climb and a bank for its motor; where it then is, is the water's answer (Water.step).

    BEFORE EVERY WISH COME THE WALLS. This body turns slowly (15 to 19 degrees a second, a circle 2.4 m in radius, and only while it beats),
    so it knows what a turn away takes it (OUT_NEED, measured) and never has less water than that between it and the glass for the way it
    is heading; the same for the sand under a dive and the surface over a climb. Then come the other animals: it looks along both their paths
    and passes over or under in good time, lightly for the small ones."""

    in_water = True
    judges = True                                  # it takes a wish whoever is at the glass just then: it gets there half a minute later, and looks first (_begin)
    deep = DEEP
    reciprocal, pass_right, mirror = True, property(lambda self: PASS), property(lambda self: MIRROR)       # with another of its own: each takes half, and passes to its right (bigtank_ahead._weigh)
    behind_yields, steady = True, property(lambda self: STEADY)           # its look ahead: coming up on another from behind it gives way; and it keeps to the side it chose
    sees_others = True                             # it is handed the other animals each step (bigtank.World._move)
    ahead = None                                   # the tank's look ahead, when the world gives it one
    hardest, steepest, lag = HARD, .18, 1.8   # what it can do, for that: rad/s, radians, seconds before a turn asked for is a turn made
    slide = 0.0                                    # m/s to its own right, now: for the checks
    heave = 0.0                                    # the body heaves by itself now: nothing is added to where it is
    berth = BERTH

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.A = B.turn(self.yaw, 0.0, 0.0)
        # turn (rad/s, to its right), speed, climb (rad), bank beyond the turn's own, glide, the most stroke the walls leave room for, the
        # turn on the spot (+-1)
        self.want = (0.0, self.base, 0.0, 0.0, False, 1.0, 0.0, 0.0)
        self.urge, self.left, self.right, self.pitch_trim, self.roll_trim = np.zeros(3), 1.0, 1.0, 0.0, 0.0
        self.top, self.low, self.glass, self.span_up = 9.0, -9.0, -.10, (.33, .31)      # its Water says where they are, and how far a wing's end swings
        self.asks, self.asks_pace, self.close = [0.0, 0.0, 0.0], [0.0, 0.0, 0.0], 0.0      # turn, climb and roll as it asks them, and how fast each is changing
        self.pushed = 0.0                                            # seconds since another animal had it off its own way, counted down
        self.leg, self.spent, self.tilt = 0, False, 0.0      # along the glass: 0 going upstream, 1 slanting in, 2 along it; its roll given up; its bank, the beat's rocking out
        self.rise, self.pressed, self.stuck, self.off = 0.0, 0.0, 0.0, 0.0
        self.clear, self.met, self.walled = np.zeros(3), None, 0.0
        # what it does about another animal on its way: radians round it, metres over it, the wing held off it (radians of roll), how much of
        # its stroke it keeps
        self.aside, self.over, self.tip, self.shy = 0.0, 0.0, 0.0, 1.0
        self.looks = 3 if self.sense > 0 else 0
        self.room = O.ROOM                                           # the walls: the world sets it, and may change it at any time
        self.mind = O.Mind([int(1e3 * abs(self.pos[0])), int(1e3 * abs(self.pos[2])), int(1e3 * self.level)], CRUISE_TURN, .5 * self.span + .7, SIGHT, KEEN, WANDER, 15.0, self.lag, CROSS, CROSS_EVERY)
        self.out = 0.0, 0.0                                          # that side, and the climb past the others, as last weighed (_out)
        self.way_out = 0.0                                           # the side it is getting out from the glass by, while it is: +1 its right
        self.shun = 0.0                                              # the side another animal keeps it from turning to just now: +1 its right
        self.way = self._way = 0.0                                   # the turn it is making for itself, rad/s
        self.rest, self.resting, self.nearing = 5.0, False, False
        self.rocks, self.ground = np.empty((0, 6)), -9.0
        self.backed, self.rolling = 0.0, False                       # getting off a wall: for how long, and whether it has come to its roll

    @property
    def half(self):
        """Half of its size sideways, up and along, metres, wings as they beat; and SPARE more, for what the look ahead cannot foresee."""
        return .5 * self.span + SPARE, .42 * self.bl * max(self.left, self.right) * (1 - self.held) + .12 * self.bl + SPARE, .60 * self.bl + .5 * SPARE

    def nudge(self, v):
        """The world's last resort (two skins too near): a wish to go that way, not a push."""
        self.urge = np.asarray(v, float)

    def bump(self, way, gap):
        """The nearest other skin: `gap` metres off, `way` pointing from it to this one. Inside BUMP the bodies press apart (Water.step)."""
        self.met = (np.asarray(way, float), float(gap))

    # ------------------------------------------------------------------------------------------------ what it wants

    def _on(self, eager=1.0):
        """Nothing in particular: it goes on through open water (bigtank_open)."""
        if self.looks % 6 == 0:                                      # with its look about it, ten times a second
            self.mind.lag = self._late()
            # (with a wish for the glass, and far from it, it goes that way: to anywhere along it, as it goes across the tank at other times. Its liking for
            # the front reaches some eight metres, and from the back of a tank 22 m deep it never came: checks/sweeps.py)
            if eager > 1 and self.pos[2] < self.glass - FAR_FROM_GLASS:
                eager = 1.0
                if not self.nearing or self.mind.over <= 0:
                    s = 1.0 if self.pos[0] < 0 else -1.0             # (on a slant, towards the emptier side: come nose on it had to be turned from the glass by the walls' rule)
                    self.nearing, self.mind.aim = True, np.array([float(np.clip(self.pos[0] + s * self.mind.rng.uniform(.7, 1.3) * (self.glass - 3.0 - self.pos[2]), .75 * self.room[0], .75 * self.room[1])), self.glass - 3.0])
                self.mind.over = 14.0
            elif self.nearing:
                self.nearing = False
                self.mind.over = min(self.mind.over, 0.0) if eager > 1 else self.mind.over
            self._way = self.mind.turn(self.pos, self.yaw, self.speed, .1, self.room, eager, self.w, self.shun if not self.nearing or abs(self.shun) > .5 else 0.0)
            if self.nearing:
                self._way = float(np.clip(self._way, -NEARING_TURN, NEARING_TURN))
        self.way += (_asks(self._way) - self.way) * (1 / 60 / .6)
        # (there, it slants in to it and follows it: left to its mind it went along four metres off, and forgot)
        if self.plan and self.plan[0][1] in ("sweep", "climb") and self.pos[2] > self.glass - 6.5 and abs(_inward(self.yaw)) < 1.0:
            s = 1.0 if np.sin(self.yaw) >= 0 else -1.0
            if (self.room[1] - self.pos[0] if s > 0 else self.pos[0] - self.room[0]) > 5.0:
                return s * (np.pi / 2 + float(np.clip(.25 * (self.glass - .5 * self.span - .9 - self.pos[2]), -.3, .5)))
        return self.yaw + self.way / 1.1

    def _late(self):
        """Seconds before a turn it asks of itself is a turn it makes, for its own way and the walls: with a margin, and more when it is slow, for
        then its wings grip less."""
        return ANSWER_LAG + 3.5 * float(np.clip(1 - self.speed / self.base, 0, .4)) + NOSE_UP * float(np.clip(self.pitch - .1, 0, .4))

    def _begin(self, others):
        """An urge has come. It acts on it only when where it is and how it is heading already make it the natural next thing, and forgets it if
        that does not come within its patience. Nothing is flown to a mark first."""
        due, do, arg = self.plan[0]
        if not due:                                                  # just told
            self.plan[0] = due, do, arg = self.t + PATIENCE, do, arg
        if self.t > due:
            self.plan.pop(0)
            return
        x, y, z = self.pos
        s, inward, x0, x1 = (1 if np.sin(self.yaw) >= 0 else -1), _inward(self.yaw), self.room[0], self.room[1]
        ahead = (x1 - x) if s > 0 else (x - x0)                      # metres of glass before it
        along = abs(inward) < .6 and z > -4.8 and self.speed > .7 * self.base and abs(self.pitch) < .35
        will = inward + s * self.w * UNDOES                          # how far in it will be heading once it has undone the turn it is in
        ok = {"sweep": along and -.05 < will < .30 and self.glass - z < NEAR_GLASS + .5 * self.span and ahead > 5.0 and y - self.low > .5 * self.span * .8 + .3,
              "climb": along and ahead > 4.5 and y < self.low + .55 * (self.top - self.low),
              "bank": .45 < inward < 1.2 and -6.5 < z < -3.0 and ahead > 3.5}.get(do, False)
        if ok and do != "bank":                                      # another animal on that stretch of glass: not now
            ok = not any(o is not self and o.pos[2] > -3.5 and -1.5 < s * (o.pos[0] - x) < 5.5 for o in others)
        if ok:
            self.plan.pop(0)
            self.do, self.arg, self.stage, self.since, self.leg, self.spent = do, s, 0, 0.0, 1, False

    def _alongside(self, s, line):
        """The heading that slants in to `line` (a depth) and then follows the glass towards s."""
        if self.leg == 1 and abs(B.wrap(self.yaw - s * np.pi / 2)) < .6 and self.pos[2] > line - 1.6:
            self.leg = 2
        return s * (np.pi / 2 + float(np.clip(.32 * (line - self.pos[2]), -.4, .55)))

    def _mind(self, others=()):
        """What it is about: (heading, height, roll towards the glass, steepest climb, glide)."""
        if self.do == "lap" and self.plan:
            self._begin(others)
        x, y, z = self.pos
        bl, span, s = self.bl, self.span, self.arg
        if self.do == "sweep":
            # BY THE GLASS. It has come round close to it, leaning out of its curve as it does anywhere, its belly already half to the glass: now it lies right
            # over, holds that along the glass for a few seconds, and goes off on the turn that leaves it. (It was once to go on along the glass to a
            # spot and roll there: by then it was always a metre or two further off: checks/sweeps.py.) It does not know where the TVs are (owner, 24 Dec)
            if self.since > ROLL_FOR or _inward(self.yaw) < -.6:
                self.do = "lap"
            return s * (np.pi / 2 + ALONG_IN), y, -s * BELLY, .3, False
        if self.do == "climb":                                       # beside the glass and up it, as steep as it goes
            if self.stage == 0 and self.leg == 2:
                self.stage, self.since = 1, 0.0
            if self.stage == 1:
                if y + CARRIES * self.speed * max(np.sin(self.pitch), 0.0) > self.top - 1.1 * bl or self.since > 10:      # (by where its climb will carry it: nose 60 degrees up it went on a metre past, to the surface, and lay there)
                    self.do = "lap"
                return s * np.pi / 2, self.top, 0.0, 1.0, False
            if self.since > 15:
                self.do = "lap"
            return self._alongside(s, self.glass - (.5 * span + .45)), y, 0.0, .3, False
        if self.do == "bank":                                        # it is heading in at the glass: on until its own room for a turn is gone, then round hard
            if self.stage == 0 and (self.walled > .05 or z > -(.5 * span + 2.2) or self.since > 8):
                self.stage, self.since = 1, 0.0
            if self.stage == 0:
                return self.yaw, y, 0.0, .3, False
            if _inward(self.yaw) < -.6 or self.since > 12:
                self.do = "lap"
            return self.yaw - s * 1.2, y, 0.0, .3, False
        self.rest -= 1 / 60                                          # now and then it rests on a stroke for a few seconds
        if self.rest < 0:
            self.resting = not self.resting
            self.rest = float(self.mind.rng.uniform(2.5, 6.0) if self.resting else self.mind.rng.exponential(REST_EVERY) + 4)
        return self._on(EAGER if self.plan else 1.0), self.level, 0.0, .3, self.resting

    def _see(self, others, dt):
        """Another animal on its way: it looks along both their paths and passes over or under, whichever it already is, or round it where the
        sand or the air is that way. Early, so that a little is enough; all of it for one larger than itself, part for a smaller one it is
        coming up on, none for one behind it."""
        self.looks += 1
        if self.looks % 6 == 0:                                      # ten times a second, each manta on a step of its own
            aside = over = lean = 0.0
            shy = 1.0
            for o in others:
                if o is self:
                    continue
                gap = o.pos - self.pos
                flat = float(np.hypot(gap[0], gap[2]))
                if flat > 11:
                    continue
                # one lying over or under a wing now: that wing is held off it (up from one below) and the stroke kept out of the water between
                near = 1 - (flat - .3 * o.span) / (.5 * self.span + .3)
                between = abs(gap[1]) - .12 * self.span - o.thick
                if near > 0 and between < 1.0:
                    side = float(np.clip(1.5 * (gap @ self.A[:, 0]) / (.5 * self.span), -1, 1))
                    lean += (1.0 if gap[1] > 0 else -1.0) * side * min(2 * near, 1.0) * float(np.clip(1.0 - between, 0, 1)) * TIP_UP
                    shy = min(shy, float(np.clip(.45 + .7 * between, .45, 1.0)))
                if self.ahead is not None:                           # the rest is the tank's own look ahead (bigtank_ahead), below
                    continue
                f = -o.A[:, 2]
                thick = max(.16 * self.span, .5 * self.span * abs(np.sin(self.tilt))) + .1
                wide, tall = .5 * (self.span + o.span) + .7, thick + o.thick + AIR
                d, when, gx, gy, gz = _meeting(*self.pos, self.yaw, self.pitch, self.speed, self.w, *o.pos, float(np.arctan2(f[0], -f[2])),
                                               float(np.arcsin(np.clip(f[1], -1, 1))), float(o.speed), float(getattr(o, "w", 0.0)), wide, tall, LOOK)
                if d >= 1:
                    continue
                share = 1.0
                if o.rank <= self.rank:
                    share = LIGHTLY if -(gap @ self.A[:, 2]) > -.3 * np.linalg.norm(gap) else 0.0
                way = -float(np.sign(gy)) or 1.0                     # over (1) or under (-1) it
                # a smaller one gives way itself, unless it cannot: boxed in between this one and the sand (or the air), it is this one that goes
                boxed = (o.pos[1] - o.thick - self.low < BOXED) if way > 0 else (self.top - o.pos[1] - o.thick < BOXED)
                if boxed or self.glass - o.pos[2] < .5 * o.span + BOXED and self.pos[2] < o.pos[2]:
                    share = 1.0
                share *= min(1.0, 1.5 * (1 - d) + .25)
                room = (self.top - .45 * self.span - .3 - self.pos[1]) if way > 0 else (self.pos[1] - self.low - .5 * self.span * .6 - .3)
                lift = way * min(max(tall - abs(gy), 0.0) * 1.2 + .1, 1.4)
                if abs(lift) > room:
                    lift = way * max(room, 0.0)
                    side = float(np.sign(gx * self.A[0, 0] + gz * self.A[2, 0])) or 1.0
                    aside -= side * .6 * share
                over = lift * share if abs(lift * share) > abs(over) else over
            self._aside, self._over, self._lean, self._shy = float(np.clip(aside, -.7, .7)), over, float(np.clip(lean, -TIP_UP, TIP_UP)), shy
        if self.looks > 12:
            self.tip += (self._lean - self.tip) * min(dt / .5, 1.0)
            self.shy += (self._shy - self.shy) * min(dt / .4, 1.0)      # (but not past what its speed needs, in step: slow, it kept half a stroke beside another
                                                                         # under the wall rule, fell from .57 to .21 m/s and could not turn: seed 21)
            self.aside += (self._aside - self.aside) * min(dt / .7, 1.0)
            self.over += (self._over - self.over) * min(dt / .7, 1.0)

    def _out(self, clear, side, spared, climb):
        """(side, climb): the hard turn away from a wall that meets the others least. A side the walls leave no water on is weighed only if the other is no better."""
        a, tracks, sizes, share, mutual = self, [], [], [], []
        mine = np.array(A_._sizes(tuple(map(float, a.half)), a.pitch, a.bank)); reach = float(a.speed) * A_.SEEN + mine.max()
        for o in self.ahead.animals:
            if o is a or np.linalg.norm(o.pos - a.pos) > reach + o.speed * A_.SEEN + max(o.half) + 1.0:
                continue
            ot, oc = getattr(o, "steering", (o.w, o.pitch)); t = np.empty((A_.TRACK, 4))
            A_._track(tuple(map(float, o.pos)), float(o.yaw), float(o.pitch), float(o.w), float(o.speed), float(ot), float(oc), float(o.lag), A_.KEEPS, t)
            tracks.append(t); sizes.append(A_._sizes(tuple(map(float, o.half)), o.pitch, o.bank))
            # (who gives way, as in the look ahead: two mantas out of the same corner, each weighing the other as fully, both rose, side by side)
            way = (o.pos - a.pos) / max(float(np.linalg.norm(o.pos - a.pos)), 1e-6)
            share.append(1.0 if (o.rank, id(o)) > (a.rank, id(a)) or (-float(way @ a.A[:, 2]) > .5 and -float(way @ o.A[:, 2]) > .2) else A_.LESS)
            mutual.append(MIRROR if getattr(o, "reciprocal", False) else -1.0)
        r, (x, _, z) = self.ahead.rocks, a.pos
        r = r[(r[:, 0] - x < reach) & (x - r[:, 1] < reach) & (r[:, 4] - z < reach) & (z - r[:, 5] < reach)]
        short = [max(spared - c, 0.0) for c in clear]                # metres too little to each side
        # (and water it would rather have, short of ROOMY, at ROOMED of what water too little costs: counted only when too little, the side with 0.6 m
        # to spare cost no more than the side with 3.7, and to keep clear of a shark nine metres off it turned into a corner and lay in it along
        # the wall: seed 8, checks/out_why.py)
        short = [x + ROOMED * max(ROOMY - c, 0.0) for x, c in zip(short, clear)]
        return _best_out(tuple(map(float, a.pos)), float(a.yaw), float(a.pitch), float(a.w), float(a.speed), HARD_LAG, mine, np.array(A_._sizes(tuple(map(float, a.half)), a.pitch, max(abs(a.bank), LEANS))), HARD, a.steepest, float(short[0]), float(short[1]),
                         float(side), float(self.way_out), float(self.out[1]), np.array(tracks) if tracks else np.empty((0, A_.TRACK, 4)), np.array(sizes, float).reshape(-1, 3),
                         self.ahead.sand, self.ahead.air, r, np.array(share, float), np.array(mutual, float), PASS)

    def _ground(self):
        """How high the bottom is for it here: the sand, and a rock near it, rising to the rock's top as it comes. So it goes over one, whichever way it
        is turning just then (the walls' rule turns it and knows no rocks)."""
        if not len(self.rocks):
            return self.low
        r, (x, _, z) = self.rocks, self.pos
        off = np.hypot(x - np.clip(x, r[:, 0], r[:, 1]), z - np.clip(z, r[:, 4], r[:, 5])) - .5 * self.span
        return max(self.low, float((r[:, 3] - .20 * np.maximum(off, 0.0)).max()))

    def _room(self):
        """The most of its stroke that the sand and the glass leave room for: a wing's end swings `span_up` lengths above and below where
        it lies in a glide, and near a wall it beats shallower, as they do over the bottom."""
        A, most = self.A, 1.0
        for c0, n in ((self.pos[1] - self.ground, A[1]), (self.glass - self.pos[2], -A[2])):       # the wall's distance; its inward normal in the body's axes
            travel = (self.span_up[1] if n[1] > 0 else self.span_up[0]) * self.bl * abs(n[1])   # belly to the wall: the downstroke goes at it
            if travel < .05:
                continue
            for side in (-1, 1):
                most = min(most, (c0 + side * .5 * self.span * n[0] - .10) / travel)
        # (shallower than that it stops swimming, and lies at the wall; and a slow one has only its stroke to hold itself up and right itself by:
        # on half a stroke beside the glass its nose sank to 45 degrees and stayed there)
        return float(np.clip(most, .55 + .4 * np.clip((.75 - self.speed / self.base) / .3, 0, 1), 1.0))

    # ------------------------------------------------------------------------------------------------ what it asks of its body

    def step(self, dt, others=()):
        self.t += dt
        self.since += dt
        self.tilt += (abs(self.bank) - self.tilt) * min(dt / 1.5, 1.0)
        self._see(others, dt)
        head, high, roll, steep, glide = self._mind(others)
        x, y, z = self.pos
        bl, span = self.bl, self.span
        head, high = head + self.aside, high + self.over
        reach = .5 * span * (.40 + .55 * min(np.sin(self.tilt), 1.0))         # how far below (or above) its middle a wing goes: its stroke, its roll
        if self.looks % 6 == 0:
            self.ground = self._ground()
        under, over = y - self.ground - reach, self.top - y - reach
        high = float(np.clip(high, self.ground + reach + .25 + OVER_ROCK * float(np.clip((self.ground - self.low) / .3, 0, 1)), self.top - reach - .25))
        climb = float(np.clip((.35 if steep < .5 else 1.0) * (high - y), -.15, min(steep, .13) if steep < .5 else steep))
        if under < .35:
            roll, self.spent = 0.0, True                             # it gives the roll up before its lower wing reaches the sand
        # another animal at its flank: it gets clear, mostly over or under (it turns slowly), and that comes before its lap
        self.clear += (self.urge - self.clear) * min(dt / (.6 if self.urge.any() else .3), 1.0)
        near = float(np.clip(np.linalg.norm(self.clear) / CLEAR_FULL, 0, 1))
        turn_clear = 0.0
        if near > .02:
            way = self.clear / max(np.linalg.norm(self.clear), 1e-6)
            if (way[1] < 0 and under < .5) or (way[1] > 0 and over < .3):
                way = way * [1, 0, 1]
            turn_clear = near * float(np.clip(1.6 * (way @ self.A[:, 0]), -1, 1)) * TURN_MOST
            climb += near * (float(np.clip(1.6 * way[1], -1, 1)) * .4 - climb)
            if near > .3:
                roll, glide = 0.0, False
        if abs(self.tip) > .03 and abs(roll) < .5:
            roll += self.tip
        if self.speed < .55 * self.base or abs(self.pitch) > .6:
            roll = 0.0                                               # it rolls over only while it is flying well
        # THE GLASS, first for what it means to do there: a heading along it never points further in than it could still turn out of
        k, room = max(self.speed, .4) / OUT_SPEED, self.glass - z
        fin = .5 * span * np.cos(self.tilt)
        if self.do in ("sweep", "climb"):
            need = EARLY * OUT_NEED * k + np.sin(OUT_ANGLE) * .62 * bl + np.cos(OUT_ANGLE) * fin + .12
            most_in = float(np.interp(room, need, OUT_ANGLE)) if room > need[0] else -float(np.clip((need[0] - room) / 1.2, 0, .5))
            if _inward(head) > most_in:
                head = (1 if np.sin(head) >= 0 else -1) * (np.pi / 2 + most_in)
        most = .15 if abs(roll) > .5 else TURN_MOST                  # rolled over it holds its line
        turn = float(np.clip(1.1 * B.wrap(head - self.yaw) + turn_clear, -most, most))
        if abs(turn) > .20 or self.speed < .8 * self.base:
            glide = False                                            # it turns by beating, and does not rest while it is slow
        # THE OTHERS: the tank's one look ahead (bigtank_ahead), which knows its walls too, turns and climbs it in good time, or leaves it alone.
        if self.ahead is not None and not self.off:
            asked = turn, climb
            self.lag = self._late()                     # what its body really does, or it dodged into the wall
            goes = float(np.clip(_makes(turn), -HARD, HARD))
            told, climb = (float(v) for v in self.ahead.steer(self, goes, climb))
            if abs(told - goes) > .01:
                turn = float(np.sign(told) * TURN_MOST) if abs(told) > .95 * HARD else _asks(told)
            # (kept from turning to one side it must not go on wishing it: it went straight on, beside the other, until the wall was there)
            kept_off = float(np.clip((goes - told) / .10, -1, 1))
            self.shun += (kept_off - self.shun) * min(dt / (.5 if abs(kept_off) > abs(self.shun) else 4.0), 1.0)
            pushed = abs(turn - asked[0]) > .05
            if pushed or abs(climb - asked[1]) > .05:
                glide, roll = False, 0.0
            self.pushed = 3.0 if pushed or self.pushed and self.way_out else max(self.pushed - dt, 0.0)
        climb = max(climb, -.45 + .40 * float(np.clip((max(abs(turn), abs(self.bank) / 2.5) - .16) / .10, 0, 1)))      # turning hard it does not dive as well: that is a spiral into the sand
        if self.do != "climb":                                       # it climbs steeply only with the speed for it: slow, the climb would stop it
            climb = min(climb, .12 + .33 * float(np.clip((self.speed / self.base - .6) / .3, 0, 1)))
        # THE WALLS again, all four: if even the hardest turn it can make, to the better side, would no longer clear them all, that turn is what it
        # wants, and it stays with that side until it is out. Its own way through the water (bigtank_open) turns long before that, so this should
        # hardly ever act. Going its own way it may pass close by the glass. When another animal has had it off its way it asks it of the turn it
        # was made to make: after HOLD seconds more of that, could it still get out? (It asked only whether it could get out from here: dodging
        # another towards the glass it had 2.4 m to spare, and two seconds later none; then it let go for two seconds as soon as it just would
        # have, and lay at the glass for minutes: checks/pinned.py, whyglass.py, stress.py)
        # (At the speed it is getting back to: come slow out of a turn it had .1 m to spare, and a second later, swimming again, two metres too little)
        fast = max(self.speed, .5 * (self.speed + self.base) if self.pushed else 0.0, .4)
        # Two forecasts. WHICH WAY by what the body does when it is going well; WHEN by what it is sure of, nose up and slow as well, from where it will
        # be when its wings begin to answer. (The careful one alone gave up the good side after a second's dodge and took it round by the glass; the
        # other alone waited too long, and six of six reached a wall)
        clear = O.last(x, z, self.yaw, fast, self.w, HARD, self._late() - ANSWER_LAG + HARD_LAG, .62 * bl, fin, *map(float, self.room), 0.0, 0.0, UNDO)
        late = LATE if self.pushed else 0.0
        to = self.yaw + .5 * self.w * late
        me = x + np.sin(to) * self.speed * late, z - np.cos(to) * self.speed * late, self.yaw + self.w * late, fast, self.w, SURE if self.pushed else SURE_CALM, self._late(), .62 * bl, fin, *map(float, self.room)
        sure = O.last(*me)
        side = self.way_out or (-1.0 if clear[0] > clear[1] else 1.0)
        if clear[int(side < 0)] > clear[int(side > 0)] + .5 and not (self.way_out and hasattr(self.ahead, "animals")):      # (_out weighs the walls' water too: the two fought, +1 for the other manta, -1 for the water, and it hung between: seed 21)
            side = -side                                             # (the other way round is clearly better by now: not the long way, past the glass)
        left, spared = max(sure), SPARED if self.pushed else .06
        if self.pushed:
            left = min(left, max(O.last(*me, float(np.clip(_makes(turn), -HARD, HARD)), HOLD)))
        wall = float(np.clip((spared - left) / .2, 0, 1))
        if self.way_out and sure[int(side > 0)] < spared + (.8 if self.pushed else .3):
            wall = 1.0
        if self.way_out:
            wall = max(wall, self.walled - dt / (1.5 if self.pushed else .5))                  # (it lets go by and by: let go at once it lost its bank within half a second, sped up, and was too late to begin again)
        # Which side, and over or under whom: weighed against where everybody will be. (It took the side with most water, knowing nobody: two mantas,
        # each turned from a wall it still had four metres to, were steered into one another. And the look ahead by itself lets a wall wait too
        # long for a body this slow: given the last word it let one swim straight at the glass from five metres)
        if wall > 0 and hasattr(self.ahead, "animals"):
            if not self.way_out or self.looks % 12 == 0:
                self.out = self._out(clear, side, spared, climb)
            side, over_them = self.out
            climb = over_them
            # (Its hardest turn takes 2.5 m of water with its nose asked up a little, 3.3 level, 3.9 going down: checks/ahead_of_turn.py. So it would rather rise out of it, RISES, unless that is at somebody)
        self.way_out = side if wall > 0 else 0.0
        self.walled = wall
        if wall > 0:
            turn += wall * (side * TURN_MOST - turn)
            glide, climb = False, max(climb, -.05)
            if wall > .6:
                roll = 0.0
        # THE SAND AND THE SURFACE, the same: where it is going (its nose, or its path if that is steeper), and what bringing that level takes
        path = float(np.arctan2(self.rise, max(self.speed, .2)))
        down, up = max(-self.pitch, -path, 0.0), max(self.pitch, path, 0.0)
        need_v = EARLY * float(np.interp(down, UP_ANGLE, UP_NEED)) * k
        sand = float(np.clip((need_v + .15 - under) / (.4 * need_v + .15), 0, 1))
        if sand > 0:
            climb, glide = max(climb, .18 * min(2 * sand, 1.0) + .27 * max(2 * sand - 1, 0.0) * float(np.clip((.25 - under) / .25, 0, 1))), False     # (steep only when it is nearly there: after a steep climb its nose stays up for seconds, and with it up it cannot turn)
            if sand > .5:
                roll = 0.0
        need_v = EARLY * float(np.interp(up, DOWN_ANGLE, DOWN_NEED)) * k
        lid = float(np.clip((need_v + .1 - over) / (.4 * need_v + .15), 0, 1))
        if lid > 0:
            climb = min(climb, .15 - lid * .45)
            climb = max(climb, -.45 + .40 * float(np.clip((abs(self.bank) - .9) / .3, 0, 1)))      # (nor here, lying well over: banked 79 degrees in a hard turn under the surface it was asked down, and spiralled into a ledge)
        # STOPPED AT A WALL (it should not come to this). Its nose on it, or lying with a wing's whole leading edge along it, it is its own stroke
        # that holds it there, and it cannot turn away: that would swing the wing's end through the glass. Nor can it back water: its beat run
        # backwards drives it on (checks/backing.py). So it lifts its nose and stops beating: it is a little heavier than water, and sinks away
        # backwards, tail first. With room for its wings again it turns round where it is, one wing beating, and swims off
        x0, x1, back = self.room
        ways = (room, -np.cos(self.yaw)), (x - x0, -np.sin(self.yaw)), (x1 - x, np.sin(self.yaw)), (z - back, np.cos(self.yaw))      # each wall: how far, how much it heads for it
        wide = .5 * span + BACK_TO
        held = self.speed < .42 and any(far < 1.2 * bl + .3 and at > .3 for far, at in ways) or self.speed < .22 and min(far for far, _ in ways) < 1.2 * bl + .5
        self.stuck = self.stuck + dt if held else max(self.stuck - .5 * dt, 0.0)
        out = B.wrap(float(np.arctan2(.5 * (x0 + x1) - x, z - .5 * back)) - self.yaw)      # how far round the middle of the tank lies from where it points
        spin = lift = 0.0
        if self.stuck > 1.5 and not self.off:
            self.off, self.backed = 14.0, 0.0
            self.way_out = 1.0 if out > 0 else -1.0                  # (out of a corner by its open side: it used to turn from the glass into the other wall)
        if self.off:
            self.off = max(self.off - dt, 0.0)
            roll, glide = 0.0, False
            if self.backed < BACK_FOR and any(far < wide and at > -.2 for far, at in ways):
                self.backed, self.off = self.backed + dt, 14.0       # (the turn's own time counts from when it is clear)
                turn, climb, lift = 0.0, NOSE_BACK, 1.0
                self.rolling = self.pitch > (.05 if self.rolling else NOSE_ROLL)
                if self.rolling:
                    turn, roll = self.way_out * TURN_MOST, self.way_out * ROLL_OFF
            else:
                self.rolling = False
                if self.speed < .4 and (self.pitch < -.25 or abs(self.bank) > .7):
                    turn, climb = 0.0, max(climb, .1)                # first upright and its nose up, with both wings; then round
                elif abs(out) > 1.1 and self.speed < .4:
                    spin = self.way_out or side
        close = max(self.walled, near, min(self.pushed, 1.0) * float(np.clip((2.0 - (self.ahead.near(self) if hasattr(self.ahead, "near") else 0.0)) / 1.5, 0, 1)))
        self.close += (close - self.close) * min(dt / .15, 1.0)
        soon = .5 - .32 * self.close
        for q, (to, most) in enumerate(((turn, .5), (float(np.clip(climb, -.5, 1.1)), .6), (float(roll), 1.2))):
            self.asks[q], self.asks_pace[q] = _follow(self.asks[q], self.asks_pace[q], to, most * (1 + 1.5 * self.close), soon, dt)
        turn, climb, roll = self.asks
        self.want = (float(turn), float(self.base), float(climb), float(roll), bool(glide), 1.0 if self.off else min(self._room(), max(self.shy, .45 + .55 * float(np.clip((.75 - self.speed / self.base) / .3, 0, 1)))), spin, lift)
        self.steering = float(np.clip(_makes(turn), -HARD, HARD)), float(np.clip(climb, -.5, 1.1))      # what the others are to count on
        self.urge = np.zeros(3)

    def record(self) -> dict:
        """As Manta.record, with the two steering twists: `pect` carries the roll twist, a turn for every two radians (so 0 is none, and the old motion's
        records mean none; as radians it wrapped at half of one, and a hard roll was drawn the other way round), the third slow value the pitch twist, 1 = TRIM_FULL."""
        return {"phase": self.phase, "amp": .5 * (self.left + self.right) / 1.3, "bend": np.clip(.5 * (self.left - self.right) / SWEEP_FULL, -1, 1),
                "pamp": self.held, "pect": (.5 * self.roll_trim) % 1.0, "k": (self.tail_k[0], self.tail_k[1], float(np.clip(self.pitch_trim / TRIM_FULL, -1, 1))), "x": wire(self.tail_x)}

    def body(self, P):
        lean = float(np.clip(.5 * (self.left - self.right), -SWEEP_FULL, SWEEP_FULL))      # as the record can say it, so films and Unreal agree
        mid = .5 * (self.left + self.right)
        Q = M.tail(M.stroke(P, self.phase, mid + lean, mid - lean, self.held, pitch_trim=self.pitch_trim, roll_trim=self.roll_trim), P, self.tail_x)
        return Q * self.bl @ self.A.T + self.pos


@njit(cache=True)
def _walls(X, R, xi, pr, mu, tip, per, felt, wall_rate, edge, rooms, glass, floor, top, skin, soft, bears, shares, tip_piece, out, press):
    """What the glass, the sand and the tank's other three walls (`rooms`: x0, x1, back of each manta) press on each section's leading and trailing edge and on each wing's end, and the buoyancy lost by what is
    lifted out of the water; added to `out`. `press`: the hardest press on each manta, newtons."""
    x, v, f3 = np.empty(3), np.empty(3), np.empty(3)
    for j in range(len(X)):
        press[j] = 0.0
        stiff, damp = felt[j] * wall_rate ** 2 / 4, felt[j] * wall_rate / 2
        x0, x1, back = rooms[j]
        near = max(X[j, 2] - glass, floor - X[j, 1], x0 - X[j, 0], X[j, 0] - x1, back - X[j, 2]) > -2.6                              # (nothing of it reaches a wall from further off)
        if near:
            for q in range(per // 2 * 2 + 2):                                            # each section's two edges, then the two wing ends
                if q < per:
                    a = j * per + q // 2 * 2
                    s0, s1, give, bear = shares[q % 2, 0], shares[q % 2, 1], soft[j * per // 2 + q // 2], bears[j * per // 2 + q // 2]
                    r0 = s0 * pr[a, 0] + s1 * pr[a + 1, 0]
                    r1 = s0 * pr[a, 1] + s1 * pr[a + 1, 1]
                    r2 = s0 * pr[a, 2] + s1 * pr[a + 1, 2]
                else:
                    a, s0, s1, give, bear = tip_piece[j, q - per], shares[2, 0], shares[2, 1], TIP_GIVE, TIP_BEARS
                    r0, r1, r2 = tip[j, q - per, 0], tip[j, q - per, 1], tip[j, q - per, 2]
                for i in range(3):
                    x[i] = R[j, i, 0] * r0 + R[j, i, 1] * r1 + R[j, i, 2] * r2
                in_glass, in_sand = X[j, 2] + x[2] + edge - glass, floor - (X[j, 1] + x[1] - edge)
                in_back, in_left, in_right = back - (X[j, 2] + x[2] - edge), x0 - (X[j, 0] + x[0] - edge), X[j, 0] + x[0] + edge - x1
                if in_glass <= 0 and in_sand <= 0 and in_back <= 0 and in_left <= 0 and in_right <= 0:
                    continue
                v[0] = xi[j, 0] + xi[j, 4] * x[2] - xi[j, 5] * x[1]
                v[1] = xi[j, 1] + xi[j, 5] * x[0] - xi[j, 3] * x[2]
                v[2] = xi[j, 2] + xi[j, 3] * x[1] - xi[j, 4] * x[0]
                f3[0] = f3[1] = f3[2] = 0.0
                if in_glass > 0:
                    f3[2] = -give * min(max(stiff * in_glass + damp * v[2], 0.0), 3.0 * felt[j])
                elif in_back > 0:
                    f3[2] = give * min(max(stiff * in_back - damp * v[2], 0.0), 3.0 * felt[j])
                if in_left > 0:
                    f3[0] = give * min(max(stiff * in_left - damp * v[0], 0.0), 3.0 * felt[j])
                elif in_right > 0:
                    f3[0] = -give * min(max(stiff * in_right + damp * v[0], 0.0), 3.0 * felt[j])
                if in_sand > 0:
                    f3[1] = bear * min(max(stiff * in_sand - damp * v[1], 0.0), 3.0 * felt[j])
                press[j] = max(press[j], abs(f3[0]), abs(f3[1]), abs(f3[2]))
                for i in range(3):
                    out[a, i] += s0 * f3[i]
                    out[a + 1, i] += s1 * f3[i]
        if X[j, 1] > top - 2.6:
            for a in range(j * per, (j + 1) * per):
                y = X[j, 1] + R[j, 1, 0] * pr[a, 0] + R[j, 1, 1] * pr[a, 1] + R[j, 1, 2] * pr[a, 2]
                out[a, 1] -= mu[a] * 9.81 * min(max((y - top) / skin, 0.0), 1.0)


class Water:
    """All the swimming mantas of a tank as one set of bodies, stepped together once a tick. The glass and the sand are what a wing meets if
    the steering failed: a springy wall on its edges and its end, never a move. The surface is no wall: what is lifted out of the water weighs
    what it weighs. (As a lid it pressed the upstroke's tips down, which lie behind the body's middle, and the nose with them up: a manta sat
    wedged under it at 35 degrees for minutes.) A wing's end breaks the surface freely, as theirs do; the body cannot follow it out."""

    GLASS, WALL, EDGE, SKIN = -.10, 10.0, .05, .12             # metres: where the glass begins to press; how stiff a wall is (rad/s); a wing's own half thickness

    def __init__(self, mantas, tank, seed=0):
        n, per = len(mantas), 4 * (STRIPS + 1)
        self.mantas, self.per = mantas, per
        self.p = W.Pieces(np.repeat(np.arange(n), per))
        self.wings = Wings(self.p, slice(0, n * per), n, [m.bl for m in mantas])
        self.wings.phase[:] = np.random.default_rng([seed, 11]).uniform(0, 1, n)
        self.wings.shape()
        self.wings.steps = 1
        self.swim = W.Swim(self.p, [m.pos for m in mantas], [m.A for m in mantas], sink=self.wings.mass * W.G * HEAVY,
                           righting=self.wings.mass * W.G * METACENTRE * self.wings.L)
        self.swim.start(np.array([-m.A[:, 2] * m.speed for m in mantas]))
        self.motor = WingMotor(self.wings, [m.base for m in mantas])
        self.motor.S["pace"] = [float(np.clip(1.0 + PACE * (2.7 - m.span) / .3, .85, 1.2)) for m in mantas]
        self.tails = Towed(mantas, current(tank))              # all of them in one call
        self.who = np.arange(n)
        self.felt = self.wings.mass + .25 * self.p.mn[: n * per].reshape(n, -1).sum(1)            # a wing meets a wall flat on: with much of its water
        # what meets a wall is a section's leading or trailing edge, or the wing's very end, and the pieces that carry its mass sit well
        # inside those (0.4 m behind the nose): each one's press is shared between the section's two pieces so that it acts where it is
        # along the chord (the far piece is pulled)
        c0, c1 = MASS_AT
        self.shares = np.array([((c1 - c) / (c1 - c0), (c - c0) / (c1 - c0)) for c in (0.0, 1.0, AXIS)])      # of the fore, aft piece: lead, trail, a wing's end
        ns = self.wings.ns
        self.tip_piece = np.array([[j * per + 2 * (ns - 1), j * per + 2 * (2 * ns - 1)] for j in range(n)])      # each wing's last section's fore piece
        self.floor, self.top = tank["floor"] + .06, tank["surface"]
        for m in mantas:
            m.top, m.low, m.glass, m.span_up = tank["surface"], tank["floor"], self.GLASS, self.wings.reach[:2]
            m.rocks = np.array([r for r in tank.get("rocks") or ()], float).reshape(-1, 6)
            m.pos[1] = max(m.pos[1], m._ground() + .5 * m.span * .5 + .25 + OVER_ROCK * (len(m.rocks) > 0))      # (put low over a ledge it began with its steepest climb)
            self.swim.X[mantas.index(m), 1] = m.pos[1]
        # the outer half of a wing bends: a wall presses it a fifth as hard as the body. (Pressed as hard, the tips, which lie behind the
        # body's middle, kicked the tail up on every downstroke and held the nose in the sand.) Held
        # rigid against the glass, wing's end and nose both on it, it stood wedged there for good: checks/noseon.py
        out = np.abs(self.p.r[: n * per, 0]).reshape(n, per)
        out = out / out.max(1, keepdims=True)
        self.soft = np.ascontiguousarray((1 - (1 - TIP_GIVE) * np.clip((out - FOLDS[0]) / FOLDS[1], 0, 1)).ravel()[0::2])          # against a wall
        self.bears = np.ascontiguousarray((1 - (1 - TIP_BEARS) * np.clip((out - .3) / .4, 0, 1)).ravel()[0::2])                    # on the sand
        self.pressed, self.press = 0.0, np.zeros(n)            # for the checks: the hardest any wall pressed last step, newtons; and on each manta
        self.rise = np.zeros(n)
        self.skin = [None] * n                                 # where each one's drawn body was a step ago, near a wall (_hard)

    def _hard(self, dt, push):
        """And the glass itself, with the other three walls: hard, for the body as it is drawn (its head fins, its wings' ends and its tail as well), so that
        no part of it is ever past one. What lies furthest at a wall is stopped STOP short of it, by a press there that takes the speed it comes on
        with; never more than that speed asks. (_walls gives way to a wing's end, for it bends: the drawn one does not, and stood 12 cm out.)"""
        sw, per = self.swim, self.per
        for j, m in enumerate(self.mantas):
            x0, x1, back = m.room
            y = sw.X[j]
            if min(-y[2], y[2] - back, y[0] - x0, x1 - y[0]) > .5 * m.span + .4:
                self.skin[j] = None
                continue
            H = m.hull()[:, :3]
            was, self.skin[j] = self.skin[j], H
            if was is None:
                continue
            a = slice(j * per, (j + 1) * per)
            mu = self.p.mu[a]
            r = self.p.r[a] @ sw.R[j].T
            mid = (mu[:, None] * r).sum(0) / mu.sum()
            c = r - mid
            turn = (mu * (c * c).sum(1)).sum() * np.eye(3) - (mu[:, None] * c).T @ c
            for axis, way, off in ((2, 1.0, 0.0), (2, -1.0, back), (0, 1.0, -x1), (0, -1.0, x0)):      # the way out through each wall; past it when way * place + off > 0
                past = way * H[:, axis] + off + STOP
                near = np.flatnonzero(past > -.12)
                if not len(near):
                    continue
                n = np.zeros(3)
                n[axis] = -way
                arm = np.cross(H[near] - y - mid, n)
                fast = way * (H[near, axis] - was[near, axis]) / dt + past[near] / .10      # what each point comes on with, against what stops it a tenth of a second from now
                felt, most = 0.0, 6.0 * self.felt[j] * dt
                for _ in range(5):                                   # the worst of them, then what is the worst with that one stopped
                    q = int(np.argmax(fast))
                    if fast[q] <= .01 or felt >= most:
                        break
                    spun = np.linalg.solve(turn, arm[q])
                    hit = min(.6 * fast[q] / (1 / self.felt[j] + arm[q] @ spun), most - felt)
                    felt += hit
                    fast -= hit * (1 / self.felt[j] + arm @ spun)
                    push[a] += mu[:, None] * hit / dt * (n / mu.sum() + np.cross(spun, c))
                self.press[j] = max(self.press[j], felt / dt)

    def step(self, dt):
        sw, p, mo, wg = self.swim, self.p, self.motor, self.wings
        for j, m in enumerate(self.mantas):
            mo.turn[j], mo.speed[j], mo.climb[j], mo.bank[j], mo.glide[j], mo.room[j], mo.spin[j], mo.back[j] = m.want
        mo.sense(sw, self.who, dt)
        mo.act(dt)
        push = np.zeros((len(p.owner), 3))
        wg.loads(sw, self.who, dt, push)
        _walls(sw.X, sw.R, sw.xi, p.r, p.mu, wg.tip, self.per, self.felt, self.WALL, self.EDGE,
               np.array([m.room for m in self.mantas], float), self.GLASS, self.floor, self.top, self.SKIN, self.soft, self.bears, self.shares,
               self.tip_piece, push, self.press)
        self._hard(dt, push)
        self.pressed = float(self.press.max())
        for j, m in enumerate(self.mantas):                     # another animal's skin within BUMP: pressed apart, the whole body alike
            if m.met is not None and m.met[1] < BUMP:
                way, gap = m.met
                closing = min(float(sw.xi[j, :3] @ way), 0.0)
                push[j * self.per : (j + 1) * self.per] += way * (self.felt[j] / self.per * min(3.0 * (BUMP - gap) - 2.5 * closing, SOFT))
            m.met = None
        sw.step(dt, push=push)
        self.rise += (sw.xi[:, 1] - self.rise) * np.clip(dt * mo.hz * 2, 0, 1)      # over half a beat: the stroke's own heave is not where it is going
        S = mo.S
        for j, m in enumerate(self.mantas):
            r = S[j]
            m.pos, m.A = sw.X[j].copy(), sw.R[j].copy()
            m.yaw, m.pitch, m.bank, m.w = float(np.arctan2(r["f0"], -r["f2"])), float(r["pitch"]), float(r["roll"]), float(-r["e1"])      # the beat's nod evened out
            # the turn it is in: how fast its nose goes round, and as much again how far it lies over for it, which comes two seconds sooner (by
            # the first alone, one already banked round from the glass was sent back the other way)
            m.w = .25 * m.w + .75 * .32 * float(np.clip(m.bank, -1, 1))
            m.speed, m.phase, m.held, m.hold = float(max(r["uq"], .05)), float(wg.phase[j]), float(wg.held[j]), float(r["hold"])
            m.left, m.right, m.pitch_trim, m.roll_trim = float(wg.left[j]), float(wg.right[j]), float(wg.pitch_trim[j]), float(wg.roll_trim[j])
            m.slide = float(sw.xi[j, :3] @ sw.R[j][:, 0])
            m.rise, m.pressed = float(self.rise[j]), float(self.press[j])
        self.tails.step(dt)                                     # and their tails after them


SwimManta.Water = Water
