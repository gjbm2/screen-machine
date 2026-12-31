"""The big tank's green turtle as a body that swims by its own flippers (aquarium/service/world/swim.py). Nothing here sets where it is or how
fast it goes: the pose the shader draws (bigtank_turtle.posed of the wire record: the front flippers' beat, each side's effort and fold, the head's
look, the hind flippers' rudder) is cut into pieces, the pieces push on the water, and the turtle goes where that takes it.

Pieces, all rewritten from the drawn pose each step:
- the shell: SHELL stations along it, a blunt lifting body (its own mass, the water it carries sideways and up and down, cross-flow drag, form drag
  along itself, and the lift a flat body sheds along its tapering rear half);
- the head and neck: one small plate each way, turned as the head looks: a rudder and elevator at the front, with a long arm;
- each front flipper: STRIPS spanwise strips, each a lifting plate lying where the drawn flipper lies at that phase, with its twist. Their lift
  stalls (the core's plates do not: the cap is applied here, see `stall`);
- each hind flipper: two strips of a paddle, flat as drawn: an elevator when the drawn `lift` curls it, and a brake on the side it is swung to.

`Turtle`: the body. `Reflex`: what the turtle does with it to get what it wants (a turn rate, a speed, a climb): the turtle's Motor.
Sizes are bigtank_turtle's (shell lengths). Mass, drag and lift numbers: GUESS from the shape unless aquarium/handover/big-tank-propulsion.md says
otherwise; each is one named number below.
"""
from __future__ import annotations

import numpy as np

from aquarium.service.world import swim as W
from aquarium.tools import bigtank_turtle_behave as B
from aquarium.tools.bigtank_behave import wrap
from aquarium.tools import bigtank_turtle as T

SHELL = np.array([.07, .21, .36, .50, .64, .79, .93])        # along the shell, from its front edge
STRIPS = 8                                                   # along each front flipper
EDGES = np.linspace(.10, T.REACH, STRIPS + 1)
MID = (EDGES[1:] + EDGES[:-1]) / 2
HIND_AT = np.array([.09, .22])                               # along each hind flipper
HIND_DS = np.array([.15, .16])
PER = len(SHELL) + 1 + 2 * STRIPS + 2 * len(HIND_AT)

FULL = .80                    # how much of its box the shell's section fills
BODY_DRAG = .22               # form and skin drag along itself, on the frontal area (a streamlined blunt body with limbs: GUESS)
CROSS = 1.0                   # cross-flow drag of the shell, sideways and up and down
ROUND = .60                   # a short wide body carries less water than a long strip of the same width would
SLOPE = 4.5                   # a flipper strip's lift slope per radian (aspect ratio about 9 for the pair)
STALL = 1.0                   # the most a strip's attached lift gives, as a normal force coefficient (a beating flipper holds more than a still wing)
PLATE = 1.15                  # a plate broadside to the flow
METACENTRE = .007             # shell lengths: buoyancy above weight (the lungs lie under the top of the shell, but the shell's bone is up there too: GUESS)
LUNGS_AHEAD = .07             # shell lengths: the lungs lie ahead of the weight, under the front two thirds of the shell: light, its head comes up (GUESS)
STEER = 1.27                  # radians a second it turns, beating at its cruise, with everything hard over (measured in the free-swimming check)
SLIP = 1.0                    # how hard it steers out of a sideways slide: without it the round shell skids on and the skid turns it further
STRIDE = 1.5                  # shell lengths a beat carries it, beating without a pause: what the free-swimming check gives for the drawn stroke
LUNGS = .035                  # of its weight: how far it can make itself heavy or light with the air it holds


def _cross(a, b):
    return np.stack([a[..., 1] * b[..., 2] - a[..., 2] * b[..., 1], a[..., 2] * b[..., 0] - a[..., 0] * b[..., 2], a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]], -1)


def _unit(a):
    return a / np.sqrt((a * a).sum(-1, keepdims=True))


