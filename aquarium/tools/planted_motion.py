"""The planted view's animals moving, as a grey clip through both real TVs: discus that turn where they hang, and tetras that kick and glide.
Run 2 of the aquarium day, stage "motion" (aquarium/handover/wip/planted/motion.md has the rounds of looking and what is still wrong).

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.planted_motion trace                       one discus in open water: what its fins give
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.planted_motion tape TAPE.npz 90 [seed]     run the two tanks, keep every frame's poses
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.planted_motion windows TAPE.npz            where in a tape a turn, a near and a far fish fall
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.planted_motion still OUT.jpg TAPE.npz 31.5 [480]
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.planted_motion film OUT.mp4 TAPE.npz 20 40 [960]
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.planted_motion sheet OUT.jpg TAPE.npz CLOSE_AT WIDE_AT [u0 v0 u1 v1]
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.planted_motion strip OUT.jpg TAPE.npz AT [u0 v0 u1 v1]     28 frames, 5 a second, across a turn
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.planted_motion close OUT.mp4 TAPE.npz 20 40 1280 u0 v0 u1 v1       a part of the left TV, larger (or: auto auto 1280)
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.planted_motion compare OUT.jpg MINE.jpg    the film's twelve frames above mine

Nothing here sets where an animal is or how fast it goes (owner, 24 Dec). The physics is the shared aquarium/service/world/swim.py: one Pieces
and one Swim hold every body of both tanks.

A DISCUS is a stiff plate that hangs in still water (aquarium/handover/planted.md, "what kind of thing the hero is"). Its pieces:
- the plate: nine stations, stiff. Broadside it carries five times its own weight of water, so it cannot be pushed sideways or spun quickly;
- the tail fin: a blade on a hinge, held shut; it bends into a turn, as a rudder;
- two pectoral fins, the small clear oars behind the gills: two strips each. Each rows about its root: broadside on the stroke that pushes,
  edge-on on the way back. Which stroke pushes, and how far the stroke's plane is tipped up or down, is all the fish chooses. Left against
  right turns it where it hangs; both together nudge it forward, back, up or down. They flutter all the time;
- the soft rear edges of the top and the bottom fin: four strips each, a ripple running along them. Top against bottom tips the nose down
  or up; both together add a slow push.
`Reflex` is what the fish does with those to get what it wants (a heading, a speed along its nose, a rate of rising, a tip of the nose);
`Mind` is its few urges, each on its own clock: look round, move a body length, keep to the group, pick at wood or sand, show itself
broadside to a junior and come on, give way to a senior. No urge knows where the TVs are.

A TETRA is a small spine fish (swim.Spine and swim.Motor): one or two hard tail beats, then a glide that dies away. `Hops` is its urges.

The tanks, their wood and the grey picture are the sketch tool's (planted_sketch.py); fish behind wood are hidden by it, and each fish is drawn
where the bent sight line through the front glass shows it.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

from aquarium.service import panes as PN
from aquarium.service.world import swim as W
from aquarium.tools import planted_sketch as S
from aquarium.tools import scene_film as F

RHO = 1000.0                  # fresh water
DT = 1 / 120                  # a step: fifteen to a tetra's tail beat, thirty to a discus's oar stroke (the machine gives a builder a sixth of a core)
FPS = 30
THINK = 4                     # steps between a discus's thoughts
LEFT, RIGHT = "south-screen", "north-screen"

# ------------------------------------------------------------------------------------------------------------------ the discus's body
# Body lengths; s runs from the snout (0) to the tail fin's tip (1). From the side-on photographs (007, 029, 030) and the head-on one (023).
_S = np.array([0.00, .04, .10, .18, .28, .40, .52, .64, .74, .82, .86])
_TOP = np.array([0.02, .085, .18, .30, .40, .465, .475, .445, .39, .30, .19])        # the outline with its fins: blunt behind, the soft fins running back past the tail's root
_BOT = -np.array([0.02, .07, .155, .28, .39, .455, .475, .445, .39, .30, .19])
_FTOP = np.array([0.015, .08, .165, .26, .33, .36, .34, .28, .19, .10, .07])         # the flesh alone
_FBOT = -np.array([0.015, .065, .14, .245, .33, .37, .35, .28, .19, .10, .07])
_HALF = np.array([0.012, .042, .07, .085, .09, .085, .07, .05, .03, .018, .012])    # half its thickness
CENTRE = .44                  # where the frame's origin sits along the body: about its balance point
HINGE = .86                   # the tail fin's root
TAIL_H = (.15, .36)           # its height at the root and at the tip
STA = np.array([.04, .12, .22, .33, .44, .55, .66, .76, .83])
NB = len(STA)
RIP_S = np.array([.54, .63, .72, .80])
RIP_FROM, RIP_WAVE, RIP_AMP, RIP_H = .46, .34, .034, .10       # where the ripple begins, its wavelength, its swing at the rear end, the strip's height
PEC_AT = (.30, -.06, .085)    # a pectoral fin's root: along, up, out
PEC_LONG = .22
PEC_R = np.array([.4, .8])    # its two strips, along its length
PEC_CHORD = np.array([.10, .15])
PEC_MID, PEC_IDLE, PEC_FULL = np.radians(78), np.radians(16), np.radians(44)       # the stroke's middle (from lying back along the body), its half swing idling and rowing hard
FEATHER_IDLE = np.radians(68)                                                     # idling, both strokes are mostly edge-on: a flutter that pushes little
PER = NB + 1 + 4 + 2 * len(RIP_S)
I_TAIL, I_PEC, I_RIP = NB, NB + 1, NB + 5

ROUND = .64                   # a disc carries 2/pi of the water a long strip of its height would (8/3 rho a^3 against 4/3 pi rho a^3)
CROSS = 1.15                  # a plate broadside
SKIN = .03                    # friction and form drag on both faces, sliding edge-on at a few cm/s (Reynolds number about 10^4)
PLATE = 1.5                   # a small fin broadside, beating: GUESS
PEC_SLOPE, TAIL_SLOPE = 2.0, 2.0
METACENTRE = .0025            # body lengths the buoyancy sits above the weight: little, as in a fish (GUESS; it holds its tilt by fin)

# what the reflexes may do
HZ_IDLE, HZ_FULL = 2.6, 4.2   # pectoral beats a second, idling and rowing hard
RIP_IDLE, RIP_HZ = .7, 6.0    # the ripple's waves a second: idling, and the most it adds either way
TAIL_MOST, TAIL_RATE = .5, 1.6
YAW_BAND, SURGE_BAND, HEAVE_BAND, PITCH_BAND = .14, .03, 0.04, .16      # the error at which it rows as hard as it can: rad/s, m/s, m/s, rad
PITCH_DAMP, ROLL_DAMP = 2.6, 2.6  # how hard it answers a nod or a sway of a radian a second
FIN_LAG = 0.15                 # seconds a fin takes to change what it does
TURN_GAIN = 1.3               # the turning it wants for a radian still to turn


RIM = np.array([[0, 0, 0], [0, 0, -.42], [0, 0, .40], [0, .42, 0], [0, -.42, 0]], float)     # a discus's middle, snout, tail root, top and bottom, body lengths
RIM_STA = np.array([NB // 2, 0, NB - 1, NB // 2, NB // 2])                                   # the station each of those presses on
ROOM = np.array([.28, .50, .50])   # a discus as another's point meets it: half its thickness and the other's, half its height, half its length


def overlaps(X, R, L, grow=1.0):
    """For every pair (i, j): how far each of j's five points is inside i's plate (0: outside; 1: at its middle), (n, n, 5), and the way out of
    it there, world, (n, n, 5, 3)."""
    n = len(X)
    pts = X[:, None] + np.einsum("jab,pb->jpa", R, RIM) * L[:, None, None]
    half = ROOM[None, None, None] * (grow * L)[:, None, None, None]
    q = np.einsum("iba,ijpb->ijpa", R, pts[None] - X[:, None, None]) / half
    deep = np.clip(1 - np.linalg.norm(q, axis=-1), 0, None)
    deep[np.arange(n), np.arange(n)] = 0
    out = np.einsum("iab,ijpb->ijpa", R, q / half)
    return deep, out / np.maximum(np.linalg.norm(out, axis=-1, keepdims=True), 1e-12)


def wrap(a):
    return (np.asarray(a) + np.pi) % (2 * np.pi) - np.pi


def _at(table, s):
    return np.interp(s, _S, table)


class Discus:
    """`n` discus in pieces[at]. Set by `stroke`: each pectoral fin's beat and effort, the stroke plane's tilt, the two ripples, the tail's angle."""

    def __init__(self, pieces: W.Pieces, at: slice, n, metres):
        self.p, self.at, self.n = pieces, at, n
        self.L = np.broadcast_to(np.asarray(metres, float), (n,)).copy()
        L = self.L[:, None]
        k = {f: np.zeros((n, PER)) for f in W.Pieces.FIELDS}
        ds = np.gradient(STA)[None] * L
        depth, tall, wide = (_at(_TOP, STA) - _at(_BOT, STA))[None] * L, (_at(_FTOP, STA) - _at(_FBOT, STA))[None] * L, 2 * _at(_HALF, STA)[None] * L
        b = slice(0, NB)
        body = RHO * np.pi / 4 * tall * wide * ds
        k["mu"][:, b] = body
        k["mn"][:, b] = ROUND * RHO * np.pi / 4 * depth ** 2 * ds
        k["mb"][:, b] = RHO * np.pi / 4 * wide ** 2 * ds
        k["kn"][:, b] = .5 * RHO * CROSS * depth * ds
        k["kb"][:, b] = .5 * RHO * CROSS * wide * ds
        k["kt"][:, b] = .5 * RHO * SKIN * 2 * depth * ds
        k["iroll"][:, b] = body * (tall ** 2 + wide ** 2) / 16 + RHO * np.pi / 128 * depth ** 4 * ds
        k["kroll"][:, b] = .5 * RHO * CROSS * depth ** 4 / 32 * ds
        lt, th, tip = (1 - HINGE) * L[:, 0], np.mean(TAIL_H) * L[:, 0], TAIL_H[1] * L[:, 0]
        per_metre = np.concatenate([ROUND * RHO * np.pi / 4 * depth ** 2, (ROUND * RHO * np.pi / 4 * th ** 2)[:, None]], 1)
        k["sn"][:, b] = np.maximum(per_metre[:, :-1] - per_metre[:, 1:], 0)          # what the plate sheds where it gets lower toward the tail
        k["mu"][:, I_TAIL] = RHO * lt * th * .006 * L[:, 0]
        k["mn"][:, I_TAIL] = ROUND * RHO * np.pi / 4 * th ** 2 * lt
        k["kn"][:, I_TAIL] = .5 * RHO * CROSS * th * lt
        k["kt"][:, I_TAIL] = .5 * RHO * SKIN * 2 * th * lt
        k["ln"][:, I_TAIL] = .5 * RHO * TAIL_SLOPE * th * lt
        k["sn"][:, I_TAIL] = k["qn"][:, I_TAIL] = ROUND * RHO * np.pi / 4 * tip ** 2
        area = (PEC_CHORD * .5 * PEC_LONG)[None] * L ** 2                              # the pectoral fins' strips
        for side in (0, 1):
            f = slice(I_PEC + 2 * side, I_PEC + 2 * side + 2)
            k["mu"][:, f] = RHO * area * .004 * L
            k["mn"][:, f] = RHO * np.pi / 4 * (PEC_CHORD[None] * L) ** 2 * .5 * PEC_LONG * L
            k["kn"][:, f] = .5 * RHO * PLATE * area
            k["kt"][:, f] = .5 * RHO * .02 * 2 * area
            k["ln"][:, f] = .5 * RHO * PEC_SLOPE * area
        dz, hr = np.gradient(RIP_S)[None] * L, RIP_H * L                              # the rippling edges
        for which in (0, 1):
            f = slice(I_RIP + 4 * which, I_RIP + 4 * which + 4)
            k["mu"][:, f] = RHO * hr * dz * .004 * L
            k["mn"][:, f] = RHO * np.pi / 4 * hr ** 2 * dz
            k["kn"][:, f] = .5 * RHO * PLATE * hr * dz
            k["kt"][:, f] = .5 * RHO * .02 * 2 * hr * dz
        for f in W.Pieces.FIELDS:
            getattr(pieces, f)[at] = k[f].ravel()
        self.mass = k["mu"].sum(1)
        self.beat, self.rip = np.zeros((n, 2)), np.zeros((n, 2))
        self.effort, self.tilt, self.tail = np.zeros((n, 2)), np.zeros((n, 2)), np.zeros(n)
        self.sweep, self.feather = np.full((n, 2), PEC_MID), np.full((n, 2), FEATHER_IDLE)
        self.stroke(0.0, np.zeros((n, 2)), self.effort, self.tilt, np.zeros((n, 2)), self.tail)

    def stroke(self, dt, hz, effort, tilt, rip_hz, tail):
        """Move the fins on by `dt`. `effort` (n, 2) left and right, -1..1: which stroke pushes (positive: the stroke toward the tail, which
        drives that side forward) and how hard. `tilt`: the stroke plane tipped so that the push is also upward. `rip_hz` (n, 2) top and
        bottom: the ripple's waves a second, positive running toward the tail."""
        self.beat += hz * dt
        self.rip += rip_hz * dt
        self.effort, self.tilt, self.tail = effort, tilt, tail
        e = self.effort
        ep, em = np.maximum(e, 0), np.maximum(-e, 0)
        c, s = np.cos(2 * np.pi * self.beat), np.sin(2 * np.pi * self.beat)
        self.sweep = PEC_MID + (PEC_IDLE + (PEC_FULL - PEC_IDLE) * np.abs(e)) * c
        back = .5 + .5 * np.tanh(2.5 * s)                                             # 1 on the stroke toward the tail
        fb = FEATHER_IDLE * (1 - ep) + (np.pi / 2 - FEATHER_IDLE) * em                # 0: broadside; a quarter turn: edge-on
        ff = FEATHER_IDLE * (1 - em) + (np.pi / 2 - FEATHER_IDLE) * ep
        self.feather = back * fb + (1 - back) * ff
        self.shape()

    def fin(self, side):
        """A pectoral fin's own directions now, body frame, each (n, 3): along its length, across it in its plane, its face."""
        sign = (-1.0, 1.0)[side]
        phi, psi, tau = self.sweep[:, side], self.feather[:, side], self.tilt[:, side]
        z = np.zeros(self.n)
        o = np.stack([z + sign, z, z], 1)
        a = np.stack([z, -np.sin(tau), np.cos(tau)], 1)                                # toward the tail, and down by the tilt
        e = np.sin(phi)[:, None] * o + np.cos(phi)[:, None] * a
        d = np.cos(phi)[:, None] * o - np.sin(phi)[:, None] * a
        u = np.cross(o, a)
        face = np.cos(psi)[:, None] * d + np.sin(psi)[:, None] * u
        chord = -np.sin(psi)[:, None] * d + np.cos(psi)[:, None] * u
        return e, chord, face

    def ripple(self, which, s):
        """The sideways place of the top (0) or bottom (1) fin's edge at `s` (m,), in body lengths, and its slope: each (n, m)."""
        k = 2 * np.pi * (self.rip[:, which, None] - (s[None] - RIP_FROM) / RIP_WAVE)
        g = RIP_AMP / (.84 - RIP_FROM)
        a = g * np.clip(s[None] - RIP_FROM, 0, None)
        return a * np.sin(k), np.where(s[None] > RIP_FROM, g, 0.0) * np.sin(k) - a * 2 * np.pi / RIP_WAVE * np.cos(k)

    def shape(self):
        n, L = self.n, self.L[:, None]
        r, t, nn, b = (np.zeros((n, PER, 3)) for _ in range(4))
        r[:, :NB, 1] = ((_at(_TOP, STA) + _at(_BOT, STA)) / 2)[None] * L
        r[:, :NB, 2] = (STA - CENTRE)[None] * L
        t[:, :NB], nn[:, :NB], b[:, :] = (0, 0, 1), (1, 0, 0), (0, 1, 0)
        th, lt = self.tail, 1 - HINGE
        r[:, I_TAIL, 0], r[:, I_TAIL, 2] = .55 * lt * np.sin(th) * self.L, (HINGE - CENTRE + .55 * lt * np.cos(th)) * self.L
        t[:, I_TAIL], nn[:, I_TAIL] = np.stack([np.sin(th), 0 * th, np.cos(th)], 1), np.stack([np.cos(th), 0 * th, -np.sin(th)], 1)
        for side, sign in ((0, -1.0), (1, 1.0)):
            e, chord, face = self.fin(side)
            base = np.array([sign * PEC_AT[2], PEC_AT[1], PEC_AT[0] - CENTRE])[None] * L
            for j in (0, 1):
                i = I_PEC + 2 * side + j
                r[:, i], t[:, i], nn[:, i], b[:, i] = base + PEC_R[j] * PEC_LONG * L * e, chord, face, e
        for which, rim in ((0, _at(_TOP, RIP_S) - RIP_H / 2), (1, _at(_BOT, RIP_S) + RIP_H / 2)):
            x, slope = self.ripple(which, RIP_S)
            f = slice(I_RIP + 4 * which, I_RIP + 4 * which + 4)
            q = np.sqrt(1 + slope ** 2)
            r[:, f] = np.stack([x, np.broadcast_to(rim, x.shape), np.broadcast_to(RIP_S - CENTRE, x.shape)], 2) * L[:, :, None]
            t[:, f] = np.stack([slope / q, 0 * q, 1 / q], 2)
            nn[:, f] = np.stack([1 / q, 0 * q, -slope / q], 2)
        p, at = self.p, self.at
        p.r[at], p.t[at], p.n[at], p.b[at] = (a.reshape(-1, 3) for a in (r, t, nn, b))


