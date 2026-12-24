"""The big tank's sharks as bodies that swim by their own movement (aquarium/service/world/swim.py): the pieces a sand tiger and a blacktip are
cut into, from the same outlines and the same middle line as the mesh and the shader (bigtank_shark.py)."""
from __future__ import annotations

import numpy as np

from aquarium.service.world import swim as W
from aquarium.tools import bigtank_shark as F
from aquarium.tools import bigtank_shark_behave as B
from aquarium.tools.bigtank_behave import wrap

STATIONS = W.Spine.GRID[::4]
HEAVY = {"sandtiger": 0.0, "blacktip": .025}       # weight in water as a share of weight in air: a sand tiger gulps air and hangs; a reef shark sinks
SWING = {"sandtiger": .85, "blacktip": .92}        # the tail's swing as a share of the drawn one (bigtank_shark.AMP): what the measured swing needs
DRAG = {"sandtiger": .008, "blacktip": .010}       # skin friction on the wetted area
LEAST = {"sandtiger": 0.0, "blacktip": .5}         # the share of its cruise it never drops below: a reef shark swims to breathe and to stay up
# The laps of a shark that must turn by bending: no tighter at their ends than about two body lengths (b squared over a: 5.1 m for the 2.3 m sand
# tiger, 2.6 m for a 1.4 m blacktip). The path-moved sharks' ring (bigtank_shark_behave.RING) has 1.75 m ends: a hairpin for a sand tiger.
LAPS = {"sandtiger": (0.0, -8.0, 7.0, 6.0), "blacktip": (0.0, -6.4, 7.4, 4.4)}
TIGHTEST = 1.5                                     # body lengths: the smallest turning circle it will ask of itself
METACENTRE = .003                                  # body lengths: how far the buoyancy sits above the weight (small in sharks: they balance by fin)


def outline(kind):
    """At STATIONS, in body lengths: the whole silhouette's depth (fins and tail in), the body's width, the body's own height."""
    k, sta = F.KINDS[kind], STATIONS
    up, down = (np.interp(sta, k.at, a) for a in (k.up, k.down))
    wide = 2 * np.interp(sta, k.at, k.wide)
    tall = np.maximum(up + down, .004)
    top, low = up.copy(), -down.copy()
    for name, (a, b, tip, rear, high, hollow) in k.fins.items():
        if name in ("pectoral", "pelvic"):
            continue
        on = (sta >= a) & (sta <= max(b, tip))
        if name.startswith("dorsal"):
            top[on] += .6 * high
        else:
            low[on] -= .6 * high
    tt, tl = np.array(k.tail_top), np.array(k.tail_low)
    tail = sta >= .78
    top[tail] = np.maximum(top[tail], np.interp(sta[tail], tt[:, 0], tt[:, 1]))
    o = np.argsort(tl[:, 0])
    low[tail] = np.minimum(low[tail], np.interp(sta[tail], tl[o, 0], tl[o, 1]))
    span = top - low                                                                 # the tail's wake: from its highest point so far to its lowest
    span[tail] = np.maximum.accumulate(top[tail]) - np.minimum.accumulate(low[tail])
    return top - low, wide, tall, span


def paired(kind):
    """The pectoral and pelvic fins as lifting plates: (along, out from the middle, up, area, lift slope), body lengths."""
    k, out = F.KINDS[kind], []
    for name, up in (("pectoral", -.03), ("pelvic", -.04)):
        a, b, tip, rear, high, hollow = k.fins[name]
        area = .55 * (b - a) * high * 1.3
        ar = high ** 2 / area
        out.append(((a + b) / 2, float(np.interp((a + b) / 2, k.at, k.wide)) + .45 * high, up, area, 2 * np.pi * ar / (ar + 2)))
    return out


def body(pieces, at, kind, n=1, envelope=None, drag=.005, cross=1.0, edge=1.0):
    k = F.KINDS[kind]
    depth, wide, tall, span = outline(kind)
    return W.Spine(pieces, at, n, k.metres, envelope or F.AMP, F.PIVOT, k.wave, STATIONS, depth, wide, tall, drag=drag, cross=cross, fins=paired(kind),
                   span=span, edge=edge)


def per(kind):
    return len(STATIONS) + 2 * len(paired(kind))


def alone(kind, **kw):
    """One shark by itself in open water, for the checks: (pieces, spine, swim, motor)."""
    k = F.KINDS[kind]
    p = W.Pieces(np.zeros(per(kind), int))
    if kw.get("envelope") is None:
        kw["envelope"] = tuple(SWING[kind] * a for a in F.AMP)
    kw.setdefault("drag", DRAG[kind])
    sp = body(p, slice(0, per(kind)), kind, **kw)
    w = W.Swim(p, [[0, 0, 0]], [np.eye(3)], sink=sp.mass * W.G * HEAVY[kind], righting=sp.mass * W.G * METACENTRE * k.metres)
    m = W.Motor(sp, k.hertz, k.speed)
    m.least = LEAST[kind]
    return p, sp, w, m


# ------------------------------------------------------------------------------------------------------- in the tank