def _shell_numbers():
    """Per station, in shell lengths: (ds, width, height, middle's height)."""
    v = SHELL
    ds = np.gradient(v)
    wide = 2 * T.WIDE(v)
    top = T.RIM(v) + T.DOME(v) + .012
    low = T.RIM(v) - T.KEEL(v) - .012
    return ds, wide, top - low, (top + low) / 2


_DS, _WIDE, _TALL, _MIDDLE = _shell_numbers()
_CHORD_MID = (T.TRAIL(MID) + T.LEAD(MID)) / 2
_I = np.clip(np.searchsorted(T.R, MID) - 1, 0, len(T.R) - 2)
_F = (MID - T.R[_I]) / T.R[1]


class Turtle:
    """`n` turtles in pieces[at]. Set the pose (`phase` in beats, `effort` (n, 2) left and right 0..1, `held`, `fold` (n, 2), `look` (n, 2) right and up,
    `rudder`), then `shape()`; the record that goes on the wire is `record(i)`, and the pose worked from is exactly what the shader makes of it."""

    def __init__(self, pieces: W.Pieces, at: slice, n=1, shell=1.0):
        self.p, self.at, self.n = pieces, at, n
        self.L = np.broadcast_to(np.asarray(shell, float), (n,)).copy()
        self.phase, self.held, self.rudder = np.zeros(n), np.zeros(n), np.zeros(n)
        self.effort, self.fold, self.look = np.ones((n, 2)), np.zeros((n, 2)), np.zeros((n, 2))
        self.was = None
        L = self.L[:, None]
        ds, wide, tall = _DS[None] * L, _WIDE[None] * L, _TALL[None] * L
        k = {f: np.zeros((n, PER)) for f in W.Pieces.FIELDS}
        s = slice(0, len(SHELL))
        body = W.RHO * FULL * wide * tall * ds
        k["mu"][:, s] = body
        k["mn"][:, s] = W.RHO * np.pi / 4 * tall ** 2 * ds
        k["mb"][:, s] = ROUND * W.RHO * np.pi / 4 * wide ** 2 * ds
        k["kn"][:, s] = .5 * W.RHO * CROSS * tall * ds
        k["kb"][:, s] = .5 * W.RHO * CROSS * wide * ds
        front = np.pi / 4 * (wide * tall).max(1, keepdims=True)
        k["kt"][:, s] = .5 * W.RHO * BODY_DRAG * front * ds / ds.sum(1, keepdims=True)
        lost = lambda m: np.concatenate([np.maximum(m[:, :-1] - m[:, 1:], 0), m[:, -1:]], 1)
        k["sb"][:, s] = lost(ROUND * W.RHO * np.pi / 4 * wide ** 2)
        k["sn"][:, s] = lost(W.RHO * np.pi / 4 * tall ** 2)
        k["iroll"][:, s] = body * (wide ** 2 + tall ** 2) / 16 + W.RHO * np.pi / 128 * (wide ** 2 - tall ** 2) ** 2 * ds
        k["kroll"][:, s] = .5 * W.RHO * CROSS * wide ** 4 / 32 * ds
        h = len(SHELL)                                                      # the head and neck: .30 long, .12 high, .13 wide
        k["mu"][:, h] = W.RHO * .7 * .30 * .12 * .13 * self.L ** 3
        k["mn"][:, h] = W.RHO * np.pi / 4 * .12 ** 2 * .30 * self.L ** 3
        k["mb"][:, h] = W.RHO * np.pi / 4 * .13 ** 2 * .30 * self.L ** 3
        k["ln"][:, h] = .5 * W.RHO * 1.5 * .30 * .12 * self.L ** 2
        k["lb"][:, h] = .5 * W.RHO * 1.5 * .30 * .13 * self.L ** 2
        k["kn"][:, h] = .5 * W.RHO * PLATE * .30 * .12 * self.L ** 2
        k["kb"][:, h] = .5 * W.RHO * PLATE * .30 * .13 * self.L ** 2
        chord = (T.TRAIL(MID) - T.LEAD(MID))[None] * L                       # the front flippers
        span = np.diff(EDGES)[None] * L
        thick = T.THICK(MID)[None] * L
        self.ln0 = np.zeros((n, PER))
        for side in (0, 1):
            f = slice(h + 1 + side * STRIPS, h + 1 + (side + 1) * STRIPS)
            k["mu"][:, f] = W.RHO * .7 * chord * thick * span
            k["mn"][:, f] = W.RHO * np.pi / 4 * chord ** 2 * span
            k["kn"][:, f] = .5 * W.RHO * PLATE * chord * span
            k["kt"][:, f] = .5 * W.RHO * .02 * 2 * chord * span
            self.ln0[:, f] = .5 * W.RHO * SLOPE * chord * span
        g = h + 1 + 2 * STRIPS                                               # the hind flippers
        hw = 2 * np.interp(HIND_AT / T.HIND, [0, .2, .45, .7, .88, .97, 1], [.066, .066, .078, .092, .084, .052, .004])[None] * L
        hs = HIND_DS[None] * L
        for side in (0, 1):
            f = slice(g + side * len(HIND_AT), g + (side + 1) * len(HIND_AT))
            k["mu"][:, f] = W.RHO * .7 * hw * .03 * self.L[:, None] * hs
            k["mn"][:, f] = W.RHO * np.pi / 4 * hw ** 2 * hs
            k["kn"][:, f] = .5 * W.RHO * PLATE * hw * hs
            k["kt"][:, f] = .5 * W.RHO * .02 * 2 * hw * hs
            self.ln0[:, f] = .5 * W.RHO * 2.2 * hw * hs                      # a short broad paddle
        k["ln"] += self.ln0
        for f in W.Pieces.FIELDS:
            getattr(pieces, f)[at] = k[f].ravel()
        self.mass = k["mu"].sum(1)
        self.plates = (self.ln0 > 0).ravel()
        self.attack = np.zeros(n * PER)                                      # each piece's angle to its own path, last step (for the checks)
        # the few rest points whose drawn places give the head's and the hind flippers' frames
        e = .01
        hy = float(T.HY(.13))
        rest = [[0, hy, T.SNOUT + .13, 3], [0, hy, T.SNOUT + .13 + e, 3], [e, hy, T.SNOUT + .13, 3]]
        for side in (-1, 1):
            for l in HIND_AT:
                rest += [[side * .5, 0, l, 2], [side * .5, 0, l + e, 2], [side * (.5 + e), 0, l, 2]]
        self.rest = np.array(rest, float)
        self.shape()

    def record(self, i=0) -> dict:
        return T.record(self.phase[i], self.effort[i], self.held[i], self.fold[i], self.look[i], self.rudder[i], own=True)

    def shape(self, swim: W.Swim = None, who=None, dt=None):
        """Write this step's pieces. With `swim`: also stall the plates by how they met the water in the step just gone."""
        mid = _MIDDLE
        r, t, n, b = (np.zeros((self.n, PER, 3)) for _ in range(4))
        ns, h = len(SHELL), len(SHELL)
        for i in range(self.n):
            L = self.L[i]
            pose = T.posed(self.record(i))
            r[i, :ns] = np.stack([0 * SHELL, mid, SHELL - T.FRONT], 1) * L
            t[i, :ns], n[i, :ns], b[i, :ns] = (0, 0, 1), (1, 0, 0), (0, 1, 0)
            Q = T.stroke(self.rest, self.phase[i], **pose)
            Q = Q.reshape(-1, 3, 3)                                           # a place, a step along and a step across, for each
            tt = _unit(Q[:, 1] - Q[:, 0])
            nn = _unit(_cross(Q[:, 2] - Q[:, 0], tt))
            r[i, h], t[i, h], b[i, h] = Q[0, 0] * L, tt[0], nn[0] * np.sign(nn[0, 1] or 1)      # the head: its length toward the tail, its top
            n[i, h] = _cross(b[i, h], tt[0])
            for side, (sign, amp, fold) in enumerate(((-1, pose["left"], pose["fold"][0]), (1, pose["right"], pose["fold"][1]))):
                line, C, N = T._flipper(self.phase[i], amp, fold, pose["trim"][side])
                at = lambda q: q[_I] + (q[_I + 1] - q[_I]) * _F[:, None]
                line, C, N = at(line), _unit(at(C)), _unit(at(N))
                f = slice(h + 1 + side * STRIPS, h + 1 + (side + 1) * STRIPS)
                flip = np.array([sign, 1, 1])
                r[i, f] = (line + C * _CHORD_MID[:, None]) * flip * L
                t[i, f], n[i, f] = C * flip, N * flip
                b[i, f] = _cross(t[i, f], n[i, f])
            g = h + 1 + 2 * STRIPS
            r[i, g:], t[i, g:], n[i, g:] = Q[1:, 0] * L, tt[1:], nn[1:]
            b[i, g:] = _cross(tt[1:], nn[1:])
        p, at = self.p, self.at
        r, t, n, b = (a.reshape(-1, 3) for a in (r, t, n, b))
        if swim is not None and self.was is not None:
            R, xi = swim.R[who], swim.xi[who]
            vel = np.einsum("fji,fj->fi", R, xi[:, :3])[:, None] + _cross(np.einsum("fji,fj->fi", R, xi[:, 3:])[:, None], self.was.reshape(self.n, PER, 3))
            v = vel.reshape(-1, 3) + (r - self.was) / dt
            vt, vn = np.einsum("ei,ei->e", v, p.t[at]), np.einsum("ei,ei->e", v, p.n[at])
            sc = np.abs(vt * vn) / np.maximum(vt ** 2 + vn ** 2, 1e-9)        # sin x cos of the angle of attack
            self.attack = np.arctan2(vn, np.abs(vt))
            want = self.cn_slope() * sc
            p.ln[at] = self.ln0.ravel() * np.where(want > STALL, STALL / np.maximum(want, 1e-9), 1.0)
        self.was = r.copy()
        p.r[at], p.t[at], p.n[at], p.b[at] = r, t, n, b

    def cn_slope(self):
        s = np.zeros((self.n, PER))
        h = len(SHELL)
        s[:, h + 1:h + 1 + 2 * STRIPS] = SLOPE
        s[:, h + 1 + 2 * STRIPS:] = 2.2
        return s.ravel()


