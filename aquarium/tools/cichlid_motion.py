"""The cichlid tanks' one thing that matters, moving: a Lake Malawi mbuna working its patch of rock (24 Dec 2026, Run 2, stage "motion").

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.cichlid_motion check                 # what the fins and the tail give, in open water
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.cichlid_motion take OUT.npz [seconds] [seed]
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.cichlid_draw ...                      # the pictures: see that file

Nothing here sets where a fish is or how fast it goes. The physics is aquarium/service/world/swim.py (imported, never copied): a fish is a
frame that carries a shape, the shape is cut into pieces, each piece pushes on the water by how it moves through it, and the sum moves and
turns the frame.

The kind of animal (aquarium/handover/cichlid.md): a small stiff body that hangs on its side fins beside its stone, repositions in hops,
and tips onto its nose to bite. So the body has two motors, and they are separate pieces:
- the tail: swim.Spine's travelling wave, the steady bend (a turn) and the arch and the tail fin's lean (a pitch). Slow and part swung for the
  easy swim that is its ordinary way about; full and fast for a dart, which is rare and has a reason; a slow sway while its mouth is on the stone.
- the two side (pectoral) fins: one paddle each, this file's own adapter (`Body.fins`). A paddle rows: it sweeps broadside to the water on
  the power stroke and comes back edge-on. Which way it sweeps (back, forward, down, up) is what the fish chooses; the water's answer to
  the sweep is the push. Held out still they are brakes; laid back along the flank they are out of the way.

`Body`: the pieces. `Reflex`: what a fish does with tail and fins to get to a place it wants to be and to face a way it wants to face.
`Mind`: a few urges with their own clocks (hang here, graze this face, move on) that choose the place. `World`: both tanks' fish as one set
of bodies, their stones, sand, glass and surface as springy walls on the pieces, never a move.

Frames: a tank's own metres, as cichlid_sketch has them: x to the viewer's right from the pane's middle, y up from the TV's middle, the glass
at z = 0 and the water behind it (z < 0), true depth (the drawing squashes it by 1.36, the physics never). A body's axes are the columns of R
(right, up, tail), its nose toward -z of the body, its origin at PIVOT along its length.
"""
from __future__ import annotations

import sys

import numpy as np

from aquarium.service.world import swim as W
from aquarium.tools import cichlid_sketch as S

# ------------------------------------------------------------------------------------------------ the fish's shape (total length = 1)
# From the photographs (photos_fish.jpg: 4, 7, 9, 10, 19 from the side; 11, 12 from above; 8, 16 head-on): a blunt steep head, deepest at
# three tenths, a long low back fin that ends in a taller soft lobe, a short deep anal fin under it, a fan tail a quarter of the length.
AT = np.array([0, .03, .08, .15, .22, .30, .40, .50, .60, .70, .78, .84, .92, 1.0])
TOP = np.array([.012, .050, .095, .135, .150, .155, .150, .135, .110, .075, .055, .085, .120, .135])      # above the middle line
LOW = np.array([.012, .040, .065, .090, .105, .115, .115, .105, .085, .060, .050, .085, .120, .135])      # below it
WIDE = np.array([.020, .060, .100, .130, .140, .135, .120, .095, .070, .045, .028, .012, .008, .004])     # the whole width
DORSAL = (np.array([.26, .30, .40, .50, .60, .68, .74, .78]), np.array([0, .035, .045, .050, .060, .085, .070, 0]))
ANAL = (np.array([.54, .58, .64, .70, .74, .77]), np.array([0, .050, .080, .075, .040, 0]))
TAIL_FROM = .78

STA = W.Spine.GRID[::4]                # 17 stations along the body
NS, PER = len(STA), len(STA) + 2       # and one paddle each side
ENV = (.015, -.07, .165)               # the tail wave's half travel along the body: head 0.015, least at a fifth, tail tip 0.11 lengths
PIVOT, WAVELEN = .38, 1.0
DRAG, EDGE = .012, .8
METACENTRE = .004                      # lengths: a fish is hardly steadied by its own weight (Webb 2002): it balances by fin

FIN_AT, FIN_UP = .29, -.05             # where a side fin is rooted: along, and below the middle line; out: the flank there
FIN_LEN, FIN_CHORD = .22, .10          # lengths
FIN_AREA = .70 * FIN_LEN * FIN_CHORD   # a leaf, not a rectangle
FIN_CENTRE = .55 * FIN_LEN             # where its push acts, from the root
FIN_CD = 2.5                           # a plate that starts and stops each stroke drags more than a steady one (1.2): GUESS, between the two
FIN_HZ = 4.5                           # strokes a second of a 11 cm fish that is working; smaller fish row faster
FIN_SWING = np.radians(36)             # the most a stroke swings each way from the fin's place
FIN_POWER = .42                        # the share of a stroke that is the power stroke
POSE = {"hang": (np.radians(38), np.radians(32)), "fold": (np.radians(78), np.radians(18)), "brake": (np.radians(8), np.radians(-20))}


def outline(s):
    """At s (0 snout to 1 tail tip), in lengths: top, low, wide, the back fin's and the anal fin's height."""
    s = np.asarray(s, float)
    return (np.interp(s, AT, TOP), np.interp(s, AT, LOW), np.interp(s, AT, WIDE),
            np.interp(s, *DORSAL, left=0, right=0), np.interp(s, *ANAL, left=0, right=0))


def _smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


class Body:
    """`n` fish as pieces: a spine each (17 stations) and two paddles. Set the tail through `spine` (amp, bend, arch, lean, then `beat`),
    the paddles through `row`, then `fins()` writes the paddles' pieces; `Swim.step` does the rest."""

    def __init__(self, metres):
        self.L = np.asarray(metres, float)
        n = self.n = len(self.L)
        top, low, wide, dorsal, anal = outline(STA)
        body = STA <= TAIL_FROM
        depth = top + low + dorsal + anal
        tall = np.where(body, top + low, .02)
        self.p = W.Pieces(np.repeat(np.arange(n), PER))
        out = float(np.interp(FIN_AT, AT, WIDE)) / 2
        self.spine = W.Spine(self.p, slice(0, n * PER), n, self.L, ENV, PIVOT, WAVELEN, STA, depth, wide, tall, drag=DRAG,
                             fins=[(FIN_AT, out, FIN_UP, FIN_AREA, 0.0)], tail_from=TAIL_FROM, edge=EDGE)
        self.at = int(np.argmin(np.abs(STA - FIN_AT)))                       # the station the fins hang from
        self.fi = np.arange(n)[:, None] * PER + NS + np.arange(2)[None]       # (n, 2): each fish's left and right paddle
        self.si = np.arange(n) * PER + self.at
        L = self.L[:, None]
        # the water a blade carries when it moves face on: a short rounded leaf carries about six tenths of what a long strip of its width would
        self.p.mn[self.fi] = .6 * W.RHO * np.pi / 4 * (FIN_CHORD * L) ** 2 * FIN_LEN * L
        self.p.mu[self.fi] = W.RHO * FIN_AREA * L ** 2 * .004 * L
        self.p.kn[self.fi] = .5 * W.RHO * FIN_CD * FIN_AREA * L ** 2
        self.kn0, self.mn0 = self.p.kn[self.fi].copy(), self.p.mn[self.fi].copy()
        self.sta = np.arange(n)[:, None] * PER + np.arange(NS)[None]          # (n, 17): each fish's stations
        self.kroll0 = self.p.kroll[self.sta].copy()
        self.mass = self.spine.mass
        self.hz = FIN_HZ * (.11 / self.L) ** .5
        self.psi = np.zeros((n, 2))                                           # each paddle's place in its stroke, 0..1
        self.u = np.zeros((n, 2, 2))                                          # what each paddle is rowing for: (sweep back, sweep down), -1..1
        self.way = np.tile([1.0, 0.0], (n, 2, 1))                             # the last direction it rowed in
        self.pose = np.tile(POSE["hang"], (n, 2, 1)).astype(float)            # where each paddle is held: (swept back, drooped), radians
        self.off = np.zeros((n, 2, 2))                                        # how far the stroke has it from there now
        self.angles = self.pose.copy()                                        # where it is now
        self.feather = np.zeros((n, 2))
        self.root = np.zeros((n, 2, 3))                                       # for the drawing: root, length and face of each paddle, body frame
        self.e = np.zeros((n, 2, 3))
        self.face = np.zeros((n, 2, 3))
        self.fins()

    def row(self, dt, want, pose, idle=0.0, held=None, tilt=None):
        """`want` (n, 2, 2): the push each paddle should give the body, as (forward, up), each -1..1. `pose` (n, 2, 2): where it is held.
        `held` (n,): this fish is not rowing: its paddles are laid back, or held out face on to the water as brakes, each turned about its own
        length by `tilt` (n, 2) radians (a brake that is tilted also lifts or presses its side of the body)."""
        if held is not None:
            want = np.where(held[:, None, None], 0.0, want)
        self.u += (np.clip(want, -1, 1) - self.u) * min(dt / .05, 1.0)
        self.pose += np.clip(pose - self.pose, -9.0 * dt, 9.0 * dt)
        mag = np.minimum(np.linalg.norm(self.u, axis=2), 1.0)
        # the way it rows turns over smoothly, and only when it is really rowing: a fin that is all but idle keeps the way it had. (It used to follow
        # the least twitch of its want: an idling fin flipped over at every step, and that buzz, 120 a second, shook the tail and drove the fish off at a
        # length a second.)
        to = self.u / np.maximum(mag, 1e-9)[..., None]
        same = np.sign((to * self.way).sum(2) + 1e-9)[..., None]              # rowing the other way along the same line is the same line
        busy = _smooth((mag - .06) / .12)[..., None]
        self.way = np.where((mag > .12)[..., None], self.way * same, self.way)
        self.way = self.way + (to - self.way) * busy * min(dt / .04, 1.0)
        self.way /= np.maximum(np.linalg.norm(self.way, axis=2, keepdims=True), 1e-9)
        self.psi = (self.psi + (self.hz[:, None] * (.55 + .45 * mag)) * dt) % 1.0
        ps, pw = self.psi, FIN_POWER
        q = np.where(ps < pw, -np.cos(np.pi * ps / pw), np.cos(np.pi * (ps - pw) / (1 - pw)))        # -1 to 1 on the power stroke, and back
        swing = FIN_SWING * np.sqrt(mag)                                       # push goes as the swing squared
        # a fin that is not working still fans a little, face half turned, both ways alike: no push in the sum
        fan = idle * np.radians(7) * np.sin(2 * np.pi * ps)
        # the blade goes to where the stroke wants it at a fin's own speed: a change of mind never makes it jump
        fast = (1.25 * FIN_SWING * np.pi / FIN_POWER * self.hz * dt)[:, None, None]
        self.off += np.clip((swing * q + fan)[..., None] * self.way - self.off, -fast, fast)
        self.angles = self.pose + self.off
        self.angles[..., 0] = np.clip(self.angles[..., 0], np.radians(-25), np.radians(86))
        self.angles[..., 1] = np.clip(self.angles[..., 1], np.radians(-35), np.radians(80))
        w = .09
        # face on for the power stroke, edge on for the way back; it turns over at the two ends of the stroke, where the fin is nearly still
        edge_on = np.where(ps < w / 2, 1 - _smooth(ps / w + .5), np.where(ps > 1 - w / 2, 1 - _smooth((ps - 1) / w + .5), _smooth((ps - pw) / w + .5)))
        work = _smooth(mag / .15)
        self.feather = np.pi / 2 * (edge_on * work + .5 * (1 - work) * (idle > 0))
        if held is not None and held.any():
            self.way[held] = (1.0, 0.0)
            self.feather[held] = 0.0 if tilt is None else tilt[held]

    def fins(self):
        """Write the paddles' pieces from where the strokes have them now (after `spine.beat` or `spine.shape`, which put them at their roots)."""
        p = self.p
        a, d = self.angles[..., 0], self.angles[..., 1]
        sg = np.array([-1.0, 1.0])[None]                                      # left, right
        ca, sa, cd, sd = np.cos(a), np.sin(a), np.cos(d), np.sin(d)
        e = np.stack([sg * ca * cd, -sd, sa * cd], -1)                        # along the fin, from the root: (right, up, tail) at its station
        ea = np.stack([-sg * sa, 0 * a, ca], -1)                              # the way it moves when it sweeps back
        ed = np.stack([-sg * ca * sd, -cd, -sa * sd], -1)                     # ... and down
        s = self.way[..., :1] * ea + self.way[..., 1:] * ed
        m = np.cross(e, s)
        f = self.feather[..., None]
        face = np.cos(f) * s + np.sin(f) * m
        right, up, tail = p.n[self.si][:, None], p.b[self.si][:, None], p.t[self.si][:, None]
        to_body = lambda v: v[..., :1] * right + v[..., 1:2] * up + v[..., 2:] * tail
        e, face = to_body(e), to_body(face)
        self.root = p.r[self.fi].copy()
        self.e, self.face = e, face
        # a fin laid back along the flank is out of the water's way: it is no paddle there, for any flow
        out = np.maximum(_smooth((np.radians(80) - a) / np.radians(25)), .03)
        p.kn[self.fi], p.mn[self.fi] = self.kn0 * out, self.mn0 * out
        p.r[self.fi] = self.root + (FIN_CENTRE * self.L)[:, None, None] * e
        p.t[self.fi], p.n[self.fi], p.b[self.fi] = e, face, np.cross(e, face)




