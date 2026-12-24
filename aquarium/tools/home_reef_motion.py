"""home-reef, Run 2, "does it move right": the one thing that matters in this view, as a rough physical model and a grey clip.
Two clownfish in a bubble-tip anemone, in the anemone tank of aquarium/tools/home_reef_sketch.py, through both real TVs at life size.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_motion check                    # the numbers: how fast it swims, how the tentacles lean
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_motion scout 120 [seed]         # step without drawing; prints gusts, entries, outings
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_motion still OUT.png T [close|tv]
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_motion sheet OUT.jpg T1 T2 T3 T4 [FILM-SHEET.jpg]
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_motion auto 90 OUT.jpg [FILM-SHEET.jpg]  # scout, find the film's four moments in ours, lay them out
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_motion close OUT.mp4 START SECONDS   # the film's own framing, 35 cm across
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_motion film OUT.mp4 START [SECONDS]  # both TVs side by side, 960 x 540 each

Nothing here sets where an animal is or how fast it goes (owner, 24 Dec).

- The clownfish are bodies of aquarium/service/world/swim.py (imported, not copied): one `Pieces` and one `Swim` for both. Each is a `Spine`
  (its outline, mass and wave from the photographs and the film) and two pieces of its own, the side fins, which ROW: broadside on the back
  sweep, feathered on the way forward (`Clown`). What the body and fins push on the water with is where the fish goes.
- Reflexes (`Clown.steer`) turn "I want to be there" into a shape, never a move. In front of it or further off: it swims at it, a C bend
  toward it, its nose following the slope by the tail fin's lean. Close by but beside it (its tightest swimming turn is 0.64 lengths, so
  it could only circle such a place): it turns on the spot, hardly beating, one fin rowing and the other backing. Just behind: it backs up.
  There: it holds, waddling. Height it gets on its side fins, rowing down or up. Too fast: both fins out, a brake. Held back: it beats harder.
  Urges with their own clocks (`Mind`) choose the place: somewhere among the anemone's fingers, which it keeps changing; a speck outside;
  the other fish to see off, or to give way to; back in when the water gusts. No turns, no schedule, nothing about the viewer.
- The anemone is not a swimming body, so its physics are here (`Anemone`): limp strands of points hinged at the root. Each joint has a weak
  spring toward straight; the spring turns everything beyond the joint against that part's drag in the water (quadratic, with the lever
  arms), so a long strand stands up slowly and a tip quickly. The water carries every point. A fish's body pushes points out of itself, and
  what that costs the points in drag is pushed back on the fish (`push` of Swim.step): it is slowed inside, nothing says so.
- The water (`Flow`): slow eddies, and the pump's gusts (0.6 s on, 1.4 s held, 0.8 s off, every 20 to 40 s: the film's). It is slower close to
  the rock and the disc. The same water carries the tentacles and the fish.

Frames: the tank's own, real metres: x from the tank's middle, y up from its base, z from the front glass (water at z < 0). Drawing squashes z
by 1.36 for the TVs (water behind flat glass), as the sketch does; the close framing is a camera in the water and does not.
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np

from aquarium.service.world import swim as W
from aquarium.tools import home_reef_sketch as SK

DT = 1 / 120
THINK = 2                                       # steps between two thoughts: 60 a second
TANK = SK.ANEMONE
WIDE, HIGH, DEEP = TANK["size"]
WL = HIGH - TANK["water"]                       # the waterline
AX, AY, AZ = SK.HERO                           # the middle of the hero anemone's disc (the scene file's, through the sketch)
DISC = 0.046                                    # the disc's radius
SOLIDS = [(k, np.array(c, float), np.array(r, float)) for _, k, c, r in TANK["solids"] if k != "animal" and not (k == "anemone" and c[0] == AX)]
BODY = (np.array([AX, AY - .028, AZ]), np.array([.048, .030, .048]))        # the anemone's column and disc, as a solid
HARD = [(c, r) for k, c, r in SOLIDS if k in ("rock", "coral")] + [BODY]     # what a fish or a tentacle cannot pass through
NEAR = [(c, r) for c, r in HARD if np.linalg.norm((c - [AX, AY, AZ]) / (r + .12)) < 1]      # those of them a tentacle can reach
CACHE = Path.home() / ".cache" / "sm-aquarium-film" / "home_reef_motion"


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


# ---------------------------------------------------------------------------------------------------------------- the water

class Flow:
    """The tank's water as a velocity anywhere, any time: a slow drift, a few slow eddies, and the pump's gusts from the left end."""

    DRIFT = np.array([.022, .003, .006])
    GUST = .30                                  # metres a second at full strength, above the crown
    ON, HELD, OFF = .6, 1.4, .8                 # the film's gust: going over, lying, standing up

    def __init__(self, rng):
        n = 5
        k = _unit(rng.normal(size=(n, 3))) * (2 * np.pi / rng.uniform(.16, .5, n))[:, None]
        a = np.cross(k, rng.normal(size=(n, 3)))
        self.k, self.a = k, _unit(a) * rng.uniform(.010, .022, n)[:, None]             # across k: nothing piles up
        self.w, self.p = 2 * np.pi / rng.uniform(2.5, 7.0, n), rng.uniform(0, 6.28, n)
        k2 = _unit(rng.normal(size=(3, 3))) * (2 * np.pi / rng.uniform(.05, .09, 3))[:, None]
        self.k2, self.a2 = k2, _unit(np.cross(k2, rng.normal(size=(3, 3))))
        self.w2, self.p2 = 2 * np.pi / rng.uniform(.25, .5, 3), rng.uniform(0, 6.28, 3)
        self.rng = rng
        self.gusts = []                         # (when it began, its direction)
        self.next = rng.uniform(6, 26)

    def tick(self, t):
        if t >= self.next:
            self.gusts = self.gusts[-1:] + [(t, _unit(np.array([1.0, self.rng.uniform(-.12, .05), self.rng.uniform(-.3, .3)])))]
            self.next = t + self.rng.uniform(20, 40)

    def level(self, t):
        """0..1: how hard the pump blows at the anemone now."""
        return max((self._env(np.array([t - g])) for g, _ in self.gusts), default=np.zeros(1))[0]

    def _env(self, age):
        return np.where(age < self.ON + self.HELD, np.clip(age / self.ON, 0, 1), np.clip(1 - (age - self.ON - self.HELD) / self.OFF, 0, 1))

    def __call__(self, P, t):
        u = self.DRIFT + np.sin(P @ self.k.T + self.w * t + self.p) @ self.a
        for began, way in self.gusts:
            if t - began < 6:
                e = self._env(t - began - (P[:, 0] - AX) / 1.5)                           # the front crosses the tank
                shiver = np.sin(P @ self.k2.T + self.w2 * t + self.p2) @ self.a2          # small quick eddies in the jet
                u = u + (self.GUST * e)[:, None] * (way + .30 * shiver)
        # close to the rock and the disc the water is slow: full speed only a hand's width above
        near = np.clip((.21 - np.hypot(P[:, 0] - AX, P[:, 2] - AZ)) / .05, 0, 1)
        slow = np.clip(.22 + .78 * (P[:, 1] - AY) / .10, .22, 1)
        return u * (1 - near * (1 - slow))[:, None]


def _out_of(P, solids, margin):
    """Where points lie inside a solid (an ellipsoid grown by `margin`): how deep (metres, about) and which way is out."""
    deep, way = np.zeros(len(P)), np.zeros_like(P)
    for c, r in solids:
        size = np.broadcast_to(r + margin, P.shape)
        rel = (P - c) / size
        q = np.linalg.norm(rel, axis=1)
        m = q < 1
        if m.any():
            g = _unit(rel[m] / size[m])
            d = (1 - q[m]) * size[m].min(1)
            more = d > deep[m]
            i = np.flatnonzero(m)[more]
            deep[i], way[i] = d[more], g[more]
    return deep, way


# ---------------------------------------------------------------------------------------------------------------- the anemone

class Anemone:
    """S strands of N points. `x` (S, N, 3); point 0 is the root, fixed on the disc."""

    N = 9
    CD = 1.2                                    # a finger across the flow
    K0 = 4.0e-4                                 # newton metres a radian, a joint of a 4 mm (radius) tentacle: tuned to the film (lean in slow water, time to stand up)
    LINEAR = 2.5e-4                             # the slow-water share of the drag, newtons per (m/s) for a 1 cm piece
    STICK = .55                                 # how much of a fish's own movement the water right at its skin has

    def __init__(self, rng, centre=(AX, AY, AZ), disc=DISC, strands=170):
        s, n = strands, self.N
        i = np.arange(s)
        rho = np.sqrt((i + .5) / s * .93 + .07)                       # 0..1 across the disc: even by area, none at the mouth
        phi = i * 2.399963 + rng.uniform(-.15, .15, s)
        out = np.stack([np.cos(phi), np.zeros(s), np.sin(phi)], 1)
        self.root = np.array(centre) + out * (rho * disc)[:, None] + np.array([0, 1.0, 0]) * (.008 * (1 - rho ** 2))[:, None]
        rim = rho > .93                                              # the outermost ring hangs over the column
        splay = np.radians(np.where(rim, rng.uniform(84, 104, s), 6 + 58 * rho ** 1.4 + rng.uniform(-8, 8, s)))
        self.rest = _unit(out * np.sin(splay)[:, None] + np.array([0, 1.0, 0]) * np.cos(splay)[:, None])
        self.len = (.075 + .035 * rho) * rng.uniform(.82, 1.12, s) * np.where(rim, .7, 1.0)      # fingers 8 to 12 cm, the inner ones shorter
        self.rad = (.0024 + .0013 * rho) * rng.uniform(.9, 1.1, s)   # and thinner
        self.L = self.len / (n - 1)
        self.K = self.K0 * (self.rad / .004) ** 3                    # a thin finger is much limper
        self.prof = np.linspace(1.0, .6, n - 1)                      # a little softer toward the tip
        self.up = np.array([0, 1.0, 0]) * (.11 * rho ** 2)[:, None]  # the outer fingers leave sideways and turn up: a bowl
        self.kink = rng.normal(size=(s, n - 1, 3)) * .05             # no finger is straight: each joint's own small set,
        own = rng.normal(size=(s, 3)) + np.array([0, .8, 0]) - .5 * out                         # and each finger's own lasting curve, mostly up and inward
        own = _unit(own - (own * self.rest).sum(1, keepdims=True) * self.rest) * rng.uniform(.04, .17, (s, 1))
        self.kink += own[:, None] * np.linspace(.6, 1.5, n - 1)[None, :, None]
        kd = .5 * W.RHO * self.CD * 2 * self.rad * self.L            # a piece's drag, newtons per (m/s)^2
        kl = self.LINEAR * self.L / .01
        m = np.arange(n - 1)
        count = n - 1 - m                                            # the pieces beyond joint m
        s3 = np.array([(np.arange(1, c + 1) ** 3).sum() for c in count], float)
        s2 = np.array([(np.arange(1, c + 1) ** 2).sum() for c in count], float)
        self.A = (kd * self.L ** 3)[:, None] * s3[None]              # the drag of all that turning about the joint, per (rad/s)^2
        self.B = (kl * self.L ** 2)[:, None] * s2[None]
        self.kd, self.kl = kd, kl
        e1 = _unit(np.cross(self.rest, [0.0, 1.0, .3]))
        self.e = np.stack([e1, np.cross(self.rest, e1)], 1)           # two directions across each finger
        self.cw = 2 * np.pi * rng.uniform(.05, .2, (s, 2))           # each finger's own slow curl: under 0.2 Hz
        self.cp = rng.uniform(0, 6.28, (s, 2))
        self.ca = (.11 - .07 * rho)[:, None] * rng.uniform(.6, 1.3, (s, 2))
        self.x = self.root[:, None] + self.rest[:, None] * (np.arange(n)[None, :, None] * self.L[:, None, None])
        self.carry = np.zeros((s, n - 1, 3))
        self.touch = np.zeros((s, n - 1), bool)

    def step(self, dt, t, flow, fish=None):
        """`fish`: (centres (K, 3), across, up, along (K, 3) each, half sizes (K, 3), velocities (K, 3)): the fishes' bodies as flat ellipsoids.
        Returns the push on each of those K pieces, newtons."""
        x, n = self.x, self.N
        dh = _unit(x[:, 1:] - x[:, :-1])
        inc = np.concatenate([self.rest[:, None], dh[:, :-1]], 1)                       # the way each joint's inner side points
        curl = (np.sin(self.cw * t + self.cp) * self.ca)[:, :, None] * self.e
        want = _unit(inc + (curl.sum(1) + self.up)[:, None] + self.kink)
        ax = np.cross(dh, want)
        sn = np.linalg.norm(ax, axis=2)
        th = np.arctan2(sn, (dh * want).sum(2))
        C = self.K[:, None] * self.prof[None] * th                                      # the joint's spring
        om = (-self.B + np.sqrt(self.B ** 2 + 4 * self.A * C)) / (2 * self.A)           # how fast it can turn what is beyond it through the water
        om = np.minimum(om, .5 * th / dt)
        ov = ax / np.maximum(sn, 1e-9)[..., None] * om[..., None]
        vel = np.cross(np.cumsum(ov, 1), x[:, 1:]) - np.cumsum(np.cross(ov, x[:, :-1]), 1)
        P = x[:, 1:].reshape(-1, 3)
        water = flow(P, t).reshape(vel.shape)
        x[:, 1:] += (water + self.carry + vel) * dt
        L = self.L[:, None]
        for sweep in range(3):                                                          # the pieces keep their lengths; a pull is shared both ways
            for j in range(1, n):
                d = x[:, j] - x[:, j - 1]
                far = np.linalg.norm(d, axis=1, keepdims=True)
                fix = d * ((far - L) / np.maximum(far, 1e-9))
                if j == 1 or sweep == 2:
                    x[:, j] -= fix
                else:
                    x[:, j - 1] += .5 * fix
                    x[:, j] -= .5 * fix
        P = x[:, 1:].reshape(-1, 3)
        deep, way = _out_of(P, NEAR, .003)
        P += way * deep[:, None]
        push = None
        self.carry[:] = 0
        self.touch[:] = False
        if fish is not None:
            c, fa, fu, ft, half, fv = fish
            push = np.zeros_like(c)
            near = np.flatnonzero((np.linalg.norm(P[:, None] - c[None, ::4], axis=2) < .035).any(1))
            if len(near):
                rel = P[near, None] - c[None]                                           # (m, K, 3)
                q3 = np.stack([(rel * fa[None]).sum(2), (rel * fu[None]).sum(2), (rel * ft[None]).sum(2)], 2) / half[None]
                q = np.linalg.norm(q3, axis=2)
                k = q.argmin(1)
                r = np.arange(len(near))
                q, q3 = q[r, k], q3[r, k]
                g = q3[:, :1] / half[k, :1] * fa[k] + q3[:, 1:2] / half[k, 1:2] * fu[k] + q3[:, 2:] / half[k, 2:] * ft[k]
                inside = q < 1
                # a finger cannot give along its own length, only sideways: out through the body's skin across the finger, and where the skin
                # faces along the finger (a fish coming down on a finger's tip) round the nearer flank
                along = _unit(x[:, 1:] - x[:, :-1]).reshape(-1, 3)[near]
                gh = _unit(g)
                side = gh - (gh * along).sum(1, keepdims=True) * along
                flank = np.where(q3[:, :1] >= 0, 1.0, -1.0) * fa[k]
                flank = flank - (flank * along).sum(1, keepdims=True) * along
                flank = np.where(np.linalg.norm(flank, axis=1, keepdims=True) < .3, fu[k], flank)
                way = _unit(np.where(np.linalg.norm(side, axis=1, keepdims=True) < .4, flank, side))
                rise = (g * way).sum(1) / np.maximum(q, 1e-6)                           # how fast it leaves, going that way
                move = way * np.minimum((1 - q) / np.maximum(rise, 1e-6), .005)[:, None]
                move[~inside] = 0
                P[near] += move
                # what that shove costs in the water comes back on the fish
                v = move / dt
                sp = np.linalg.norm(v, axis=1, keepdims=True)
                v *= np.minimum(1, .15 / np.maximum(sp, 1e-9))
                kd, kl = np.repeat(self.kd, n - 1)[near, None], np.repeat(self.kl, n - 1)[near, None]
                np.add.at(push, k, -(kd * np.minimum(sp, .15) + kl) * v)
                # the water at a fish's skin goes with the fish, less with distance
                share = self.STICK * np.clip((2.0 - q) / 1.0, 0, 1)
                self.carry.reshape(-1, 3)[near] = share[:, None] * (fv[k] - water.reshape(-1, 3)[near])
                self.touch.reshape(-1)[near] = inside
        x[:, 1:] = P.reshape(len(x), n - 1, 3)
        for j in range(1, n):                                                           # lengths exact again, from the root out
            d = x[:, j] - x[:, j - 1]
            x[:, j] = x[:, j - 1] + d * (L / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9))
        return push

    def lean(self):
        """Degrees: how far the outer fingers' tips are turned from where they stand at rest, on average (for the checks)."""
        tip = _unit(self.x[:, -1] - self.x[:, 0])
        outer = self.len > np.median(self.len)
        return float(np.degrees(np.arccos(np.clip((tip * self.rest).sum(1), -1, 1)))[outer].mean())