def walls(body: Turtle, swim: W.Swim, who=0, floor=None, surface=None, i=0, glass=None):
    """The sand's and the air's push on one turtle's pieces, newtons, world, for Swim.step(push=): a firm bed with grip under whatever touches it,
    and the weight of whatever is lifted out of the water (it has no buoyancy there). Nothing is moved: these are forces."""
    p = body.p
    at = np.arange(len(p.owner))[body.at].reshape(body.n, PER)[i]            # the i-th turtle's pieces; `who`: its body in the swim
    R, X, xi = swim.R[who], swim.X[who], swim.xi[who]
    r = p.r[at] @ R.T
    y = X[1] + r[:, 1]
    v = xi[:3] + np.cross(xi[3:], r)
    half = np.full(PER, .02 * body.L[i])
    half[:len(SHELL)] = _TALL * body.L[i] / 2
    half[len(SHELL)] = .06 * body.L[i]
    push = np.zeros((PER, 3))
    share = body.mass[i] * W.G / len(SHELL)
    if floor is not None:
        deep = np.clip(floor - (y - half), 0, None)
        on = deep > 0
        push[on, 1] += share * (deep[on] / .01) - 60.0 * v[on, 1]                 # a centimetre of give carries its share of the weight
        push[on, 0] -= 40.0 * v[on, 0]
        push[on, 2] -= 40.0 * v[on, 2]
    if surface is not None:
        out = np.clip((y + half - surface) / (2 * half), 0, 1)
        push[:, 1] -= p.mu[at] * W.G * out
    if glass is not None:                                                    # z: the glass stands at `glass`, the water behind it (z below)
        wide = half.copy()
        wide[:len(SHELL)] = _WIDE * body.L[i] / 2
        deep = np.clip(X[2] + r[:, 2] + wide - glass, 0, None)
        on = deep > 0
        push[on, 2] -= np.maximum(share * (deep[on] / .02) + 60.0 * v[on, 2], 0)       # it gives two centimetres under a share of the weight; it never pulls
    full = np.zeros((len(p.owner), 3))
    full[at] = push
    return full