def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def yaw_pitch_roll(R):
    """Heading (0 into the tank, positive to the viewer's right), nose up, right side up: radians."""
    fwd = -R[:, :, 2]
    return np.arctan2(fwd[:, 0], -fwd[:, 2]), np.arcsin(np.clip(fwd[:, 1], -1, 1)), np.arcsin(np.clip(R[:, 1, 0], -1, 1))


def facing(yaw, pitch=0.0):
    """A body's axes (right, up, tail as columns) for a heading and a nose-up angle."""
    cy, sy, cp, sp = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch)
    tail = -np.array([sy * cp, sp, -cy * cp])
    right = np.array([cy, 0.0, sy])
    return np.stack([right, np.cross(tail, right), tail], 1)


def allocation():
    """What each paddle must row for a wanted push and turn. A paddle's push is never clean: rowing back also lifts the nose (the fins sit under
    the balance point) and pushes the body sideways. From the fins' own geometry at the hanging pose: B (6 x 4), the push and turn on the body
    (right, up, tail; about right, up, tail; forces in one fin's full push, lengths) for each of (left forward, left up, right forward, right up),
    and G (4 x 6), the least-squares way back, which cares most about roll, then heading, then place, and leaves pitch to the tail."""
    a, d = POSE["hang"]
    out = float(np.interp(FIN_AT, AT, WIDE)) / 2
    cols = []
    for sg in (-1.0, 1.0):
        e = np.array([sg * np.cos(a) * np.cos(d), -np.sin(d), np.sin(a) * np.cos(d)])
        ea = np.array([-sg * np.sin(a), 0.0, np.cos(a)])
        ed = np.array([-sg * np.cos(a) * np.sin(d), -np.cos(d), -np.sin(a) * np.sin(d)])
        r = np.array([sg * out, FIN_UP, FIN_AT - PIVOT]) + FIN_CENTRE * e
        for s in (ea, ed):
            cols.append(np.concatenate([-s, np.cross(r, -s)]))
    B = np.array(cols).T
    w = np.array([.15, 1.0, 1.0, 0.0, 8.0, 12.0])
    A = B * w[:, None]
    return np.linalg.solve(A.T @ A + 1e-3 * np.eye(4), A.T * w[None]), B


G, B = allocation()

# ------------------------------------------------------------------------------------------------ what a fish does with tail and fins
HOP = .8                    # lengths: a dart is for a place further off than this
DIVE = np.radians(40)       # the steepest a dart goes, nose up or down (the film, 0:15.75: about 35)
TIP = np.radians(75)        # the steepest it tips onto its nose to bite (the grazing clip: anything up to nearly upright)
# The easy swim (take F had none, and moved in some fifty darts a minute; in the film one fish in ten darts in four seconds, and the rest drift
# and swim slowly and smoothly, the tail hardly seen to work): the paddles row and the tail sways, slow and part swung, on a body bent the way
# it means to go. It goes at `EASY` times the distance still to go, never faster than its own `cruise`.
EASY = 1.1                  # lengths a second for each length still to go
CRUISE = (.6, 1.1)          # lengths a second: each fish has its own, between these
SWIM, SWIM_HZ = .50, 2.4    # the tail's swing (share of the dart's) and its rate at one length a second, 11 cm fish
CLIMB = np.radians(38)      # the steepest it points its nose to where it swims (the film's barred fish climbs at 40)
BURST_HZ, BURST_MOST = 18.0, .35        # tail beats a second in a dart (11 cm fish), and the longest it beats, seconds
WAG, WAG_HZ = .30, 2.4      # the slow sway while it holds or presses: its share of the dart's swing, and its rate
GLIDE = .12                 # seconds of glide it allows itself when it stops beating: with its fins out it stops within a third of a length
# How a hovering fish tips its nose down (take F: it could not; the weak wag's lean is a hundredth of what is needed, so it only ever tipped
# in a whirl of the tail). Its side fins sit under its balance point: it pulls back on them, hung low, and drives with its tail. The two
# pushes cancel as a push and add as a turn about its own middle.
PULL = 1.2                  # the back-pull, in one fin's full push, when it wants its nose 28 degrees or more further down
DRIVE, DRIVE_HZ = .60, 5.5  # the tail's swing and rate that carry that pull
SLACK = np.radians(8)       # a nose this near where it wants it is left alone: a hanging fish does not fidget
MUSCLE = .05                # seconds: how far a bend, an arch or a lean lags what is asked of it
REST = .10                  # lengths: a place this near is near enough: it lets itself drift
# How it turns on the spot (rowing alone took 4 s for 45 degrees; a full flick spun it right round): it bends toward where it wants to look
# and beats its tail, and pulls back on both fins so that the beat turns it and does not carry it off. As the turn nears its end the bend goes
# by what is left less what the turning will still bring. For a way far round it is one or two quick strokes on a body bent into a C (the
# film's barred fish at 0:17.5: 150 degrees in half a second); for a little it is a slow sway.
TURN, TURN_HZ, TURN_BEND, TURN_LEAD = .8, 6.0, 4.0, .13     # the tail's swing and rate, bend a radian still to go, seconds of turning it allows for
TURN_FULL = np.radians(20)                                  # beyond the slack, how much further round calls for all of it
TURN_SLOW, TURN_MOST = 3.0, 2.4                             # its rate for a little turn, and the most it bends, radians head to tail
TURN_PULL = 1.0