# ---------------------------------------------------------------------------------------------------------------- the clownfish

# An ocellaris from the side, snout to the end of the tail fin = 1 (photographs 9 and 15 of the hero sheet, and the film).
_S = np.array([0, .04, .10, .20, .30, .40, .50, .60, .70, .78, .85, .92, 1.0])
_TALL = np.array([0, .13, .215, .295, .335, .345, .32, .265, .185, .125, .03, .02, .012])      # the body's own height
_DEPTH = np.array([0, .13, .215, .31, .40, .43, .44, .42, .33, .15, .22, .27, .24])            # with the back, belly and tail fins
_WIDE = np.array([0, .065, .105, .135, .145, .140, .120, .095, .065, .040, .012, .006, .004])
STA = W.Spine.GRID[::4]
NS = len(STA)
PER = NS + 2                                    # a fish's pieces: its spine's stations, then its left and right side fins
ENV = (.030, -.105, .200)                       # the wave's half travel along the body, in lengths: a waddle, the head swings too
PIVOT, WAVE = .35, 1.05
FIN_AT, FIN_LEN, FIN_AREA = 5, .21, .026        # the side fin: its station (s = 0.31), its length, its area (lengths squared)
METACENTRE = .012                               # lengths: how far its buoyancy sits above its weight


class Clown:
    """F clownfish. Each step: set `hz`, `amp`, `bend`, `arch`, `lean`, `row` (F, 2: left and right, -1 backing .. 1 rowing), `tilt`, then `shape(dt)`."""

    def __init__(self, metres, X, R):
        f = len(metres)
        self.f, self.L = f, np.asarray(metres, float)
        self.p = W.Pieces(np.repeat(np.arange(f), PER))
        depth, wide, tall = (np.interp(STA, _S, a) for a in (_DEPTH, _WIDE, _TALL))
        self.spine = [W.Spine(self.p, slice(i * PER, i * PER + NS), 1, self.L[i], ENV, PIVOT, WAVE, STA, depth, wide, tall, drag=.02, cross=1.1)
                      for i in range(f)]
        self.mass = np.array([float(s.mass[0]) for s in self.spine])
        p = self.p
        for i in range(f):
            area, chord = FIN_AREA * self.L[i] ** 2, .13 * self.L[i]
            for side in (0, 1):
                j = i * PER + NS + side
                p.mn[j] = W.RHO * np.pi / 4 * chord ** 2 * FIN_LEN * self.L[i] * .5
                p.kn[j] = .5 * W.RHO * 1.2 * area                       # a plate broadside
                p.kt[j] = .5 * W.RHO * .02 * 2 * area
                p.ln[j] = .5 * W.RHO * 2.0 * area                       # and a small wing when it is held edge on to the flow at an angle
        self.swim = W.Swim(p, X, R, righting=self.mass * W.G * METACENTRE * self.L)
        self.hz, self.amp = np.full(f, 3.0), np.full(f, .5)
        self.bend, self.arch, self.lean, self.tilt = np.zeros(f), np.zeros(f), np.zeros(f), np.zeros((f, 2))
        self.row = np.zeros((f, 2))
        self.holding = np.zeros(f, bool)                                # it is at its place, and stays until the place is well off again
        self.flare = np.zeros(f)                                        # 0..1: both side fins held out broadside, a brake
        self.beat = np.zeros(f)                                         # the side fins' own count of strokes
        self.fin = np.zeros((f, 2, 3, 3))                               # for the picture: each side fin's root, the way it points, its chord (body frame)
        half = np.stack([wide / 2, .45 * depth, np.full(NS, .07)], 1)   # the body as flat ellipsoids for the tentacles (lengths)
        self.half = np.concatenate([half * L for L in self.L]) + np.array([.0035, .0035, 0])
        self.sta = np.concatenate([np.arange(i * PER, i * PER + NS) for i in range(f)])
        self.was = None
        self.look = None                                                # the way it faces, evened out over the waddle
        self.turning = np.zeros(f)
        self.shape(DT)

    def shape(self, dt):
        p = self.p
        self.beat += self.hz * dt
        for i, s in enumerate(self.spine):
            s.amp[0], s.bend[0], s.arch[0], s.lean[0] = self.amp[i], self.bend[i], self.arch[i], self.lean[i]
            s.beat(self.hz[i], dt)
            j = i * PER + FIN_AT
            c, across, up, along = p.r[j], p.n[j], p.b[j], p.t[j]
            for side, sign in ((0, -1.0), (1, 1.0)):
                hold = self.flare[i]
                ct, st = np.cos(self.tilt[i, side] * (1 - hold)), np.sin(self.tilt[i, side] * (1 - hold))
                z, y = ct * along - st * up, ct * up + st * along        # the stroke's plane, tipped: the back sweep also presses down
                th = 2 * np.pi * (self.beat[i] + .5 * side)              # left and right take turns
                e = self.row[i, side]
                phi = np.radians(52) + np.radians(18 + 20 * abs(e)) * np.sin(th)
                forward = .5 + .5 * np.tanh(3 * np.cos(th))              # 1 while the fin swings forward
                psi = np.pi / 2 * ((1 - max(-e, 0)) * forward + (1 - max(e, 0)) * (1 - forward))        # 0 broadside, a quarter turn feathered
                phi, psi = phi * (1 - hold) + np.pi / 2 * hold, psi * (1 - hold)
                x = sign * across
                d, w = np.cos(phi) * z + np.sin(phi) * x, -np.sin(phi) * z + np.cos(phi) * x
                root = c + x * (np.interp(STA[FIN_AT], _S, _WIDE) / 2 * self.L[i]) - up * .035 * self.L[i]
                k = i * PER + NS + side
                p.r[k] = root + d * (.62 * FIN_LEN * self.L[i])
                p.n[k] = np.cos(psi) * w + np.sin(psi) * y
                p.t[k] = -np.sin(psi) * w + np.cos(psi) * y
                p.b[k] = d
                self.fin[i, side] = root, d, p.t[k]

    def bodies(self):
        """The fishes' stations in the world, for the tentacles: centres, across, up, along, half sizes, velocities."""
        sw, p, o = self.swim, self.p, self.p.owner[self.sta]
        rot = lambda v: np.einsum("eij,ej->ei", sw.R[o], v[self.sta])
        c = sw.X[o] + rot(p.r)
        v = np.zeros_like(c) if self.was is None else (c - self.was) / DT
        self.was = c
        return c, rot(p.n), rot(p.b), rot(p.t), self.half, v

    def sense(self, dt):
        sw = self.swim
        fwd = -sw.R[:, :, 2]
        if self.look is None:
            self.look = fwd.copy()
        k = min(dt / .10, 1.0)
        self.look = _unit(self.look + (fwd - self.look) * k)
        rates = np.einsum("fji,fj->fi", sw.R, sw.xi[:, 3:])
        self.turning += (-rates[:, 1] - self.turning) * min(dt / .12, 1.0)              # to the right, evened out
        self.speed = np.einsum("fi,fi->f", sw.xi[:, :3], self.look)

    def steer(self, i, target, dt, hurry=1.0, flow=None):
        """The reflexes of fish i: make the shape that takes its nose toward `target`. Never a move: only bend, arch, beat and fins."""
        sw, L = self.swim, self.L[i]
        R = sw.R[i]
        look = self.look[i]
        flat = _unit(look * [1.0, 0.0, 1.0])                                              # the way it faces, on the level
        right = np.array([-flat[2], 0.0, flat[0]])
        d = np.asarray(target) - (sw.X[i] + look * .25 * L)
        far, ahead, across, rise = float(np.linalg.norm(d)), float(d @ flat), float(d @ right), float(d[1])
        level = float(np.hypot(ahead, across))                                            # how far off it is, on the level
        yaw = float(np.arctan2(across, ahead))
        nose = float(np.arcsin(np.clip(look[1], -1, 1)))                                  # how far its nose is up now
        most = (.34 if hurry > 1 else .22) * L / .075                                     # metres a second: a clownfish is no sprinter
        pivot = False
        self.holding[i] = level < (.45 if self.holding[i] else .2) * L
        if self.holding[i]:                                                               # there, or right under or over it: it holds; its fins see to the height
            want, yaw = 0.0, 0.0
        elif level < 1.2 * L and abs(yaw) > .95:                                          # close by but not in front of it. Its tightest swimming turn is
            if abs(yaw) > 2.2 and level < .5 * L:                                         # wider than that, so: just behind, it backs up without turning;
                want, yaw = max(3.0 * ahead, -.06), 0.0
            else:                                                                         # beside it, it turns on the spot, hardly beating
                want, pivot = 0.0, True
        else:                                                                             # in front or further off: it swims at it, bending round
            want = min(2.4 * level, most) * (.25 + .75 * max(np.cos(yaw), 0.0)) * hurry
        through = self.speed[i] - (0.0 if flow is None else float(flow @ look))            # its speed through the water
        short = max((want - through) / most, 0.0)                                         # held back, by tentacles or a current: it works harder
        b = np.clip(1.5 * yaw - .10 * self.turning[i], -1.5, 1.5)
        self.bend[i] += np.clip(b - self.bend[i], -14 * dt, 14 * dt)
        self.arch[i] += np.clip(-self.arch[i], -6 * dt, 6 * dt)
        # its nose follows the slope to where it is going (or comes level), by the tail fin's lean, and only while its body is fairly straight:
        # a leaning tail on a bent body rolls it over
        pitch = float(np.clip(np.arctan2(rise, max(level, .5 * L)), -.6, .6)) if want > 0 else 0.0
        tipping = float(R[:, 0] @ sw.xi[i, 3:])                                           # how fast its nose is coming up
        lean = float(np.clip(.6 * (pitch - nose) - .03 * tipping, -.15, .15)) if abs(self.bend[i]) < .5 else 0.0
        self.lean[i] += np.clip(lean - self.lean[i], -20 * dt, 20 * dt)
        brake = float(np.clip((through - want - .04) / .06, 0, 1)) if through > .05 and want >= 0 and not pivot else 0.0
        self.flare[i] += np.clip(brake - self.flare[i], -10 * dt, 10 * dt)                # going too fast: both fins out, a brake
        # height it gets on its side fins, rowing down or up, its body staying near level: as they bob
        h = float(np.clip(rise / .03, -1, 1))
        rising = abs(h) > .5
        if rising:
            row, tilt = np.full(2, .9 * abs(h)), 1.4 * np.sign(h)
        else:
            e = np.clip((want - through) / .05, -1, 1)
            turn = np.clip(1.3 * yaw, -1.2, 1.2)
            row, tilt = np.clip([e + turn, e - turn], -1, 1), 0.0
        self.row[i] += np.clip(row - self.row[i], -16 * dt, 16 * dt)
        self.tilt[i] += np.clip(tilt - self.tilt[i], -10 * dt, 10 * dt)
        effort = np.clip(abs(want) / most + .45 * abs(yaw) * ((0.0 if rising else .45) if pivot else 1.0) + 1.5 * short, 0, 1.35)      # one thing at a time: up first, then round
        self.amp[i] += np.clip(.22 + .85 * effort - self.amp[i], -4 * dt, 4 * dt)          # never still: it waddles in place too
        self.hz[i] += np.clip(2.6 + 2.8 * effort - self.hz[i], -8 * dt, 8 * dt)
        return far