def alone(shell=1.0):
    """One turtle by itself in open water: (pieces, body, swim, reflex)."""
    p = W.Pieces(np.zeros(PER, int))
    body = Turtle(p, slice(0, PER), 1, shell)
    w = W.Swim(p, [[0, 0, 0]], [np.eye(3)], sink=[0.0], righting=body.mass * W.G * METACENTRE * shell)
    return p, body, w, Reflex(body)


class Reflex:
    """What the turtle does with its body to get what it wants. In: `turn` (radians a second, positive to the right), `speed` (m/s), `climb` (radians,
    nose up), and four states a behaviour may ask for: `hang` (hold still in mid water), `settle` (lie on the bottom), `breathe` (at the surface:
    light, the head up and out), `fold` (n, 2) (a flipper laid back, as along the glass). Out: the pose on the wire and the air in its lungs (`swim.sink`).
    Each step: `sense(swim, who, dt)`, `act(dt)`, then `swim.step(dt, push=reflex.push(floor, surface))`.

    How each is done with the body:
    - speed: it beats, a whole beat at a time, at a rate that would carry it a little faster than it wants (`burst`), and when it is going
      faster than it wants it holds the flippers in the glide until it has slowed: beats and glides are the result, not a timetable.
    - turn: the outer flipper beats harder than the inner (thrust far from the middle turns it), the head looks into the turn and the front
      flippers follow the head (bigtank_turtle.TRIM: the inner one's leading edge down, the outer one's up), which rolls it into the turn and
      lets the flippers' lift pull it round; the hind flipper on the inside is swung out (a brake on that side). It steers by how fast it is
      really turning and by how it is sliding sideways, so going straight is held too; gliding, it takes a beat when the turn is off.
    - climb and dive: the head looks up or down; the hind flippers curl with it and the front flippers' leading edges turn with it: wings in
      front, an elevator behind. Pitch is held by the same reflex. Swimming, its lungs stay trimmed level: it climbs by its flippers (lighter
      lungs lift it bodily, and rising level like that pushes the flippers, which lie ahead of its weight, down: its nose goes the wrong way).
      It does not hold its depth by itself (a beat sinks it a centimetre or two a second): the behaviour asks for the climb that holds it.
    - hang, rise to breathe, settle: the air it holds, no beats. Hanging, a little more air when it is sinking and less when rising. At the
      surface light, which also brings its head up (the lungs lie ahead of the weight: `push`), with the head looking up and out. Settling,
      heavy, the flippers folded back; the sand holds it up (`push`). It leaves the sand by taking the weight off (settle off) and beating.
    """

    def __init__(self, body: Turtle, hertz=1 / T.BEAT, cruise=.36, slow=.8, quick=1.45, burst=1.2):
        self.b, self.hz0, self.u0, self.slow, self.quick, self.burst = body, hertz, cruise, slow, quick, burst
        n = body.n
        self.turn, self.speed, self.climb = np.zeros(n), np.full(n, float(cruise)), np.zeros(n)
        self.hang, self.settle, self.breathe, self.fold = np.zeros(n, bool), np.zeros(n, bool), np.zeros(n, bool), np.zeros((n, 2))
        self.beating, self.hz = np.zeros(n, bool), np.full(n, float(hertz))
        self.u, self.fwd, self.air = np.zeros(n), None, np.zeros(n)
        self.calm, self.gaze, self.lift = np.zeros(n, bool), np.zeros((n, 2)), np.zeros(n)     # lying calm it looks about (`gaze`); `lift`: more air, -1..1
        self.nod = np.zeros(n)                                               # the steady look up or down it has found it needs to hold its angle
        body.held[:], body.phase[:] = 1.0, T.GLIDE_AT                        # it starts in the glide
        body.shape()

    def sense(self, swim: W.Swim, who, dt):
        R, xi = swim.R[who], swim.xi[who]
        fwd = -R[:, :, 2]
        k = min(dt / .6, 1.0)                                                # the turtle's own feel of where it points: evened over half a second
        self.fwd = fwd.copy() if self.fwd is None else self.fwd + (fwd - self.fwd) * k
        self.fwd /= np.linalg.norm(self.fwd, axis=1)[:, None]
        self.now = np.einsum("fi,fi->f", xi[:, :3], fwd)
        self.u += (self.now - self.u) * min(dt / 1.5, 1.0)
        self.pitch = np.arcsin(np.clip(self.fwd[:, 1], -1, 1))
        self.roll = np.arcsin(np.clip(R[:, 1, 0], -1, 1))
        rates = np.einsum("fji,fj->fi", R, xi[:, 3:])                        # about its own right, up and tail axes
        late = min(dt / W.LAG, 1.0)                                          # felt a little late: a reflex answering the very last step's rate would chatter
        self.rates = rates if getattr(self, "rates", None) is None else self.rates + (rates - self.rates) * late
        self.rise = xi[:, 1]
        self.path = getattr(self, "path", 0.0) + (np.arctan2(self.rise, np.maximum(self.u, .12)) - getattr(self, "path", 0.0)) * min(dt / 3.0, 1.0)   # the slope it is really going along, over a beat
        side = np.einsum("fi,fi->f", xi[:, :3], R[:, :, 0])                  # how fast it is sliding to its right
        self.side = side if getattr(self, "side", None) is None else self.side + (side - self.side) * min(dt / .5, 1.0)
        self.swim, self.who = swim, who

    def act(self, dt):
        b = self.b
        still = self.hang | self.settle | self.breathe
        want = np.where(still, 0.0, np.maximum(self.speed, 0))
        # beats and glides: a beat starts and ends with the flipper level on its way back
        before = np.floor(b.phase - T.GLIDE_AT)
        rate = self.burst * want / (STRIDE * b.L) * np.where(self.climb > .25, 1.12, 1.0)         # beats a second that would carry it a little faster than it wants
        self.hz += (np.clip(rate, self.slow * self.hz0, self.quick * self.hz0) - self.hz) * min(dt / 1.0, 1)
        b.phase += np.where(self.beating, self.hz * dt, 0.0)
        done = self.beating & (np.floor(b.phase - T.GLIDE_AT) > before)
        off = np.abs(self.turn + self.rates[:, 1]) > .10                         # it is not turning as it means to: worth a beat to put right
        self.beating &= ~(done & (((self.u > 1.04 * want) & ~off) | still))
        self.beating |= ~self.beating & ((self.now < .80 * want) | off) & ~still
        b.held += (np.where(self.beating, 0.0, 1.0) - b.held) * min(dt / .45, 1)
        # the turn
        right = -self.rates[:, 1]                                               # how fast it is turning to the right now
        slip = self.side / np.maximum(np.abs(self.u), .15)                      # sliding sideways, it turns its nose the way it is really going
        lean = np.clip(self.turn / STEER + 3.0 * (self.turn - right) + SLIP * slip, -1, 1)   # what the turn takes, and more until it turns as it means to
        effort = np.stack([1 + np.minimum(lean, 0) * .45, 1 - np.maximum(lean, 0) * .45], 1) * (1 - .9 * self.fold)
        b.effort += (effort - b.effort) * min(dt / .6, 1)
        b.fold += (np.where(self.settle[:, None], 1.0, self.fold) - b.fold) * min(dt / .8, 1)
        b.rudder += (-.75 * lean * (1 - b.fold.min(1) ** 1.5) - b.rudder) * min(dt / .5, 1)
        # the head: into the turn, and up or down for the climb; the hind flippers follow its look up
        p_err = np.where(still, 0.0, self.climb) - self.pitch
        self.nod = np.clip(self.nod + .5 * np.where(still, p_err, self.climb - self.path) * dt, -.3, .3)     # a beat sinks it a little: it holds its nose up by what that takes
        ahead = np.stack([np.clip(.55 * lean, -.55, .55), np.clip(1.6 * p_err + self.nod - .8 * self.rates[:, 0] + np.where(self.breathe, .45, 0.0), -.5, .5)], 1)
        ahead = np.where(self.calm[:, None], self.gaze, ahead)
        b.look += (ahead - b.look) * min(dt / .5, 1)
        # the lungs
        heavy = np.where(self.settle, .35, np.where(self.breathe, -.6, np.where(self.hang, np.clip(2.5 * self.rise, -1, 1), -self.lift)))  # swimming, it is trimmed level: it climbs by its flippers
        self.air += np.clip(heavy - self.air, -dt / 3, dt / 3)
        self.swim.sink[self.who] = self.air * LUNGS * b.mass * W.G
        b.shape(self.swim, self.who, dt)

    def push(self, floor=None, surface=None, glass=None):
        """What Swim.step(push=) must be given each step for these turtles: where the lungs' lift really acts (ahead of the weight: a couple that
        brings a light turtle's head up and a heavy one's down), and the sand's and the air's push (walls) when a floor or a surface is given."""
        b, w = self.b, self.swim
        full = np.zeros((len(b.p.owner), 3))
        idx = np.arange(len(b.p.owner))[b.at].reshape(b.n, PER)
        level = np.sqrt(np.clip(1 - w.R[self.who][:, 1, 2] ** 2, .09, 1))                               # how far from upright its length lies
        arm = (b.p.r[idx[:, len(SHELL) - 1]] - b.p.r[idx[:, 0]])[:, 2] * level                          # from the first shell piece to the last, metres across
        f = -self.air * LUNGS * b.mass * W.G * LUNGS_AHEAD * b.L * level / arm                          # light: up in front, down behind
        full[idx[:, 0], 1] += f
        full[idx[:, len(SHELL) - 1], 1] -= f
        if floor is not None or surface is not None or glass is not None:
            for i in range(b.n):
                full += walls(b, w, self.who[i], floor, surface, i, glass)
        return full