class Reflex:
    """What a discus does with its fins to get what it wants. In: `head` (radians: the way it wants to point; 0 is into the tank, a quarter
    turn is toward the viewer's right), `go` (m/s along its nose; 0 holds still, below 0 backs off), `rise` (m/s), `tip` (radians, nose up).
    Out: the fins' strokes. Turning: the outer oar pushes and the inner one backs, and the tail bends into the turn. Staying upright: one
    oar lifts and the other presses. The nose's tip: the top fin's ripple against the bottom one's."""

    def __init__(self, body: Discus, rate):
        self.b = body
        n = body.n
        self.rate = np.broadcast_to(np.asarray(rate, float), (n,)).copy()                # the fastest it turns by choice, rad/s
        self.head, self.go, self.rise, self.tip = np.zeros(n), np.zeros(n), np.zeros(n), np.zeros(n)
        self.eff, self.tilt, self.rip, self.tail = np.zeros((n, 2)), np.zeros((n, 2)), np.zeros((n, 2)), np.zeros(n)
        self.gy = np.zeros(n)
        self.easy, self.swing = np.zeros(n), np.zeros(n)                                 # the speed and the turning it asks for now: it eases into both, and out
        self.felt = None
        self.lean = np.zeros(n)                                                          # how far over it lets itself hang (radians, right side up)

    def sense(self, swim: W.Swim, who, dt=DT):
        """What it feels. Its own speeds and turning reach it a tenth of a second late (swim.LAG): the beat of its fins does not come back as a shiver."""
        R, xi = swim.R[who], swim.xi[who]
        fwd = -R[:, :, 2]
        self.yaw = np.arctan2(fwd[:, 0], -fwd[:, 2])
        self.pitch = np.arcsin(np.clip(fwd[:, 1], -1, 1))
        self.roll = np.arcsin(np.clip(R[:, 1, 0], -1, 1))                                 # how far the right side is raised
        # along its nose, upward, about its own axes (nose up, to the left, right side up), and turning toward the viewer's right
        raw = np.concatenate([np.einsum("fi,fi->f", xi[:, :3], fwd)[:, None], xi[:, 1:2], np.einsum("fji,fj->fi", R, xi[:, 3:]), -xi[:, 4:5]], 1)
        self.felt = raw if self.felt is None else self.felt + (raw - self.felt) * min(dt / W.LAG, 1.0)
        self.u, self.vy, self.rates, self.yawing = self.felt[:, 0], self.felt[:, 1], self.felt[:, 2:5], self.felt[:, 5]

    def act(self, dt):
        b = self.b
        k = min(dt / FIN_LAG, 1.0)                                                      # a fin takes a fifth of a second to change what it does
        turn = np.clip(TURN_GAIN * wrap(self.head - self.yaw), -self.rate, self.rate)
        self.swing += (turn - self.swing) * min(dt / .3, 1.0)
        self.easy += (self.go - self.easy) * min(dt / .5, 1.0)
        gy = np.clip((self.swing - self.yawing) / YAW_BAND, -1, 1)
        gs = np.clip((self.easy - self.u) / SURGE_BAND, -1, 1)
        gz = np.clip((self.rise - self.vy) / HEAVE_BAND, -1, 1)
        gr = np.clip(2.5 * (self.roll - self.lean) + ROLL_DAMP * self.rates[:, 2], -1, 1)
        gp = np.clip((self.tip - self.pitch) / PITCH_BAND - PITCH_DAMP * self.rates[:, 0] - .35 * gs, -1, 1)       # the oars push from under its middle, which lifts the nose: it answers that at once
        fwd = np.stack([gs + gy, gs - gy], 1)                                             # each oar's push along the body: left, right
        up = np.stack([gz + gr, gz - gr], 1)
        mag = np.minimum(np.hypot(fwd, up), 1.0)
        ahead = fwd >= 0
        eff = np.where(ahead, mag, -mag)
        tilt = np.where(ahead, np.arctan2(up, fwd), np.arctan2(-up, -fwd))
        self.eff += (eff - self.eff) * k
        self.tilt += (tilt - self.tilt) * k
        rip = RIP_IDLE + RIP_HZ * np.clip(np.stack([.6 * gs - gp, .6 * gs + gp], 1), -1, 1)
        self.rip += (rip - self.rip) * k
        self.gy += (gy - self.gy) * k
        self.tail += np.clip(TAIL_MOST * self.gy - self.tail, -TAIL_RATE * dt, TAIL_RATE * dt)
        hz = HZ_IDLE + (HZ_FULL - HZ_IDLE) * np.abs(self.eff)
        b.stroke(dt, hz, self.eff.copy(), self.tilt.copy(), self.rip.copy(), self.tail.copy())


# ------------------------------------------------------------------------------------------------------------------ a tank, as its fish feel it

class Tank:
    """One of the sketch's tanks in the world: where its glass stands, and how far any point in its water is from the nearest solid or wall.
    Its own frame is the sketch's: u along the glass from its left end, v up from its base, w back from the front glass."""

    def __init__(self, screen, pane):
        self.t = S.TANKS[screen]
        self.set = S.BUILD[self.t["key"]](self.t, False)
        high = pane["width"] * S.ASPECT
        self.x0, self.y0 = float(pane["mid"][0] - self.t["width"] / 2), float(pane["mid"][1] - high / 2)
        self.W, self.D, self.water = self.t["width"], self.t["depth"], self.set.water

    def own(self, x):
        return np.stack([x[..., 0] - self.x0, x[..., 1] - self.y0, -x[..., 2]], -1)

    def world(self, q):
        return np.stack([q[..., 0] + self.x0, q[..., 1] + self.y0, -q[..., 2]], -1)

    def solid(self, q):
        return self.set.dist(np.atleast_2d(q))

    def clear(self, q):
        """Metres from each point (m, 3; the tank's frame) to the nearest wood, leaf, floor, pane or the surface."""
        q = np.atleast_2d(q)
        return np.minimum(self.set.dist(q), np.minimum.reduce([q[:, 0], self.W - q[:, 0], q[:, 2], self.D - q[:, 2], self.water - q[:, 1]]))

    def panes(self, q):
        q = np.atleast_2d(q)
        return np.minimum.reduce([q[:, 0], self.W - q[:, 0], q[:, 2], self.D - q[:, 2], self.water - q[:, 1]])

    def room(self, q):
        """Clearance as a discus counts it: it hangs nearer to glass than it does to wood."""
        return np.minimum(self.solid(q), self.panes(q) / .55)

    def away(self, q, f=None, e=.004):
        """The way out from the nearest thing, a unit vector in the tank's frame for each point."""
        f = f or self.clear
        q = np.atleast_2d(q)
        g = np.stack([f(q + e * np.eye(3)[k]) - f(q - e * np.eye(3)[k]) for k in range(3)], 1)
        return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)