class Reflex:
    """In: for each fish a place it wants its balance point to be (`goal`, the tank's metres), a way to face (`face_yaw`, nan: whichever;
    `face_pitch`), whether it may dart (`gentle` forbids it) and whether it presses forward (`press`: its mouth is on the stone).
    Out: the tail's beat, bend, arch and lean, and each paddle's stroke. Nothing else: where the fish then goes is the water's answer.

    Three gaits. 0, easy: at its place the paddles hold place and roll, and a weak tail wag, bent or leaned, turns the fish or tips it while the
    paddles row against the wag's push; to a place further off it swims, slowly, tail and paddles together, on a curve. 1, the dart: a few full tail beats, the body bent toward the place, paddles laid back. 2, the glide: tail
    still, paddles laid back and then held out as brakes."""

    def __init__(self, body: Body):
        n = body.n
        self.b = body
        self.cruise = np.full(n, sum(CRUISE) / 2)                             # lengths a second: its own easy speed
        self.goal, self.face_yaw, self.face_pitch = np.zeros((n, 3)), np.full(n, np.nan), np.zeros(n)
        self.gentle, self.press = np.zeros(n, bool), np.zeros(n)
        self.gait, self.since, self.rest = np.zeros(n, int), np.zeros(n), np.zeros(n)
        self.away = np.zeros(n)                                               # how far from the place, lengths (for the mind)
        self.speed = np.zeros(n)
        self.vel, self.rate = np.zeros((n, 3)), np.zeros((n, 3))              # its speed and turning as it feels them: evened over a fin stroke
        self.hz = np.full(n, WAG_HZ)                                          # its tail's rate now, beats a second
        self.down = np.zeros(n)                                               # how hard it is tipping its nose down, 0..1

    def act(self, sw: W.Swim, dt):
        b, sp, L, n = self.b, self.b.spine, self.b.L, self.b.n
        X, R, xi = sw.X, sw.R, sw.xi
        yaw, pitch, roll = yaw_pitch_roll(R)
        # every stroke of a fin throws the body back a little and the glide after it brings it on: a fish does not steer by that. It feels its
        # speed evened out over a stroke, and its turning over a quarter of one
        self.vel += (xi[:, :3] - self.vel) * np.clip(dt * b.hz, 0, 1)[:, None]
        self.rate += (xi[:, 3:] - self.rate) * np.clip(4 * dt * b.hz, 0, 1)[:, None]
        vb = np.einsum("fji,fj->fi", R, self.vel)                             # its speed along its own right, up and tail
        wb = np.einsum("fji,fj->fi", R, self.rate)                            # turning about them: nose up, to the left, right side up
        u = -vb[:, 2]
        now = -np.einsum("fi,fi->f", R[:, :, 2], xi[:, :3])                   # its speed along its nose this instant: a tail beat hardly shakes that
        d = self.goal - X
        D = np.linalg.norm(d, axis=1)
        db = np.einsum("fji,fj->fi", R, d)                                    # the place as the fish sees it: to its right, above, behind
        dn = db / np.maximum(D, 1e-9)[:, None]
        off, rise, ahead = np.arctan2(dn[:, 0], -dn[:, 2]), np.arcsin(np.clip(dn[:, 1], -1, 1)), -dn[:, 2]
        self.away, self.speed = D / L, np.linalg.norm(self.vel, axis=1) / L

        # the way it wants its nose to point, as it sees it: to the right of the nose now, above it. While it swims, along its way
        bearing, climb = np.arctan2(d[:, 0], -d[:, 2]), np.arcsin(np.clip(d[:, 1] / np.maximum(D, 1e-9), -1, 1))
        given = ~np.isnan(self.face_yaw) & (D < 1.0 * L)
        going = (D > .5 * L) & ~((ahead < -.5) & (D < 1.0 * L)) & ~given
        fy = np.where(given, self.face_yaw, np.where(going, bearing, yaw))
        fp = np.where(going, np.clip(climb, -CLIMB, CLIMB) * np.clip((D / L - .5) / .5, 0, 1), self.face_pitch)
        cp = np.cos(fp)
        fb = np.einsum("fji,fj->fi", R, np.stack([np.sin(fy) * cp, np.sin(fp), -np.cos(fy) * cp], 1))
        ye, pe = np.arctan2(fb[:, 0], -fb[:, 2]), np.arcsin(np.clip(fb[:, 1], -1, 1))
        turning = -wb[:, 1]
        tip_y, tip_p = ye - TURN_LEAD * turning, pe - .12 * wb[:, 0]
        # the speed it wants along its nose, lengths a second. On its way somewhere off to one side it goes round to it, it does not stop to turn
        uL = u / L
        left_to_go = db * np.maximum(1 - REST * L / np.maximum(D, 1e-9), 0)[:, None]
        facing = np.clip((np.cos(off) + .1) / .8, 0, 1)
        us = np.clip(-EASY * left_to_go[:, 2] / L, -.5, self.cruise)
        us = np.where(going & (D > 1.2 * L), np.maximum(us, .35 * self.cruise), us)

        # which gait. A dart only when it means to (`gentle` off), and when it faces the place; otherwise it rows and swims
        self.since += dt
        self.rest -= dt
        g = self.gait
        aside = np.abs(off) > np.radians(40)
        # a place nearly straight above or below and not far: no dart. A mbuna does not plunge on its nose; it rises and sinks on its paddles
        steep = (np.abs(d[:, 1]) > .82 * D) & (D < 1.6 * L)
        ready = (g == 0) & (self.rest <= 0)
        # a dart is for a place ahead. A fish that darts at a place abeam of it goes round it, on its own turning circle, and never arrives
        # (seen: take E). To a place off to one side it first swings its head round on the spot, and darts when it faces it
        start = ready & ~self.gentle & (D > HOP * L) & ~steep & ~aside
        g[start], self.since[start] = 1, 0.0
        carry = np.maximum(now, 0) * GLIDE + .12 * L
        stop = (g == 1) & ((D < carry) | (self.since > BURST_MOST) | ((ahead < .2) & (self.since > .2)))
        g[stop], self.since[stop] = 2, 0.0
        done = (g == 2) & ((now < 1.2 * L) | (self.since > .8))
        g[done], self.rest[done], self.since[done] = 0, .3, 0.0
        hover, burst, glide = g == 0, g == 1, g == 2

        # the tail. In a dart the head comes round first on a bent body and a part swing; once the place is ahead, the full beat
        full = (np.abs(off) < np.radians(50)) & (D > .9 * L)
        moving = np.clip(uL / .6, 0, 1)
        # the hovering fish's pitch: nose down by pulling back on the fins and driving with the tail; nose up by rowing forward (weaker:
        # nothing pulls it back but the water). Under way the leaned tail does it alone
        down = np.where(hover, np.clip((-tip_p - SLACK) / np.radians(20), 0, 1), 0.0) * (1 - .8 * moving)
        lift = np.where(hover, np.clip((tip_p - SLACK) / np.radians(20), 0, 1), 0.0) * (1 - .8 * moving)
        self.down = down
        far = np.where(hover, np.clip((np.abs(tip_y) - SLACK) / TURN_FULL, 0, 1), 0.0)       # how hard it turns
        snap = far * np.clip((np.abs(ye) - np.radians(50)) / np.radians(40), 0, 1)                # a turn far round: the quick C
        swim = np.where(hover, np.clip((us - .15) / .45, 0, 1) * facing * np.clip(1 + .8 * (us - uL), .3, 1.5), 0.0)
        amp = np.where(hover, np.maximum.reduce([self.press * WAG, DRIVE * np.sqrt(down), (.45 + (TURN - .45) * snap) * np.sqrt(far), SWIM * swim]),
                       np.where(burst, np.where(full, 1.0, .6), 0.0))
        hz = np.where(burst, BURST_HZ, np.maximum.reduce([np.full(n, WAG_HZ), WAG_HZ + (DRIVE_HZ - WAG_HZ) * down, TURN_SLOW * far + (TURN_HZ - TURN_SLOW) * snap,
                                                          SWIM_HZ * (.55 + .45 * np.maximum(us, 0))])) * (.11 / L) ** .5
        self.hz += np.clip(hz - self.hz, -60 * dt, np.where(burst, 200, 60) * dt)                   # a beat quickens; it does not jump to a new rate
        bend = np.where(burst, np.clip(1.6 * off - .14 * turning, -2.0, 2.0), np.where(hover, np.clip(TURN_BEND * tip_y, -TURN_MOST, TURN_MOST), 0.0))
        # a dart goes no steeper than DIVE, whatever the place: the paddles lift or sink it the rest of the way once it has stopped
        aim = np.clip(pitch + rise, -DIVE, DIVE) - pitch - .1 * wb[:, 0]
        # it tips by the tail fin's lean, hardly by arching: an arched body carries its tail off the roll axis, and the tail's sideways push
        # then rolls it over
        arch = np.where(burst, 0.0, np.clip(.4 * tip_p, -.15, .15))
        lean = np.where(burst, np.clip(.35 * aim, -.2, .2), np.clip(1.4 * tip_p, -.6, .6))
        sp.amp += np.clip(amp - sp.amp, -np.where(burst, 25, 5) * dt, np.where(burst, 25, 5) * dt)
        quick = np.where(burst, 16.0, 4.0 + 12.0 * snap) * dt
        # a muscle takes a moment. Without it the bend answers the turning that its own last change threw the head into, and the two shake each other
        # at every step (measured: 120 reversals a second, which shook the tail like an oar and drove a resting fish off at half a length a second)
        soft = np.where(burst, dt / .02, dt / MUSCLE)
        sp.bend += np.clip((bend - sp.bend) * soft, -quick, quick)
        sp.arch += np.clip((arch - sp.arch) * soft, -3 * dt, 3 * dt)
        sp.lean += np.clip((lean - sp.lean) * soft, -6 * dt, 6 * dt)
        sp.beat(self.hz, dt)

        # the paddles
        f_fwd = np.where(hover, np.clip(5.0 * (us - uL), -2, 2) * (1 - .5 * swim) - np.maximum(PULL * down, TURN_PULL * far * np.maximum(1 - us, 0)) + .5 * PULL * lift, 0.0)
        f_up = np.where(hover, np.clip((6.0 * left_to_go[:, 1] - 5.0 * vb[:, 1]) / L, -2, 2), 0.0)
        m_yaw = np.where(hover, np.clip(.35 * ye - .10 * turning, -.2, .2), 0.0)
        m_roll = np.clip(-.6 * roll - .08 * wb[:, 2], -.25, .25)              # the back is kept up in every gait, and before anything else
        zero = np.zeros(n)
        first = (np.stack([zero, zero, zero, zero, zero, m_roll], 1) @ G.T).reshape(n, 2, 2)
        first /= np.maximum(np.linalg.norm(first, axis=2, keepdims=True), 1.0)
        rest = (np.stack([zero, f_up, -f_fwd, zero, -m_yaw, zero], 1) @ G.T).reshape(n, 2, 2)
        left = np.maximum(1 - np.linalg.norm(first, axis=2, keepdims=True), 0.0)
        want = first + rest * np.minimum(1.0, left / np.maximum(np.linalg.norm(rest, axis=2, keepdims=True), 1e-9))
        braking = glide & ((D < np.maximum(now, 0) * .2 + .2 * L) | (ahead < .3))
        # the fins sit under the balance point, so rowing forward lifts the nose and backing drops it. Where that helps the tip it wants, it
        # rows with the fins hung low; where it would fight it, with the fins raised to the balance point's own height
        helps = np.tanh(3.0 * f_fwd * tip_p)
        hang = np.array(POSE["hang"])[None] + np.stack([zero, np.where(helps > 0, np.radians(12), np.radians(55)) * helps], 1)
        # in a dart the paddles lie back, but not when the tail's push is rolling it over: then they come part way out, tilted, as keels
        keel = np.abs(m_roll) / .25
        fold = np.array(POSE["fold"])[None] + np.stack([-np.radians(38) * keel, -np.radians(20) * keel], 1)
        pose = np.where(hover[:, None, None], hang[:, None], np.where(braking[:, None, None], POSE["brake"], fold[:, None]))
        # a brake's push grows with the square of the speed: the faster it goes, the less it tilts them for the same roll
        tilt = np.repeat((-np.radians(32) * m_roll / .25 * np.minimum(1.0, (1.2 * L / np.maximum(now, 1e-3)) ** 2))[:, None], 2, 1)
        # the tall back and anal fins resist a roll by the square of its rate; swim.Spine's figure is for one radian a second
        spin = np.abs(np.einsum("fi,fi->f", R[:, :, 2], xi[:, 3:]))
        b.p.kroll[b.sta] = b.kroll0 * np.maximum(spin, 1.0)[:, None]
        b.row(dt, want, pose, idle=hover.astype(float)[:, None], held=~hover, tilt=tilt)
        b.fins()