class Mind:
    """What one clownfish wants, as urges with their own clocks. It knows the anemone, the water it feels and the other fish; nothing else."""

    STAY = 7.0                                  # seconds in the anemone before it goes out again, on average
    SPOT = (.4, 2.0)                            # how long one spot in the anemone holds it
    OUT = (.09, .26)                            # how far a speck is that it goes for, metres from the anemone
    TEMPER = .14                                # a second: how often the bigger one sees a near neighbour off

    def __init__(self, rng, boss, nem):
        self.rng, self.boss, self.nem = rng, boss, nem
        self.mode, self.until, self.spot_until = "in", rng.exponential(self.STAY), 0.0
        self.target = self.spot()

    def spot(self):
        """A place among the fingers: on one of them, somewhere along its outer half, where it is now."""
        x = self.nem.x
        for _ in range(20):
            p = x[self.rng.integers(len(x)), self.rng.integers(5, x.shape[1])]
            if p[1] > AY + .025:
                break
        return p + self.rng.normal(size=3) * .006

    def speck(self, away=None):
        for _ in range(30):
            a, up = self.rng.uniform(0, 6.28), np.radians(self.rng.uniform(8, 62))
            way = np.array([np.cos(a) * np.cos(up), np.sin(up), np.sin(a) * np.cos(up)])
            if away is not None and way @ away < .2:
                continue
            p = np.array([AX, AY + .05, AZ]) + way * self.rng.uniform(*self.OUT)
            if p[2] < -.035 and p[2] > -DEEP + .05 and p[1] < WL - .04 and abs(p[0]) < WIDE / 2 - .05 and _out_of(p[None], HARD, .03)[0][0] == 0:
                return p
        return self.spot()

    def think(self, t, me, other, gust, reached):
        """me, other: (where, velocity). Returns (target, hurry)."""
        rng = self.rng
        apart = other[0] - me[0]
        gap = float(np.linalg.norm(apart))
        if self.mode == "out":
            if gust > .10:                                           # a gust: get back in
                self.mode, self.until, self.target = "in", t + max(rng.exponential(self.STAY), 1.5), self.spot()
            elif reached or t > self.until:
                if rng.uniform() < .35 and t <= self.until:
                    self.target = self.speck()                        # another speck before going home
                else:
                    self.mode, self.until, self.target = "in", t + max(rng.exponential(self.STAY), 1.5), self.spot()
        elif self.mode == "in":
            if t > self.spot_until or reached:
                if t > self.spot_until:
                    self.target = self.spot()
                    self.spot_until = t + rng.uniform(*self.SPOT)
            if t > self.until and gust < .05:
                self.mode, self.until, self.target = "out", t + 3.0, self.speck()
            elif self.boss and gap < .07 and rng.uniform() < self.TEMPER * DT * THINK:
                self.mode, self.until = "see off", t + rng.uniform(.5, 1.1)
            elif not self.boss and gap < .055 and (other[1] - me[1]) @ apart < -.05 * gap:      # the big one is coming at it: give way
                self.mode, self.until, self.target = "out", t + 2.0, self.speck(away=-apart / max(gap, 1e-6))
        if self.mode == "see off":
            self.target = other[0]
            if t > self.until:
                self.mode, self.until, self.target = "in", t + max(rng.exponential(self.STAY), 1.5), self.spot()
        return self.target, (1.5 if self.mode == "see off" or (self.mode == "in" and gust > .10) else 1.0)