# ------------------------------------------------------------------------------------------------------------------ a discus's urges

# Each urge speaks on its own clock: the mean seconds between, for a fish hanging at ease (planted.md, "what each animal does all day").
# `show` is a senior's; the film showed none in five seconds, the notes guess "every few minutes": with six seniors, one scene in the tank about every half minute.
CLOCKS = {"look": 24.0, "move": 24.0, "peck": 70.0, "show": 200.0}
BAND = (.32, .64)             # the heights it keeps to, metres above the tank's base: the middle of the water, clear of sand and surface
PACE = (.06, .10)             # m/s when it moves to a new place


class Mind:
    """One discus's urges. Each thought turns what it senses (its place and heading, the others, the wood and the walls) into four wants for
    its reflexes. `mode` is what it is doing: hang, move, peck, back, show, press, yield."""

    def __init__(self, i, rank, metres, yaw, rng, tank: Tank):
        self.i, self.rank, self.L, self.rng, self.tank = i, rank, metres, rng, tank
        self.t, self.mode, self.until = 0.0, "hang", 0.0
        self.head, self.go, self.rise, self.tip = yaw, 0.0, 0.0, 0.0
        self.spread, self.dark, self.keep = 0.0, 0.0, None
        self.temper = rng.uniform(.75, 1.35)
        self.pace = rng.uniform(*PACE)
        self.clock = {k: rng.exponential(v * self.temper) for k, v in CLOCKS.items()}
        self.aim, self.who, self.side, self.blocked, self.crowd, self.pressed = None, None, 1.0, 0.0, [], 0.0
        self.trim()

    def trim(self):
        """How it hangs: nose tipped down, often by 10 to 20 degrees, and a little over to one side, each fish its own way (the film). It changes
        when the fish shifts itself."""
        self.rest, self.lean = float(np.clip(self.rng.normal(-.13, .09), -.34, .05)), float(np.clip(self.rng.normal(0, .06), -.13, .13))

    def hang(self, yaw):
        self.trim()
        if abs(np.sin(yaw)) < .6:
            self.clock["look"] = min(self.clock["look"], self.rng.exponential(4.0))                  # done with what it did, it soon turns to where its room is
        self.mode, self.head, self.go, self.rise, self.tip, self.keep, self.spread, self.who = "hang", yaw, 0.0, 0.0, 0.0, None, 0.0, None

    def place(self, q, yaw, others, bold):
        """Somewhere to go: near the others, in clear water, at its own heights. Or, now and then, anywhere in the open water."""
        t, rng = self.tank, self.rng
        mid, open_ = np.mean([q] + [o for o, _ in others], 0), []
        for _ in range(24):
            if bold:
                p = np.array([rng.uniform(.25, t.W - .1), rng.uniform(*BAND), rng.uniform(.05, t.D - .09)])
            else:
                p = mid + rng.normal(0, 1, 3) * (.27, .10, .14)
            if not (BAND[0] < p[1] < BAND[1]) or t.room(p)[0] < .75 * self.L or np.linalg.norm(p - q) < .9 * self.L:
                continue
            if any(np.linalg.norm((p - o) * (1, .8, 1.6)) < .8 * self.L for o, _ in others):    # beside another at 0.8 of a length, above or below it at 1, behind it at half
                continue
            open_.append(p)
            if len(open_) == 4:
                break
        return min(open_, key=lambda p: abs(float(wrap(np.arctan2(p[0] - q[0], p[2] - q[2]) - yaw)))) if open_ else None      # of a few, the one it need turn least for

    def think(self, dt, q, yaw, others):
        """`q`: its place in the tank's frame. `others`: [(place, mind)] of the other discus."""
        self.t += dt
        t, L, rng, tank = self.t, self.L, self.rng, self.tank
        nose = np.array([np.sin(yaw), 0.0, np.cos(yaw)])
        gap = [float(np.linalg.norm(o - q)) for o, _ in others]
        bearing = lambda p: float(np.arctan2(p[0] - q[0], p[2] - q[2]))
        self.dark += ((1.0 if self.mode == "yield" else 0.0) - self.dark) * min(dt / 4, 1)
        # a senior coming on, or showing itself close by: give way
        if self.mode not in ("yield",):
            for (o, m), d in zip(others, gap):
                if m.who == self.i and ((m.mode == "press" and d < 1.3 * L) or (m.mode == "show" and d < .8 * L)):
                    self.mode, self.until, self.who, self.side = "yield", t + 6.0, m.i, rng.choice((-1.0, 1.0))
                    self.aim, self.spread = o, 0.0
        if self.mode == "hang":
            self.go, self.tip = 0.0, self.rest
            if self.keep is None:
                self.keep = q[1]
            self.rise = float(np.clip(.5 * (self.keep - q[1]), -.01, .01))                  # it holds its height, as it holds its heading
            for k in self.clock:
                self.clock[k] -= dt
            lonely = not gap or min(gap) > 1.1 * L
            self.pressed = self.pressed + dt if self.crowd else 0.0
            crowded = self.pressed > 2.5                                                    # a senior too close for a while, not in passing
            if lonely and others and self.clock["move"] < .6 * CLOCKS["move"]:              # too far from the others: go to the nearest, soon
                o = others[int(np.argmin(gap))][0]
                p = o + rng.normal(0, 1, 3) * (.8, .4, .5) * L                              # beside it, not over it
                if tank.room(p)[0] > .7 * L and BAND[0] < p[1] < BAND[1]:
                    self.mode, self.aim, self.until = "move", p, t + 14
                    self.clock["move"] = rng.exponential(CLOCKS["move"] * self.temper)
            elif crowded:                                                                   # a senior too close: off, the way that is away from it
                way = np.sum(self.crowd, 0) * (1, .3, 1) + rng.normal(0, .02, 3) * (1, 0, 1)      # sideways or back, seldom up or down: the group is wide and low
                way = way / max(np.linalg.norm(way), 1e-6)
                self.pressed = 0.0
                for _ in range(6):
                    p = q + (way * rng.uniform(.7, 1.1) + rng.normal(0, 1, 3) * (.3, .12, .3)) * L
                    if tank.room(p)[0] > .7 * L and BAND[0] < p[1] < BAND[1]:
                        self.mode, self.aim, self.until = "move", p, t + 8
                        break
            elif self.clock["move"] <= 0:
                self.clock["move"] = rng.exponential(CLOCKS["move"] * self.temper)
                p = self.place(q, yaw, others, bold=rng.uniform() < .15)
                if p is not None:
                    self.mode, self.aim, self.until = "move", p, t + 14
            elif self.clock["look"] <= 0:
                self.clock["look"] = rng.exponential(CLOCKS["look"] * self.temper)
                self.trim()
                r = rng.uniform()
                if others and r < .15:                                                      # toward one of the others, roughly
                    self.head = float(wrap(bearing(others[rng.integers(len(others))][0]) + rng.normal(0, .35)))
                elif r < .85:                                                               # along the tank, where its room is (the film: three of five lie so):
                    way = (1.0 if np.sin(yaw) >= 0 else -1.0) * (-1.0 if rng.uniform() < .25 else 1.0)      # mostly the way it nearly faces, now and then right about
                    self.head = float(wrap(way * np.pi / 2 + rng.normal(0, .38)))
                else:
                    self.head = float(wrap(yaw + rng.choice((-1, 1)) * rng.uniform(.6, 1.5)))
            elif self.clock["peck"] <= 0:
                self.clock["peck"] = rng.exponential(CLOCKS["peck"] * self.temper)
                d = float(tank.solid(q)[0])
                if d < 2.5 * L:
                    self.mode, self.until = "peck", t + rng.uniform(5, 10)
                    self.aim = q - tank.away(q, tank.solid)[0] * d
            elif self.clock["show"] <= 0:
                self.clock["show"] = rng.exponential(CLOCKS["show"] * self.temper)
                junior = [(d, m.i) for (o, m), d in zip(others, gap) if m.rank > self.rank and d < 1.8 * L and m.mode != "yield"]
                if junior:
                    self.mode, self.who, self.until, self.side = "show", min(junior)[1], t + rng.uniform(3, 4.5), rng.choice((-1.0, 1.0))
        elif self.mode == "move":
            d = self.aim - q
            far = float(np.hypot(d[0], d[2]))
            self.head = bearing(self.aim)
            err = abs(float(wrap(self.head - yaw)))
            room = float(tank.clear(q + nose * 1.0 * L)[0])
            ahead = any(0 < (o - q) @ nose < 1.1 * L and abs((o - q) @ np.array([nose[2], 0, -nose[0]])) < .25 * L and abs(o[1] - q[1]) < .7 * L
                        for o, _ in others)
            ok = err < .45 and room > .3 * L and not ahead
            self.blocked = 0.0 if ok or err >= .45 else self.blocked + dt
            self.go = self.pace * min(1.0, far / (.8 * L)) if ok else 0.0
            self.rise = float(np.clip(.8 * d[1], -.03, .03))
            if (far < .35 * L and abs(d[1]) < .3 * L) or t > self.until or self.blocked > 1.5:
                self.blocked = 0.0
                self.hang(yaw)
        elif self.mode == "peck":
            d = self.aim - q
            self.head = bearing(self.aim)
            low = d[1] < -.3 * L
            self.tip = -.42 if low else -.22
            self.rise = float(np.clip(d[1] - .45 * L * np.sin(self.tip), -.02, .02))          # its nose, not its middle, at the place
            reach = float(tank.solid(q + nose * .5 * L + np.array([0, .45 * L * np.sin(self.tip), 0]))[0])
            if abs(float(wrap(self.head - yaw))) > .5:
                self.go = 0.0
            elif reach > .10 * L:
                self.go = .03
            else:
                self.go = .035 if (t * .9) % 1.0 < .25 else -.015                           # a pick, and back a little
            if t > self.until:
                self.mode, self.until, self.tip, self.go, self.rise = "back", t + 1.3, 0.0, -.025, 0.0
        elif self.mode == "back":
            if t > self.until:
                self.hang(yaw)
        elif self.mode in ("show", "press"):
            o = next((o for o, m in others if m.i == self.who), None)
            if o is None:
                self.hang(yaw)
            else:
                d = float(np.linalg.norm(o - q))
                self.spread = 1.0
                if self.mode == "show":                                                    # broadside to the junior, fins spread
                    self.head, self.go = float(wrap(bearing(o) + self.side * np.pi / 2)), 0.0
                    if t > self.until:
                        self.mode, self.until = "press", t + 5.0
                else:                                                                      # and then at it
                    self.head = bearing(o)
                    self.go = .06 if abs(float(wrap(self.head - yaw))) < .5 and d > .75 * L else 0.0
                    self.rise = float(np.clip(.8 * (o[1] - q[1]), -.02, .02))
                    if t > self.until or d > 2.2 * L:
                        self.hang(yaw)
        elif self.mode == "yield":
            o = next((o for o, m in others if m.i == self.who), self.aim)
            d = float(np.linalg.norm(o - q))
            self.head = float(wrap(np.arctan2(q[0] - o[0], q[2] - o[2]) + self.side * .35))
            self.tip = -.2
            room = float(tank.clear(q + nose * 1.0 * L)[0])
            self.go = (.08 if abs(float(wrap(self.head - yaw))) < .7 else .02) if room > .3 * L else 0.0
            if t > self.until or d > 1.7 * L:
                self.hang(yaw)
        # always: its own heights, and room from wood and glass
        if q[1] > BAND[1] + .03:
            self.rise = min(self.rise, -.015)
        if q[1] < BAND[0] - .03:
            self.rise = max(self.rise, .015)
        if self.mode in ("hang", "back", "show"):
            near = float(tank.room(q)[0])
            if near < .55 * L:
                g = tank.away(q, tank.room)[0]
                self.rise += .02 * g[1]
                along = g[0] * nose[0] + g[2] * nose[2]
                self.go = .025 * float(np.sign(along)) if abs(along) > .3 else self.go      # ahead of it: back off; behind it: ease forward
                if self.keep is not None:
                    self.keep = q[1]