# ------------------------------------------------------------------------------------------------ the tank: stones, sand, glass
class Tank:
    """One screen's tank as the fish meet it: cichlid_sketch's box and boulders, in the pane's own metres, true depth."""

    def __init__(self, screen, pane_width):
        t = dict(S.TANK)
        b = S.box(t)
        assert abs(pane_width - t["w"]) < .02, "the tank's front glass is the pane itself"
        self.screen, self.box = screen, t
        self.floor, self.surface, self.back, self.x = b["floor"], b["surface"], b["back"], (b["left"], b["right"])
        r = S.boulders(S.LAYOUTS[screen], t)
        r[:, 1] += self.floor
        self.rocks = r
        self.perches()

    def sand(self, z):
        return self.floor + S._sand(z, self.box)

    def near(self, P, skip=None):
        """For points (E, 3): the distance to the nearest stone's skin (metres, first order; negative inside), its outward normal, which stone."""
        c, r = self.rocks[None, :, :3], self.rocks[None, :, 3:]
        d = (P[:, None] - c) / r
        q = np.maximum(np.linalg.norm(d, axis=2), 1e-9)
        g = d / r / q[..., None]
        gn = np.maximum(np.linalg.norm(g, axis=2), 1e-9)
        dist = (q - 1) / gn
        if skip is not None:
            dist[np.arange(len(P)), skip] = np.inf
        k = np.argmin(dist, axis=1)
        i = np.arange(len(P))
        return dist[i, k], g[i, k] / gn[i, k][:, None], k

    def room(self, P):
        """How much clear water is round each point, metres: to stone, sand, glass, walls or surface, whichever is nearest."""
        return np.minimum.reduce([self.near(P)[0], P[:, 1] - self.sand(P[:, 2]), -P[:, 2], P[:, 2] - self.back, P[:, 0] - self.x[0],
                                  self.x[1] - P[:, 0], self.surface - P[:, 1]])

    def way_clear(self, a, b, need=.014):
        s = np.linspace(0, 1, 14)[:, None]
        return bool((self.room(a[None] * (1 - s) + b[None] * s) > need).all())

    def perches(self, per_stone=70):
        """Places on the stones' skins a fish can get its mouth to: point, outward normal, stone. Not under the sand, not inside another stone,
        with a body's room in front."""
        k = np.arange(per_stone) + .5
        phi, th = np.arccos(1 - 2 * k / per_stone), np.pi * (1 + 5 ** .5) * k
        u = np.stack([np.sin(phi) * np.cos(th), np.cos(phi), np.sin(phi) * np.sin(th)], 1)
        pts, nrm, who = [], [], []
        for i, (c, r) in enumerate(zip(self.rocks[:, :3], self.rocks[:, 3:])):
            p = c + r * u
            n = u / r
            n /= np.linalg.norm(n, axis=1)[:, None]
            ok = (n[:, 1] > -.25) & (p[:, 1] > self.sand(p[:, 2]) + .02)
            ok &= self.near(p, skip=np.full(len(p), i))[0] > .006
            ok &= self.room(p + n * .06) > .028
            pts.append(p[ok]); nrm.append(n[ok]); who.append(np.full(ok.sum(), i))
        self.at, self.out, self.stone = np.concatenate(pts), np.concatenate(nrm), np.concatenate(who)


# ------------------------------------------------------------------------------------------------ the urges
# The tanks' stocking, as a scene file will have it: how many a tank and how long each is. The first of the left tank is the one the pictures
# follow; its ground is the front outlier and the face of the heap behind it, so it works both near the glass and further back.
SIZES = (.110, .100, .090, .090, .080, .080, .070, .070)
FIRST = {"south-screen": (-.30, -.20)}


def stock(tanks, seed=0):
    """[(screen, metres, the centre of its ground: x across, z behind the glass)]: grounds spread over each tank's stones, well apart."""
    rng, out = np.random.default_rng([seed, 17]), []
    for t in tanks:
        xz = t.at[:, [0, 2]]
        homes = [np.array(FIRST[t.screen])] if t.screen in FIRST else [xz[rng.integers(len(xz))]]
        while len(homes) < len(SIZES):
            far = np.min([np.hypot(*(xz - h).T) for h in homes], 0)
            homes.append(xz[rng.choice(np.flatnonzero(far > .6 * far.max()))])
        out += [(t.screen, m, (float(h[0]), float(h[1]))) for m, h in zip(SIZES, homes)]
    return out


GROUND = .25                # metres: how far from its ground's centre a fish works (the notes: 0.23 to 0.36)
HANG = (2.0, 6.0)           # seconds a fish hangs in one place (the film: one to more than four)
BITE = (.8, 2.2)            # seconds its mouth stays on one spot (seen in the grazing clip)
BITES = (4, 9)              # bites in a bout (the notes: 3 to 10)
HUNGER, RESTLESS = .05, .03  # how fast the two urges grow, a second
NEXT_BITE = (.15, .55)      # lengths from one bite to the next of a bout: it works along the face, it does not back off (the grazing clip)
SWAY, SWAY_FOR = np.radians(28), (.7, 1.8)      # how far its body swings round its mouth while it bites, and how often it swings another way
ALONG = np.radians(15)      # how loosely a hanging fish lies along the stone's face
NEAR, PATIENCE, TEMPER = 1.8, .4, .07          # a smaller fish within so many lengths, ahead, for so many seconds, is seen off; and how fast the will to grows, a second
WHIM = .05                  # the share of its moves that it darts, for no reason that shows