# ------------------------------------------------------------------------------------------------------- in the tank

class SwimTurtle(B.Turtle):
    """The tank's turtle moving only by its flippers and its lungs. Its behaviour (bigtank_turtle_behave.Turtle.think) says what it wants: a
    heading, a climb, to beat or to glide, a flipper folded, to lie still, to be at the top. Each step that becomes wants for its reflex; where
    it then is, is the water's answer (Water.step). Nothing here or there sets its place."""

    in_water = True
    TURN_IN = 3.0                                  # shell lengths from the glass at which it begins its turn along it: it turns by flippers, in a metre or so
    PASS = 1.0                                     # shell lengths from the glass to its middle as it goes along it. The path-moved turtle goes at 0.62
                                                   # with its near flipper folded; one flipper beating alone turns a real body into the glass, so
                                                   # this one keeps both free and passes a flipper's length further out
    CRUISE = .36                                   # m/s for a metre of shell: what the measured beat carries it at (STRIDE)

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.speed, self.heave, self.urge, self.want, self.rec = .30, 0.0, np.zeros(3), None, None

    def nudge(self, v):
        """The world's last resort (two skins too near): a wish to go that way, not a push."""
        self.urge = np.asarray(v, float)

    def think(self):
        w = super().think()
        if self.do == "glass" and self.stage >= 2:                          # along the glass and off it: further out, both flippers free
            w = w | {"fold": (0.0, 0.0)}
            if self.stage == 2:
                aim = np.pi / 2 + np.clip(.7 * (-self.PASS * self.shell - self.pos[2]), -.45, .25)
                w = w | {"head": self.arg[1] * aim, "glide": None}
                if self.since > 30:                                         # it never got along it: it gives up and goes
                    self._next(3)
        return w

    def step(self, dt):
        self.t += dt
        self.since += dt
        top = self.do == "breathe" and self.stage == 1
        up = top and self.pos[1] > self.surface - .22 * self.shell          # its back is at the surface: it stops swimming and breathes
        if top and not up:
            self.since = 0.0                                                # the breath is timed from when it is up
        if self.do == "glass" and self.stage == 1 and self.pos[2] > -self.TURN_IN * self.shell:
            self._next(2)
        w = self.think()
        still, calm = w["still"] >= 1.0, bool(w.get("calm", False))
        turn = 0.0 if calm else float(np.clip(.95 * wrap(w["head"] - self.yaw), -w["w"], w["w"])) + .6 * float(self.urge @ self.A[:, 0])
        beat = w["glide"] is False or (top and not up)
        speed = self.CRUISE * self.shell * (1.1 if beat else 0.0 if w["glide"] else 1.0)
        self.want = {"turn": turn, "speed": speed, "climb": float(np.clip(w["climb"] + .15 * self.urge[1], -.42, .42)), "fold": w["fold"],
                     "settle": still, "breathe": bool(up), "calm": calm, "gaze": (.35 * np.sin(self.t * .23), .06 + .05 * np.sin(self.t * .4)),
                     "lift": .5 if self.do == "rest" and self.stage == 3 else 0.0}      # it leaves the sand by its lungs first
        self.urge = np.zeros(3)

    def record(self) -> dict:
        return super().record() if self.rec is None else self.rec

    def body(self, P):
        r = self.record()
        return T.stroke(P, r["phase"], **T.posed(r)) * self.shell @ self.A.T + self.pos