# ------------------------------------------------------------------------------------------------------------------ the tetras

T_STA = W.Spine.GRID[::8]
T_TALL = np.array([.06, .20, .27, .28, .25, .19, .12, .09, .03])                    # a cardinal's body, in body lengths
T_DEPTH = np.array([.06, .20, .27, .36, .30, .27, .14, .22, .30])                   # with its fins and its forked tail
T_WIDE = np.array([.05, .11, .13, .13, .11, .08, .05, .02, .006])
T_ENV, T_PIVOT, T_WAVE = (.020, -.0983, .1943), .30, 1.0                            # the same travelling wave as the big tank's trevally (a carangiform fish)
T_FINS = ((.27, .09, -.06, .010, 2.6),)
T_PER = len(T_STA) + 2 * len(T_FINS)
T_HZ, T_CRUISE = 8.0, .14      # a kick's beats a second (a real cardinal's are quicker; the step is too coarse for more); the speed a kick is after (Calovi 2018: 0.14 m/s, a kick about every half second in a bare tank)
KICK = (1.0, 6.0)               # seconds between a settled cardinal's kicks: the film's fish mostly sat (most moved under a length in 1.4 s)
T_DRAG = .006                  # the part of a tetra's drag that goes as speed squared (swim.Spine's `drag`)
LAMINAR = 1.33                 # and the part that does not: at Reynolds numbers of 300 to 3000 the skin's friction coefficient is 1.33 / sqrt(Re) (Blasius), so
                               # the force goes as speed to the 1.5. It is what stops a small fish's glide in under a second (Calovi 2018: 0.8 s). Added in World.push
NU = 1.0e-6                    # water's kinematic viscosity, m2/s
T_COVER = {"discus": .10, "green": None}     # metres from wood or leaves beyond which a tetra's next kick is back toward them (cardinals keep to cover with big fish about)
T_BEATS = (1.0, 1.7)           # a kick's tail beats: the least, and what a hard one adds
T_BAND = {"discus": (.20, .52), "green": (.26, .74)}


def laminar(long):
    """For tetras of these lengths (metres), each piece's laminar friction: newtons for each (m/s) to the 1.5 along itself."""
    ds = np.gradient(T_STA)
    wet = np.pi * np.sqrt((T_TALL ** 2 + T_WIDE ** 2) / 2) * ds + 2 * np.maximum(T_DEPTH - T_TALL, 0) * ds        # body lengths squared, skin and both faces of the fins
    k = .5 * RHO * LAMINAR * np.sqrt(NU) * wet[None] * np.asarray(long, float)[:, None] ** 1.5
    return np.concatenate([k, np.zeros((len(k), T_PER - len(T_STA)))], 1).ravel()


class Hops:
    """The tetras' urges, all of them at once. A tetra sits; on its own clock it kicks: it chooses a way (mostly along the tank, the way it
    already faces or the other; toward the others if they are far; away from a wall, the wood, or a big fish that is close), gives one or two
    hard tail beats bent toward that way, and glides. What it wants goes to its Motor as a turn, a speed and a climb."""

    def __init__(self, n, tanks, which, rng):
        self.n, self.tanks, self.which, self.rng = n, tanks, which, rng
        self.next = rng.uniform(0, KICK[1], n)
        self.until, self.head, self.push = np.zeros(n), np.zeros(n), np.zeros(n)
        self.t = 0.0

    def think(self, dt, X, yaw, big):
        """`X` (n, 3) world, `yaw` (n,), `big`: the discus's places (world). Gives turn, speed, climb, and who has just begun a kick."""
        self.t += dt
        t, rng, n = self.t, self.rng, self.n
        begin = np.flatnonzero((t >= self.next) & (t >= self.until))
        for k, tank in enumerate(self.tanks):
            mine = begin[self.which[begin] == k]
            if not len(mine):
                continue
            all_k = np.flatnonzero(self.which == k)
            q, qa = tank.own(X[mine]), tank.own(X[all_k])
            head = np.where(np.sin(yaw[mine]) >= 0, 1.0, -1.0) * np.where(rng.uniform(size=len(mine)) < .15, -1.0, 1.0) * np.pi / 2 + rng.normal(0, .28, len(mine))
            hard = rng.uniform(.3, 1.0, len(mine)) ** 2
            d = qa[None] - q[:, None]                                                    # the others: come back if they are far
            far = np.linalg.norm(d, axis=2)
            far[far == 0] = 9.0
            along = lambda v: np.where(np.abs(v[:, 0]) > .35 * np.linalg.norm(v, axis=1), np.sign(v[:, 0]) * np.pi / 2, np.arctan2(v[:, 0], v[:, 2]))
            order = np.argsort(far, 1)[:, :3]
            alone = np.take_along_axis(far, order[:, -1:], 1)[:, 0] > .30                # its third nearest is more than ten lengths off: back toward those three
            mid = qa[order].mean(1) - q
            head = np.where(alone, along(mid) + rng.normal(0, .3, len(mine)), head)
            nose = np.stack([np.sin(head), 0 * head, np.cos(head)], 1)
            ahead = tank.clear(q + nose * .09)                                           # three lengths ahead
            g = tank.away(q + nose * .05)
            cover = T_COVER[tank.t["key"]]
            if cover:
                back = -tank.away(q, tank.solid)
                head = np.where(tank.solid(q) > cover, along(back) + rng.normal(0, .4, len(mine)), head)
            shy = ahead < .045                                                           # something close ahead: along the tank the way that leads off it, or straight off it
            head = np.where(shy, along(g) + rng.normal(0, .3, len(mine)), head)
            if len(big) and k == 0:                                                      # a big fish within two of its lengths: away from it, harder
                b = tank.own(big)[None] - q[:, None]
                j = np.linalg.norm(b, axis=2).argmin(1)
                bj = b[np.arange(len(mine)), j]
                close = np.linalg.norm(bj, axis=1) < .16
                head = np.where(close, np.arctan2(-bj[:, 0], -bj[:, 2]) + rng.normal(0, .4, len(mine)), head)
                hard = np.where(close, np.maximum(hard, .8), hard)
            self.head[mine], self.push[mine] = head, hard
            self.until[mine] = t + (T_BEATS[0] + T_BEATS[1] * hard) / T_HZ
            self.next[mine] = t + rng.uniform(*KICK, len(mine))
        kicking = t < self.until
        turn = np.where(kicking, np.clip(wrap(self.head - yaw) * 9.0, -14, 14), 0.0)
        speed = np.where(kicking, T_CRUISE * (.5 + .9 * self.push), 0.0)
        climb = np.zeros(n)
        for k, tank in enumerate(self.tanks):
            m = self.which == k
            v = X[m, 1] - tank.y0
            lo, hi = T_BAND[tank.t["key"]]
            climb[m] = np.clip(np.where(v < lo, 3.0 * (lo - v), np.where(v > hi, 3.0 * (hi - v), 0.0)), -.3, .3)
        return turn, speed, climb, begin


# ------------------------------------------------------------------------------------------------------------------ the two tanks together

def windows():
    """The two TVs as panes at life size, each with its own standing eye (the sketch tool's EYE, through aquarium/service/panes.py)."""
    return S.panes()


def facing(yaw):
    """A body's axes (right, up, tail as columns) for a level body pointing `yaw`."""
    s, c = np.sin(yaw), np.cos(yaw)
    z, o = np.zeros_like(s), np.ones_like(s)
    return np.stack([np.stack([c, z, -s], -1), np.stack([z, o, z], -1), np.stack([s, z, c], -1)], -2)