class Mind:
    """What each fish wants next. Two urges grow by their own clocks: hunger (it grazes a bout when that is strongest) and restlessness (it
    moves to another stone of its ground). Between them it hangs at a place beside a stone and now and then shifts a length or two, at an easy
    swim. A smaller fish that stays close in front of it is seen off, when its temper is up: one short dart at it, and the smaller one darts away.
    No fish knows where the glass is, and nothing here places a body: a want is a place for the reflexes to make for."""

    def __init__(self, world, seed=0):
        self.w = world
        n = world.body.n
        self.rng = np.random.default_rng([seed, 31])
        self.state = ["hang"] * n
        self.until, self.began = np.full(n, np.inf), np.zeros(n)
        self.spot = np.zeros(n, int)                                          # which perch it is at or making for
        self.bites = np.zeros(n, int)
        self.hunger, self.restless = self.rng.uniform(0, .6, n), self.rng.uniform(0, .4, n)
        self.square, self.sway, self.sway_at = np.zeros((n, 3)), np.zeros((n, 2)), np.zeros(n)      # while it bites: the way its nose first pointed, how far its body swings from that, when it swings again
        self.temper, self.close = self.rng.uniform(0, 1, n), np.zeros(n)       # its will to see another off; how long a smaller one has been close
        self.flee_at, self.flee_from = np.full(n, np.inf), np.zeros((n, 3))
        world.reflex.cruise[:] = self.rng.uniform(*CRUISE, n)
        self.log = []                                                         # (time, fish, what)
        self.ground = []
        for f, (screen, metres, home) in enumerate(world.fish):
            t = world.tanks[world.tank_of[f]]
            centre = np.array([home[0], 0.0, home[1]])
            far = np.hypot(*(t.at[:, [0, 2]] - centre[[0, 2]]).T)
            self.ground.append(np.flatnonzero(far < GROUND))
            assert len(self.ground[-1]) > 8, f"fish {f}: no stone within its ground"

    def place(self, f, k, off):
        t = self.w.tanks[self.w.tank_of[f]]
        return t.at[k] + t.out[k] * off * self.w.body.L[f]

    def pick(self, f, lo, hi, top=None, frm=None, seen=False):
        """A perch of its ground between `lo` and `hi` lengths from where it is (or from `frm`), with a clear way there and nobody else's.
        `seen`: only a face that is turned toward the fish (it bites what it is looking at; it does not go round a stone to bite its back)."""
        w, r = self.w, self.rng
        t, L, X = w.tanks[w.tank_of[f]], w.body.L[f], w.swim.X[f]
        frm = X if frm is None else frm
        g = self.ground[f]
        far = np.linalg.norm(t.at[g] - frm, axis=1) / L
        ok = (far > lo) & (far < hi)
        if top is not None:
            ok &= t.out[g, 1] > top
        if seen:
            to = X - t.at[g]
            ok &= (to * t.out[g]).sum(1) > .35 * np.linalg.norm(to, axis=1)
        others = [o for o in range(w.body.n) if o != f and w.tank_of[o] == w.tank_of[f]]
        for o in others:
            ok &= np.linalg.norm(t.at[g] - w.reflex.goal[o], axis=1) > 1.6 * max(L, w.body.L[o])
        cand = g[ok]
        if len(cand):
            # it goes where it is looking, and along the rock rather than up or down it: of the places it could take, the ones ahead of its
            # nose and near its own height come first, loosely (seen in the film: the hops are level and forward)
            to = t.at[cand] - X
            flat = np.maximum(np.linalg.norm(to[:, [0, 2]], axis=1), 1e-6)
            nose = -w.swim.R[f][[0, 2], 2]
            ahead = to[:, [0, 2]] @ nose / flat / max(np.linalg.norm(nose), 1e-6)
            steep = np.abs(to[:, 1]) / np.maximum(np.linalg.norm(to, axis=1), 1e-6)
            cand = cand[np.argsort(-(r.uniform(0, 1, len(cand)) + .5 * ahead - 1.0 * steep))]
        for k in cand[:12]:
            to = self.place(f, k, .75)
            if t.room(to[None])[0] > .3 * L and t.way_clear(X, to):
                return int(k)
        return None

    def go(self, f, state, k=None, **kw):
        w = self.w
        self.state[f], self.began[f], self.until[f] = state, w.t, np.inf
        if k is not None:
            self.spot[f] = k
        rf = w.reflex
        rf.gentle[f], rf.press[f], rf.face_yaw[f], rf.face_pitch[f] = kw.get("gentle", True), kw.get("press", 0.0), kw.get("yaw", np.nan), kw.get("pitch", 0.0)
        if "goal" in kw:
            rf.goal[f] = kw["goal"]
        self.log.append((round(w.t, 3), f, state))

    def think(self, dt):
        w, r, rf = self.w, self.rng, self.w.reflex
        self.hunger = np.minimum(self.hunger + HUNGER * dt, 1.5)
        self.restless = np.minimum(self.restless + RESTLESS * dt, 1.5)
        self.temper = np.minimum(self.temper + TEMPER * dt, 1.5)
        self.quarrels(dt)
        for f in range(w.body.n):
            s, since = self.state[f], w.t - self.began[f]
            L, t = w.body.L[f], w.tanks[w.tank_of[f]]
            there = rf.away[f] < (1.0 if s == "hang" else .7) and rf.speed[f] < 1.0 and rf.gait[f] == 0
            if s == "hang":
                if self.until[f] == np.inf and (there or since > 12.0):
                    self.until[f] = w.t + r.uniform(*HANG)
                    # it hangs where it comes to rest, near the place: it does not creep to a point, and it does not creep back to where it
                    # was when it began to stop (take F: it did). One that could not get there gives the place up
                    rest = w.swim.X[f] + .5 * rf.vel[f]
                    if t.room(rest[None])[0] > .3 * L:
                        rf.goal[f] = rest
                    elif t.room(w.swim.X[f][None])[0] > .3 * L or not there:
                        rf.goal[f] = w.swim.X[f]
                    self.along(f)
                if w.t >= self.until[f]:
                    self.next(f)
            elif s == "dart":                                                 # seeing off, giving way, or a whim: one short burst, and it stops where that leaves it
                if (rf.gait[f] == 0 and rf.since[f] > .05 and since > .25 and rf.rest[f] > 0) or since > 1.2:
                    self.go(f, "hang", goal=w.swim.X[f] + .15 * rf.vel[f])
            elif s == "approach":                                             # to a hanging place a little off the spot it means to bite, at its easy swim
                if there or since > 6.0:
                    self.go(f, "tip", gentle=True)
                    self.aim(f)
            elif s == "tip":                                                  # tipping its nose at the spot and closing on it, from wherever it is
                nose = self.aim(f)
                # the bite begins when its mouth is on the stone and it is facing the spot. A cheek that brushes the stone is not a bite
                if w.touch[f] > 0 and -w.swim.R[f][:, 2] @ nose > np.cos(np.radians(28)) and w.hold(f):
                    self.go(f, "bite", gentle=True, press=1.0, yaw=rf.face_yaw[f], pitch=rf.face_pitch[f],
                            goal=w.anchor[f] - nose * PIVOT * L)
                    self.until[f] = w.t + r.uniform(*BITE)
                    self.square[f], self.sway[f], self.sway_at[f] = nose, 0.0, w.t + r.uniform(.2, .8)
                elif since > 3.0:                                             # it could not get its mouth there: it gives this spot up
                    self.hunger[f] = min(self.hunger[f], .45)
                    self.go(f, "hang", pitch=self.tilt(), goal=w.swim.X[f].copy())
            elif s == "bite":
                if w.t >= self.sway_at[f]:                                    # its mouth stays and its body swings round it (the grazing clip)
                    self.sway[f], self.sway_at[f] = r.uniform(-SWAY, SWAY, 2), w.t + r.uniform(*SWAY_FOR)
                y0, p0 = np.arctan2(self.square[f, 0], -self.square[f, 2]), np.arcsin(np.clip(self.square[f, 1], -1, 1))
                rf.face_yaw[f], rf.face_pitch[f] = y0 + self.sway[f, 0], np.clip(p0 + .6 * self.sway[f, 1], -TIP, TIP)
                cp = np.cos(rf.face_pitch[f])
                rf.goal[f] = w.anchor[f] - np.array([np.sin(rf.face_yaw[f]) * cp, np.sin(rf.face_pitch[f]), -np.cos(rf.face_yaw[f]) * cp]) * PIVOT * L
                if w.t >= self.until[f] or not w.grip[f]:
                    w.grip[f] = False
                    self.bites[f] -= 1
                    # the next bite of the bout is a little along the same face: it lets go, swings its head there and bites again
                    k = self.pick(f, *NEXT_BITE, top=-.05, frm=t.at[self.spot[f]], seen=True) if self.bites[f] > 0 else None
                    if k is None:
                        self.hunger[f] = 0.0
                        self.go(f, "hang", goal=self.place(f, self.spot[f], .8), gentle=True)
                    else:
                        self.go(f, "tip", k, gentle=True)
                        self.aim(f)

    def aim(self, f):
        """It looks at the spot it means to bite: the place it makes for is the one that puts its mouth there, along its own line of sight."""
        w, rf = self.w, self.w.reflex
        t, L = w.tanks[w.tank_of[f]], w.body.L[f]
        nose = t.at[self.spot[f]] - w.swim.X[f]
        nose /= max(np.linalg.norm(nose), 1e-6)
        if nose[1] < -np.sin(TIP):                                            # no steeper than TIP: it comes at the spot from further out instead
            h = nose[[0, 2]]
            if np.linalg.norm(h) < .05:
                h = -w.swim.R[f][[0, 2], 2]
            h = h / max(np.linalg.norm(h), 1e-6) * np.cos(TIP)
            nose = np.array([h[0], -np.sin(TIP), h[1]])
        rf.goal[f] = t.at[self.spot[f]] - nose * (PIVOT * L - .22 * L)                   # a little into the stone, so that it closes on it and does not stop short
        rf.face_yaw[f], rf.face_pitch[f] = np.arctan2(nose[0], -nose[2]), np.arcsin(nose[1])
        return nose

    def along(self, f):
        """A fish that hangs beside a stone lies along its face, loosely: the way round that is nearer to how it lies now. Over the top of
        a stone, or out in open water, it stays as it is."""
        w, rf = self.w, self.w.reflex
        t, L = w.tanks[w.tank_of[f]], w.body.L[f]
        dist, nrm, _ = t.near(w.swim.X[f][None])
        rf.gentle[f] = True                                                   # it has arrived: whatever turning is left, it rows
        if dist[0] > 1.5 * L or abs(nrm[0, 1]) > .8:
            return
        h = np.cross(nrm[0], [0.0, 1.0, 0.0])
        yaw = np.arctan2(h[0], -h[2])
        now = yaw_pitch_roll(w.swim.R[f][None])[0][0]
        if abs(wrap(yaw - now)) > np.pi / 2:
            yaw += np.pi
        rf.face_yaw[f] = wrap(yaw + self.rng.normal(0, ALONG))

    def stand(self, f, k):
        """Where it hangs before it bites spot k: six tenths of a length off the stone, on the side it comes from, but no further than 45
        degrees from straight out of the face (so it meets the stone at 45 to 90 degrees to its face: seen), wherever there is room. Coming
        from its own side, it arrives with the spot ahead of its nose and need not whirl round to face it (take F: it did)."""
        t, L, r = self.w.tanks[self.w.tank_of[f]], self.w.body.L[f], self.rng
        n = t.out[k]
        m = self.w.swim.X[f] - t.at[k]
        m /= max(np.linalg.norm(m), 1e-6)
        c = float(m @ n)
        if c < np.cos(np.radians(45)):
            side = m - c * n
            if np.linalg.norm(side) < 1e-3:
                side = np.cross(n, [0.0, 1.0, 0.0])
            side /= max(np.linalg.norm(side), 1e-6)
            m = n * np.cos(np.radians(45)) + side * np.sin(np.radians(45))
        if m[1] > np.sin(TIP - .1):                                           # a spot on top of a stone: it stands off to one side of it, not over it
            h = m[[0, 2]]
            if np.linalg.norm(h) < .05:
                a = r.uniform(0, 2 * np.pi)
                h = np.array([np.cos(a), np.sin(a)])
            h = h / np.linalg.norm(h) * np.cos(TIP - .1)
            m = np.array([h[0], np.sin(TIP - .1), h[1]])
        p = t.at[k] + m * .62 * L
        return p if t.room(p[None])[0] > .3 * L else self.place(f, k, .7)

    def next(self, f):
        """A hang is over: what now."""
        r = self.rng
        if self.hunger[f] + r.normal(0, .15) > .6:
            k = self.pick(f, .5, 3.0, top=-.05, seen=True)
            if k is not None:
                self.bites[f] = r.integers(BITES[0], BITES[1] + 1)
                return self.go(f, "approach", k, goal=self.stand(f, k))
        if self.restless[f] + r.normal(0, .15) > .55:
            k = self.pick(f, 3.0, 9.0)
            if k is not None:
                self.restless[f] = 0.0
                return self.go(f, "hang", k, goal=self.place(f, k, r.uniform(.6, 1.0)), pitch=self.tilt())
        k = self.pick(f, 1.0, 3.0) if r.uniform() < .6 else None
        if k is None:
            return self.go(f, "hang", pitch=self.tilt())                      # stays where it is
        if r.uniform() < WHIM:
            return self.go(f, "dart", k, goal=self.place(f, k, .9), gentle=False)
        self.go(f, "hang", k, goal=self.place(f, k, r.uniform(.6, 1.0)), pitch=self.tilt())

    def quarrels(self, dt):
        """A smaller fish close in front of a bigger one, for longer than it will bear, is seen off when its temper is up: a short dart at it. The
        smaller one darts away an eighth of a second later, to the clear water furthest from the other."""
        w, rf = self.w, self.w.reflex
        X, L = w.swim.X, w.body.L
        for f in range(w.body.n):
            if w.t >= self.flee_at[f]:
                self.flee_at[f] = np.inf
                self.flee(f)
            who = np.flatnonzero((w.tank_of == w.tank_of[f]) & (L < L[f] - 1e-6))
            if not len(who) or self.state[f] not in ("hang", "bite", "tip"):
                self.close[f] = 0.0
                continue
            to = X[who] - X[f]
            far = np.linalg.norm(to, axis=1)
            seen = (far < NEAR * L[f]) & (to @ -w.swim.R[f][:, 2] > -.2 * far)
            if not seen.any():
                self.close[f] = 0.0
                continue
            self.close[f] += dt
            if self.close[f] < PATIENCE or self.temper[f] < 1.0:
                continue
            o = int(who[np.argmin(np.where(seen, far, np.inf))])
            self.close[f], self.temper[f] = 0.0, 0.0
            w.grip[f] = w.grip[o] = False
            at = X[o] + (X[o] - X[f]) / max(np.linalg.norm(X[o] - X[f]), 1e-6) * .3 * L[f]
            self.go(f, "dart", goal=at, gentle=False)
            self.flee_at[o], self.flee_from[o] = w.t + .12, X[f]

    def flee(self, f):
        w, r = self.w, self.rng
        t, L, X = w.tanks[w.tank_of[f]], w.body.L[f], w.swim.X[f]
        away = X - self.flee_from[f]
        away /= max(np.linalg.norm(away), 1e-6)
        best, to = -9.0, X + away * L
        for _ in range(14):
            u = away + .8 * r.normal(0, 1, 3) * (1, .5, 1)
            p = X + u / max(np.linalg.norm(u), 1e-6) * r.uniform(1.6, 3.0) * L
            good = min(t.room(p[None])[0] / L, .6) + .4 * float(u @ away) / max(np.linalg.norm(u), 1e-6) + (.5 if t.way_clear(X, p) else 0)
            if good > best:
                best, to = good, p
        w.grip[f] = False
        self.go(f, "dart", goal=to, gentle=False)

    def tilt(self):
        """How it holds itself while it hangs: level, or nose down by 20 to 45 degrees (seen in the film)."""
        return 0.0 if self.rng.uniform() < .8 else -np.radians(self.rng.uniform(15, 35))