class Water:
    """All the tank's turtles on their own flippers, stepped together once a tick. The sand, the glass and the air are forces on the pieces that
    meet them (walls): the sand carries a turtle that lies on it, and what is lifted out of the water weighs what it weighs."""

    def __init__(self, turtles, tank, seed=0):
        self.turtles, n = list(turtles), len(turtles)
        self.p = W.Pieces(np.repeat(np.arange(n), PER))
        self.body = Turtle(self.p, slice(0, n * PER), n, [t.shell for t in self.turtles])
        self.swim = W.Swim(self.p, [t.pos for t in self.turtles], [t.A for t in self.turtles], sink=np.zeros(n),
                           righting=self.body.mass * W.G * METACENTRE * self.body.L)
        self.swim.start(np.array([-t.A[:, 2] * t.speed for t in self.turtles]))
        self.reflex, self.who = Reflex(self.body), np.arange(n)
        self.floor, self.surface, self.glass = tank["floor"], tank["surface"], -B.CLEAR
        self.rows = np.arange(n * PER).reshape(n, PER)
        self.pressed = 0.0                         # for the checks: the hardest any wall pressed last step, newtons

    def step(self, dt):
        m, sw, b = self.reflex, self.swim, self.body
        for j, t in enumerate(self.turtles):
            w = t.want
            if w is not None:
                m.turn[j], m.speed[j], m.climb[j], m.fold[j] = w["turn"], w["speed"], w["climb"], w["fold"]
                m.settle[j], m.breathe[j], m.calm[j], m.gaze[j], m.lift[j] = w["settle"], w["breathe"], w["calm"], w["gaze"], w["lift"]
        m.sense(sw, self.who, dt)
        m.act(dt)
        push = m.push(self.floor, self.surface, self.glass)
        self.pressed = float(np.abs(push).max())
        sw.step(dt, push=push)
        for j, t in enumerate(self.turtles):
            t.pos, t.A = sw.X[j].copy(), sw.R[j].copy()
            fwd = m.fwd[j]                         # where it is heading, the beat's nod evened out: what it steers by
            t.yaw, t.pitch, t.bank, t.w = float(np.arctan2(fwd[0], -fwd[2])), float(m.pitch[j]), float(-m.roll[j]), float(-m.rates[j, 1])
            t.speed, t.climb, t.gliding = float(max(m.u[j], 0.0)), float(m.climb[j]), not bool(m.beating[j])
            t.phase, t.held, t.fold, t.effort, t.look = float(b.phase[j]), float(b.held[j]), b.fold[j].copy(), b.effort[j].copy(), b.look[j].copy()
            t.flat, t.rec = float(b.fold[j].min() ** 1.5), b.record(j)
            shell = self.rows[j, :len(SHELL)]
            low = sw.X[j, 1] + (self.p.r[shell] @ sw.R[j].T)[:, 1] - _TALL * b.L[j] / 2
            t.down = bool(low.min() < self.floor + .004)


SwimTurtle.Water = Water