class SwimShark(B.Shark):
    """A shark of the tank that moves only by its body. Its behaviour (bigtank_shark_behave.Shark) decides what it wants: a heading, a height, a
    speed. Each step that becomes a turn, a speed and a climb for its motor; where it then is, is the water's answer (Water.step)."""

    in_water = True

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.want, self.amp, self.urge = (0.0, self.base, 0.0), SWING[self.kind], np.zeros(3)
        self.lap, self.most = LAPS[self.kind], self.k.speed / (TIGHTEST * self.k.metres)
        self.enter = (-7.5, -3.5, self.lap[1] + .25 * self.lap[3])       # its laps are deeper: it turns in from further back and further upstream

    def nudge(self, v):
        """The world's last resort (two skins too near): a wish to go that way, not a push."""
        self.urge = np.asarray(v, float)

    def step(self, dt, others=()):
        self.t += dt
        self._away(others, dt)
        head, high = self.think(others)
        head = wrap(head + self.dodge)
        # the snout goes ahead: never point it further towards the glass than there is water for it
        most_in = np.arcsin(np.clip(.8 * (-self.pos[2] - .20 * self.bl - .14) / (.40 * self.bl), 0, 1))
        if -np.cos(head) > np.sin(most_in):
            head = (1 if np.sin(head) >= 0 else -1) * (np.pi / 2 + most_in)
        turn = .8 * wrap(head - self.yaw) + .6 * float(self.urge @ self.A[:, 0])
        climb = (high + self.sink - self.pos[1]) * (.6 if self.managed else .35) + .15 * self.urge[1]
        speed = self.base * (1 + .05 * np.sin(self.t * .31 + self.slow[1]) + .03 * np.sin(self.t * .83 + self.slow[2]))
        self.want = (float(np.clip(turn, -self.most, self.most)), float(speed), float(np.clip(climb, -.24, .24)))       # never steeper than 14 degrees
        self.urge = np.zeros(3)

    def record(self) -> dict:
        return {"phase": self.phase, "amp": self.amp, "bend": self.bend / 1.3, "pamp": 0.0, "pect": 0.0}

    def body(self, P):
        return F.swim(P, self.phase, self.amp, self.bend, self.k.wave) * self.bl @ self.A.T + self.pos


class Water:
    """All the swimming sharks of a tank as one set of bodies, stepped together once a tick. The glass, the sand and the surface are what a body
    meets if its steering failed: a springy wall on each piece of it, never a move."""

    GLASS, WALL = -.10, 5.0                        # metres: where the glass begins to press; how stiff a wall is (radians a second, critically damped)

    def __init__(self, sharks, tank, seed=0):
        kinds = sorted({s.kind for s in sharks})
        order = [s for k in kinds for s in sharks if s.kind == k]
        n = per(kinds[0])
        self.p = W.Pieces(np.repeat(np.arange(len(order)), n))
        self.groups, sink, righting, side, vert, mass = [], [], [], [], [], []
        rng = np.random.default_rng([seed, 7])
        for k in kinds:
            mine = [s for s in order if s.kind == k]
            first = order.index(mine[0])
            K = F.KINDS[k]
            sp = body(self.p, slice(first * n, (first + len(mine)) * n), k, len(mine), envelope=tuple(SWING[k] * a for a in F.AMP), drag=DRAG[k])
            sp.phase[:] = rng.uniform(0, 1, len(mine))
            sp.shape()
            motor = W.Motor(sp, K.hertz, K.speed)
            motor.least = LEAST[k]
            self.groups.append((mine, sp, motor, np.arange(first, first + len(mine))))
            sink.append(sp.mass * W.G * HEAVY[k])
            righting.append(sp.mass * W.G * METACENTRE * K.metres)
            depth, wide, tall, span = outline(k)
            fins = np.full(2 * len(paired(k)), .06)
            side.append(np.tile(np.concatenate([wide / 2, fins]) * K.metres, len(mine)))
            vert.append(np.tile(np.concatenate([depth / 2, 0 * fins]) * K.metres, len(mine)))
            mass.append(np.repeat(sp.mass, n))
        self.swim = W.Swim(self.p, [s.pos for s in order], [s.A for s in order], sink=np.concatenate(sink), righting=np.concatenate(righting))
        self.swim.start(np.array([-s.A[:, 2] * s.speed for s in order]))
        self.side, self.vert, mass = np.concatenate(side), np.concatenate(vert), np.concatenate(mass)
        self.stiff, self.damp = mass * self.WALL ** 2 / 4, mass * 2 * self.WALL / 4      # a body meets a wall with about four of its pieces
        self.floor, self.surface = tank["floor"] + .06, tank["surface"] - .06
        self.pressed = 0.0                         # for the checks: the hardest any wall pressed last step, newtons

    def step(self, dt):
        sw, p = self.swim, self.p
        for mine, sp, motor, who in self.groups:
            for j, s in enumerate(mine):
                motor.turn[j], motor.speed[j], motor.climb[j] = s.want
            motor.sense(sw, who, dt)
            motor.act(dt)
        o = p.owner
        at = sw.X[o] + np.einsum("eij,ej->ei", sw.R[o], p.r)
        v = sw.xi[o, :3]
        push = np.zeros_like(at)
        for axis, way, past in ((2, -1.0, at[:, 2] + self.side - self.GLASS), (1, 1.0, self.floor - (at[:, 1] - self.vert)),
                                (1, -1.0, at[:, 1] + self.vert - self.surface)):
            push[:, axis] += way * np.where(past > 0, np.maximum(self.stiff * past - self.damp * way * v[:, axis], 0), 0)
        self.pressed = float(np.abs(push).max())
        sw.step(dt, push=push)
        for mine, sp, motor, who in self.groups:
            for j, s in enumerate(mine):
                b = who[j]
                s.pos, s.A = sw.X[b].copy(), sw.R[b].copy()
                fwd = motor.fwd[j]                  # where it is heading, the beat's swing evened out: what it steers by
                s.yaw, s.pitch, s.bank, s.w = float(np.arctan2(fwd[0], -fwd[2])), float(motor.pitch[j]), float(-motor.roll[j]), float(motor.yawing[j])
                s.speed, s.phase, s.bend, s.amp = float(max(motor.u[j], .05)), float(sp.phase[j]), float(sp.bend[j]), float(SWING[s.kind] * sp.amp[j])


SwimShark.Water = Water