# ------------------------------------------------------------------------------------------------ the world
class World:
    """Both tanks' fish as one set of bodies. `step()`: the urges choose places, the reflexes move tail and fins, the stones, sand, glass and
    surface press back on whatever piece touches them, and the water does the rest."""

    DT = 1 / 240
    WALL = 80.0                 # how stiff a stone is to a fish: radians a second
    GRIP = 30.0                 # how stiff its jaws' hold on the stone is: radians a second, on its whole mass
    GRIP_MOST = 3.0             # the most the hold bears, in the fish's own weight; and it tears off when stretched past GRIP_FAR
    GRIP_FAR = .012

    def __init__(self, seed=0, fish=None, pane_width=1.65, screens=("south-screen", "north-screen")):
        self.t = 0.0
        screens = list(screens)                                               # south (the left TV) first
        self.tanks = [Tank(s, pane_width) for s in screens]
        self.fish = stock(self.tanks, seed) if fish is None else list(fish)
        self.tank_of = np.array([screens.index(f[0]) for f in self.fish])
        n = len(self.fish)
        self.body = b = Body([f[1] for f in self.fish])
        rng = np.random.default_rng([seed, 5])
        self.reflex = Reflex(b)
        self.touch = np.zeros(n)
        self.grip, self.anchor = np.zeros(n, bool), np.zeros((n, 3))          # its jaws hold the stone, and where
        X, R = np.zeros((n, 3)), np.zeros((n, 3, 3))
        # each starts hanging at a place of its own ground
        starts = []
        for f, (screen, metres, home) in enumerate(self.fish):
            t = self.tanks[self.tank_of[f]]
            far = np.hypot(*(t.at[:, [0, 2]] - np.array(home)).T)
            g = np.flatnonzero((far < GROUND) & (t.room(t.at + t.out * .7 * metres) > .3 * metres))
            k = int(rng.choice(g))
            starts.append(k)
            X[f] = t.at[k] + t.out[k] * .7 * metres
            R[f] = facing(rng.uniform(-np.pi, np.pi))
        self.swim = W.Swim(b.p, X, R, sink=np.zeros(n), righting=b.mass * W.G * METACENTRE * b.L)
        b.spine.amp[:] = 0.0
        b.spine.phase[:] = rng.uniform(0, 1, n)
        b.psi[:] = rng.uniform(0, 1, n)[:, None]
        b.spine.shape()
        b.fins()
        self.reflex.goal[:] = X
        o = b.p.owner
        station = np.zeros(len(o), bool)
        station.reshape(n, PER)[:, :NS] = True
        self.station = station
        top, low, wide, dorsal, anal = outline(STA)
        self.half, self.tall = np.zeros(len(o)), np.zeros(len(o))             # a piece's reach sideways, and up and down
        self.half.reshape(n, PER)[:, :NS] = np.maximum(wide[None] / 2, .012) * b.L[:, None]
        self.tall.reshape(n, PER)[:, :NS] = np.maximum((top + low)[None] / 2, .012) * np.where(STA <= TAIL_FROM, 1.0, .5)[None] * b.L[:, None]
        self.middle = np.arange(n) * PER + int(np.argmin(np.abs(STA - PIVOT)))
        share = np.repeat(b.mass, PER) / 6
        self.stiff, self.damp, self.rub = share * self.WALL ** 2, 2 * share * self.WALL, .12
        self.head = np.zeros(len(o), bool)
        self.head.reshape(n, PER)[:, :3] = True
        self.mind = Mind(self, seed)
        self.mind.spot[:] = starts

    def snout(self, f):
        return self.swim.X[f] + self.swim.R[f] @ self.body.p.r[f * PER]

    def hold(self, f):
        """Fish f shuts its jaws. If its snout is on a stone they hold it there: a bite is a grip, and while it lasts the body hangs from the
        mouth (it is the stone that then answers the pull of the fins). Gives back whether they hold."""
        t = self.tanks[self.tank_of[f]]
        s = self.snout(f)
        dist, nrm, _ = t.near(s[None])
        if dist[0] > .015 * self.body.L[f] / .11 + .004:
            return False
        self.grip[f], self.anchor[f] = True, s - nrm[0] * (dist[0] - .0015)
        return True

    def walls(self):
        sw, p = self.swim, self.body.p
        o = p.owner
        rr = np.einsum("eij,ej->ei", sw.R[o], p.r)
        at = sw.X[o] + rr
        v = sw.xi[o, :3] + np.cross(sw.xi[o, 3:], rr)
        push = np.zeros_like(at)
        self.touch[:] = 0.0
        if self.grip.any():                                                   # the jaws' hold: a spring on the snout, which gives way
            f = np.flatnonzero(self.grip)
            i0, m = f * PER, self.body.mass[f][:, None]
            gap = self.anchor[f] - at[i0]
            far = np.linalg.norm(gap, axis=1)
            pull = m * self.GRIP ** 2 * gap - 1.4 * m * self.GRIP * v[i0]
            most = self.GRIP_MOST * m[:, 0] * W.G
            size = np.maximum(np.linalg.norm(pull, axis=1), 1e-12)
            push[i0] += pull * np.minimum(1.0, most / size)[:, None]
            self.grip[f[far > self.GRIP_FAR]] = False
        for k, t in enumerate(self.tanks):
            idx = np.flatnonzero(self.station & (self.tank_of[o] == k))
            P, h, hv, V = at[idx], self.half[idx], self.tall[idx], v[idx]
            dist, nrm, _ = t.near(P)
            e = np.eye(3)
            meets = [((h + hv) / 2 - dist, nrm), (hv - (P[:, 1] - t.sand(P[:, 2])), e[1]), (h + P[:, 2], -e[2]), (h - (P[:, 2] - t.back), e[2]),
                     (h - (P[:, 0] - t.x[0]), e[0]), (h - (t.x[1] - P[:, 0]), -e[0]), (hv - (t.surface - P[:, 1]), -e[1])]
            for j, (deep, nr) in enumerate(meets):
                on = deep > 0
                if not on.any():
                    continue
                nr = np.broadcast_to(nr, P.shape)
                vn = (V * nr).sum(1)
                f = np.where(on, np.maximum(self.stiff[idx] * deep - self.damp[idx] * vn, 0.0), 0.0)
                slide = V - vn[:, None] * nr
                push[idx] += f[:, None] * nr - (self.rub * np.clip(deep / .002, 0, 1))[:, None] * slide
                if j == 0:
                    np.maximum.at(self.touch, o[idx], np.where(self.head[idx], f, 0.0))
            # two fish do not pass through each other: a soft push between any two that are nearer than their bodies allow
            who = np.flatnonzero(self.tank_of == k)
            gap = sw.X[who][:, None] - sw.X[who][None]
            far = np.linalg.norm(gap, axis=2) + np.eye(len(who))
            L = self.body.L[who]
            near = .2 * (L[:, None] + L[None]) - far
            f = np.where(near > 0, near, 0.0) * (self.body.mass[who][:, None] * 20.0 ** 2)
            push[self.middle[who]] += (f[..., None] * gap / far[..., None]).sum(1)
        return push

    def step(self):
        self.mind.think(self.DT)
        self.reflex.act(self.swim, self.DT)
        self.swim.step(self.DT, push=self.walls())
        self.t += self.DT

    def frame(self):
        """What the drawing needs of this moment."""
        b, sw, sp = self.body, self.swim, self.body.spine
        return {"X": sw.X.copy(), "R": sw.R.copy(), "phase": sp.phase.copy(), "amp": sp.amp.copy(), "bend": sp.bend.copy(), "arch": sp.arch.copy(),
                "root": b.root.copy(), "e": b.e.copy(), "face": b.face.copy(), "gait": self.reflex.gait.copy(), "goal": self.reflex.goal.copy(),
                "state": np.array([("hang", "approach", "tip", "bite", "dart").index(s) for s in self.mind.state]), "touch": self.touch.copy(),
                "speed": self.reflex.speed.copy(), "grip": self.grip.copy(), "down": self.reflex.down.copy(),
                "wants": np.stack([self.reflex.face_yaw, self.reflex.face_pitch], 1)}