class World:
    """Seven discus and forty tetras behind the left TV, eighty tetras behind the right one: one Pieces, one Swim."""

    def __init__(self, seed=1, discus=7, tetras=(40, 80)):
        rng = self.rng = np.random.default_rng(seed)
        pn = windows()
        self.tanks = [Tank(LEFT, pn[LEFT]), Tank(RIGHT, pn[RIGHT])]
        dt_, gt = self.tanks
        nd, nt = discus, int(sum(tetras))
        self.nd, self.nt = nd, nt
        owner = np.concatenate([np.repeat(np.arange(nd), PER), nd + np.repeat(np.arange(nt), T_PER)]).astype(int)
        self.p = W.Pieces(owner)
        size = np.sort(rng.uniform(.140, .178, nd))[::-1]                                  # the biggest is the senior
        self.body = Discus(self.p, slice(0, nd * PER), nd, size)
        self.body.beat[:] = rng.uniform(0, 1, (nd, 1)) + (0, .5)                           # the two oars beat in turn
        self.body.rip[:] = rng.uniform(0, 1, (nd, 2))
        X, yaw = [], []
        while len(X) < nd:                                                                 # they begin in clear water in the tank's open half, near each other
            q = np.array([rng.uniform(.80, 1.46), rng.uniform(.34, .62), rng.uniform(.12, .46)])
            if dt_.clear(q)[0] > .09 and all(np.linalg.norm((q - o) * (1, 1, 2.0)) > .15 for o in X):
                X.append(q)
                yaw.append(rng.uniform(-np.pi, np.pi))
        yaw = np.array(yaw)
        self.reflex = Reflex(self.body, rng.uniform(.27, .36, nd))                         # 15 to 20 degrees a second, each its own
        self.reflex.head[:] = yaw
        self.minds = [Mind(i, i, size[i], yaw[i], np.random.default_rng([seed, i]), dt_) for i in range(nd)]
        Xw, Rw = [dt_.world(np.array(X))], [facing(yaw)]
        sink, right = [np.zeros(nd)], [self.body.mass * W.G * METACENTRE * size]
        if nt:
            at = slice(nd * PER, nd * PER + nt * T_PER)
            long = rng.uniform(.027, .034, nt)
            self.spine = W.Spine(self.p, at, nt, long, T_ENV, T_PIVOT, T_WAVE, T_STA, T_DEPTH, T_WIDE, T_TALL, drag=T_DRAG, fins=T_FINS, tail_from=.80)
            self.spine.phase[:] = rng.uniform(0, 1, nt)
            self.spine.amp[:] = 0.0
            self.spine.shape()
            self.motor = W.Motor(self.spine, T_HZ, T_CRUISE, bend_rate=40.0, bend_most=1.2)
            self.motor.speed[:] = 0.0
            self.lam = laminar(long)
            which = np.repeat([0, 1], tetras)
            q = np.empty((nt, 3))
            for k, tank in enumerate(self.tanks):
                lo, hi = T_BAND[tank.t["key"]]
                todo = np.flatnonzero(which == k)
                while len(todo):
                    if k == 0:                                                             # a loose cloud low among the back roots
                        c = np.array([1.10, .35, .40]) + rng.normal(0, 1, (len(todo), 3)) * (.28, .08, .07)
                    else:                                                                  # through the open water over the path and the carpet
                        c = np.stack([rng.uniform(.08, tank.W - .08, len(todo)), rng.uniform(lo, hi, len(todo)), rng.uniform(.05, tank.D - .08, len(todo))], 1)
                    ok = (tank.clear(c) > .035) & (c[:, 1] > lo) & (c[:, 1] < hi)
                    q[todo[ok]] = c[ok]
                    todo = todo[~ok]
            ty = np.where(rng.uniform(size=nt) < .5, 1.0, -1.0) * np.pi / 2 + rng.normal(0, .5, nt)
            self.hops = Hops(nt, self.tanks, which, np.random.default_rng([seed, 99]))
            self.which = which
            Xw.append(np.concatenate([self.tanks[k].world(q[which == k]) for k in (0, 1)]))
            Rw.append(facing(ty))
            sink.append(np.zeros(nt))
            right.append(self.spine.mass * W.G * .02 * long)
        self.swim = W.Swim(self.p, np.concatenate(Xw), np.concatenate(Rw), sink=np.concatenate(sink), righting=np.concatenate(right))
        self.dw, self.tw = np.arange(nd), nd + np.arange(nt)
        # walls, as each piece meets them: how far it reaches (its own half thickness), how stiff, how damped
        reach = np.full(PER, .004)
        reach[:NB] = _at(_HALF, STA) + .02
        self.reach = (reach[None] * size[:, None]).ravel()
        self.reach[np.tile(np.arange(PER) >= NB, nd)] = .003
        m = np.repeat(self.body.mass, PER)
        self.stiff, self.damp = m * 20.0 ** 2 / 4, m * 2 * 20.0 / 4
        self.k, self.t = 0, 0.0
        self.pressed = 0.0

    def think(self, dt):
        tank = self.tanks[0]
        q = tank.own(self.swim.X[self.dw])
        yaw = self.reflex.yaw
        deep = overlaps(self.swim.X[self.dw], self.swim.R[self.dw], self.body.L, grow=1.12)[0].max(2)
        near = (deep + deep.T) > 0                                                         # closer than it likes: the junior of the two moves off
        for i, m in enumerate(self.minds):
            m.crowd = [q[i] - q[j] for j in range(i) if near[i, j]]
            m.think(dt, q[i], float(yaw[i]), [(q[j], self.minds[j]) for j in range(self.nd) if j != i])
            self.reflex.head[i], self.reflex.go[i], self.reflex.rise[i], self.reflex.tip[i] = m.head, m.go, m.rise, m.tip
            self.reflex.lean[i] = m.lean

    def push(self):
        """What the wood, the sand, the glass, the surface and each other press on the pieces with, newtons, world. Forces only."""
        sw, p, nd, tank = self.swim, self.p, self.nd, self.tanks[0]
        push = np.zeros((len(p.owner), 3))
        e = nd * PER
        o = p.owner[:e]
        rel = np.einsum("eij,ej->ei", sw.R[o], p.r[:e])
        q = tank.own(sw.X[o] + rel)
        gap = tank.clear(q) - self.reach
        hit = np.flatnonzero(gap < 0)
        if len(hit):
            g = tank.away(q[hit]) * (1, 1, -1)                                             # to world
            v = sw.xi[o[hit], :3] + np.cross(sw.xi[o[hit], 3:], rel[hit])
            f = np.maximum(self.stiff[hit] * -gap[hit] - self.damp[hit] * np.einsum("ei,ei->e", v, g), 0)
            push[hit] = f[:, None] * g
        X, R, L = sw.X[self.dw], sw.R[self.dw], self.body.L
        rim = np.concatenate([X + s * .45 * L[:, None] * R[:, :, 1] for s in (1, -1)])     # the plate's top and bottom edges, pressed at its middle
        qr = tank.own(rim)
        gap = tank.clear(qr) - .006
        for h in np.flatnonzero(gap < 0):
            i = h % nd
            g = tank.away(qr[h])[0] * (1, 1, -1)
            push[i * PER + NB // 2] += max(self.body.mass[i] * 100.0 * -gap[h] - self.body.mass[i] * 10.0 * float(sw.xi[i, :3] @ g), 0) * g
        # two discus touching: the one's snout, tail, top or bottom is pressed out of the other's plate, and presses back on its middle
        deep, out = overlaps(X, R, L)
        for i, j, k in zip(*np.nonzero(deep)):
            f = self.body.mass[i] * 6.0 * deep[i, j, k] * out[i, j, k]
            push[j * PER + RIM_STA[k]] += f
            push[i * PER + NB // 2] -= f
        if self.nt:
            o = p.owner[e:]                                                                # the laminar friction along each piece of each tetra
            rel, along = np.einsum("eij,ej->ei", sw.R[o], p.r[e:]), np.einsum("eij,ej->ei", sw.R[o], p.t[e:])
            vt = np.einsum("ei,ei->e", sw.xi[o, :3] + np.cross(sw.xi[o, 3:], rel), along)
            push[e:] = (-self.lam * np.sqrt(np.abs(vt)) * vt)[:, None] * along
            first = e + np.arange(self.nt) * T_PER + 1                                     # a tetra's head against anything: a soft wall
            for k, tk in enumerate(self.tanks):
                m = self.which == k
                at = sw.X[self.tw[m]]
                q = tk.own(at)
                gap = tk.clear(q) - .012
                hit = np.flatnonzero(gap < 0)
                if len(hit):
                    g = tk.away(q[hit]) * (1, 1, -1)
                    v = sw.xi[self.tw[m][hit], :3]
                    mass = self.spine.mass[m][hit]
                    f = np.maximum(mass * 900.0 * -gap[hit] - mass * 60.0 * np.einsum("ei,ei->e", v, g), 0)
                    for c in range(3):                                                     # shared over three pieces round its middle
                        push[first[m][hit] + 1 + c] += (f / 3)[:, None] * g
        self.pressed = float(np.abs(push).max())
        return push

    def step(self):
        sw = self.swim
        self.reflex.sense(sw, self.dw)
        if self.k % THINK == 0:
            self.think(THINK * DT)
        self.reflex.act(DT)
        if self.nt:
            m = self.motor
            m.sense(sw, self.tw, DT)
            yaw = np.arctan2(m.fwd[:, 0], -m.fwd[:, 2])
            m.turn, m.speed, m.climb, begin = self.hops.think(DT, sw.X[self.tw], yaw, sw.X[self.dw])
            m.hz[:] = T_HZ                                                                 # a kick is at full rate at once: nothing winds up
            m.act(DT)
        sw.step(DT, push=self.push())
        self.k += 1
        self.t += DT

    MODES = ("hang", "move", "peck", "back", "show", "press", "yield")

    def frame(self):
        """This moment's poses: all a picture needs."""
        b, sw = self.body, self.swim
        f = {"dX": sw.X[self.dw].copy(), "dR": sw.R[self.dw].copy(), "sweep": b.sweep.copy(), "feather": b.feather.copy(), "tilt": b.tilt.copy(),
             "rip": b.rip.copy(), "tail": b.tail.copy(), "mode": np.array([self.MODES.index(m.mode) for m in self.minds]),
             "spread": np.array([m.spread for m in self.minds]), "dark": np.array([m.dark for m in self.minds])}
        if self.nt:
            x = self.spine.line()[0][:, ::4]
            f.update(tX=sw.X[self.tw].copy(), tR=sw.R[self.tw].copy(), tline=x.copy())
        return f


def tape(path, seconds, seed=1, discus=7, tetras=(40, 80), quiet=False):
    """Run the world and keep every thirtieth of a second: the poses, not pictures."""
    import time
    w = World(seed, discus, tetras)
    every = int(round(1 / (FPS * DT)))
    frames, began = [], time.time()
    for i in range(int(seconds * FPS)):
        for _ in range(every):
            w.step()
        frames.append(w.frame())
        if not quiet and i % (FPS * 10) == FPS * 10 - 1:
            print(f"  {w.t:5.0f} s simulated in {time.time() - began:5.0f} s; hardest wall press {w.pressed:.3f} N", flush=True)
    out = {k: np.stack([f[k] for f in frames]) for k in frames[0]}
    out["L"], out["seed"] = w.body.L, np.array(seed)
    if w.nt:
        out["tL"], out["twhich"] = w.spine.L, w.which
    if path:
        np.savez_compressed(path, **out)
    return out


def yaws(R):
    return np.arctan2(-R[..., 0, 2], R[..., 2, 2])


def windows_of(tp, long=20.0):
    """Where in a tape the things the clip must show fall: a fish turning where it hangs, one close to the glass, one further off."""
    X, R = tp["dX"], tp["dR"]
    yaw = np.unwrap(yaws(R), axis=0)
    n, k = len(X), int(long * FPS)
    rows = []
    for a in range(0, n - k + 1, FPS):
        w = -X[a:a + k, :, 2]
        y = yaw[a:a + k]
        swing, drift = np.zeros(X.shape[1]), np.zeros(X.shape[1])
        for j in range(0, k - 4 * FPS, FPS // 2):                                         # the biggest turn in any four seconds, and how far that fish went
            d = np.abs(y[j + 4 * FPS] - y[j])
            far = np.linalg.norm(X[a + j + 4 * FPS] - X[a + j], axis=1)
            better = d > swing
            swing[better], drift[better] = d[better], far[better]
        i = int(np.argmax(swing))
        rows.append((a / FPS, np.degrees(swing[i]), drift[i] / tp["L"][i], float(w.min()), float(w.max()), int((np.degrees(swing) > 40).sum()),
                     float(np.abs(np.sin(y)).mean())))
    return rows


def clip_from(tp, long=20.0, score_too=False):
    """The twenty seconds of a tape to film: a discus turning where it hangs, one changing place, one close to the glass and one further off,
    the group together and mostly side-on. A choice among what happened, by rule; nothing in the world knows of it."""
    X, L, best = tp["dX"], tp["L"], None
    d = np.linalg.norm(X[:, :, None] - X[:, None], axis=-1) + 9 * np.eye(X.shape[1])
    apart = np.median(d.min(2) / L[None], axis=1)
    for at, deg, went, near, far, turned, side in windows_of(tp, long):
        a, k = int(at * FPS), int(long * FPS)
        trip = max(float((np.linalg.norm(X[j + 4 * FPS] - X[j], axis=1) / L).max()) for j in range(a, a + k - 4 * FPS, FPS))
        score = (min(deg, 80) / 80 + (went < 1.0) + min(max(.16 - near, 0) / .08, 1) + min(max(far - .32, 0) / .10, 1) + .1 * min(turned, 4)
                 + min(trip, 1.5) / 1.5 + 2 * min(side, .75) - float(apart[a:a + k].mean()))
        if at >= 20 and (best is None or score > best[0]):                                  # after the first seconds, when they have settled from where they began
            best = (score, at)
    return best[::-1] if score_too else best[1]


# ------------------------------------------------------------------------------------------------------------------ the grey shapes

def _grid(ni, nj):
    i, j = np.meshgrid(np.arange(ni - 1), np.arange(nj - 1), indexing="ij")
    a, b, c, d = i * nj + j, i * nj + j + 1, (i + 1) * nj + j, (i + 1) * nj + j + 1
    return np.concatenate([np.stack([a, b, d], -1), np.stack([a, d, c], -1)]).reshape(-1, 3)


class Shape:
    """A discus as a grey shape with its moving parts apart: the plate with its rippling edges, the tail fin on its hinge, the two oars
    (clear in life: drawn in the water's tone), the two thread fins under the chest. Body lengths, the frame's origin at CENTRE."""

    def __init__(self):
        s = .86 * (1 - np.cos(np.linspace(0, np.pi, 72))) / 2
        eta = np.sin(np.linspace(-np.pi / 2, np.pi / 2, 27))
        top, bot, ftop, fbot, half = (_at(a, s)[:, None] for a in (_TOP, _BOT, _FTOP, _FBOT, _HALF))
        y = bot + (top - bot) * (eta[None] + 1) / 2
        fm, fh = (ftop + fbot) / 2, np.maximum((ftop - fbot) / 2, 1e-6)
        flesh = half * np.clip(1 - ((y - fm) / fh) ** 2, 0, 1) ** .75                        # flat-sided, thin at its edges: a lens, not a cushion
        x = np.maximum(flesh, .006)
        x[:, [0, -1]] = 0
        self.fin = np.clip((np.abs(y - fm) - fh) / np.maximum(np.where(y > fm, top - ftop, fbot - bot), 1e-6), 0, 1)      # 0 on the flesh, 1 at the fin's rim
        self.fin[[0]] = 0
        self.s, self.y, self.x = np.broadcast_to(s[:, None], y.shape).ravel(), y.ravel(), x.ravel()
        self.fin, self.upper = self.fin.ravel(), (y > fm).ravel()
        g = _grid(len(s), len(eta))
        nb = len(self.s)
        ts = np.linspace(HINGE, 1.0, 5)                                                    # the tail fin: a fan, flat
        th = np.interp(ts, [HINGE, 1.0], TAIL_H)
        te = np.linspace(-1, 1, 7)
        self.tail_s, self.tail_y = np.repeat(ts, len(te)), (th[:, None] * te[None] / 2).ravel()
        gt = _grid(len(ts), len(te))
        self.pr, self.pc = np.array([0, 0, .5, .5, .85, .85, 1]) * PEC_LONG, np.array([-.015, .015, -.045, .045, -.04, .045, .005])       # an oar: a small rounded fan
        gp = np.array([[0, 1, 3], [0, 3, 2], [2, 3, 5], [2, 5, 4], [4, 5, 6]])
        thread = []                                                                        # the thread fins: long, thin, trailing down and back
        for sign in (-1, 1):
            thread += [[sign * .035, _at(_FBOT, .30) + .02, .285 - CENTRE], [sign * .035, _at(_FBOT, .30) + .02, .315 - CENTRE], [sign * .05, -.64, .56 - CENTRE]]
        self.thread = np.array(thread)
        n0 = 2 * nb
        self.faces = np.concatenate([g, g + nb, gt + n0, gp + n0 + len(self.tail_s), gp + n0 + len(self.tail_s) + 7,
                                     np.array([[0, 1, 2], [3, 4, 5]]) + n0 + len(self.tail_s) + 14])
        bars = sum(np.exp(-((self.s - b) / .011) ** 2) for b in (.13, .235, .33, .42, .51, .60, .69, .775))     # the nine bars of a wild discus, the first through the eye
        eye = 1 / (1 + (((self.s - .135) ** 2 + (self.y - .05) ** 2) / .026 ** 2) ** 4)
        tone = (.30 + .16 * self.fin) * (1 - .42 * np.clip(bars, 0, 1)) * (1 - .92 * eye)
        tone = np.concatenate([tone, tone])
        grey = np.concatenate([tone, np.full(len(self.tail_s), .46), np.full(14, .27), np.full(6, .30)])
        self.colours = np.repeat(grey[:, None], 3, 1)
        self.clear = np.arange(len(grey)) >= len(grey) - 20                                # the oars and threads: clear in life, so the water's tone on every fish

    def points(self, body: "Pose", i):
        """The i-th discus's points now, in its own frame, metres."""
        dx = np.zeros_like(self.s)
        for which, m in ((0, self.upper), (1, ~self.upper)):
            dx[m] = body.ripple(which, self.s[m])[0][i] * self.fin[m]
        side = lambda sign: np.stack([sign * self.x + dx, self.y, self.s - CENTRE], 1)
        th = body.tail[i]
        tail = np.stack([(self.tail_s - HINGE) * np.sin(th), self.tail_y, HINGE - CENTRE + (self.tail_s - HINGE) * np.cos(th)], 1)
        parts = [side(-1.0), side(1.0), tail]
        for sd, sign in ((0, -1.0), (1, 1.0)):
            e, chord, face = (a[i] for a in body.fin(sd))
            base = np.array([sign * PEC_AT[2], PEC_AT[1], PEC_AT[0] - CENTRE])
            parts.append(base + self.pr[:, None] * e + self.pc[:, None] * chord)
        parts.append(self.thread)
        return np.concatenate(parts) * body.L[i]


class Pose(Discus):
    """A tape's frame as the fins' angles, with the body's own geometry (Discus.fin, Discus.ripple) and no physics."""

    def __init__(self, tp, k):
        self.n, self.L = len(tp["L"]), tp["L"]
        self.sweep, self.feather, self.tilt, self.rip, self.tail = (tp[a][k] for a in ("sweep", "feather", "tilt", "rip", "tail"))


def tetra_shape():
    """A tetra: a small spindle with a forked tail fin, one body length long, its snout at 0; and how far along each point is."""
    P, Fc = F._blob(.86, .13, .27, nu=8, nv=7)
    tail = np.array([[0, 0, .80], [0, .15, 1.0], [0, .02, .93], [0, -.15, 1.0], [0, -.02, .93]])
    faces = np.concatenate([Fc, np.array([[0, 1, 2], [0, 2, 4], [0, 4, 3]]) + len(P)])
    return np.concatenate([P, tail]), faces


# ------------------------------------------------------------------------------------------------------------------ the picture

def backdrop(screen, size, part=(0.0, 0.0, 1.0, 1.0)):
    """The sketch's grey picture of one tank through its TV, and for each point of it how far behind the glass the first wood, floor or wall
    is (in a mirror, the end walls and the surface: what it shows). Slow to make: kept until the sketch tool changes."""
    def make():
        img, what, deep = S.window(S.panes()[screen], S.TANKS[screen], size, False, part=part)
        return {"img": img, "deep": deep, "what": what}
    return F.kept(f"planted-{screen}-{size[0]}" + ("" if part == (0, 0, 1, 1) else "-" + "-".join(f"{int(round(1000 * x))}" for x in part)), make, S.__file__, PN.__file__)


def seen(P, pane):
    """Where each point in the water is seen from the eye: on the sight line that bends at the front glass (the pane, z = 0) to reach it,
    as far behind the glass as it truly is. So a straight-line picture of these points is the true refracted one."""
    eye = pane["eye"]
    w = np.maximum(-P[:, 2], 0)
    lat = P[:, :2] - eye[:2]
    rho = np.maximum(np.linalg.norm(lat, axis=1), 1e-9)
    r1 = rho * eye[2] / (eye[2] + w / S.N_WATER)
    for _ in range(8):
        sa = r1 / np.hypot(r1, eye[2])
        r1 = rho - w * np.tan(np.arcsin(sa / S.N_WATER))
    k = (eye[2] + w) / eye[2] * r1 / rho
    return np.concatenate([eye[:2] + lat * k[:, None], P[:, 2:3]], 1)


class Painter:
    """Both TVs' pictures of a tape's frames. `part` (u0, v0, u1, v1; shares from the left and the top): only that much of the left TV's glass, seen
    from the same eye, as large as the whole picture would be."""

    def __init__(self, tp, width=960, part=None, screens=(LEFT, RIGHT)):
        self.tp, self.size = tp, (width, int(round(width * 9 / 32)) * 2)
        self.full, self.panes = windows(), windows()
        if part is not None:
            part, screens = tuple(round(float(x), 3) for x in part), (LEFT,)
            p = self.panes[LEFT]
            right, up = p["lr"] - p["ll"], p["ul"] - p["ll"]
            ll = p["ll"] + part[0] * right + (1 - part[3]) * up
            p.update(ll=ll, lr=ll + (part[2] - part[0]) * right, ul=ll + (part[3] - part[1]) * up)
        self.shape = Shape()
        self.skin = F.Plain(self.shape.points(Pose(tp, 0), 0), self.shape.faces, self.shape.colours)
        self.back = {s: backdrop(s, self.size, part or (0.0, 0.0, 1.0, 1.0)) for s in screens}
        shades = np.resize([1.0, .55, 1.35, .75, 1.15, .45, .9], len(tp["L"]))                   # each fish its own grey, so that one shows against another
        pts = self.skin.mesh["points"]
        self.skins, self.dims = ([F.Plain(pts, self.shape.faces, self.shape.colours * np.where(self.shape.clear, 1.0, g)[:, None] * k) for g in shades] for k in (1.0, .8))
        if "tX" in tp:
            P, Fc = tetra_shape()
            self.tP, self.tS = P, np.clip(P[:, 2], 0, 1)
            self.tskin = {}
            for k in (0, 1):
                n = int((tp["twhich"] == k).sum())
                faces = np.concatenate([Fc + i * len(P) for i in range(n)])
                self.tskin[k] = F.Plain(np.zeros((n * len(P), 3)), faces, ((.62, .62, .62), (.07, .07, .07))[k])       # pale on the dark tank, dark on the pale one

    def mirrored(self, P, pane):
        """The same points as the left end wall, the right one and the surface show them: each a mirror at these angles. Only what stands
        near enough to one to be seen in it."""
        for axis, at, near in ((0, pane["ll"][0], .34), (0, pane["lr"][0], .34), (1, pane["ul"][1], .30)):
            if np.abs(P[:, axis] - at).min() < near:
                Q = P.copy()
                Q[:, axis] = 2 * at - Q[:, axis]
                yield Q

    def things(self, k, which):
        tp, pane, full = self.tp, self.panes[(LEFT, RIGHT)[which]], self.full[(LEFT, RIGHT)[which]]
        out = []
        if which == 0:
            pose = Pose(tp, k)
            for i in range(pose.n):
                R = tp["dR"][k, i]
                P = self.shape.points(pose, i) @ R.T + tp["dX"][k, i]
                out.append((self.skins[i], seen(P, pane), R))
                out += [(self.dims[i], seen(Q, pane), R) for Q in self.mirrored(P, full)]
        if "tX" in tp:
            m = np.flatnonzero(tp["twhich"] == which)
            X, R, L, line = tp["tX"][k, m], tp["tR"][k, m], tp["tL"][m], tp["tline"][k, m]
            grid = np.linspace(0, 1, line.shape[1])
            P = np.repeat(self.tP[None], len(m), 0)
            P[:, :, 0] += np.stack([np.interp(self.tS, grid, row) for row in line])        # the spine's own bend and wave
            P[:, :, 2] -= T_PIVOT
            P = np.einsum("fij,fpj->fpi", R, P * L[:, None, None]) + X[:, None]
            P = P.reshape(-1, 3)
            out.append((self.tskin[which], seen(P, pane), np.eye(3)))
            out += [(self.tskin[which], seen(Q, pane), np.eye(3)) for Q in self.mirrored(P, full)]
        return out

    def picture(self, k, which):
        screen = (LEFT, RIGHT)[which]
        pane, bg, tank = self.panes[screen], self.back[screen], S.TANKS[screen]
        w, h = self.size[0] * F.SS, self.size[1] * F.SS
        eye, ll, right, up, toward, width, height, glass = F.frame(pane)
        seed = np.where(bg["deep"] > 0, 1 / (glass + bg["deep"]), 1e9)                      # no water there: nothing of a fish shows
        zb = np.repeat(np.repeat(seed, F.SS, 0), F.SS, 1)
        out, ids, bary = np.zeros((h, w, 3)), np.full((h, w), -1), np.zeros((h, w, 2))
        first, rows = 0, []
        for skin, P, axes in self.things(k, which):
            P, a = np.ascontiguousarray(P, np.float64), F._arrays(skin)
            rel = eye - P
            dep = rel @ toward
            hit = eye - rel * (glass / np.maximum(dep, 1e-3))[:, None] - ll
            scr = np.stack([hit @ right / width * w, (1 - hit @ up / height) * h], 1)
            F.cover(scr, dep, a[0], first, zb, ids, bary)
            rows.append((first, skin, P, np.ascontiguousarray(axes, np.float64), a))
            first += len(a[0])
        veil = np.array(tank["veil"], float)
        for first, skin, P, axes, (Fc, C, flat, skn, maps, relief, across) in rows:
            F.shade(out, first, ids, bary, P, F.normals(P, Fc), Fc, C, flat, skn, maps, relief, across, axes, 1.0, 1.0, eye, 0.0, np.ones(3), veil)
        zb[ids < 0] = 0
        back = np.ascontiguousarray(bg["img"], np.float64)
        return F.finish(out, zb, back, np.ascontiguousarray(np.broadcast_to(veil, back.shape)), glass, np.full(3, tank["loss"]), F.CURVE, F.NOISE, F.SS, 0)

    def both(self, k):
        gap = np.full((self.size[1], 0, 3), 0, np.uint8)
        return np.concatenate([self.picture(k, 0), gap, self.picture(k, 1)], 1)


# ------------------------------------------------------------------------------------------------------------------ the tools

def trace():
    """One discus in open water, no walls and no urges: what its fins give. The numbers the note's habits ask for are beside each."""
    def one(L=.155):
        p = W.Pieces(np.zeros(PER, int))
        b = Discus(p, slice(0, PER), 1, L)
        sw = W.Swim(p, [[0, 0, 0]], [np.eye(3)], sink=[0.0], righting=b.mass * W.G * METACENTRE * L)
        return b, sw, Reflex(b, .32)
    b, sw, rx = one()
    print(f"a discus of {b.L[0] * 100:.1f} cm weighs {b.mass[0] * 1000:.0f} g; the water it carries broadside {b.p.mn[:NB + 1].sum() * 1000:.0f} g")
    who = np.arange(1)
    def run(seconds, wants, note, every=1.0):
        print(note)
        for i in range(int(seconds / DT)):
            rx.sense(sw, who)
            for k, v in wants(i * DT).items():
                getattr(rx, k)[:] = v
            rx.act(DT)
            sw.step(DT)
            if (i + 1) % int(every / DT) == 0:
                print(f"   {(i + 1) * DT:4.1f} s  heading {np.degrees(rx.yaw[0]):7.1f}  turning {np.degrees(rx.yawing[0]):6.1f} deg/s  along {rx.u[0] * 100:5.1f} cm/s  "
                      f"rising {rx.vy[0] * 100:5.2f} cm/s  nose {np.degrees(rx.pitch[0]):6.1f}  lean {np.degrees(rx.roll[0]):5.1f}  "
                      f"at {sw.X[0, 0] * 100:6.1f} {sw.X[0, 1] * 100:6.1f} {sw.X[0, 2] * 100:6.1f} cm")
    run(4, lambda t: {}, "hanging: it should stay put and upright")
    run(6, lambda t: {"head": np.radians(70)}, "asked to face 70 degrees round (the film: 60 to 70 degrees in 4 s, drifting under a length)")
    run(5, lambda t: {"go": .07}, "asked for 7 cm/s (the film: a length in 1.5 to 3 s)")
    run(4, lambda t: {"go": 0.0}, "asked to stop (the film: it stops beside the others)")
    run(5, lambda t: {"tip": -.35}, "asked to tip its nose down 20 degrees")
    run(4, lambda t: {"tip": 0.0, "rise": .02}, "asked to level and rise 2 cm/s")
    run(3, lambda t: {"rise": 0.0, "go": -.02}, "asked to back off at 2 cm/s")
    hop()


def hop():
    """Five tetras in open water, no walls: each is asked for one kick of a different strength and a turn, then left to glide."""
    n = 5
    p = W.Pieces(np.repeat(np.arange(n), T_PER))
    sp = W.Spine(p, slice(0, n * T_PER), n, .03, T_ENV, T_PIVOT, T_WAVE, T_STA, T_DEPTH, T_WIDE, T_TALL, drag=T_DRAG, fins=T_FINS, tail_from=.80)
    sp.amp[:] = 0.0
    sp.shape()
    sw = W.Swim(p, np.zeros((n, 3)) + np.arange(n)[:, None] * (.3, 0, 0), np.repeat(np.eye(3)[None], n, 0), righting=sp.mass * W.G * .02 * .03)
    m = W.Motor(sp, T_HZ, T_CRUISE, bend_rate=40.0, bend_most=1.2)
    who, lam = np.arange(n), laminar(np.full(n, .03))
    hard, head = np.array([.2, .5, 1.0, .5, 1.0]), np.radians([0, 0, 0, 60, 150])
    print(f"a tetra of 3 cm weighs {sp.mass[0] * 1000:.2f} g. Kicks at 0.2 s: strengths {hard}, turns asked {np.degrees(head)} degrees")
    X0 = sw.X.copy()
    for i in range(int(2.4 / DT)):
        t = i * DT
        m.sense(sw, who, DT)
        yaw = np.arctan2(m.fwd[:, 0], -m.fwd[:, 2])
        kicking = (t >= .2) & (t < .2 + (T_BEATS[0] + T_BEATS[1] * hard) / T_HZ)
        m.turn = np.where(kicking, np.clip(wrap(head - yaw) * 9.0, -14, 14), 0.0)
        m.speed = np.where(kicking, T_CRUISE * (.5 + .9 * hard), 0.0)
        m.climb = np.zeros(n)
        m.hz[:] = T_HZ
        m.act(DT)
        o = p.owner
        along = np.einsum("eij,ej->ei", sw.R[o], p.t)
        vt = np.einsum("ei,ei->e", sw.xi[o, :3] + np.cross(sw.xi[o, 3:], np.einsum("eij,ej->ei", sw.R[o], p.r)), along)
        sw.step(DT, push=(-lam * np.sqrt(np.abs(vt)) * vt)[:, None] * along)
        if (i + 1) % int(.2 / DT) == 0:
            far = np.linalg.norm(sw.X - X0, axis=1) / .03
            print(f"   {t + DT:3.1f} s  speed cm/s " + " ".join(f"{v * 100:5.1f}" for v in m.u) + "   gone, lengths " + " ".join(f"{v:4.1f}" for v in far)
                  + "   heading " + " ".join(f"{np.degrees(v):5.0f}" for v in yaw) + "   nose " + " ".join(f"{np.degrees(v):4.0f}" for v in m.pitch)
                  + "   lean " + " ".join(f"{np.degrees(v):4.0f}" for v in m.roll))


def chatter(seconds=20.0, settle=10.0, seed=1):
    """Do the reflexes chatter (docs/AQUARIUM_DAY.md, "Using swim.py")? Over a steady stretch of both tanks: for each control, and for each
    body's turning rates (xi[:, 3:6]), the share of steps in which its step-to-step change reverses. Over 10 to 20 % is chatter. What a beat
    alone gives: twice its rate times the step (an oar at 2.6 to 4.2 Hz: 4 to 7 %; a tetra's tail at 8 Hz, while it kicks: 13 %)."""
    w = World(seed)
    for _ in range(int(settle / DT)):
        w.step()
    log = {k: [] for k in ("discus oar effort", "discus stroke tilt", "discus ripple rate", "discus tail", "discus turning rates",
                           "tetra bend", "tetra beat strength", "tetra lean", "tetra fins", "tetra arch", "tetra turning rates")}
    sp, rx, sw = w.spine, w.reflex, w.swim
    for _ in range(int(seconds / DT)):
        w.step()
        for k, v in (("discus oar effort", rx.eff), ("discus stroke tilt", rx.tilt), ("discus ripple rate", rx.rip), ("discus tail", rx.tail),
                     ("discus turning rates", sw.xi[w.dw, 3:6]), ("tetra bend", sp.bend), ("tetra beat strength", sp.amp), ("tetra lean", sp.lean),
                     ("tetra fins", sp.fin), ("tetra arch", sp.arch), ("tetra turning rates", sw.xi[w.tw, 3:6])):
            log[k].append(np.array(v, float).reshape(len(v), -1).copy())
    worst = 0.0
    print(f"share of steps in which the change reverses, over {seconds:.0f} s after {settle:.0f} s (the mean over the bodies, and the worst body):")
    for k, v in log.items():
        d = np.diff(np.stack(v), axis=0)                                                   # (steps, bodies, parts)
        rev = ((d[1:] * d[:-1]) < 0).mean(0)                                               # (bodies, parts)
        moving = (np.abs(d) > 1e-12).mean()
        worst = max(worst, float(rev.max()))
        print(f"  {k:22s} mean {rev.mean():.3f}   worst {rev.max():.3f}   (changing in {moving:.2f} of the steps)")
    print("worst of all: %.3f: %s" % (worst, "CHATTER" if worst > .2 else "no chatter" if worst < .1 else "between 10 and 20 %: look at it"))
    return worst


def busy(tp, long=5.0):
    """How busy the discus are, counted as the film's wide shot was (planted.md: in 5 s, of five fish, two turned 40 to 70 degrees, one
    drifted a body length, one did not move at all): over every 5 s of the tape after the first 20."""
    X, yaw, L = tp["dX"], np.unwrap(yaws(tp["dR"]), axis=0), tp["L"]
    k = int(long * FPS)
    a = np.arange(20 * FPS, len(X) - k, FPS // 2)
    swing = np.degrees(np.abs(yaw[a + k] - yaw[a]))
    far = np.linalg.norm(X[a + k] - X[a], axis=2) / L[None]
    rate = np.degrees(np.abs(yaw[FPS:] - yaw[:-FPS]))[20 * FPS:]
    turning = rate > 8
    print(f"discus over every {long:.0f} s (the film's one wide shot in brackets):")
    print(f"  turned over 30 degrees: {(swing > 30).mean():.2f} of the fish (0.40), on average {(swing > 30).sum(1).mean():.1f} of {X.shape[1]} at once; over 90: {(swing > 90).mean():.2f} (0)")
    print(f"  went over a body length: {(far > 1).mean():.2f} (0.20); under a quarter of a length and under 10 degrees, 'did not move': {((far < .25) & (swing < 10)).mean():.2f} (0.20)")
    print(f"  fish turning (over 8 deg/s) at any moment: mean {turning.sum(1).mean():.1f}, 90th {np.percentile(turning.sum(1), 90):.0f} of {X.shape[1]} (the film: 1 to 2 of 5)")
    side = np.abs(np.sin(yaw[20 * FPS:]))
    print(f"  seen as a disc (within 30 degrees of side-on): {(side > .866).mean():.2f}; as a line (within 20 degrees of edge-on): {(side < .342).mean():.2f} (the film: 3 of 5 discs, 1 of 5 a line)")
    print("  share of time in each mode:", {m: round(float((tp["mode"] == i).mean()), 2) for i, m in enumerate(World.MODES)})


def stats(tp):
    """What a tape's animals did, as the numbers the view's note gives for the film."""
    w = windows()
    L, X, R = tp["L"], tp["dX"], tp["dR"]
    q = Tank(LEFT, w[LEFT]).own(X)
    print("discus, share of time in each mode:", {m: round(float((tp["mode"] == i).mean()), 3) for i, m in enumerate(World.MODES)})
    print("  along the tank %.2f to %.2f m, height %.2f to %.2f, from the glass %.2f to %.2f; the group's spread (std) %.2f %.2f %.2f m" % (
        q[..., 0].min(), q[..., 0].max(), q[..., 1].min(), q[..., 1].max(), q[..., 2].min(), q[..., 2].max(), *q.std(1).mean(0)))
    d = np.linalg.norm(q[:, :, None] - q[:, None], axis=-1)
    d[d == 0] = 9
    print("  nearest neighbour, lengths: median %.2f, 90th %.2f, least %.2f (the film: under one)" % tuple(np.percentile(d.min(2) / L[None], [50, 90, 0])))
    deep = np.array([overlaps(X[k], R[k], L)[0].max() for k in range(0, len(X), 5)])
    print("  through one another (how far a snout, tail, edge or middle is inside another's plate, 1 is its middle): most %.2f; share of the time over a quarter %.3f" % (deep.max(), (deep > .25).mean()))
    sp = np.linalg.norm(X[FPS:] - X[:-FPS], axis=2) * 100
    print("  speed over a second, cm/s: median %.2f, 90th %.2f, most %.2f (the film: most under 3; a move 5 to 10)" % tuple(np.percentile(sp, [50, 90, 100])))
    yaw = np.unwrap(yaws(R), axis=0)
    yr = np.degrees(np.abs(yaw[FPS:] - yaw[:-FPS]))
    print("  turning over a second, deg/s: median %.1f, 90th %.1f, most %.1f; share of the time over 8 deg/s: %.2f (the film: 15 to 20 when turning, 2 of 5 fish in 5 s)" % (
        *np.percentile(yr, [50, 90, 100]), (yr > 8).mean()))
    pitch, roll = np.degrees(np.arcsin(np.clip(-R[..., 1, 2], -1, 1))), np.degrees(np.arcsin(np.clip(R[..., 1, 0], -1, 1)))
    print("  nose: 5th %.1f, median %.1f, 95th %.1f deg; lean: 95th %.1f, most %.1f deg" % (*np.percentile(pitch, [5, 50, 95]), np.percentile(np.abs(roll), 95), np.abs(roll).max()))
    jerk = np.degrees(np.abs(np.diff(pitch, 2, axis=0))) * FPS ** 2
    print("  nodding: the nose's rate, 95th %.1f deg/s; heading's wobble frame to frame, 95th %.2f deg" % (
        np.percentile(np.abs(np.diff(pitch, axis=0)) * FPS, 95), np.percentile(np.degrees(np.abs(np.diff(yaw, 2, axis=0))), 95)))
    if "tX" in tp:
        for k, name in enumerate(("with the discus", "in the green tank")):
            m = tp["twhich"] == k
            tX, tL = tp["tX"][:, m], tp["tL"][m]
            tq = Tank((LEFT, RIGHT)[k], w[(LEFT, RIGHT)[k]]).own(tX)
            v = np.linalg.norm(np.diff(tX, axis=0), axis=2) * FPS
            gone = np.linalg.norm(tX[42::42] - tX[:-42:42], axis=2) / tL[None]
            d = np.linalg.norm(tq[::30, :, None] - tq[::30, None], axis=-1)
            d[d == 0] = 9
            ty = yaws(tp["tR"][:, m])
            up = np.degrees(np.arcsin(np.clip(-tp["tR"][:, m][..., 1, 2], -1, 1)))
            print(f"tetras {name} ({m.sum()}): speed cm/s median %.1f, 90th %.1f, most %.1f; gone in 1.4 s, lengths: median %.2f, 90th %.2f (the film: most under 1, a few a whole length in a frame)" % (
                *np.percentile(v * 100, [50, 90, 100]), *np.percentile(gone, [50, 90])))
            print("  nearest neighbour, lengths: median %.1f, 10th %.1f, 90th %.1f (the film: 2 to 5); facing along the tank within 30 deg: %.2f, right %.2f; nose abs 95th %.0f deg" % (
                *np.percentile(d.min(2) / tL[None], [50, 10, 90]), (np.abs(np.sin(ty)) > .866).mean(), (np.sin(ty) > 0).mean(), np.percentile(np.abs(up), 95)))
            print("  along %.2f to %.2f m, height %.2f to %.2f, from the glass %.2f to %.2f" % (tq[..., 0].min(), tq[..., 0].max(), tq[..., 1].min(), tq[..., 1].max(), tq[..., 2].min(), tq[..., 2].max()))


def on_screen(P, pane):
    """Where points in the water show on a pane: shares of its width (from the left) and of its height (from the top)."""
    A = seen(np.atleast_2d(P), pane)
    eye = pane["eye"]
    hit = eye + (A - eye) * (eye[2] / (eye[2] - A[:, 2]))[:, None]
    return (hit[:, 0] - pane["ll"][0]) / pane["width"], 1 - (hit[:, 1] - pane["ll"][1]) / pane["height"]


def turn(tp, long=4.0, within=None):
    """The tape's best turn on the spot (or the best that begins `within` these seconds): (when it begins, which discus, how many degrees,
    how far it went in lengths)."""
    X, yaw = tp["dX"], np.unwrap(yaws(tp["dR"]), axis=0)
    k = int(long * FPS)
    best = None
    lo, hi = (FPS, len(X) - 8 * FPS) if within is None else (int(within[0] * FPS), int(within[1] * FPS))
    for a in range(lo, hi, FPS // 2):
        d = np.abs(yaw[a + k] - yaw[a])
        far = np.linalg.norm(X[a + k] - X[a], axis=1) / tp["L"]
        score = np.where((far < 1.0) & (tp["mode"][a:a + k] < 4).all(0), d, 0)              # not in a rank scene: the plain habit
        i = int(score.argmax())
        if best is None or score[i] > best[0]:
            best = (float(score[i]), a / FPS, i, float(np.degrees(d[i])), float(far[i]))
    return best[1:]


def _label(img, text, px=16):
    from PIL import Image, ImageDraw
    strip = Image.new("RGB", (img.width, px + 10), (12, 12, 12))
    ImageDraw.Draw(strip).text((4, 3), text, fill=(235, 235, 235), font=S._font(px))
    out = Image.new("RGB", (img.width, img.height + strip.height))
    out.paste(img, (0, 0))
    out.paste(strip, (0, img.height))
    return out


def sheet(out, tp, close_at, wide_at, box=None):
    """Twelve frames laid out as the film's sheet is: six half a second apart, close (a part of the left TV, enlarged), then six a second
    apart of the whole discus tank. `box`: the close part, as shares of the left TV's picture (u0, v0, u1, v1)."""
    from PIL import Image
    wide = windows()[LEFT]
    if close_at is None:                                                                 # the best turn on the spot, and the six seconds round it
        a0 = clip_from(tp)
        close_at, i, deg, far = turn(tp, within=(a0 + 1.5, a0 + 12.5))                     # inside the twenty seconds that are filmed
        u, v = on_screen(tp["dX"][int((close_at + 1.5) * FPS), i], wide)
        cu, cv = float(np.clip(u[0], .3, .7)), float(np.clip(v[0], .3, .7))
        box, wide_at = (cu - .3, cv - .3, cu + .3, cv + .3), close_at - 1.0
        print(f"the clip is {a0:.0f} to {a0 + 20:.0f} s; the turn: discus {i} from {close_at:.1f} s, {deg:.0f} degrees in 4 s, going {far:.2f} lengths; close on {cu:.2f}, {cv:.2f} of the left TV")
    pt, near = Painter(tp, 640, screens=(LEFT,)), Painter(tp, 640, box or (.42, .22, .92, .72))
    cells = []
    for j in range(6):
        t = close_at + .5 * j
        im = Image.fromarray(near.picture(int(round(t * FPS)), 0)).resize((636, 358), Image.LANCZOS)
        cells.append(_label(im, f"{t:.1f} s  close" if j == 0 else f"{t:.1f} s"))
    for j in range(6):
        t = wide_at + 1.0 * j
        im = Image.fromarray(pt.picture(int(round(t * FPS)), 0)).resize((636, 358), Image.LANCZOS)
        cells.append(_label(im, f"{t:.1f} s  the whole tank (left TV)" if j == 0 else f"{t:.1f} s"))
    hh = max(c.height for c in cells)
    page = Image.new("RGB", (4 * 640, 3 * (hh + 6)), (12, 12, 12))
    for n, c in enumerate(cells):
        page.paste(c, ((n % 4) * 640, (n // 4) * (hh + 6)))
    page.save(out, quality=90)
    print(out)


def strip(out, tp, at, box=None):
    """Twenty-eight frames, five a second, of a part of the left TV: to lay beside a strip of the film cut the same way."""
    from PIL import Image
    if at is None:                                                                       # on the best turn; the film's strip shows 0.8 m of its tank
        a0 = clip_from(tp)
        at, i = turn(tp, within=(a0 + 1.5, a0 + 12.5))[:2]
        at -= .8
        u, v = on_screen(tp["dX"][int((at + 2.5) * FPS), i], windows()[LEFT])
        cu, cv = float(np.clip(u[0], .26, .74)), float(np.clip(v[0], .28, .72))
        box = (cu - .25, cv - .25, cu + .25, cv + .25)
    pt = Painter(tp, 416, box or (.30, .12, .98, .80))
    cells = []
    for j in range(28):
        im = Image.fromarray(pt.picture(int(round((at + .2 * j) * FPS)), 0))
        cells.append(im.resize((420, 236), Image.LANCZOS))
    page = Image.new("RGB", (7 * 420, 4 * 236))
    for n, c in enumerate(cells):
        page.paste(c, ((n % 7) * 420, (n // 7) * 236))
    page.save(out, quality=88)
    print(out)


def compare(out, mine):
    """The film's sheet above mine, in one picture."""
    from PIL import Image
    from aquarium.tools.common import workspace
    film = Image.open(workspace() / "assets" / "planted" / "references" / "planted_film_sheet.jpg").convert("RGB")
    own = Image.open(mine).convert("RGB")
    wide = 2560
    a, b = (im.resize((wide, im.height * wide // im.width), Image.LANCZOS) for im in (film, own))
    a, b = _label(a, "THE FILM: Jungle River, 0:05.5 to 0:08 close and 1:12 to 1:17 the whole tank", 26), _label(b, "OURS, grey: the same spacing in time, through the left TV", 26)
    page = Image.new("RGB", (wide, a.height + b.height))
    page.paste(a, (0, 0))
    page.paste(b, (0, a.height))
    page.save(out, quality=88)
    print(out)


def main():
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == "trace":
        return trace()
    if a[0] == "tape":
        tp = tape(a[1], float(a[2]), int(a[3]) if len(a) > 3 else 1, tetras=tuple(int(x) for x in a[4].split(",")) if len(a) > 4 else (40, 80))
        a = ["windows", a[1]]
    load = lambda p: dict(np.load(p))
    if a[0] == "hop":
        return hop()
    if a[0] == "chatter":
        return chatter(*(float(x) for x in a[1:3]))
    if a[0] == "busy":
        return busy(load(a[1]))
    if a[0] == "best":                                                                    # of several tapes, the one with the best twenty seconds to film
        rows = [(clip_from(load(p), score_too=True)[::-1], p) for p in a[1:]]
        for (score, at), p in rows:
            print(f"# {p}: {score:.2f} from {at:.0f} s", file=sys.stderr)
        return print(int(np.load(max(rows)[1])["seed"]))
    if a[0] == "windows":
        tp = load(a[1])
        stats(tp)
        print("from s | biggest turn in 4 s, deg | that fish went, lengths | nearest to the glass, m | furthest, m | fish that turned over 40 | side-on share")
        for r in windows_of(tp):
            print("  %5.0f   %6.0f   %5.2f   %5.2f   %5.2f   %d   %.2f" % r)
    elif a[0] == "still":
        from PIL import Image
        pt = Painter(load(a[2]), int(a[4]) if len(a) > 4 else 480)
        Image.fromarray(pt.both(int(round(float(a[3]) * FPS)))).save(a[1], quality=92)
        print(a[1])
    elif a[0] == "film":
        tp = load(a[2])
        if a[3] == "auto":
            a[3] = clip_from(tp)
            a[4] = a[3] + 20
            print(f"filming {a[3]:.0f} to {a[4]:.0f} s")
        pt = Painter(tp, int(a[5]) if len(a) > 5 else 960)
        film = F.Film(a[1], (2 * pt.size[0], pt.size[1]), FPS)
        for k in range(int(round(float(a[3]) * FPS)), int(round(float(a[4]) * FPS))):
            film.add(pt.both(k))
        film.close()
        print(a[1])
    elif a[0] == "close":                                                                # a closer view of a part of the left TV, from the same eye
        tp = load(a[2])
        if a[3] == "auto":                                                                # the twenty seconds, close on where the group is in them
            a[3] = clip_from(tp)
            a[4] = a[3] + 20
            u, v = on_screen(tp["dX"][int(a[3] * FPS):int(a[4] * FPS):5].reshape(-1, 3), windows()[LEFT])
            cu, cv = np.clip((np.percentile(u, 4) + np.percentile(u, 96)) / 2, .3, .7), np.clip((np.percentile(v, 4) + np.percentile(v, 96)) / 2, .3, .7)
            a[6:] = [cu - .3, cv - .3, cu + .3, cv + .3]
            print("close on", np.round(a[6:], 2), f"from {a[3]:.0f} s")
        pt = Painter(tp, int(a[5]), tuple(float(x) for x in a[6:10]))
        film = F.Film(a[1], pt.size, FPS)
        for k in range(int(round(float(a[3]) * FPS)), int(round(float(a[4]) * FPS))):
            film.add(pt.picture(k, 0))
        film.close()
        print(a[1])
    elif a[0] == "sheet":
        if a[3] == "auto":
            sheet(a[1], load(a[2]), None, None)
        else:
            sheet(a[1], load(a[2]), float(a[3]), float(a[4]), tuple(float(x) for x in a[5:9]) if len(a) >= 9 else None)
    elif a[0] == "strip":
        strip(a[1], load(a[2]), None if a[3] == "auto" else float(a[3]), tuple(float(x) for x in a[4:8]) if len(a) >= 8 else None)
    elif a[0] == "compare":
        compare(a[1], a[2])


if __name__ == "__main__":
    main()