# ---------------------------------------------------------------------------------------------------------------- the world

class World:
    WALL = 40.0                                 # how stiff a wall is to a fish (radians a second)

    def __init__(self, seed=1, strands=170):
        rng = np.random.default_rng(seed)
        self.rng, self.t, self.n = rng, 0.0, 0
        self.flow = Flow(rng)
        self.nem = Anemone(rng, strands=strands)
        yaw = rng.uniform(0, 6.28, 2)
        R = np.array([[[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]] for a in yaw])
        X = np.array([[AX - .03, AY + .10, AZ + .02], [AX + .05, AY + .13, AZ - .03]])
        self.fish = Clown([.080, .060], X, R)
        self.minds = [Mind(np.random.default_rng([seed, 5, i]), i == 0, self.nem) for i in range(2)]
        self.targets = np.array([m.target for m in self.minds])
        self.push = np.zeros((len(self.fish.p.owner), 3))
        m = np.repeat(self.fish.mass, PER)
        self.stiff, self.damp = m * self.WALL ** 2 / 4, m * 2 * self.WALL / 4
        self.grown = np.concatenate([np.concatenate([self.fish.half[i * NS:(i + 1) * NS, 0], [.004, .004]]) for i in range(2)])
        self.log = []

    def water(self, P):
        return self.flow(P, self.t)

    def step(self):
        dt, f, sw, p = DT, self.fish, self.fish.swim, self.fish.p
        self.flow.tick(self.t)
        f.sense(dt)
        felt = self.flow(sw.X, self.t)
        if self.n % THINK == 0:                                        # it makes up its mind 60 times a second
            for i, m in enumerate(self.minds):
                j = 1 - i
                near = np.linalg.norm(self.targets[i] - (sw.X[i] - sw.R[i, :, 2] * .25 * f.L[i])) < .25 * f.L[i]
                self.targets[i], m.hurry = m.think(self.t, (sw.X[i], sw.xi[i, :3]), (sw.X[j], sw.xi[j, :3]), float(np.linalg.norm(felt[i])), near)
        # rock close in front of its nose: it makes for a place further out and higher, and so goes over or round
        deep, way = _out_of(sw.X + f.look * (.25 * f.L)[:, None], HARD, .035)
        aim = self.targets + (way * [.08, 0, .08] + [0, .06, 0]) * (deep > 0)[:, None]
        for i, m in enumerate(self.minds):
            f.steer(i, aim[i], dt, m.hurry, felt[i])
        f.shape(dt)
        tent = self.nem.step(dt, self.t, self.flow, f.bodies())
        # walls, rock and the tentacles' weight on it: pushes on its pieces, never a move
        o = p.owner
        at = sw.X[o] + np.einsum("eij,ej->ei", sw.R[o], p.r)
        v = sw.xi[o, :3]
        push = np.zeros_like(at)
        push[f.sta] = tent
        deep, way = _out_of(at, HARD, self.grown[:, None])
        hit = deep > 0
        push[hit] += way[hit] * np.maximum(self.stiff[hit] * deep[hit] - self.damp[hit] * (v[hit] * way[hit]).sum(1), 0)[:, None]
        for axis, sign, past in ((2, -1.0, at[:, 2] + self.grown + .006), (1, -1.0, at[:, 1] + .01 - WL), (1, 1.0, .15 - at[:, 1]),
                                 (0, 1.0, -WIDE / 2 + .02 - at[:, 0]), (0, -1.0, at[:, 0] - WIDE / 2 + .02), (2, 1.0, -DEEP + .02 - at[:, 2])):
            push[:, axis] += sign * np.where(past > 0, np.maximum(self.stiff * past - self.damp * sign * v[:, axis], 0), 0)
        self.push = push
        sw.step(dt, water=self.water, push=push)
        self.t += dt
        self.n += 1

    def run(self, seconds, note=True):
        for _ in range(int(round(seconds / DT))):
            self.step()
            if note and self.n % 4 == 0:
                sw = self.fish.swim
                touch = self.nem.touch.sum()
                self.log.append((self.t, *sw.X[0], *sw.X[1], self.flow.level(self.t), self.nem.lean(), touch, self.minds[0].mode, self.minds[1].mode,
                                 float(np.linalg.norm(sw.xi[0, :3])), float(np.linalg.norm(sw.xi[1, :3])),
                                 *np.degrees(np.arcsin(np.clip(-sw.R[:, 1, 2], -1, 1))), *np.degrees(np.arcsin(np.clip(sw.R[:, 1, 0], -1, 1)))))