def take(path, seconds=30.0, seed=0, fps=30):
    """Step the world and keep what the drawing needs, `fps` times a second."""
    import json
    import time
    w = World(seed)
    every = int(round(1 / (fps * w.DT)))
    frames, t0 = [], time.time()
    for i in range(int(seconds / w.DT)):
        if i % every == 0:
            frames.append(w.frame())
        w.step()
    out = {k: np.stack([f[k] for f in frames]) for k in frames[0]}
    np.savez_compressed(path, fps=fps, seed=seed, metres=w.body.L, tank_of=w.tank_of, screens=np.array([t.screen for t in w.tanks]),
                        log=json.dumps(w.mind.log), **out)
    print(f"{seconds:.0f} s of {w.body.n} fish in {time.time() - t0:.0f} s ({(time.time() - t0) / (seconds / w.DT) * 1000:.1f} ms a step): {path}")
    report(path)


def report(path):
    """What the fish of a take did, in the film's terms."""
    import json
    d = np.load(path, allow_pickle=False)
    fps, L, X, gait, state = float(d["fps"]), d["metres"], d["X"], d["gait"], d["state"]
    n = len(L)
    for f in range(n):
        sp = d["speed"][:, f]
        still = sp < .35                                                      # lengths a second: it hangs
        darts = np.flatnonzero((gait[1:, f] == 1) & (gait[:-1, f] != 1)) + 1
        hops = []
        for a in darts:
            e = a
            while e < len(sp) - 1 and (gait[e, f] != 0 or sp[e] > .5):
                e += 1
            hops.append((np.linalg.norm(X[e, f] - X[a, f]) / L[f], (e - a) / fps, sp[a:e + 1].max()))
        hops = np.array(hops).reshape(-1, 3)
        _, pitch, roll = yaw_pitch_roll(d["R"][:, f])
        glass = -X[:, f, 2]
        line = f"fish {f} ({L[f] * 100:.0f} cm, {str(d['screens'][d['tank_of'][f]])}): still {still.mean():.0%} of the time; {len(hops)} darts"
        if len(hops):
            line += f", {np.median(hops[:, 0]):.1f} lengths (most {hops[:, 0].max():.1f}) in {np.median(hops[:, 1]):.2f} s, top {np.median(hops[:, 2]):.1f} L/s"
        line += (f"; biting {np.mean(state[:, f] == 3):.0%}; nose down past 30 deg {np.mean(pitch < -np.radians(30)):.0%}; roll past 25 deg {np.mean(np.abs(roll) > np.radians(25)):.0%}; "
                 f"from the glass {glass.min() * 100:.0f} to {glass.max() * 100:.0f} cm; x {X[:, f, 0].min():+.2f} to {X[:, f, 0].max():+.2f}")
        print(line)
    log = json.loads(str(d["log"]))
    print("wants:", " ".join(f"{t:.1f}:{f}{s[0]}" for t, f, s in log[:80]))


# ------------------------------------------------------------------------------------------------ checks
def alone(metres=.11, n=1):
    """Fish by themselves in open water, apart: (body, swim)."""
    b = Body(np.full(n, metres))
    X = np.zeros((n, 3))
    X[:, 0] = np.arange(n) * 1.0
    sw = W.Swim(b.p, X, np.tile(np.eye(3), (n, 1, 1)), sink=np.zeros(n), righting=b.mass * W.G * METACENTRE * b.L)
    b.spine.amp[:] = 0.0
    return b, sw


def check():
    """Open water, one fish, no reflex: each motor by itself, and what the water answers. Speeds in lengths a second."""
    dt, deg = 1 / 240, np.degrees
    hang, fold, brake = (np.tile(POSE[k], (1, 2, 1)) for k in ("hang", "fold", "brake"))
    zero = np.zeros((1, 2, 2))

    def run(seconds, tail, fins, pose, note):
        b, sw = alone()
        sp, out = b.spine, []
        for i in range(int(seconds / dt)):
            t = i * dt
            amp, hz, bend, arch, lean = tail(t)
            sp.amp += np.clip(amp - sp.amp, -14 * dt, 14 * dt)
            sp.bend += np.clip(bend - sp.bend, -14 * dt, 14 * dt)
            sp.arch += np.clip(arch - sp.arch, -5 * dt, 5 * dt)
            sp.lean[:] = lean
            sp.beat(hz, dt)
            b.row(dt, fins(t), pose(t))
            b.fins()
            sw.step(dt)
            y, p, r = yaw_pitch_roll(sw.R)
            out.append((t, *sw.X[0], -(sw.R[0, :, 2] @ sw.xi[0, :3]), deg(y[0]), deg(p[0]), deg(r[0])))
        o = np.array(out)
        print(f"{note}")
        for t in np.arange(0, seconds + 1e-6, max(seconds / 4, .1)):
            k = min(int(t / dt), len(o) - 1)
            print(f"   t {o[k, 0]:.2f} s: x {o[k, 1] / .11:+.2f} y {o[k, 2] / .11:+.2f} z {o[k, 3] / .11:+.2f} lengths, forward {o[k, 4] / .11:+.2f} L/s, "
                  f"yaw {o[k, 5]:+.0f} pitch {o[k, 6]:+.0f} roll {o[k, 7]:+.0f}")
        return o

    still = lambda t: (0.0, 0.0, 0.0, 0.0, 0.0)
    run(1.0, lambda t: (1.0 if t < 3 / 9 else 0.0, 9.0, 0.0, 0.0, 0.0), lambda t: zero, lambda t: fold, "three tail beats at 9 a second, fins laid back, then a glide")
    run(1.0, lambda t: (1.0 if t < 2 / 9 else 0.0, 9.0, 0.0, 0.0, 0.0), lambda t: zero, lambda t: fold if t < .35 else brake, "two beats, a glide, fins out as brakes from 0.35 s")
    run(1.2, still, lambda t: np.tile([1.0, 0.0], (1, 2, 1)), lambda t: hang, "both fins rowing forward, tail still")
    run(1.2, still, lambda t: np.tile([0.0, 1.0], (1, 2, 1)), lambda t: hang, "both fins rowing up")
    run(1.2, still, lambda t: (np.array([0, 0, 0, 0, -.2, 0]) @ G.T).reshape(1, 2, 2), lambda t: hang, "fins asked for a turn to the right only")
    run(1.2, still, lambda t: (np.array([0, 0, 0, 0, 0, .25]) @ G.T).reshape(1, 2, 2), lambda t: hang, "fins asked for a roll only, right side up")
    run(1.2, still, lambda t: (np.array([0, 0, -2.0, 0, 0, 0]) @ G.T).reshape(1, 2, 2), lambda t: hang, "fins asked for a push forward only")
    b, sw = alone()
    print(f"mass {b.mass[0] * 1000:.1f} g; a fin's own water {b.p.mn[b.fi][0, 0] * 1000:.2f} g; pieces a fish {PER}")
    print("what the paddles give (rows: right, up, tail, about right, about up, about tail; columns: left forward, left up, right forward, right up):")
    print(np.round(B, 3))


def check_reflex(every=.25):
    """Open water, one fish with its reflexes: hold a place, swim three lengths at its ease, to a place abeam and behind, dart, tip nose down."""
    dt, deg = 1 / 240, np.degrees
    b, sw = alone()
    rf = Reflex(b)
    rf.gentle[:] = True
    L = b.L[0]
    # where the place is, in lengths to its right, above it and ahead of it as it is then; or which way to face
    plan = [(0.0, "hold", dict(at=(0, 0, 0))), (2.0, "swim three lengths ahead", dict(at=(0, 0, 3))), (7.0, "swim to a place two lengths off, abeam", dict(at=(2, .3, 0))),
            (12.0, "swim to a place two and a half lengths off, behind", dict(at=(.4, 0, -2.5))), (17.0, "up a slope", dict(at=(0, 1.2, 1.8))),
            (21.0, "dart a length and a half", dict(at=(.4, -.4, 1.4), dart=True)), (23.0, "tip 60 degrees nose down, same place", dict(at=(0, 0, 0), pitch=-np.radians(60))),
            (26.0, "level again, half a length back", dict(at=(0, 0, -.5)))]
    k = 0
    for i in range(int(29 / dt)):
        t = i * dt
        if k < len(plan) and t >= plan[k][0]:
            what = plan[k][2]
            r, u, a = what["at"]
            y = yaw_pitch_roll(sw.R)[0][0]
            rf.goal[0] = sw.X[0] + L * (r * np.array([np.cos(y), 0, np.sin(y)]) + u * np.array([0, 1.0, 0]) + a * np.array([np.sin(y), 0, -np.cos(y)]))
            rf.face_pitch[0], rf.face_yaw[0], rf.gentle[0] = what.get("pitch", 0.0), np.nan, not what.get("dart", False)
            print(f"--- {plan[k][0]:.0f} s: {plan[k][1]}")
            k += 1
        rf.act(sw, dt)
        sw.step(dt)
        if i % int((every if not 21 <= t < 22 else .05) / dt) == 0:
            y, p, r = yaw_pitch_roll(sw.R)
            print(f"   t {t:5.2f} gait {rf.gait[0]} away {rf.away[0]:.2f} L, speed {np.linalg.norm(sw.xi[0, :3]) / L:.2f} L/s, yaw {deg(y[0]):+4.0f} pitch {deg(p[0]):+4.0f} roll {deg(r[0]):+4.0f}, "
                  f"tail {b.spine.amp[0]:.2f} at {rf.hz[0]:.1f}/s bend {b.spine.bend[0]:+.1f}, fins {np.linalg.norm(b.u[0], axis=1).round(2)}")