def world_at(t, seed=1, keep=5.0):
    """The world at second `t`: from the nearest kept moment before it (a kept moment every `keep` seconds, in ~/.cache), stepping on from there."""
    CACHE.mkdir(parents=True, exist_ok=True)
    stamp = int(Path(__file__).stat().st_mtime)
    k = int(t // keep)
    w = None
    while k > 0:
        f = CACHE / f"w{seed}-{stamp}-{k * keep:07.1f}.pkl"
        if f.exists():
            w = pickle.loads(f.read_bytes())
            break
        k -= 1
    if w is None:
        w, k = World(seed), 0
    while w.t < t - 1e-9:
        nxt = min((int(w.t / keep + 1e-6) + 1) * keep, t)
        w.run(nxt - w.t)
        if abs(w.t / keep - round(w.t / keep)) < 1e-6:
            (CACHE / f"w{seed}-{stamp}-{w.t:07.1f}.pkl").write_bytes(pickle.dumps(w))
    return w


# ---------------------------------------------------------------------------------------------------------------- the grey shapes

def _ellipsoid(c, r, nu=18, nv=10):
    v, u = np.meshgrid(np.linspace(0, np.pi, nv), np.linspace(0, 2 * np.pi, nu, endpoint=False), indexing="ij")
    P = np.stack([np.cos(u) * np.sin(v), np.cos(v), np.sin(u) * np.sin(v)], -1).reshape(-1, 3) * r + c
    return P, _grid(nv, nu, True)


def _grid(rows, cols, wrap=False):
    i, j = np.meshgrid(np.arange(rows - 1), np.arange(cols if wrap else cols - 1), indexing="ij")
    j1 = (j + 1) % cols
    a, b, c, d = i * cols + j, i * cols + j1, (i + 1) * cols + j, (i + 1) * cols + j1
    return np.concatenate([np.stack([a, b, d], -1), np.stack([a, d, c], -1)]).reshape(-1, 3)


def _join(parts):
    """[(points, faces, colours)] as one mesh."""
    P, F, C, n = [], [], [], 0
    for p, f, c in parts:
        P.append(p), F.append(f + n), C.append(np.broadcast_to(np.asarray(c, float), (len(p), 3)))
        n += len(p)
    return np.concatenate(P), np.concatenate(F), np.concatenate(C)


def set_mesh():
    """The tank's rock, corals, the small anemone and the sand, as the sketch has them."""
    grey = {"rock": .11, "coral": .17, "anemone": .20, "sand": .34}
    parts = [(*_ellipsoid(c, r), (grey[k],) * 3) for k, c, r in SOLIDS] + [(*_ellipsoid(*BODY, 14, 8), (grey["anemone"] * .45,) * 3)]
    s0, s1 = TANK["sand"]
    half = WIDE / 2 - SK.GLASS
    x, z = np.meshgrid(np.linspace(-half, half, 9), np.linspace(0, -DEEP, 7), indexing="ij")
    sand = np.stack([x, s0 + (s1 - s0) * (-z / DEEP), z], -1).reshape(-1, 3)
    parts.append((sand, _grid(9, 7)[:, ::-1], (grey["sand"],) * 3))
    front = np.array([[-half, 0, -.001], [half, 0, -.001], [-half, s0, -.001], [half, s0, -.001]])         # the bed's cut face at the glass
    parts.append((front, np.array([[0, 1, 3], [0, 3, 2]]), (grey["sand"] * .8,) * 3))
    return _join(parts)


SIDES = 6
_RIM = np.linspace(0, 2 * np.pi, SIDES, endpoint=False)
# a finger's thickness along itself: a slight waist, the swelling a fifth from the tip, the pale nipple
_THICK = np.interp(np.linspace(0, 1, Anemone.N), [0, .15, .6, .80, .90, 1.0], [1.0, 1.0, .88, 1.30, 1.25, .62])


def nem_faces(strands):
    n = Anemone.N
    one = _grid(n, SIDES, True)
    return (one[None] + (np.arange(strands) * n * SIDES)[:, None, None]).reshape(-1, 3)


def nem_colours(nem):
    n = nem.N
    along = np.interp(np.linspace(0, 1, n), [0, .7, .9, 1.0], [.10, .19, .24, .50])           # darker inside the crown, pale tips
    c = along[None, :, None] * np.ones((len(nem.x), 1, SIDES))
    return np.repeat(c.reshape(-1, 1), 3, 1)


def nem_points(nem):
    x = nem.x
    t = np.empty_like(x)
    t[:, 1:-1], t[:, 0], t[:, -1] = x[:, 2:] - x[:, :-2], x[:, 1] - x[:, 0], x[:, -1] - x[:, -2]
    t = _unit(t)
    a = np.cross(t, nem.e[:, None, 0])
    a = _unit(np.where(np.linalg.norm(a, axis=2, keepdims=True) < .25, np.cross(t, nem.e[:, None, 1]), a))        # a finger bent along its own side vector
    b = np.cross(t, a)
    r = (nem.rad[:, None] * _THICK[None])[:, :, None, None]
    ring = x[:, :, None] + r * (np.cos(_RIM)[None, None, :, None] * a[:, :, None] + np.sin(_RIM)[None, None, :, None] * b[:, :, None])
    return ring.reshape(-1, 3)


def _fish_rest():
    """One clownfish at rest, in lengths: (across, up, along) for every point, faces, greys. The body as rings; the fins as sheets."""
    parts = []
    s = np.linspace(0, .80, 21)
    tall, wide = np.interp(s, _S, _TALL), np.interp(s, _S, _WIDE)
    u = np.linspace(0, 2 * np.pi, 10, endpoint=False)
    P = np.stack([wide[:, None] / 2 * np.cos(u)[None], .01 + tall[:, None] / 2 * np.sin(u)[None], np.broadcast_to(s[:, None], (21, 10))], -1).reshape(-1, 3)
    band = lambda z: np.where(((z > .165) & (z < .245)) | ((z > .43) & (z < .535)) | ((z > .715) & (z < .79)), .85, .07)      # the three white bands
    parts.append((P, _grid(21, 10, True), np.repeat(band(P[:, 2])[:, None], 3, 1)))

    def sheet(along, low, high, grey, rows=3):
        g = np.linspace(0, 1, rows)
        Q = np.stack([np.zeros((len(along), rows)), low[:, None] + (high - low)[:, None] * g[None], np.broadcast_to(along[:, None], (len(along), rows))], -1)
        parts.append((Q.reshape(-1, 3), _grid(len(along), rows), (grey,) * 3))
    top, bot = lambda z: .01 + np.interp(z, _S, _TALL) / 2, lambda z: .01 - np.interp(z, _S, _TALL) / 2
    z = np.linspace(.78, 1.0, 6)                                         # the round tail fin
    h = np.interp(z, [.78, .84, .90, .95, 1.0], [.06, .11, .135, .135, .10])
    sheet(z, .01 - h, .01 + h, .30)
    z = np.linspace(.26, .76, 11)                                        # the back fin, in two lobes
    sheet(z, top(z) - .01, top(z) + np.interp(z, [.26, .32, .44, .52, .62, .70, .76], [.0, .065, .055, .035, .075, .06, .01]), .28, 2)
    z = np.linspace(.52, .76, 6)                                         # the anal fin
    sheet(z, bot(z) - np.interp(z, [.52, .60, .68, .76], [.0, .07, .065, .01]), bot(z) + .01, .28, 2)
    z = np.linspace(.30, .44, 4)                                         # the belly fins
    sheet(z, bot(z) - np.interp(z, [.30, .36, .44], [.0, .075, .05]), bot(z) + .01, .28, 2)
    return _join(parts)


_FAN = np.linspace(-.62, .62, 5)


def fish_faces_colours():
    P, F, C = _fish_rest()
    n = len(P)
    fan = np.array([[0, 1, 2], [0, 2, 3], [0, 3, 4], [0, 4, 5]])
    return n, np.concatenate([F, fan + n, fan + n + 6]), np.concatenate([C, np.full((12, 3), .55)])


_REST = _fish_rest()[0]


def fish_points(f, i):
    """Fish i now, in the tank: its rest shape laid along its spine's middle line, and the two side fins where the rowing has them."""
    x, y, z, a, e = (q[0] for q in f.spine[i].line())
    g = W.Spine.GRID
    s = _REST[:, 2]
    x, y, z, a, e = (np.interp(s, g, q) for q in (x, y, z, a, e))
    across = np.stack([np.cos(a), np.zeros_like(a), -np.sin(a)], 1)
    up = np.stack([-np.sin(a) * np.sin(e), np.cos(e), -np.cos(a) * np.sin(e)], 1)
    body = (np.stack([x, y, z], 1) + _REST[:, :1] * across + _REST[:, 1:2] * up) * f.L[i]
    fins = []
    for side in (0, 1):
        root, d, chord = f.fin[i, side]
        rays = np.cos(_FAN)[:, None] * d + np.sin(_FAN)[:, None] * chord
        fins.append(np.concatenate([root[None], root + rays * (FIN_LEN * f.L[i] * (1 - .3 * (_FAN / .62) ** 2))[:, None]]))
    return np.concatenate([body] + fins) @ f.swim.R[i].T + f.swim.X[i]


class Shapes:
    """The grey meshes of a world, made once; `things(world, place)` gives scene_film what to draw now."""

    def __init__(self, world):
        from aquarium.tools import scene_film as F
        P, Fs, C = set_mesh()
        self.set, self.set_points = F.Plain(P, Fs, C), P
        self.nem = F.Plain(nem_points(world.nem), nem_faces(len(world.nem.x)), nem_colours(world.nem))
        n, Ff, Cf = fish_faces_colours()
        self.fish = [F.Plain(np.zeros((n + 12, 3)), Ff, Cf) for _ in range(world.fish.f)]

    def things(self, world, place):
        eye = np.eye(3)
        out = [(self.set, place(self.set_points), eye), (self.nem, place(nem_points(world.nem)), eye)]
        return out + [(s, place(fish_points(world.fish, i)), eye) for i, s in enumerate(self.fish)]


# ---------------------------------------------------------------------------------------------------------------- the pictures

def tv(screen):
    """A real TV as scene_film wants it, in its own frame (x and y from the pane's middle, the glass at z = 0), and the sketch's record of it.
    The eye is the layout's (home_reef_sketch.panes: the room's, as the big tank takes it)."""
    p = SK.panes("room")[screen]
    w, h = p["wide"], p["high"]
    return {"eye": p["eye"], "ll": np.array([-w / 2, -h / 2, 0]), "lr": np.array([w / 2, -h / 2, 0]), "ul": np.array([-w / 2, h / 2, 0])}, p


def tv_place(p):
    base = -p["high"] / 2 + TANK["foot"]
    return lambda P: (P + [TANK["x"], base, 0]) * [1, 1, 1 / SK.SQUASH]


def tv_background(tank, p, size):
    """The sketch's own picture of a tank through its TV, as a background for scene_film (linear light)."""
    from PIL import Image
    img, _ = SK.look(tank, p, size[0])
    if img.shape[:2] != (size[1], size[0]):
        img = np.stack([np.asarray(Image.fromarray(img[..., k].astype(np.float32)).resize(size, Image.BILINEAR)) for k in range(3)], -1)
    veil = np.ones_like(img) * [.05, .11, .17]
    return lambda size_, t, pane: (img, veil)


def water_look():
    from aquarium.tools import scene_film as F
    return F.Water(np.array([.80, .90, 1.0]), np.array([.05, .11, .17]), np.array([.9, .9, .9]))


CLOSE_W = .34                                   # the film's frame is about 35 cm across


def close():
    """The film's own framing: a camera in the water in front of the anemone, a little above it. No squash."""
    w, h = CLOSE_W, CLOSE_W * 9 / 16
    c = np.array([AX + .005, AY + .055, AZ])
    pane = {"eye": c + [0.0, .09, .80], "ll": c + [-w / 2, -h / 2, 0], "lr": c + [w / 2, -h / 2, 0], "ul": c + [-w / 2, h / 2, 0]}

    def background(size, t, pane_):
        g = np.linspace(1.25, .8, size[1])[:, None, None] * np.array([.035, .075, .13])[None, None]
        img = np.ascontiguousarray(np.broadcast_to(g, (size[1], size[0], 3)))
        return img, img
    return pane, (lambda P: P), background


def close_picture(world, shapes, size=(768, 432)):
    from aquarium.tools import scene_film as F
    pane, place, back = close()
    return F.picture(shapes.things(world, place), pane, world.t, back, water_look(), size)


def tv_setup(size):
    """The left TV's `shot(things, t)`, its placing, and the right TV's whole picture (the seahorse tank stands still in this stage).
    The grey shapes are drawn only where the picture is water seen through the tank's front glass: the tank's ends and rim hide the rest."""
    from aquarium.tools import scene_film as F
    lp, lrec = tv(SK.TVS[0])
    rp, rrec = tv(SK.TVS[1])
    look = water_look()
    right = F.picture([], rp, 0.0, tv_background(SK.SEAHORSE, rrec, size), look, size)
    back = tv_background(dict(TANK, solids=[]), lrec, size)
    bare = F.picture([], lp, 0.0, back, look, size)
    x = ((np.arange(size[0]) + .5) / size[0] - .5) * lrec["wide"] - TANK["x"]
    y = (.5 - (np.arange(size[1]) + .5) / size[1]) * lrec["high"] + lrec["high"] / 2 - TANK["foot"]
    wet = ((np.abs(x) < WIDE / 2 - SK.GLASS)[None, :] & ((y > SK.TRIM) & (y < WL))[:, None])[..., None]
    return (lambda things, t: np.where(wet, F.picture(things, lp, t, back, look, size), bare)), tv_place(lrec), right


def film(path, start, seconds=20.0, size=(960, 540), fps=30, seed=1):
    from aquarium.tools import scene_film as F
    w = world_at(start, seed)
    shapes = Shapes(w)
    shot, place, right = tv_setup(size)
    out = F.Film(path, (2 * size[0], size[1]), fps)
    for k in range(int(round(seconds * fps))):
        out.add(np.concatenate([shot(shapes.things(w, place), w.t), right], 1))
        w.run(1 / fps, note=False)
        if k % 30 == 0:
            print(f"  {k / fps:.0f} s", flush=True)
    out.close()
    print("wrote", path)


def close_film(path, start, seconds, size=(768, 432), fps=30, seed=1):
    from aquarium.tools import scene_film as F
    w = world_at(start, seed)
    shapes = Shapes(w)
    out = F.Film(path, size, fps)
    for k in range(int(round(seconds * fps))):
        out.add(close_picture(w, shapes, size))
        w.run(1 / fps, note=False)
    out.close()
    print("wrote", path)


# the film's sheet: four moments, three frames each, at these seconds after each moment's first frame
SPACING = ((0, .5, 1.0), (0, .5, 1.0), (0, .66, 2.64), (0, .75, 1.75))
TITLES = ("1  It ploughs in and turns in its own length", "2  The tentacles close over it",
          "3  A gust throws the whole crown over, and it stands up again", "4  It lies in the hollow with tentacles across its back")


def sheet(path, starts, above=None, seed=1, size=(768, 432)):
    """Twelve frames of ours laid out as the film's twelve (same moments, same spacing, the film's framing); with `above`, the film's sheet on top."""
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
    small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
    gap, head, foot, top = 8, 34, 28, 44
    W_ = 3 * size[0] + 4 * gap
    img = Image.new("RGB", (W_, top + 4 * (head + size[1] + foot)), (16, 16, 16))
    dr = ImageDraw.Draw(img)
    dr.text((gap, 10), "Ours, grey: the same four moments, the same spacing in time, the film's framing (34 cm across)", fill=(240, 240, 240), font=font)
    order = sorted(range(4), key=lambda r: starts[r])
    shots = {}
    w = shapes = None
    for r in order:
        for c, dt in enumerate(SPACING[r]):
            t = starts[r] + dt
            if w is None or t < w.t - 1e-6:
                w = world_at(t, seed)
                shapes = shapes or Shapes(w)
            else:
                w.run(t - w.t, note=False)
            shots[r, c] = close_picture(w, shapes, size)
    for r in range(4):
        y = top + r * (head + size[1] + foot)
        dr.text((gap, y + 4), TITLES[r], fill=(255, 214, 150), font=font)
        for c in range(3):
            x = gap + c * (size[0] + gap)
            img.paste(Image.fromarray(shots[r, c]), (x, y + head))
            dr.text((x + 4, y + head + size[1] + 3), f"{starts[r] + SPACING[r][c]:.2f} s", fill=(230, 230, 230), font=small)
    if above:
        a = Image.open(above).convert("RGB")
        a = a.resize((W_, round(a.height * W_ / a.width)), Image.LANCZOS)
        both = Image.new("RGB", (W_, a.height + img.height), (16, 16, 16))
        both.paste(a, (0, 0))
        both.paste(img, (0, a.height))
        img = both
    img.save(path, quality=90)
    print("wrote", path)


# ---------------------------------------------------------------------------------------------------------------- the checks

def check():
    """Numbers to tune by, none of them a picture: the fish alone in still open water, and the anemone alone in a steady stream and a gust."""
    still = lambda P, t=0: np.zeros_like(P)
    print("a 75 mm clownfish alone in still, open water (no anemone, no walls):")
    for hz, amp, row in ((3.0, .6, 0.0), (4.0, 1.0, 0.0), (4.0, 1.0, 1.0), (3.0, .45, 1.0), (5.2, 1.2, 1.0)):
        f = Clown([.075], [[0, 0, 0]], [np.eye(3)])
        f.hz[:], f.amp[:], f.row[:] = hz, amp, row
        for _ in range(int(3 / DT)):
            f.shape(DT)
            f.swim.step(DT)
        v = f.swim.xi[0, :3]
        print(f"  beat {hz} Hz, strength {amp}, fins {row:+.0f}: after 3 s {np.linalg.norm(v):.3f} m/s = {np.linalg.norm(v) / .075:.1f} lengths/s, "
              f"gone {np.linalg.norm(f.swim.X[0]):.3f} m, nose {np.degrees(np.arcsin(-f.swim.R[0, 1, 2])):+.0f} deg up")
    for bend, arch, lean in ((1.2, 0, 0), (0, .5, 0), (0, 0, .45), (0, .5, .45), (0, -.5, -.45)):
        f = Clown([.075], [[0, 0, 0]], [np.eye(3)])
        f.hz[:], f.amp[:], f.bend[:], f.arch[:], f.lean[:] = 4.5, 1.0, bend, arch, lean
        f.row[:] = (1, -1) if bend else (.5, .5)
        for _ in range(int(.6 / DT)):
            f.shape(DT)
            f.swim.step(DT)
        fwd = -f.swim.R[0, :, 2]
        print(f"  bend {bend}, arch {arch}, lean {lean}, 0.6 s: heading {np.degrees(np.arctan2(fwd[0], -fwd[2])):+.0f} deg to the right, nose {np.degrees(np.arcsin(fwd[1])):+.0f} deg up, "
              f"moved {np.linalg.norm(f.swim.X[0]) / .075:.2f} lengths")
    print(f"  mass {Clown([.075], [[0, 0, 0]], [np.eye(3)]).mass[0] * 1000:.1f} g")
    print("the reflexes, alone in still open water: from rest facing -z, to a place 6 cm off (reached = nose within 1.5 cm):")
    for name, to in (("ahead", (0, 0, -.06)), ("to the right", (.06, 0, 0)), ("above", (0, .06, 0)), ("below", (0, -.06, 0)), ("behind", (0, 0, .06)), ("up and right", (.04, .045, 0))):
        f = Clown([.075], [[0, 0, 0]], [np.eye(3)])
        to = np.array(to, float) - [0, 0, .25 * .075]
        when, least, held = None, 9.0, []
        for k in range(int(4 / DT)):
            f.sense(DT)
            far = f.steer(0, to, DT)
            least = min(least, far)
            if k * DT > 2:
                held.append((far, np.linalg.norm(f.swim.xi[0, :3])))
            if far < .2 * .075 and when is None:
                when = k * DT
            f.shape(DT)
            f.swim.step(DT)
        fwd = -f.swim.R[0, :, 2]
        print(f"  {name}: reached after {when and round(when, 2)} s; nearest {least * 100:.1f} cm; after 4 s {far * 100:.1f} cm off, nose {np.degrees(np.arcsin(fwd[1])):+.0f} deg up, "
              f"rolled {np.degrees(np.arcsin(np.clip(f.swim.R[0, 1, 0], -1, 1))):+.0f} deg; from 2 to 4 s on average {np.mean(held, 0)[0] * 100:.1f} cm off at {np.mean(held, 0)[1]:.3f} m/s")
    rng = np.random.default_rng(1)
    nem = Anemone(rng)
    base = None
    for speed in (0.0, .03, .06, .30):
        stream = lambda P, t, s=speed: np.broadcast_to(np.array([s, 0.0, 0.0]), P.shape)
        for k in range(int(3 / DT)):
            nem.step(DT, k * DT, stream)
        base = nem.lean() if base is None else base
        print(f"  anemone in a steady {speed} m/s: outer tips turned {nem.lean():.0f} deg from rest after 3 s")
    t0 = None
    for k in range(int(3 / DT)):
        nem.step(DT, k * DT, still)
        if t0 is None and nem.lean() < base + 8:
            t0 = k * DT
    print(f"  the stream stops: back within 8 deg of its still-water set after {t0 and round(t0, 2)} s; after 3 s {nem.lean():.0f} deg")


def scout(seconds, seed=1):
    import time
    began = time.time()
    w = world_at(seconds, seed)
    log = w.log
    print(f"{seconds} s of the world in {time.time() - began:.0f} s of processor")
    t = np.array([r[0] for r in log])
    X = np.array([r[1:7] for r in log], float).reshape(-1, 2, 3)
    gust, lean, touch = (np.array([r[k] for r in log], float) for k in (7, 8, 9))
    modes = [(r[10], r[11]) for r in log]
    speed = np.array([r[12:14] for r in log], float)
    nose, roll = np.array([r[14:16] for r in log], float), np.array([r[16:18] for r in log], float)
    print("gusts begin:", [round(g, 1) for g, _ in w.flow.gusts], " the lean in a gust:", round(float(lean[gust > .9].mean()), 0) if (gust > .9).any() else None,
          " between:", round(float(lean[gust < .05].mean()), 0))
    far = np.linalg.norm(X - [AX, AY + .04, AZ], axis=2)
    print(f"touching the anemone {np.mean(touch > 0):.0%} of the time; mean speed {speed.mean(0).round(3)} m/s; farthest from it {far.max(0).round(2)} m; "
          f"nearest the glass {(-X[..., 2]).min(0).round(3)} m")
    print(f"nose up or down, degrees: mean {nose.mean(0).round(0)}, typical {np.abs(nose).mean(0).round(0)}, most {np.abs(nose).max(0).round(0)}; "
          f"rolled: typical {np.abs(roll).mean(0).round(0)}, most {np.abs(roll).max(0).round(0)}; lowest {X[..., 1].min(0).round(2)} m (disc at {AY}); "
          f"below the disc {np.mean(X[..., 1] < AY - .03, 0).round(2)} of the time")
    for i in (0, 1):
        m = np.array([a[i] for a in modes])
        change = np.flatnonzero(m[1:] != m[:-1]) + 1
        print(f"fish {i}:", " ".join(f"{t[c]:.1f}:{m[c]}" for c in change))
    np.savez(CACHE / f"log{seed}.npz", t=t, X=X, gust=gust, lean=lean, touch=touch, speed=speed, mode=np.array(modes))
    return w


def moments(seed=1, after=3.0):
    """From a scouted log, the four moments the film's sheet shows, as starting seconds: an entry, the tentacles closing over a fish, a gust, a
    fish lying still in the hollow. Found by what happened, never arranged."""
    with np.load(CACHE / f"log{seed}.npz") as f:
        t, X, gust, touch, speed = (f[k] for k in ("t", "X", "gust", "touch", "speed"))
    far = np.linalg.norm(X - [AX, AY + .04, AZ], axis=2)
    calm = gust < .02
    ok = (t > after) & (t < t[-1] - 3.2)
    entries = [(k, i) for i in (0, 1) for k in range(20, len(t)) if ok[k] and far[k, i] < .10 <= far[k - 1, i] and far[k - 15, i] > .135 and calm[k] and X[k, i, 1] > AY + .04]
    entries.sort()
    out = [t[entries[0][0]] - .15 if entries else after]
    rest = entries[1:] or entries
    if rest:
        k = rest[len(rest) // 2][0]
        out.append(t[k + int(np.argmax(touch[k:k + 75]))] - .5)
    else:
        out.append(t[int(np.argmax(np.where(ok, touch, 0)))] - .5)
    g = np.flatnonzero((gust[1:] > 0) & (gust[:-1] == 0) & ok[1:])
    out.append(t[g[0]] + .30 if len(g) else after)
    best = (9.0, after)
    for i in (0, 1):
        low = (far[:, i] < .10) & (X[:, i, 1] < AY + .10) & calm & ok
        for k in range(0, len(t) - 60, 5):
            if low[k:k + 60].all():
                best = min(best, (float(speed[k:k + 60, i].mean()), float(t[k])))
    out.append(best[1])
    print("moments (entry, closed over, gust, lying):", [round(float(x), 2) for x in out], " entries at", [(round(float(t[k]), 1), i) for k, i in entries])
    for k in g:
        a, b = np.searchsorted(t, [t[k] - 8, t[k] + 12])
        z = X[a:b, :, 2]
        if b > a:
            print(f"  a clip from {t[k] - 8:.1f} s: entries {sum(a <= e < b for e, _ in entries)}; nearest the glass {-z.max():.3f} m at {t[a + z.max(1).argmax()]:.1f} s; "
                  f"farthest {-z.min():.3f} m; touching {np.mean(touch[a:b] > 0):.0%}")
    return [float(x) for x in out]


def main():
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == "check":
        check()
    elif a[0] == "scout":
        scout(float(a[1]), int(a[2]) if len(a) > 2 else 1)
    elif a[0] == "still":
        from aquarium.tools import scene_film as F
        w = world_at(float(a[2]))
        shapes = Shapes(w)
        if len(a) > 3 and a[3] == "tv":
            shot, place, right = tv_setup((960, 540))
            pic = np.concatenate([shot(shapes.things(w, place), w.t), right], 1)
        else:
            pic = close_picture(w, shapes)
        F.save(pic, a[1])
        print("wrote", a[1])
    elif a[0] == "auto":                                  # auto SECONDS OUT.jpg [FILM-SHEET.jpg]: scout, find the four moments, lay them out
        scout(float(a[1]))
        sheet(a[2], moments(), a[3] if len(a) > 3 else None)
    elif a[0] == "sheet":
        sheet(a[1], [float(x) for x in a[2:6]], a[6] if len(a) > 6 else None)
    elif a[0] == "close":
        close_film(a[1], float(a[2]), float(a[3]))
    elif a[0] == "film":
        film(a[1], float(a[2]), float(a[3]) if len(a) > 3 else 20.0)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