def check_tip(sweep=((1.2, .6, 5.5), (2.0, .6, 5.5), (2.0, .8, 5.5), (2.0, .8, 4.0))):
    """Open water, one fish: the hovering fish's pitch and its turns, for several strengths of the pitch motor (PULL, DRIVE, DRIVE_HZ).
    It holds a place and is asked to tip 50 degrees nose down, then level again. Then, with the first strengths: asked to face 45 and 85
    degrees round by rowing (gentle), and 85 by a flick."""
    dt, deg, g = 1 / 240, np.degrees, globals()
    keep = PULL, DRIVE, DRIVE_HZ

    def run(seconds, ask, note):
        b, sw = alone()
        rf = Reflex(b)
        L, out, k = b.L[0], [], 0
        rf.face_yaw[0] = 0.0
        for i in range(int(seconds / dt)):
            t = i * dt
            while k < len(ask) and t >= ask[k][0]:
                rf.face_yaw[0], rf.face_pitch[0], rf.gentle[0] = ask[k][1], ask[k][2], ask[k][3]
                k += 1
            rf.act(sw, dt)
            sw.step(dt)
            y, p, r = yaw_pitch_roll(sw.R)
            out.append((deg(y[0]), deg(p[0]), deg(r[0]), *(sw.X[0] / L), b.spine.amp[0], rf.gait[0]))
        o = np.array(out)
        at = lambda t: o[min(int(t / dt), len(o) - 1)]
        print(f"{note}: " + "; ".join(f"{t:.2f} s yaw {at(t)[0]:+.0f} pitch {at(t)[1]:+.0f}" for t in (.25, .5, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0) if t <= seconds)
              + f" | worst roll {np.abs(o[:, 2]).max():.0f}, drifted {np.linalg.norm(o[-1, 3:6]):.2f} L (most {np.linalg.norm(o[:, 3:6], axis=1).max():.2f}), "
              f"tail swing mean {o[:, 6].mean():.2f}, steps in a flick {int((o[:, 7] == 1).sum())}")

    try:
        for pull, drive, hz in sweep:
            g["PULL"], g["DRIVE"], g["DRIVE_HZ"] = pull, drive, hz
            run(5.0, [(0.0, 0.0, -np.radians(50), True), (3.0, 0.0, 0.0, True)], f"pull {pull} drive {drive} at {hz}/s, tip 50 down for 3 s then level")
    finally:
        g["PULL"], g["DRIVE"], g["DRIVE_HZ"] = keep


def check_turn(sweep=((.8, 6, 4.0, .13, 1.0, 20), (.8, 6, 4.0, .08, 1.0, 20), (.8, 6, 3.0, .13, 1.0, 12), (1.0, 6, 5.0, .13, 1.0, 15), (.8, 5, 4.0, .18, 1.0, 12), (.8, 6, 4.0, .13, .5, 20))):
    """Open water, one fish on the spot, asked to face another way: 45, 85 and 150 degrees round, and 60 round with 45 nose down."""
    dt, deg, g = 1 / 240, np.degrees, globals()
    names = ("TURN", "TURN_HZ", "TURN_BEND", "TURN_LEAD", "TURN_PULL", "TURN_FULL")
    keep = [g[k] for k in names]
    try:
        for row in sweep:
            print(dict(zip(names, row)))
            g.update(zip(names, (*row[:5], np.radians(row[5]))))
            for yaw, tip in ((45, 0), (85, 0), (150, 0), (60, -45)):
                b, sw = alone()
                rf = Reflex(b)
                rf.face_yaw[0], rf.face_pitch[0], rf.gentle[0] = np.radians(yaw), np.radians(tip), True
                out = []
                for i in range(int(3 / dt)):
                    rf.act(sw, dt)
                    sw.step(dt)
                    y, p, r = yaw_pitch_roll(sw.R)
                    out.append((deg(y[0]), deg(p[0]), deg(r[0]), *(sw.X[0] / b.L[0])))
                o = np.array(out)
                o[:, 0] = np.degrees(np.unwrap(np.radians(o[:, 0])))
                near = np.flatnonzero(np.abs(o[:, 0] - yaw) < 12)
                print(f"   {yaw} round, {tip} up: within 12 degrees after {near[0] * dt if len(near) else 9:.2f} s, most {o[:, 0].max():.0f}, at 3 s {o[-1, 0]:.0f}; pitch at 1 s {o[int(1 / dt), 1]:.0f}, "
                      f"at 3 s {o[-1, 1]:.0f}; worst roll {np.abs(o[:, 2]).max():.0f}; drifted at most {np.linalg.norm(o[:, 3:], axis=1).max():.2f} L, at 3 s {np.linalg.norm(o[-1, 3:]):.2f}")
    finally:
        g.update(zip(names, keep))


def chatter(seconds=20.0):
    """The plan's measure ("a reflex must not chatter"): one fish holding a place in open water for a steady 20 s. For each control (the
    tail's swing, bend, arch and lean; what each paddle rows for) and for the body's turning rates, the share of steps in which its
    step-to-step change reverses sign. Over 10 to 20% is chatter."""
    dt = 1 / 240
    b, sw = alone()
    rf = Reflex(b)
    sp, log = b.spine, []
    for i in range(int((seconds + 2) / dt)):
        rf.act(sw, dt)
        sw.step(dt)
        log.append((sp.amp[0], sp.bend[0], sp.arch[0], sp.lean[0], *b.u[0].ravel(), *sw.xi[0, 3:6]))
    d = np.diff(np.array(log)[int(2 / dt):], axis=0)
    rev = ((np.sign(d[1:]) != np.sign(d[:-1])) & (d[1:] != 0) & (d[:-1] != 0)).mean(0)
    names = ("tail swing", "bend", "arch", "lean", "left fin forward", "left fin up", "right fin forward", "right fin up", "turning: nose up", "to the left", "roll")
    print("share of steps in which the change reverses: " + ", ".join(f"{k} {v:.0%}" for k, v in zip(names, rev)))
    print("worst:", f"{rev.max():.0%}", "(chatter is 10 to 20% and over; a paddle's own stroke is 4.5 a second: 4% of steps)")
    return rev


def budget(path):
    """Where the fish of a take spend their time, beside the film's: how often they look still, how many tail bursts, and whether a bite is
    a bite (nose down on the stone, held)."""
    d = np.load(path, allow_pickle=False)
    fps, L, X, R, g, st = float(d["fps"]), d["metres"], d["X"], d["R"], d["gait"], d["state"]
    T, n = X.shape[:2]
    yaw, pit, rol = (np.stack(q, 1) for q in zip(*(yaw_pitch_roll(R[:, f]) for f in range(n))))
    yr = np.abs(wrap(np.diff(yaw, axis=0))) * fps
    yr = np.vstack([yr, yr[-1:]])
    v = np.linalg.norm(np.diff(X, axis=0), axis=2) * fps / L
    v = np.vstack([v, v[-1:]])
    still = (v < .35) & (yr < np.radians(40))
    names = ("hang", "approach", "tip", "bite", "dart")
    print(f"{T / fps:.0f} s, {n} fish. Looks still (under 0.35 lengths a second and 40 degrees a second of turning): {still.mean():.0%} of the time (the film: about 70%)")
    print("   by what it is doing: " + ", ".join(f"{names[k]} {np.mean(st == k):.0%} of the time, still {still[st == k].mean() if (st == k).any() else 0:.0%}" for k in range(5)))
    starts = (g[1:] == 1) & (g[:-1] != 1)
    print(f"   tail bursts a fish a minute: {starts.sum() / n / (T / fps) * 60:.1f}; in a burst or glide {np.mean(g != 0):.0%} of the time; "
          f"turning faster than 200 degrees a second {np.mean(yr > np.radians(200)):.1%}")
    hops = []
    for f in range(n):
        for a in np.flatnonzero(starts[:, f]) + 1:
            e = a
            while e < T - 1 and g[e, f] != 0:
                e += 1
            z = e
            while z < T - 1 and v[z, f] > .5:
                z += 1
            hops.append((np.linalg.norm(X[e, f] - X[a, f]) / L[f], (e - a) / fps, (z - a) / fps, v[a:e + 1, f].max(), np.degrees(np.abs(rol[a:e + 1, f]).max())))
    h = np.array(hops).reshape(-1, 5)
    far = h[h[:, 0] > .8]
    if len(far):
        print(f"   hops of more than 0.8 lengths: {len(far)}; median {np.median(far[:, 0]):.1f} lengths, the burst and glide {np.median(far[:, 1]):.2f} s, "
              f"until it is slow again {np.median(far[:, 2]):.2f} s, top {np.median(far[:, 3]):.1f} lengths a second, roll {np.median(far[:, 4]):.0f} (the film: 1 to 2 lengths in 0.3 to 0.7 s)")
    print(f"   flicks on the spot (under 0.8 lengths): {len(h) - len(far)}")
    bites = []
    grip = d["grip"] if "grip" in d.files else np.zeros_like(st, bool)
    for f in range(n):
        b = (st[:, f] == 3).astype(int)
        for a in np.flatnonzero(np.diff(b) == 1) + 1:
            e = a
            while e < T - 1 and st[e, f] == 3:
                e += 1
            bites.append((np.degrees(pit[a:e, f].mean()), (e - a) / fps, grip[a:e, f].mean(), np.degrees(pit[a:e, f].min())))
    tips = sum(int(((st[1:, f] == 2) & (st[:-1, f] != 2)).sum()) for f in range(n))
    if bites:
        b = np.array(bites)
        print(f"   bites: {len(b)} of {tips} tries ({len(b) / n / (T / fps) * 60:.1f} a fish a minute); held {np.median(b[:, 1]):.2f} s; jaws on the stone {b[:, 2].mean():.0%} of a bite; "
              f"nose down on average {-np.median(b[:, 0]):.0f} degrees; steeper than 30: {np.mean(b[:, 0] < -30):.0%}, steeper than 65 at any moment: {np.mean(b[:, 3] < -65):.0%}")
    else:
        print(f"   bites: none of {tips} tries")
    hs = (st == 0) & still
    if hs.any():
        print(f"   hanging and still: side on to the glass (within 45 degrees) {np.mean(np.abs(np.sin(yaw[hs])) > .7):.0%}; level within 15 degrees {np.mean(np.abs(pit[hs]) < np.radians(15)):.0%}; "
              f"roll past 25 degrees at any time {np.mean(np.abs(rol) > np.radians(25)):.1%}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] not in ("check", "reflex", "take", "report", "tip", "turn", "chatter", "budget"):
        raise SystemExit(__doc__)
    if a[0] == "check":
        check()
    elif a[0] == "reflex":
        check_reflex()
    elif a[0] == "tip":
        check_tip()
    elif a[0] == "turn":
        check_turn()
    elif a[0] == "chatter":
        chatter()
    elif a[0] == "budget":
        budget(a[1])
    elif a[0] == "take":
        take(a[1], float(a[2]) if len(a) > 2 else 30.0, int(a[3]) if len(a) > 3 else 0)
    else:
        report(a[1])
