"""The deep sea's one thing that matters, moving: an anglerfish (a football-fish, Himantolophus, 42 cm and its tail fan) that hangs in still water and is moved
and turned only by its own small fans, as a grey clip through both real TVs. Run 2 of the aquarium day (aquarium/handover/deep-sea.md;
this stage's note: aquarium/handover/wip/deep-sea/motion.md).

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.deep_sea_motion check                      # what the body does when asked: numbers, no picture; then `chatter`
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.deep_sea_motion chatter                    # do its reflexes chatter: the plan's measure
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.deep_sea_motion scout [seeds] [seconds]     # step worlds without drawing; print the 20 s worth filming
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.deep_sea_motion film SEED START [seconds] [width]   # the clip, both TVs side by side, and its record
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.deep_sea_motion sheets NAME                 # the judging sheets: the film's frames above ours
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.deep_sea_motion first [seeds] [seconds]     # scout, then three small stills of the best stretch
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.deep_sea_motion clip SEED START NAME        # the record, the sheets, then the clip, in one job
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.deep_sea_motion round NAME seeds [seconds]  # scout, then the record and sheets of the best stretch
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.deep_sea_motion final NAME seeds [seconds]  # scout, the sheets, then the clip
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.deep_sea_motion judge SEED START NAME       # the record and the sheets, no clip: a round of looking
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.deep_sea_motion card NAME                   # a filmed clip and its sheets into the review card's folder
Everything it writes goes to <workspace>/assets/deep-sea/motion/ (never the repo).

What kind of thing it is (both MBARI films at ten frames a second): a dark round bag that hardly moves, pushed slowly along by its rear, which
never stops: a limp wave, one beat in 1 to 2 s, runs out along the tapering stalk, the back fan and the tail fan. It hangs or slides at any
attitude, mostly head down, and turns as a whole at 8 to 15 degrees a second. The side fins flutter and row at about the same pace.

How it moves here: on the shared physics, aquarium/service/world/swim.py (imported, never copied). Nothing sets where it is or how fast it goes.
The fish is cut into PER pieces, rewritten each step from the shape it makes:
- the body: eight stations (its mass, the water it carries, cross-flow and form drag); the ball is stiff, the rear carries the wave (`line`);
- the tail fan: two plates on the same wave, the outer one with a sharp trailing edge. A curve added to the wave steers;
- the back fan and the belly fan: plates on the stalk, whose rays come after it;
- the two side fins ("small ears"): paddles that row: broadside and open on the stroke, feathered and closed on the return, in whatever plane the
  push is wanted (forward, back, up, down);
- the rod and its lure: a thin rod that tips forward in a flick.
It is a few thousandths of a newton lighter than the water (gelatinous; GUESS), so it drifts up slowly when it rests, and its weight sits a
little toward the snout and belly from its lift, so it comes slowly head down when it does nothing. That offset is a couple through `push`
(swim.py has one righting stiffness toward upright for pitch and roll alike: see the note's tool faults).

`Reflex`: what the fins do to get what the fish wants (an effort, a turn, a tilt). `Habits`: a few urges with their own clocks that choose among
the reflexes (scull on or hang, turn, tilt, keep near its own depth, flick the lure, open a fan), and two reactions: water too near the glass
ahead, and a solid thing or another fish close to its skin. No urge knows where a TV is. The sphere's gear (the sketch's GEAR) and the glass are
springy walls on whatever piece reaches them; two fish that touch press each other apart.

The picture: the view's grey layout (deep_sea_sketch: the lamps, the haze, the rim, the gear) as the background; the fish lit by the same lamps;
specks riding the same slow current that carries the fish; the fans drawn as skins the water shows through. Drawn with scene_film's rasteriser and finish; the light is this file's (scene_film's
own is a sunlit tank's: one lamp from above through a moving surface).
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np
from numba import njit

from aquarium.service import panes as PN
from aquarium.service.world import deep_sea_angler as AN
from aquarium.service.world import swim as W
from aquarium.tools import deep_sea_sketch as SK
from aquarium.tools import scene_film as F

SCREENS = ("south-screen", "north-screen")          # the left TV, the right TV
FPS, SUB = 30, 1                                    # pictures a second; steps of the water for each (the fins are slow: a thirtieth is fine)

# ------------------------------------------------------------------------------------------------------------------ the body
# Metres. Body axes: x right, y up, z toward the tail; the origin is where its lift acts. Outline read off the photographs
# (<workspace>/assets/deep-sea/references/photos_hero.jpg, 1 to 8) and the film: a ball with a big head, a short stalk and a fan.
LEN, Z0 = .42, -.18                                  # snout to the end of the tail stalk; the tail fan adds .17
S_AT = np.array([0, .0343, .1029, .24, .386, .531, .66, .80, 1.0])
TOP = np.array([.012, .062, .110, .140, .144, .114, .070, .038, .022])       # above the axis
BOT = np.array([.050, .106, .136, .152, .148, .112, .066, .036, .022])       # below it
HALF = np.array([.022, .068, .090, .100, .098, .075, .045, .024, .011])      # half the width
STA = np.array([-.155, -.105, -.05, .005, .06, .115, .165, .215])            # the body's stations
BEAT, SWING = (.48, .22), (.58, .42)                 # beats a second: at rest, and more at full effort; the wave's angle (radians), the same
BEND0, ZJ, TIP, WAVE, LATE = AN.BEND0, AN.ZJ, AN.TIP, AN.WAVE, AN.LATE          # the wave: where it starts, the stalk's end, past the fan's tips, its length; beats that
                                                     # a ray's tip comes after its root for each metre it stands off the body. The running world's own numbers (24 Dec)

AXIAL = .40                   # the water a short fat body carries along itself, as a share of its own mass (an ellipsoid of these axes: about .4)
ROUND = .50                   # a ball carries less water sideways than a long body of the same section would
CROSS = 1.0                   # cross-flow drag of the body
FORM = .60                    # form drag along itself on the frontal area: a rough ball with an open mouth and spines (GUESS)
PLATE = 1.2                   # a fan broadside to its motion
EDGE = .20                    # the tail fan's trailing-edge pull, as a share of the theory's: its rays are limp and curl
THICK = .004                  # a fan's own thickness, for its mass

TAIL_L = .175                                        # the tail fan's rays
TAIL_H = (.050, .105)                                # the fan's mean height, closed and open
TAIL_G = (np.radians(9), np.radians(27))             # its rays' spread, closed and open
DORSAL = dict(z=(.050, .185), rays=19, long=.125, area=(.0035, .0110), closed=(20, 30), open=(100, 42), side=1.0)
ANAL = dict(z=(.095, .190), rays=13, long=.090, area=(.0020, .0060), closed=(20, 28), open=(100, 44), side=-1.0)
PECT_AT = np.array([.074, -.020, .052])              # the right one's root; the left one mirrored
PECT_OUT = np.array([.80, .10, .60]) / np.linalg.norm([.80, .10, .60])       # at rest it sticks out and back
PECT_L, PECT_AREA, PECT_G = .118, (.0020, .0060), (np.radians(16), np.radians(44))
ROD_AT, ROD_L, ROD_REST = np.array([0, .084, -.150]), .112, np.radians(-42)  # the rod's root, just above the mouth; its angle from straight up toward the snout: it lies back up the brow (the film)
LURE = .009
GAPE = .038                   # half the mouth's opening, lip to lip

HEAVY = -.012                 # newtons: weight less lift. A little lighter than the water: it drifts up slowly when it rests (GUESS)
TRIM = np.array([0, -.000006, -.000016])             # metres: where its weight acts, from where its lift acts: toward the snout, and a little toward the belly
                                                     # (both films' fish are head down); small enough that its side fins can hold another tilt
PER = len(STA) + 7                                   # pieces a fish: body, tail fan (inner, outer), back fan, belly fan, two side fins, rod
I_TAIL, I_DORSAL, I_ANAL, I_PECT, I_ROD = len(STA), len(STA) + 2, len(STA) + 3, len(STA) + 4, len(STA) + 6


def prof(a, z):
    return np.interp((np.asarray(z) - Z0) / LEN, S_AT, a)


def _unit(a):
    return a / np.maximum(np.sqrt((a * a).sum(-1, keepdims=True)), 1e-12)


def _cross(a, b):
    return np.stack([a[..., 1] * b[..., 2] - a[..., 2] * b[..., 1], a[..., 2] * b[..., 0] - a[..., 0] * b[..., 2], a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]], -1)


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def sweep(q, share):
    """A fin's sweep over one beat: from -1 out to +1 in `share` of the beat, and back in the rest. (position, 1 on the way out and -1 back)."""
    out = q < share
    x = np.where(out, -np.cos(np.pi * q / share), np.cos(np.pi * (q - share) / (1 - share)))
    return x, np.where(out, 1.0, -1.0)


_GRID, _RISE, _CURVE = AN.GRID, AN.RISE_, AN.CURVE_


def line(amp, bias, q):
    """The rear's middle line now: its angle along the grid (radians, to the right), and where it is. A wave that starts at the ball and runs
    out to the fan's tips, `amp` radians strong at beat `q` (0..1), on a curve of `bias` radians. The line's length is kept."""
    beta = amp * _RISE * np.sin(2 * np.pi * (q - (_GRID - BEND0) / WAVE)) + bias * _CURVE
    step = _GRID[1] - _GRID[0]
    sn, cs = np.sin(beta), np.cos(beta)
    return beta, np.concatenate([[0], np.cumsum((sn[1:] + sn[:-1]) / 2)]) * step, BEND0 + np.concatenate([[0], np.cumsum((cs[1:] + cs[:-1]) / 2)]) * step


def bend(P, how):
    """Body points with the rear on the middle line `how` (from `line`); and the line's angle at each."""
    P = np.asarray(P, float)
    beta_g, cx, cz = how
    z = P[..., 2]
    zc = np.clip(z, BEND0, TIP)
    beta, mx, mz = np.interp(zc, _GRID, beta_g), np.interp(zc, _GRID, cx), np.interp(zc, _GRID, cz)
    past = z - zc
    rear = z > BEND0
    x = np.where(rear, mx + P[..., 0] * np.cos(beta) + past * np.sin(beta), P[..., 0])
    zz = np.where(rear, mz - P[..., 0] * np.sin(beta) + past * np.cos(beta), z)
    return np.stack([x, P[..., 1], zz], -1), np.where(rear, beta, 0.0)


# ------------------------------------------------------------------------------------------------------------------ the grey shape

def _ball(r, nu=8, nv=5):
    v, u = np.meshgrid(np.linspace(0, np.pi, nv), np.linspace(0, 2 * np.pi, nu, endpoint=False), indexing="ij")
    P = r * np.stack([np.sin(v) * np.cos(u), np.cos(v), np.sin(v) * np.sin(u)], -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(nv - 1), np.arange(nu), indexing="ij")
    a, b, c, d = i * nu + j, i * nu + (j + 1) % nu, (i + 1) * nu + j, (i + 1) * nu + (j + 1) % nu
    return P, np.concatenate([np.stack([a, b, d], -1), np.stack([a, d, c], -1)]).reshape(-1, 3)


ALONG = (0.0, .26, .50, .75, 1.0)                    # the points along a ray, root to tip: enough for it to curl


def _fan_faces(k, first):
    """A fan of k rays, each a chain of points (ALONG); then the membrane's k - 1 edge points between the tips (shorter: the scallops)."""
    f, m = [], len(ALONG)
    for i in range(k - 1):
        for r in range(m - 2):
            a, b, c, d = first + r * k + i, first + r * k + i + 1, first + (r + 1) * k + i, first + (r + 1) * k + i + 1
            f += [[a, c, d], [a, d, b]]
        m0, t0, e = first + (m - 2) * k + i, first + (m - 1) * k + i, first + m * k + i
        f += [[m0, t0, e], [m0, e, m0 + 1], [m0 + 1, e, t0 + 1]]
    return f


def _fan(roots, dirs, lens, normal, bend, wrist=0.0):
    """The fan's points. Its rays are soft: they curl over by `bend` radians toward `normal` by their tips, the last rays most.
    `wrist` 0..1: how far the rays run side by side before they splay (a side fin stands on a short arm)."""
    k = len(roots)
    bend = bend * np.linspace(.7, 1.3, k)
    rows, at = [roots], roots
    for a, b in zip(ALONG[:-1], ALONG[1:]):
        mid = (a + b) / 2
        w = wrist * max(1 - mid / .6, 0)
        way = _unit(dirs * (1 - w) + dirs.mean(0) * w)
        way = _unit(way * np.cos(bend * mid * 1.3)[:, None] + normal * np.sin(bend * mid * 1.3)[:, None])
        at = at + way * ((b - a) * lens)[:, None]
        rows.append(at)
    edge = (rows[-1][:-1] + rows[-1][1:]) / 2 * .72 + (rows[-2][:-1] + rows[-2][1:]) / 2 * .28
    return np.concatenate(rows + [edge])


class Shape:
    """The grey fish: its points at rest, its faces, and what each point is (how bright, lit from both sides or not, glowing or not)."""

    NU, NV = 60, 60
    K_TAIL, K_PECT = 19, 17

    def __init__(self):
        nu, nv = self.NU, self.NV
        z = Z0 + LEN * (1 - np.cos(np.linspace(0, np.pi, nv))) / 2                    # rings closer at the ends
        top, bot, half = prof(TOP, z), prof(BOT, z), prof(HALF, z)
        u = np.linspace(0, 2 * np.pi, nu, endpoint=False)
        ring = np.stack([half[:, None] * np.cos(u), ((top - bot) / 2)[:, None] + ((top + bot) / 2)[:, None] * np.sin(u), np.broadcast_to(z[:, None], (nv, nu))], -1)
        body = np.concatenate([ring.reshape(-1, 3), [[0, (top[0] - bot[0]) / 2, z[0] - .006], [0, 0, z[-1] + .002]]])
        i, j = np.meshgrid(np.arange(nv - 1), np.arange(nu), indexing="ij")
        a, b, c, d = i * nu + j, i * nu + (j + 1) % nu, (i + 1) * nu + j, (i + 1) * nu + (j + 1) % nu
        faces = np.concatenate([np.stack([a, b, d], -1), np.stack([a, d, c], -1)]).reshape(-1, 3).tolist()      # wound so that the skin faces outward
        n0 = nv * nu
        faces += [[n0, (j + 1) % nu, j] for j in range(nu)] + [[n0 + 1, (nv - 1) * nu + j, (nv - 1) * nu + (j + 1) % nu] for j in range(nu)]
        grey = np.full(len(body), .078)                                                # a dark skin: in the lamps a little brighter than the water, out of them darker
        # the mouth: a wide dark gape running down and back from the top of the snout, the lower jaw jutting under it (both films: the jaw and
        # its teeth are what the eye goes to, and they say which way the fish faces)
        line = lambda zz: .046 - 1.10 * (zz + .176)
        cleft = (np.abs(body[:, 1] - line(body[:, 2])) < GAPE) & (body[:, 2] < -.066)
        inside = np.stack([0 * body[:, 0], (prof(TOP, body[:, 2]) - prof(BOT, body[:, 2])) / 2, body[:, 2] + .03], 1)
        body[cleft] += (inside[cleft] - body[cleft]) * .36                              # a real gape: the skin is drawn in along it
        grey[cleft] = .004
        # a living skin is not an egg: low lumps all over, two bony ridges from the snout back over the eyes, a small dull eye under each
        rng = np.random.default_rng(12)
        still = np.clip((.06 - body[:, 2]) / .06, 0, 1) * ~cleft
        out = body * [1 / .11 ** 2, 1 / .14 ** 2, 0] + [0, 0, 1] * ((body[:, 2:3] + .04) / .16 ** 2)
        out = _unit(out)
        lump = sum(np.sin(body @ rng.normal(0, 42, 3) + rng.uniform(0, 6.3)) for _ in range(7)) / 7
        ridge = np.exp(-((np.abs(body[:, 0]) - .038 - .15 * (body[:, 2] + .15)) / .013) ** 2) * (body[:, 1] > .03) * smooth((-.01 - body[:, 2]) / .06)
        socket = np.exp(-(((np.abs(body[:, 0]) - .072) / .018) ** 2 + ((body[:, 1] - .070) / .018) ** 2 + ((body[:, 2] + .100) / .022) ** 2))
        body += out * (.007 * lump * still + .012 * ridge * still - .010 * socket)[:, None]
        grey *= 1 + .35 * lump * still + .30 * ridge * still - .5 * socket
        eye = np.hypot(np.abs(body[:, 0]) - .070, np.hypot(body[:, 1] - .066, body[:, 2] + .100)) < .011
        grey[eye] = .11
        # the teeth: thin pale spikes standing on both lips, leaning in, the middle ones longest
        zs = np.linspace(Z0 + .001, -.068, 300)
        tp, bt, hf = prof(TOP, zs), prof(BOT, zs), prof(HALF, zs)
        across = _unit(np.array([0.0, 1.0, 1.10]))                                     # straight across the gape, from the lower lip to the upper
        teeth, skin_n = [], len(body)

        def lip(u, sign):
            y = (tp - bt) / 2 + (tp + bt) / 2 * np.sin(u)
            f = y - line(zs) - sign * GAPE
            k = np.nonzero(f[:-1] * f[1:] < 0)[0]
            if not len(k):
                return None
            a = f[k[0]] / (f[k[0]] - f[k[0] + 1])
            zz = zs[k[0]] + a * (zs[k[0] + 1] - zs[k[0]])
            return np.array([np.interp(zz, zs, hf) * np.cos(u), np.interp(zz, zs, y), zz])
        for sign, count, long in ((1.0, 11, .026), (-1.0, 9, .032)):
            for u in np.radians(np.linspace(22, 158, count)):
                at, a, b = lip(u, sign), lip(u - .05, sign), lip(u + .05, sign)
                if at is None or a is None or b is None:
                    continue
                along = _unit(b - a)
                size = long * (.45 + .55 * np.sin(u) ** 2)
                inward = _unit(np.array([0.0, (np.interp(at[2], zs, tp) - np.interp(at[2], zs, bt)) / 2, at[2] + .05]) - at)
                tip = at - sign * across * size + inward * (.30 * size)
                faces.append([len(body) + len(teeth), len(body) + len(teeth) + 1, len(body) + len(teeth) + 2])
                teeth += [at - along * .0035, at + along * .0035, tip]
        body = np.concatenate([body, np.array(teeth).reshape(-1, 3)])
        grey = np.concatenate([grey, np.full(len(teeth), .34)])
        # its tubercles: low bony cones scattered over the ball and the stalk (a football-fish has them; the dreamer's outline is notched by them)
        cones, shade_ = [], []
        ring_ = body[:nv * nu].reshape(nv, nu, 3)
        for _ in range(70):
            a_, b_ = rng.integers(16, nv - 8), rng.integers(0, nu)
            c0 = ring_[a_, b_]
            if abs(c0[1] - line(c0[2])) < .06 and c0[2] < -.05:
                continue
            axis = _unit(np.cross(ring_[a_ + 1, b_] - ring_[a_ - 1, b_], ring_[a_, (b_ + 1) % nu] - ring_[a_, b_ - 1]))
            axis = axis if axis @ (c0 - [0, 0, c0[2]]) > 0 else -axis
            size = rng.uniform(.5, 1.3)
            e1 = _unit(np.cross(axis, [.3, .2, .9]))
            e2 = np.cross(axis, e1)
            base = len(body) + len(cones)
            cones += [c0 + size * .0075 * (np.cos(w_) * e1 + np.sin(w_) * e2) - axis * .002 for w_ in np.arange(5) * 2 * np.pi / 5] + [c0 + axis * size * .009]
            shade_ += [.078] * 5 + [.15]
            faces += [[base + m, base + (m + 1) % 5, base + 5] for m in range(5)]
        body = np.concatenate([body, np.array(cones)])
        grey = np.concatenate([grey, np.array(shade_)])
        self.body = body
        parts = [grey]
        self.first = {}
        n = len(body)
        for name, k in (("tail", self.K_TAIL), ("dorsal", DORSAL["rays"]), ("anal", ANAL["rays"]), ("right", self.K_PECT), ("left", self.K_PECT)):
            self.first[name] = n
            faces += _fan_faces(k, n)
            ray = np.arange(k) % 2 == 0                                                # every other line is a ray, pale; between them the skin, dark
            parts.append(np.concatenate([np.where(ray, .15 + .09 * a, .045 + .015 * a) for a in ALONG] + [np.full(k - 1, .09)]))
            n += (len(ALONG) + 1) * k - 1
        self.first["rod"] = n                                                          # a thin four-sided rod
        faces += [[n + a, n + (a + 1) % 4, n + 4 + (a + 1) % 4] for a in range(4)] + [[n + a, n + 4 + (a + 1) % 4, n + 4 + a] for a in range(4)]
        parts.append(np.full(8, .16))                                                  # a pale stalk, as the film's: it is seen, so the lure does not hang in open water
        n += 8
        self.ball, bf = _ball(LURE)
        self.first["lure"] = n
        faces += (bf + n).tolist()
        parts.append(np.full(len(self.ball), 1.0))
        n += len(self.ball)
        self.faces = np.array(faces, np.int64)
        self.grey = np.concatenate(parts)
        self.thin = np.zeros(n, bool)
        self.thin[len(body):self.first["lure"]] = True                                 # the fans and the rod: lit from both sides
        self.thin[skin_n:skin_n + len(teeth)] = True                                             # and the teeth
        self.glow = np.zeros(n)
        self.glow[self.first["lure"]:] = 1.0
        self.n = n
        fan = (self.faces >= len(body)).all(1) & (self.faces < self.first["rod"]).all(1)
        self.solid = ~fan                                                              # the faces that hide what is behind them: a fan is a skin between rays, and the water shows through it


SHAPE = Shape()


# ------------------------------------------------------------------------------------------------------------------ the fish in pieces

class Angler:
    """`n` anglerfish in pieces[at]. The reflexes write what the fins are doing (below); `shape(dt)` moves the fins on and rewrites the pieces;
    `points(i)` is the same shape as the grey fish that is drawn, in the body's own axes."""

    def __init__(self, pieces: W.Pieces, at: slice, n=1, rng=None):
        self.p, self.at, self.n = pieces, at, n
        rng = rng or np.random.default_rng(0)
        z2 = np.zeros((n, 2))
        # what the fins are doing: set by the reflexes
        self.effort, self.curve = np.zeros(n), np.zeros(n)                              # how hard the tail sculls, 0..1; the curve that steers, radians to the right
        self.own_hz = np.exp(rng.normal(0, .10, n))                                     # each fish's own pace
        self.fan_want = np.full((n, 3), .5)                                             # tail, back, belly: how open, 0..1
        self.pect_push = z2.copy(), z2.copy()                                           # each side fin's wanted push on the body: forward, up (0..1); [:, 0] left, [:, 1] right
        self.rod_dip = np.zeros(n)                                                      # the flick: 0..1
        # where they are
        self.tail_q, self.amp, self.bias, self.hz = rng.uniform(0, 1, n), np.zeros(n), np.zeros(n), np.full(n, BEAT[0])
        self.fan = np.full((n, 3), .5)
        self.pect_rate = z2.copy()                                                      # how fast each side fin sweeps
        self.pect_q, self.pect_amp, self.pect_plane = rng.uniform(0, 1, (n, 2)), z2.copy(), z2.copy()
        self.pect_phi, self.pect_psi, self.pect_open = z2.copy(), z2.copy(), np.full((n, 2), .5)
        self.rod = np.zeros(n)
        self.wash = np.zeros((n, 3))                                                    # tail, back, belly fan: how far their soft rays are bent over by the water passing them (the world writes it)
        z = STA
        ds = np.gradient(z)
        tall, wide = prof(TOP, z) + prof(BOT, z), 2 * prof(HALF, z)
        body = W.RHO * np.pi / 4 * tall * wide * ds
        k = {f: np.zeros(PER) for f in W.Pieces.FIELDS}
        s = slice(0, len(z))
        k["mu"][s] = body * (1 + AXIAL)
        k["mn"][s] = np.maximum(ROUND * W.RHO * np.pi / 4 * tall ** 2 * ds - AXIAL * body, 0)
        k["mb"][s] = np.maximum(ROUND * W.RHO * np.pi / 4 * wide ** 2 * ds - AXIAL * body, 0)
        k["kn"][s] = .5 * W.RHO * CROSS * tall * ds
        k["kb"][s] = .5 * W.RHO * CROSS * wide * ds
        k["kt"][s] = .5 * W.RHO * FORM * np.pi / 4 * (tall * wide).max() * ds / ds.sum()
        lost = lambda m: np.concatenate([np.maximum(m[:-1] - m[1:], 0), m[-1:]])
        k["sn"][s] = lost(ROUND * W.RHO * np.pi / 4 * tall ** 2)
        k["sb"][s] = lost(ROUND * W.RHO * np.pi / 4 * wide ** 2)
        k["iroll"][s] = body * (tall ** 2 + wide ** 2) / 16
        k["kroll"][s] = .5 * W.RHO * .05 * (tall * wide) ** 2 / 32 * ds                # a round body turning about its length: skin and spines only
        k["mu"][I_ROD], k["kn"][I_ROD], k["kb"][I_ROD] = .012, .5 * W.RHO * 1.1 * .010 * ROD_L, .5 * W.RHO * 1.1 * .010 * ROD_L
        self.mass = float(body.sum())
        self.k = {f: np.tile(v, (n, 1)) for f, v in k.items()}
        self.mid = (prof(TOP, z) - prof(BOT, z)) / 2
        self.pose = {}
        self.shape(0.0)

    # the fans' numbers change as their rays open and close
    def _plate(self, col, area, height, long, edge=0.0, lift=1.6):
        k = self.k
        k["mu"][:, col] = W.RHO * THICK * area
        k["mn"][:, col] = W.RHO * np.pi / 4 * height ** 2 * long * .6
        k["kn"][:, col] = .5 * W.RHO * PLATE * area
        k["kt"][:, col] = .5 * W.RHO * .02 * 2 * area
        k["ln"][:, col] = .5 * W.RHO * lift * area
        k["qn"][:, col] = edge * W.RHO * np.pi / 4 * height ** 2

    def shape(self, dt):
        n = self.n
        # --- the tail: its wave, quicker and wider with effort; it dies down when the fish rests
        on = .50 + .50 * smooth(self.effort / .25)                                      # resting, a slow limp ripple still runs: neither film's fish is ever still
        self.amp += np.clip(on * (SWING[0] + SWING[1] * self.effort) - self.amp, -.30 * dt, .30 * dt)
        self.hz += (self.own_hz * (BEAT[0] + BEAT[1] * self.effort) - self.hz) * min(dt / 1.5, 1.0)
        self.tail_q = (self.tail_q + self.hz * dt) % 1.0
        self.bias += np.clip(self.curve - self.bias, -.25 * dt, .25 * dt)
        self.fan += np.clip(self.fan_want - self.fan, -dt / 1.2, dt / 1.2)              # the film's back fan takes 1.4 s to open
        # --- the side fins: row in the plane the push is wanted in
        for side in (0, 1):
            fwd, up = self.pect_push[0][:, side], self.pect_push[1][:, side]
            amp = .16 + np.clip(np.hypot(fwd, up), 0, 1) * .50                          # they flutter even when nothing is asked of them (both films)
            self.pect_amp[:, side] += np.clip(amp - self.pect_amp[:, side], -1.2 * dt, 1.2 * dt)
            plane = np.arctan2(up, fwd)
            turn = (plane - self.pect_plane[:, side] + np.pi) % (2 * np.pi) - np.pi
            self.pect_plane[:, side] += np.clip(turn, -3.0 * dt, 3.0 * dt) * (amp > .02)
            hz = self.own_hz * (.40 + .45 * self.pect_amp[:, side])                     # about the tail's own pace, each fin on its own
            self.pect_q[:, side] = (self.pect_q[:, side] + hz * dt) % 1.0
        q = self.pect_q
        x, _ = sweep(q, .45)
        self.pect_rate = (self.pect_amp * x - self.pect_phi) / dt if dt else 0 * x
        self.pect_phi = self.pect_amp * x
        feather = smooth((q - .45 + .08) / .16) * (1 - smooth((q - .84) / .16))        # 0 on the stroke, 1 on the way back
        work = smooth((self.pect_amp - .17) / .12)                                       # a flutter pushes nowhere; a row does
        self.pect_psi = np.radians(42) * feather * work                                  # half feathered: it sculls, it does not flip
        self.pect_open += np.clip((1 - .8 * feather) * work + .45 * (1 - work) - self.pect_open, -dt / .12, dt / .12) if dt else 0.0
        # --- the rod
        self.rod = .95 * np.sin(np.pi * self.rod_dip) ** 2
        # --- the pieces
        r, t, nn, b = (np.zeros((n, PER, 3)) for _ in range(4))
        ns = len(STA)
        rest = np.stack([0 * STA, self.mid, STA], 1)
        fans = np.array([[0, 0, ZJ + .30 * TAIL_L], [0, 0, ZJ + .80 * TAIL_L]])
        b[:] = (0, 1, 0)
        for i in range(n):
            how = line(self.amp[i], self.bias[i], self.tail_q[i])
            pts, beta = bend(np.concatenate([rest, fans]), how)
            m = ns + 2
            r[i, :m], t[i, :m], nn[i, :m] = pts, np.stack([np.sin(beta), 0 * beta, np.cos(beta)], 1), np.stack([np.cos(beta), 0 * beta, -np.sin(beta)], 1)
            for col, cfg, o in ((I_DORSAL, DORSAL, self.fan[i, 1]), (I_ANAL, ANAL, self.fan[i, 2])):
                zm, off = np.mean(cfg["z"]), cfg["long"] * (.18 + .30 * o)
                y = cfg["side"] * (float(prof(TOP if cfg["side"] > 0 else BOT, zm)) + off)
                pt, beta = bend(np.array([[0, y, zm + .03]]), line(self.amp[i], self.bias[i], self.tail_q[i] - LATE * off))      # its middle comes after its root
                r[i, col], t[i, col], nn[i, col] = pt[0], (np.sin(beta[0]), 0, np.cos(beta[0])), (np.cos(beta[0]), 0, -np.sin(beta[0]))
        f = self._frames()
        for side in (0, 1):
            col = I_PECT + side
            r[:, col], t[:, col], nn[:, col], b[:, col] = f["pect_at"][:, side], f["pect_t"][:, side], f["pect_n"][:, side], f["pect_e"][:, side]
        r[:, I_ROD], t[:, I_ROD], nn[:, I_ROD] = ROD_AT + .5 * ROD_L * f["rod"], f["rod"], (1, 0, 0)
        b[:, I_ROD] = _cross(t[:, I_ROD], nn[:, I_ROD])
        o = self.fan
        h = TAIL_H[0] + o[:, 0] * (TAIL_H[1] - TAIL_H[0])
        self._plate(I_TAIL, .5 * TAIL_L * h * .8, h * .8, .5 * TAIL_L, lift=0.0)
        self._plate(I_TAIL + 1, .5 * TAIL_L * h * 1.2, h * 1.2, .5 * TAIL_L, EDGE, lift=0.0)
        self.k["sn"][:, I_TAIL + 1] = W.RHO * np.pi / 4 * (h * 1.2) ** 2                # the water its trailing edge leaves behind keeps its sideways momentum
        for j, (col, cfg) in enumerate(((I_DORSAL, DORSAL), (I_ANAL, ANAL))):
            area = cfg["area"][0] + o[:, 1 + j] * (cfg["area"][1] - cfg["area"][0])
            self._plate(col, area, area / .08, .08)
        for side in (0, 1):
            area = PECT_AREA[0] + self.pect_open[:, side] * (PECT_AREA[1] - PECT_AREA[0])
            self._plate(I_PECT + side, area, area / PECT_L, PECT_L, lift=1.2)
        p, at = self.p, self.at
        for name, parts in (("r", r), ("t", t), ("n", nn), ("b", b)):
            getattr(p, name)[at] = parts.reshape(-1, 3)
        for name in W.Pieces.FIELDS:
            getattr(p, name)[at] = self.k[name].ravel()
        self.pose = {"amp": self.amp.copy(), "bias": self.bias.copy(), "q": self.tail_q.copy(), "fan": self.fan.copy(), "phi": self.pect_phi.copy(),
                     "psi": self.pect_psi.copy(), "plane": self.pect_plane.copy(), "open": self.pect_open.copy(), "rod": self.rod.copy(),
                     "prate": np.array(self.pect_rate, float), "wash": self.wash.copy()}

    def _frames(self, pose=None):
        """Where the side fins and the rod are, from the pose: the same sums for the pieces and for the grey fish."""
        q = pose or {"phi": self.pect_phi, "psi": self.pect_psi, "plane": self.pect_plane, "rod": self.rod}
        n = len(np.atleast_1d(q["rod"]))
        zero, out = np.zeros(n), {}
        phi, psi, plane = np.atleast_2d(q["phi"]), np.atleast_2d(q["psi"]), np.atleast_2d(q["plane"])
        at, e_, t_, n_ = (np.zeros((n, 2, 3)) for _ in range(4))
        for side, sign in ((0, -1.0), (1, 1.0)):
            flip = np.array([sign, 1, 1])
            e0 = PECT_OUT * flip
            f1 = _unit(np.array([0, 0, 1.0]) - e0[2] * e0)                              # across the fin, toward the tail
            f2 = _cross(e0, f1)
            f2 = f2 * (-1.0 if f2[1] > 0 else 1.0)                                     # across the fin, downward
            d = np.cos(plane[:, side])[:, None] * f1 + np.sin(plane[:, side])[:, None] * f2       # the way the stroke sweeps: its push on the body is the other way
            c, s = np.cos(phi[:, side])[:, None], np.sin(phi[:, side])[:, None]
            e = c * e0 + s * d                                                          # along the fin
            w = -s * e0 + c * d                                                         # the way it is moving
            g = _cross(e, w)
            cp, sp = np.cos(psi[:, side])[:, None], np.sin(psi[:, side])[:, None]
            e_[:, side], n_[:, side], t_[:, side] = e, cp * w + sp * g, -sp * w + cp * g
            at[:, side] = PECT_AT * flip + e * (.55 * PECT_L)
        out.update(pect_at=at, pect_e=e_, pect_t=t_, pect_n=n_)
        th = ROD_REST + np.atleast_1d(q["rod"])
        out["rod"] = np.stack([zero, np.cos(th), -np.sin(th)], 1)
        return out

    def points(self, i=0, pose=None):
        """The grey fish's points in its own axes, for fish i of `pose` (default: now)."""
        q = pose or self.pose
        one = {k: np.asarray(v)[i:i + 1] for k, v in q.items()}
        f = self._frames(one)
        wash = one["wash"][0]
        amp, bias, beat = float(one["amp"][0]), float(one["bias"][0]), float(one["q"][0])
        S = SHAPE
        how = line(amp, bias, beat)
        parts = [bend(S.body, how)[0]]
        X = np.array([1.0, 0, 0])

        def on(rest, k, late):
            """A fan's points at rest onto the wave: roots with the body, the rest of each ray later the further out it is."""
            rows = np.split(rest, [k * (m + 1) for m in range(len(ALONG))])
            return np.concatenate([bend(p, line(amp, bias, beat - late * share))[0] for p, share in zip(rows, ALONG + (.93,))])
        # the tail fan: along the wave itself, its upper and lower rays a little late
        k = S.K_TAIL
        spread = TAIL_G[0] + float(one["fan"][0, 0]) * (TAIL_G[1] - TAIL_G[0])
        gam = np.linspace(-spread, spread, k)
        roots = np.stack([0 * gam, np.linspace(-.020, .020, k), np.full(k, ZJ - .012)], 1)
        dirs = np.stack([0 * gam, np.sin(gam), np.cos(gam)], 1)
        parts.append(on(_fan(roots, dirs, TAIL_L * (.92 + .10 * np.abs(gam / spread) ** 2), X, float(np.clip(.6 * wash[0], -.4, .4))), k, .05))
        for j, cfg in enumerate((DORSAL, ANAL)):
            k, side, o = cfg["rays"], cfg["side"], float(one["fan"][0, 1 + j])
            z = np.linspace(*cfg["z"], k)
            roots = np.stack([0 * z, side * (prof(TOP if side > 0 else BOT, z) - .006), z], 1)
            alpha = np.radians(np.linspace(*cfg["closed"], k) * (1 - o) + np.linspace(*cfg["open"], k) * o)
            dirs = np.stack([0 * z, side * np.sin(alpha), np.cos(alpha)], 1)
            parts.append(on(_fan(roots, dirs, cfg["long"] * np.linspace(1, .7, k), X, float(np.clip(.6 * wash[1 + j], -.5, .5))), k, LATE * cfg["long"]))
        k = S.K_PECT
        for name, side in (("right", 1), ("left", 0)):
            sign = 1.0 if side else -1.0
            e, t = f["pect_e"][0, side], f["pect_t"][0, side]
            spread = PECT_G[0] + float(one["open"][0, side]) * (PECT_G[1] - PECT_G[0])
            gam = np.linspace(-spread, spread, k)
            roots = PECT_AT * [sign, 1, 1] + t * np.linspace(-.010, .010, k)[:, None]
            dirs = np.cos(gam)[:, None] * e + np.sin(gam)[:, None] * t
            trail = -float(np.clip(.22 * one["prate"][0, side], -.6, .6)) * float(np.cos(one["psi"][0, side]))      # the tips trail the stroke
            parts.append(_fan(roots, dirs, PECT_L * (1 - .16 * (gam / max(spread, 1e-6)) ** 2), f["pect_n"][0, side], trail, wrist=.75))
        rod = f["rod"][0]
        tip = ROD_AT + ROD_L * rod
        a, b = np.array([1.0, 0, 0]), _cross(rod, np.array([1.0, 0, 0]))
        ring = np.array([a, b, -a, -b])
        parts.append(np.concatenate([ROD_AT + .0042 * ring, tip + .0028 * ring]))
        parts.append(S.ball + tip + rod * LURE * .6)
        return np.concatenate(parts)


# ------------------------------------------------------------------------------------------------------------------ reflexes and urges

class Reflex:
    """What the fish does with its fins to get what it wants. In: `go` (0..1: how hard its tail sculls; 0: it hangs), `turn` (radians a second
    about the world's vertical, clockwise seen from above), `tilt` (radians nose up), `back` (0..1: back-paddle with the side fins). It also
    keeps its back from rolling under.

    How each is done with the body:
    - go: the wave along its rear, wider and quicker with effort. Whatever speed comes of it is the water's answer; it never brakes.
    - turn: by whichever fins can turn it about the vertical as it now hangs. Level, that is the tail, by a curve added to its wave. Head down
      (as both films' fish are) the vertical is its own long axis: the side fins row against each other up and down. In between, both, each by
      its share. It acts on the turning it feels, evened out over a beat, so it also stops a turn, lazily: a slow drift round is left alone.
    - tilt: the side fins stand behind its middle: rowed up together they put its nose down, rowed down, up. Weakly: it arrives late, or not.
    - resting, it rows gently against rising or sinking.
    """

    LAZY = np.radians(7.0)        # turning it leaves alone when it wants none: a slow free turn runs on
    SINK = .004                   # m/s of rise or fall it leaves alone

    def __init__(self, body: Angler, rng):
        self.b, self.rng = body, rng
        n = body.n
        self.turn, self.go, self.back = np.zeros(n), np.zeros(n), np.zeros(n)
        self.fidget = np.zeros((n, 2, 2))                                               # each side fin's own small restlessness: forward, up
        self.itch, self.itch2 = np.zeros((n, 2, 2)), np.zeros((n, 2, 2))                # where that restlessness comes from: noise, evened out twice before a fin follows it
        self.yawing, self.way, self.rise = np.zeros(n), np.zeros(n), np.zeros(n)        # what it feels, evened out
        self.up = np.tile([0.0, 1.0, 0.0], (n, 1))
        self.tilt, self.pitch, self.nodding = np.full(n, np.radians(-50.0)), np.zeros(n), np.zeros(n)

    def sense(self, swim: W.Swim, who, dt, flow=None):
        R, xi = swim.R[who], swim.xi[who]
        v = xi[:, :3] - (0 if flow is None else flow)                                    # through the water: what its skin feels
        own = np.einsum("fji,fj->fi", R, xi[:, 3:])                                      # turning about its own axes
        k = min(dt / .4, 1.0)
        self.up = R[:, 1, :]                                                             # the world's up in its own axes: the weight of its ear stones
        self.pitch = np.arcsin(np.clip(-R[:, 1, 2], -1, 1))
        self.nodding += (own[:, 0] - self.nodding) * k                                   # nose up, evened out over 0.4 s
        self.yawing += (-(own * self.up).sum(1) - self.yawing) * min(dt / 1.5, 1.0)     # about the vertical, evened out over a sweep of the tail
        self.way += (-np.einsum("fi,fi->f", v, R[:, :, 2]) - self.way) * k
        self.rise += (v[:, 1] - self.rise) * k

    def act(self, dt):
        b = self.b
        want_turn = self.turn - self.yawing
        idle = np.abs(self.turn) < 1e-4
        want_turn = np.where(idle, np.sign(want_turn) * np.maximum(np.abs(want_turn) - self.LAZY, 0.0), want_turn)       # a soft band, no step at its edge
        by_tail, by_fins = want_turn * self.up[:, 1], want_turn * self.up[:, 2]          # the turn's share about its own up, and about its own length
        b.effort += np.clip(self.go - b.effort, -.35 * dt, .35 * dt)
        b.curve = np.clip(3.0 * by_tail, -.55, .55) * (.25 + .75 * b.effort)
        # the side fins: a push forward and a push up for each, in its own axes
        self.itch += (-self.itch * dt / 2.5) + self.rng.normal(0, 1, self.itch.shape) * .13 * np.sqrt(dt / 2.5 * 2)
        self.itch2 += (self.itch - self.itch2) * min(dt / .45, 1.0)                     # a fin cannot follow noise: what it follows changes smoothly,
        self.fidget += (self.itch2 - self.fidget) * min(dt / .45, 1.0)                  # so its stroke never reverses from one step to the next (no chatter)
        lift = -np.sign(self.rise) * np.clip((np.abs(self.rise) - self.SINK) / .015, 0, 1) * (1 - np.clip(b.effort / .5, 0, 1))      # resting: against rising or sinking (nothing inside the band)
        fwd_all = -self.back
        nod = np.clip(-1.6 * (self.tilt - self.pitch) + 5.0 * self.nodding, -.7, .7)    # the side fins stand behind its middle: up together is nose down
        ux, uy = self.up[:, 0], self.up[:, 1]                                           # past a quarter turn of roll (as much as it is not head down) the righting
        under = np.clip((np.abs(np.arctan2(ux, uy)) - 1.0) / .6, 0, 1) * np.clip(np.hypot(ux, uy) / .5, 0, 1)      # comes first (run 5; the world's _act)
        level = np.clip(1.5 * ux, -.6, .6) * (1 - under) + 1.2 * np.clip(ux / .15, -1, 1) * under      # its right side is riding high: the left fin pushes up, the right one down
        for side, sign in ((0, 1.0), (1, -1.0)):                                        # turning right: the left fin drives forward (or up), the right one backs (or down)
            fwd = fwd_all + sign * np.clip(2.0 * by_tail, -.5, .5) + lift * -self.up[:, 2] + self.fidget[:, side, 0]
            up = lift * self.up[:, 1] + sign * (np.clip(9.0 * by_fins, -1.2, 1.2) * (1 - under) + level) + nod + self.fidget[:, side, 1]
            b.pect_push[0][:, side], b.pect_push[1][:, side] = fwd, up
        b.shape(dt)


HABITS = {                        # seconds unless said. Urges come more often than in nature (allowed: docs/AQUARIUM_NEW_SCENE.md), their sizes are the film's
    "turn_every": 10.0, "turn_rate": (10.0, 24.0), "turn_for": (5.0, 12.0),              # degrees a second
    "effort": (.40, .90), "scull_for": (25.0, 120.0), "hang_for": (6.0, 16.0),          # it sculls on most of the time, with rests (both films' fish never stop; the 2026 study in the research note has hangs of 12 s and more)
    "tilt_every": 25.0, "tilt": (-86.0, -45.0), "climb": (0.0, 40.0), "dive": (-80.0, -35.0), "band": .35,      # degrees nose up: any attitude, mostly head down; more than `band` metres from its own depth it picks one that brings it back
    "flick_every": 8.0, "flick_for": (.23, .56),                                       # the lure (a 2026 study of robot film, in the research note)
    "fan_every": 5.0,                                                                  # each fan picks a new opening
    "berth": .30,                                                                      # metres of clear water it wants between its skin and a solid thing
    "wall": .42,                                                                       # metres of clear water it wants ahead of its snout
}


class Habits:
    """A few urges, each with its own clock, that choose among the reflexes. None knows a TV, a viewer or another fish's turn."""

    def __init__(self, reflex: Reflex, rng, cfg=HABITS):
        self.r, self.rng, self.c = reflex, rng, cfg
        n = reflex.b.n
        self.turn_left, self.go_left, self.flick_left, self.flick_for = np.zeros(n), np.zeros(n), np.zeros(n), np.ones(n)
        self.hang_left = np.where(rng.uniform(0, 1, n) < .2, rng.uniform(*cfg["hang_for"], n), 0.0)
        self.go_left = rng.uniform(*cfg["scull_for"], n) * rng.uniform(0, 1, n)
        self.effort = rng.uniform(*cfg["effort"], n)
        self.home = None                                                                 # its own depth: where it is found

    def step(self, dt, wall_ahead, thing=None, nose=None, depth=None):
        """`wall_ahead` (n,): metres of water between its snout and a wall along the way it points, or inf."""
        r, c, rng, b = self.r, self.c, self.rng, self.r.b
        n = b.n
        fire = lambda every: rng.uniform(0, 1, n) < dt / every
        self.turn_left -= dt
        new = (self.turn_left <= -1.0) & fire(c["turn_every"])                           # at least a second of rest between turns
        r.turn = np.where(self.turn_left <= 0, 0.0, r.turn)
        r.turn = np.where(new, np.radians(rng.uniform(*c["turn_rate"], n)) * rng.choice([-1.0, 1.0], n), r.turn)
        self.turn_left = np.where(new, rng.uniform(*c["turn_for"], n), self.turn_left)
        # scull on, or hang
        self.go_left, self.hang_left = self.go_left - dt, self.hang_left - dt
        rest = (self.go_left <= 0) & (self.hang_left <= 0)
        self.hang_left = np.where(rest, rng.uniform(*c["hang_for"], n), self.hang_left)
        self.go_left = np.where(rest, self.hang_left + rng.uniform(*c["scull_for"], n), self.go_left)
        self.effort = np.where(rest, rng.uniform(*c["effort"], n), self.effort)
        r.go = np.where(self.hang_left > 0, 0.0, self.effort)
        # (below: it is lighter than the water, so resting takes it up again)
        # how it tilts: any way, but one that brings it back when it has left its own depth
        if self.home is None:
            self.home = depth.copy()
            r.tilt = r.pitch.copy()
        off = depth - self.home
        far = np.where(np.abs(off) > c["band"], -np.sign(off), 0.0)                      # +1: it wants up
        wrong = (far * r.tilt < 0) | ((far < 0) & (r.tilt > np.radians(c["dive"][1])))
        new = fire(c["tilt_every"]) | (wrong & fire(3.0))
        pick = np.where(far > 0, rng.uniform(*c["climb"], n), np.where(far < 0, rng.uniform(*c["dive"], n), rng.uniform(*c["tilt"], n)))
        r.tilt = np.where(new, np.radians(pick), r.tilt)
        up_again = (off < -1.5 * c["band"]) & (self.hang_left <= 0) & fire(6.0)          # well under its own depth: it rests more readily, and rises
        self.hang_left = np.where(up_again, rng.uniform(*c["hang_for"], n), self.hang_left)
        self.go_left = np.where(up_again, self.hang_left + rng.uniform(*c["scull_for"], n), self.go_left)
        # a solid thing close by: it swings its snout away from it and sculls off, and does not scull toward it
        if thing is not None:
            gap, way = thing
            lie = np.linalg.norm(way[:, [0, 2]], axis=1)                                 # 0: the thing is straight above or below it
            flat = lambda a: a[:, [0, 2]] / np.maximum(np.linalg.norm(a[:, [0, 2]], axis=1), 1e-6)[:, None]
            n2, w2 = flat(nose), flat(way)
            clear = (n2 * w2).sum(1)                                                     # 1: its snout points straight away
            side = n2[:, 1] * w2[:, 0] - n2[:, 0] * w2[:, 1]                             # > 0: the way out is anticlockwise of its snout, seen from above
            close = (gap < c["berth"]) & (lie > .3)
            swing = close & (clear < .6)
            r.turn = np.where(swing, -np.where(side >= 0, 1.0, -1.0) * np.radians(12), r.turn)
            self.turn_left = np.where(swing, np.maximum(self.turn_left, .5), self.turn_left)
            leave = close & (clear > .2)
            r.go = np.where(close, np.where(leave, np.maximum(r.go, .6), .35), r.go)
        # a wall close ahead: it eases its sculling, backs with its side fins and turns away the way it is already turning
        near = wall_ahead < c["wall"]
        r.go = np.where(near, np.minimum(r.go, .35), r.go)                               # its tail eases, never stops
        r.back = np.where(near, .7, 0.0)
        away = np.where(r.yawing >= 0, 1.0, -1.0) * np.radians(14)
        r.turn = np.where(near & (np.abs(r.turn) < 1e-4), away, r.turn)
        self.turn_left = np.where(near, np.maximum(self.turn_left, .5), self.turn_left)
        # the lure
        new = (self.flick_left <= 0) & fire(c["flick_every"])
        self.flick_for = np.where(new, rng.uniform(*c["flick_for"], n), self.flick_for)
        self.flick_left = np.where(new, self.flick_for, np.maximum(self.flick_left - dt, 0.0))
        b.rod_dip = np.where(self.flick_left > 0, 1 - self.flick_left / self.flick_for, 0.0)
        # the fans
        new = rng.uniform(0, 1, (n, 3)) < dt / c["fan_every"]
        b.fan_want = np.where(new, rng.uniform(.25, 1, (n, 3)), b.fan_want)


# ------------------------------------------------------------------------------------------------------------------ the water and the world

DRIFT = np.array([.011, -.001, .003])                # m/s: the one slow current everything rides (the specks' fall is their own)
EDDY, EDDY_M = .005, 5.0                             # m/s and metres: how much it wanders from place to place
GLASS_Z = -.17                                       # the sea's face of the pane


def current(x, t=0.0):
    """The water's velocity at points (.., 3): one slow drift with wide slow eddies. Each part depends only on the other two coordinates, so
    no water is made or lost."""
    x = np.asarray(x, float)
    k = 2 * np.pi / EDDY_M
    w = .02 * t
    e = np.stack([np.sin(k * x[..., 2] + .7 * k * x[..., 1] + w), .35 * np.sin(k * x[..., 0] + .5 * k * x[..., 2] + 1.3 - w),
                  np.sin(k * x[..., 0] + .6 * k * x[..., 1] + 2.1 + w)], -1)
    return DRIFT + EDDY * e


def turned(rng, n):
    """Where a world that has run for hours finds them: any heading, hanging near the head-down attitude their trim gives, with the spread
    their own fins leave."""
    yaw, pitch, roll = rng.uniform(0, 2 * np.pi, n), np.radians(rng.uniform(-86, -45, n)), np.radians(rng.normal(0, 8, n))
    R = W.rodrigues(np.stack([0 * yaw, yaw, 0 * yaw], 1)) @ W.rodrigues(np.stack([pitch, 0 * yaw, 0 * yaw], 1)) @ W.rodrigues(np.stack([0 * yaw, 0 * yaw, roll], 1))
    return R


def _solids():
    tubes, boxes = [], []
    for g in SK.GEAR:
        if g[0] == "tube":
            tubes.append((g[1], g[2], g[3]))
        elif g[0] == "ball":
            tubes.append((g[1], g[1], g[2]))
        else:
            boxes.append((g[1], g[2]))
    return (np.array([t[0] for t in tubes], float), np.array([t[1] for t in tubes], float), np.array([t[2] for t in tubes], float),
            np.array([b[0] for b in boxes], float).reshape(-1, 3), np.array([b[1] for b in boxes], float).reshape(-1, 3))


SOLIDS = _solids()                                   # the sphere's own gear in the water (the sketch's): tubes and balls, and boxes
WASH = 9.0                                           # radians a fan's soft rays lean for each m/s of water across them
BALL = .15                                           # metres: a fish's body as a ball, for what another fish feels of it and where they touch
REACH = np.array([.08] * 5 + [.03] * 10)              # metres from each piece's middle to its skin, roughly: where a solid thing touches it


def solid(P):
    """For each point: metres of clear water to the nearest solid thing (negative inside it), and the unit way straight out from it."""
    A, B, Rr, C, Hh = SOLIDS
    ab = B - A
    ap = P[:, None] - A[None]
    along = np.clip((ap * ab).sum(2) / np.maximum((ab ** 2).sum(1), 1e-12), 0, 1)
    off = ap - along[..., None] * ab
    d = np.linalg.norm(off, axis=2)
    gap, way = d - Rr, off / np.maximum(d, 1e-9)[..., None]
    if len(C):
        q = P[:, None] - C[None]
        out = q - np.clip(q, -Hh, Hh)
        dd = np.linalg.norm(out, axis=2)
        inside = dd < 1e-9
        up = np.zeros_like(out)
        up[..., 1] = 1.0
        gap = np.concatenate([gap, np.where(inside, -.05, dd)], 1)
        way = np.concatenate([way, np.where(inside[..., None], up, out / np.maximum(dd, 1e-9)[..., None])], 1)
    k, i = gap.argmin(1), np.arange(len(P))
    return gap[i, k], way[i, k]


class Sea:
    """Every anglerfish of the view as one set of bodies in one water. `step(dt)` is one tick."""

    def __init__(self, n=1, seed=0, box=((-3.4, 3.4), (-.3, .7), (-3.6, -.8)), X=None, R=None, habits=True):
        self.rng = rng = np.random.default_rng([seed, 41])
        self.n, self.t = n, 0.0
        self.p = W.Pieces(np.repeat(np.arange(n), PER))
        self.body = Angler(self.p, slice(0, n * PER), n, rng)
        X = np.stack([rng.uniform(*b, n) for b in box], 1) if X is None else np.array(X, float)
        R = turned(rng, n) if R is None else np.array(R, float)
        self.swim = W.Swim(self.p, X, R, sink=np.full(n, HEAVY))
        self.swim.start(current(X))
        self.reflex = Reflex(self.body, rng)
        self.habits = Habits(self.reflex, rng) if habits else None
        self.weight = self.body.mass * W.G
        self.pressed = 0.0
        self.reach = np.tile(REACH, n)

    def _trim(self):
        """The couple of a weight that does not sit where the lift does, as forces on the pieces (they sum to nothing)."""
        sw, p = self.swim, self.p
        push = np.zeros((len(p.owner), 3))
        for i in range(self.n):
            at = slice(i * PER, (i + 1) * PER)
            R = sw.R[i]
            tau = np.cross(R @ TRIM, [0.0, -self.weight, 0.0])
            rho = p.r[at] @ R.T
            rho = rho - rho.mean(0)
            J = (rho ** 2).sum() * np.eye(3) - rho.T @ rho
            push[at] = np.cross(np.linalg.solve(J, tau), rho)
        return push

    def others(self):
        """Each fish's nearest other fish: metres of clear water between their skins (bodies as balls), and the unit way from it."""
        X = self.swim.X
        d = X[:, None] - X[None]
        r = np.linalg.norm(d, axis=2) + np.eye(self.n) * 1e9
        k, i = r.argmin(1), np.arange(self.n)
        return r[i, k] - 2 * BALL, d[i, k] / r[i, k][:, None]

    def wall_ahead(self):
        sw = self.swim
        nose = -sw.R[:, :, 2]
        snout = sw.X + nose * .18
        toward = np.maximum(nose[:, 2], 1e-6)                                            # the glass is the only wall: at GLASS_Z, the water behind it
        return np.where(nose[:, 2] > .05, (GLASS_Z - snout[:, 2]) / toward, np.inf)

    def step(self, dt):
        sw, p = self.swim, self.p
        t = self.t
        water = lambda x: current(x, t)
        self.reflex.sense(sw, np.arange(self.n), dt, water(sw.X))
        if self.habits:
            gap, way = solid(sw.X)                                                      # what its skin feels of a solid thing close by (the lateral line)
            gap2, way2 = self.others()                                                  # and of another fish
            nearer = gap2 < gap - .12
            self.habits.step(dt, self.wall_ahead(), (np.where(nearer, gap2, gap - .12), np.where(nearer[:, None], way2, way)), -sw.R[:, :, 2], sw.X[:, 1])
        self.reflex.act(dt)
        push = self._trim()
        o = p.owner
        at = sw.X[o] + np.einsum("eij,ej->ei", sw.R[o], p.r)
        past = at[:, 2] + .09 - GLASS_Z                                                  # the glass: a springy wall on whatever piece reaches it, never a move
        v = sw.xi[o, 2]
        hit = np.where(past > 0, np.maximum(40.0 * past + 6.0 * v, 0), 0)
        push[:, 2] -= hit
        self.pressed = float(hit.max())
        gap, way = solid(at)                                                             # the gear: the same springy wall, straight out from it
        press = np.where(gap < self.reach, np.maximum(40.0 * (self.reach - gap) - 6.0 * (sw.xi[o, :3] * way).sum(1), 0), 0)
        push += way * press[:, None]
        gap2, way2 = self.others()                                                       # two fish that touch press each other apart, as bodies do
        push += (way2 * (np.maximum(-gap2, 0) * 150.0 / PER)[:, None])[o]
        sw.step(dt, water=water, push=push)
        # the fans' soft rays lean over with the water that passes them, as any soft ray does (the drawn shape only: the plates' push is the pieces')
        b, fish = self.body, np.arange(self.n)
        for j, col in enumerate((I_TAIL + 1, I_DORSAL, I_ANAL)):
            e = fish * PER + col
            arm = np.einsum("fij,fj->fi", sw.R, p.r[e])
            through = sw.xi[:, :3] + np.cross(sw.xi[:, 3:], arm) - water(sw.X + arm)
            across = (through * np.einsum("fij,fj->fi", sw.R, p.n[e])).sum(1)
            b.wash[:, j] += (np.clip(-WASH * across, -.7, .7) - b.wash[:, j]) * min(dt / .6, 1.0)
        self.t += dt

    def record(self):
        return {"X": self.swim.X.copy(), "R": self.swim.R.copy(), **{k: v.copy() for k, v in self.body.pose.items()}}


# ------------------------------------------------------------------------------------------------------------------ the picture

LOSS = np.array([.44, .41, .39])                     # per metre behind the glass: how fast a body fades into the lit water in front of it
FAN_SHOWS = .62                                      # how much of a fan's own skin is seen; the rest is whatever is behind it
SKIN, SAIL = np.array([1.42, .98, .74]), np.array([1.0, 1.0, 1.05])                 # the films' fish: warm brown skin, blue-grey fins
LURE_GLOW = 4.0                                      # the lure's own light, as a multiple of white


def room_panes():
    back, drop = SK.room_eye()
    return PN.panes(scale=1.0, eye_back=back, eye_drop=drop)


def _layout(size, bare=False):
    """Both windows' grey layout at this size, without stand-ins or specks: (back, veil, rim, z_set) each, in linear light; and the exposure."""
    def make():
        panes = SK.panes()
        k = 0.30 * SK.GAIN / np.mean([SK.card(panes[s]) for s in SCREENS])
        out = {"k": np.array(k)}
        for n, s in enumerate(SCREENS):
            r = SK.window(panes[s], size, () if bare else SK.GEAR, (), None, 0, 5 + n)
            code = np.clip(SK.dress(r, k), 0, 255) / 255
            back = np.where(code <= .04045, code / 12.92, ((code + .055) / 1.055) ** 2.4)
            veil = 1 - np.exp(-np.clip(r["veil"] * k, 0, None) * 1.15)
            shape = (size[1], size[0])
            out[s + "__back"], out[s + "__veil"] = back.reshape(*shape, 3), veil.reshape(*shape, 3)
            out[s + "__rim"], out[s + "__z_set"] = (r["kind"] == "rim").reshape(shape), r["z_set"].reshape(shape)
        return out
    return F.kept(f"deep-sea-layout-{SK.LOOK}-{'bare-' if bare else ''}{size[0]}x{size[1]}", make, SK.__file__)


def lit(P, N, grey, thin, glow, k, colour=None):
    """Each point's light toward the eye, linear 0..1 before the haze: the sketch's lamps on a matt grey skin, and the lure's own."""
    arrive = np.zeros(len(P))
    for _, at, aim, half, power in SK.LAMPS:
        lp = np.asarray(at, float)
        to = lp - P
        r = np.linalg.norm(to, axis=1)
        off = np.degrees(np.arccos(np.clip((-to / r[:, None]) @ SK._unit(np.asarray(aim, float) - lp), -1, 1)))
        face = (N * to).sum(1) / r
        face = thin * (.25 + .6 * np.abs(face)) + (1.0 - thin) * np.clip((face + .45) / 1.45, 0, 1) ** 1.3       # a fan passes light; the skin is soft and full of water: light goes round it, no hard shadow
        arrive += power * np.exp(-0.693 * (off / half) ** 2) / np.maximum(r * r, .02) * face * np.exp(-(SK.ABSORB[1] + SK.SCATTER) * r)
    if colour is not None:                                                             # its own colours, not one brown for all of it
        v = 1 - np.exp(-np.clip(colour * (arrive / np.pi * k)[:, None], 0, None) * 1.15)
        return np.where((glow > 0)[:, None], LURE_GLOW, v)
    v = 1 - np.exp(-np.clip(grey * arrive / np.pi * k, 0, None) * 1.15)
    v = np.where(glow > 0, LURE_GLOW, v)                                                # far brighter than white: it is still a dot when the body has gone into the haze
    return v[:, None] * np.where((glow > 0)[:, None], 1.0, np.where(thin[:, None], SAIL, SKIN))


@njit(cache=True, fastmath=True)
def _flat(out, first, ids, bary, faces, C):
    """Colour every point that shows this thing from its corners' light."""
    h, w = ids.shape
    for y in range(h):
        for x in range(w):
            i = ids[y, x] - first
            if i < 0 or i >= len(faces):
                continue
            a, b, d = faces[i]
            u, v = bary[y, x]
            q = 1 - u - v
            for k in range(3):
                out[y, x, k] = C[a, k] * u + C[b, k] * v + C[d, k] * q


@njit(cache=True, fastmath=True)
def _splat(acc, px, py, rad, lum):
    """Soft discs of light added to a picture."""
    h, w = acc.shape[:2]
    for n in range(len(px)):
        r = rad[n]
        x0, x1 = max(int(px[n] - 2.2 * r - 1), 0), min(int(px[n] + 2.2 * r + 2), w)
        y0, y1 = max(int(py[n] - 2.2 * r - 1), 0), min(int(py[n] + 2.2 * r + 2), h)
        s = 0.0
        for y in range(y0, y1):
            for x in range(x0, x1):
                s += np.exp(-((x + .5 - px[n]) ** 2 + (y + .5 - py[n]) ** 2) / (r * r))
        if s <= 0:
            continue
        for y in range(y0, y1):
            for x in range(x0, x1):
                g = np.exp(-((x + .5 - px[n]) ** 2 + (y + .5 - py[n]) ** 2) / (r * r)) / max(s, 1.0)
                for k in range(3):
                    acc[y, x, k] += g * lum[n, k]


class Specks:
    """Grains in the water of one window, riding the same current as the fish and falling a millimetre a second. Three sizes (the film): very
    many fine points, a dozen or so soft flakes, one or two big soft flocs near the glass."""

    glint = 1.3                                                                          # a fine grain's brightness, of a white card's

    def __init__(self, pane, seed, fine=3600, flakes=36, flocs=2):
        rng = np.random.default_rng([seed, 9])
        eye, ll, right, up, toward, width, height, glass = F.frame(pane)

        def scatter(n, near, far):
            d = near + (far - near) * rng.uniform(0, 1, n) ** .8                         # metres behind the glass
            grow = (glass + d) / glass
            a, b = rng.uniform(-.2, 1.2, n), rng.uniform(-.2, 1.2, n)
            on = eye + ((ll + right * (a * width)[:, None] + up * (b * height)[:, None]) - eye) * grow[:, None]
            return on
        self.x = np.concatenate([scatter(fine, .2, 7.0), scatter(flakes, .2, 2.5), scatter(flocs, .18, .5)])
        self.size = np.concatenate([.0007 * np.exp(rng.normal(0, .5, fine)), rng.uniform(.004, .008, flakes), rng.uniform(.014, .022, flocs)])
        self.tint = np.concatenate([np.ones((fine + flakes, 3)), np.tile([1.0, .93, .70], (flocs, 1))])
        self.soft = np.concatenate([np.zeros(fine), np.ones(flakes + flocs)])
        self.fall = np.array([0, -.001, 0])

    def step(self, dt, t):
        self.x += (current(self.x, t) + self.fall) * dt

    def draw(self, pic, zb, pane, rim, k):
        """Add them to a finished picture (bytes), behind whatever animal is nearer than they are."""
        h, w = pic.shape[:2]
        eye, ll, right, up, toward, width, height, glass = F.frame(pane)
        rel = eye - self.x
        dep = rel @ toward
        hit = eye - rel * (glass / np.maximum(dep, 1e-3))[:, None] - ll
        px, py = hit @ right / width * w, (1 - hit @ up / height) * h
        behind = dep - glass
        ok = (px >= 1) & (px < w - 1) & (py >= 1) & (py < h - 1) & (behind > .16)
        i, j = np.clip(px.astype(int), 0, w - 1), np.clip(py.astype(int), 0, h - 1)
        z = zb[np.clip((py * F.SS).astype(int), 0, zb.shape[0] - 1), np.clip((px * F.SS).astype(int), 0, zb.shape[1] - 1)]
        ok &= ~rim[j, i] & ((z <= 0) | (1 / np.maximum(dep, 1e-6) > z))
        if not ok.any():
            return pic
        x, size, dep, behind = self.x[ok], self.size[ok], dep[ok], behind[ok]
        arrive, _ = SK.lamplight(x)
        metres = width / w * dep / glass                                                 # a pixel's width out there
        rad = np.maximum(size / metres * .5, .55)
        cover = np.minimum(np.pi * (size / metres) ** 2, np.pi * rad ** 2)           # how much of a pixel's worth of picture it fills
        strength = np.where(self.soft[ok] > 0, .12, self.glint)                                 # a flake is loose and mostly water; a fine grain glints (the films' specks are the brightest things after the lure)
        lum = strength[:, None] * arrive / np.pi * np.exp(-(SK.ABSORB + SK.SCATTER) * behind[:, None]) * cover[:, None] * self.tint[ok] * k * 1.15
        acc = np.zeros((h, w, 3))
        _splat(acc, px[ok], py[ok], rad, lum)
        on = acc.sum(2) > 1e-5
        code = pic[on].astype(float) / 255
        lin = np.where(code <= .04045, code / 12.92, ((code + .055) / 1.055) ** 2.4) + acc[on]
        pic[on] = F.CURVE[(np.sqrt(np.clip(lin, 0, 1)) * 4095).astype(int)].astype(np.uint8)
        return pic


class Drawer:
    """Pictures of recorded moments through any part of either window."""

    def __init__(self, size=(960, 540), specks=True, seed=0, bare=False):
        self.size = size
        self.panes = room_panes()
        self.lay = _layout(size, bare)
        self.k = float(self.lay["k"])
        self.fish = Angler(W.Pieces(np.zeros(PER, int)), slice(0, PER), 1)
        self.specks = {s: Specks(self.panes[s], seed + n) for n, s in enumerate(SCREENS)} if specks else {}
        self.at = None                                                                  # the world's time the specks have drifted to
        self.big = {}

    def drift(self, t):
        """Let the specks ride the current on to the world's time `t` (they start where they are at the first call)."""
        if self.at is None:
            self.at = t
        while self.at < t - 1e-9:
            dt = min(t - self.at, .5)
            for s in self.specks.values():
                s.step(dt, self.at)
            self.at += dt

    def things(self, rec):
        """[(points in the world, faces, light)] for every fish of a record."""
        out = []
        S = SHAPE
        pose = {k: rec[k] for k in ("amp", "bias", "q", "fan", "phi", "psi", "plane", "open", "rod", "prate", "wash")}
        for i in range(len(rec["X"])):
            P = self.fish.points(i, pose) @ rec["R"][i].T + rec["X"][i]
            N = F.normals(np.ascontiguousarray(P), S.faces)
            out.append((P, S.faces, lit(P, N, S.grey, S.thin, S.glow, self.k), S.solid))
        return out

    def picture(self, things, screen, t=0.0, part=None, size=None):
        """One window (or `part` of it: (left, bottom, width, height) as shares of the pane) as h x w x 3 bytes."""
        pane = self.panes[screen]
        size = size or self.size
        lay = self.lay
        back, veil, rim, z_set = (lay[f"{screen}__{k}"] for k in ("back", "veil", "rim", "z_set"))
        if part is not None:
            from PIL import Image
            l, b, pw, ph = part
            pane = dict(pane)
            ll, lr, ul = pane["ll"], pane["lr"], pane["ul"]
            pane["ll"] = ll + (lr - ll) * l + (ul - ll) * b
            pane["lr"], pane["ul"] = pane["ll"] + (lr - ll) * pw, pane["ll"] + (ul - ll) * ph
            H, Wd = back.shape[:2]
            box = (l * Wd, (1 - b - ph) * H, (l + pw) * Wd, (1 - b) * H)

            def cut(a, how):
                if a.ndim == 3:
                    return np.stack([np.array(Image.fromarray(a[..., c].astype(np.float32)).resize(size, how, box=box)) for c in range(3)], -1).astype(float)
                return np.array(Image.fromarray(a.astype(np.float32)).resize(size, how, box=box)).astype(float)
            back, veil = cut(back, Image.BICUBIC), cut(veil, Image.BICUBIC)
            rim, z_set = cut(rim.astype(float), Image.NEAREST) > .5, cut(np.maximum(z_set, -1e6), Image.NEAREST)
        w, h = size[0] * F.SS, size[1] * F.SS
        eye, ll, right, up, toward, width, height, glass = F.frame(pane)
        big = lambda a: np.repeat(np.repeat(a, F.SS, 0), F.SS, 1)
        if part is None:
            if screen not in self.big:
                self.big[screen] = big(rim), big(z_set)
            rim2, z2 = self.big[screen]
        else:
            rim2, z2 = big(rim), big(z_set)
        back, veil = np.ascontiguousarray(back), np.ascontiguousarray(veil)

        def layer(fans):
            out, zb, ids, bary = np.zeros((h, w, 3)), np.zeros((h, w)), np.full((h, w), -1), np.zeros((h, w, 2))
            first, rows = 0, []
            for P, faces, light, solid in things:
                if not fans:
                    faces = np.ascontiguousarray(faces[solid])
                rel = eye - P
                k = rel @ toward
                hit = eye - rel * (glass / np.maximum(k, 1e-3))[:, None] - ll
                scr = np.stack([hit @ right / width * w, (1 - hit @ up / height) * h], 1)
                F.cover(np.ascontiguousarray(scr), np.ascontiguousarray(k), faces, first, zb, ids, bary)
                rows.append((first, faces, light))
                first += len(faces)
            for first, faces, light in rows:
                _flat(out, first, ids, bary, faces, np.ascontiguousarray(light))
            seen = zb > 0
            behind = np.where(seen, 1 / np.maximum(zb, 1e-9) - glass, 0)
            zb[seen & (rim2 | (-behind < z2))] = 0                                       # the pane's rim and the gear in front hide it
            return F.finish(out, zb, back, veil, glass, LOSS, F.CURVE, F.NOISE, F.SS, int(t * 7919 * FPS)), zb
        pic, zb = layer(True)
        if FAN_SHOWS < 1:                                                               # the same picture without the fans, showing through them
            under, _ = layer(False)
            pic = np.clip(np.rint(under + FAN_SHOWS * (pic.astype(float) - under)), 0, 255).astype(np.uint8)
        if screen in self.specks:
            pic = self.specks[screen].draw(pic, zb, pane, rim, self.k)
        return pic

    def where(self, rec, i, screen):
        """Fish i on a window: (across 0..1 from the left, up 0..1 from the bottom, metres behind the glass, its length as a share of the width)."""
        pane = self.panes[screen]
        eye, ll, right, up, toward, width, height, glass = F.frame(pane)
        rel = eye - rec["X"][i]
        k = rel @ toward
        hit = eye - rel * (glass / max(k, 1e-3)) - ll
        return float(hit @ right / width), float(hit @ up / height), float(k - glass), float(.46 * glass / max(k, 1e-3) / width)


# ------------------------------------------------------------------------------------------------------------------ the commands

def folder():
    from aquarium.tools.common import workspace
    p = workspace() / "assets" / "deep-sea" / "motion"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _angles(R):
    """Heading (degrees, 0 = away from the glass, + to the right), nose up (degrees), roll (degrees, right side up)."""
    nose = -R[:, 2]
    return np.degrees(np.arctan2(nose[0], -nose[2])), np.degrees(np.arcsin(np.clip(nose[1], -1, 1))), np.degrees(np.arcsin(np.clip(R[1, 0], -1, 1)))


def check():
    """What the body does when asked, in still water and with no urges: numbers to read, nothing forced."""
    dt = 1 / (FPS * SUB)

    def run(seconds, turn=0.0, go=0.0, tilt=-60.0, at=None, label="", every=5.0):
        global DRIFT, EDDY
        sea = Sea(1, 1, X=[[0, 0, -3.0]], R=W.rodrigues(np.radians([[tilt if at is None else at, 0, 0]])), habits=False)
        sea.swim.start(np.zeros((1, 3)))
        sea.reflex.turn[:], sea.reflex.go[:], sea.reflex.tilt[:] = np.radians(turn), go, np.radians(tilt)
        d, e = DRIFT, EDDY
        DRIFT, EDDY = np.zeros(3), 0.0
        print(f"-- {label}")
        sway, was = [], sea.swim.X.copy()
        for n in range(int(seconds / dt) + 1):
            if n and n % int(every / dt) == 0:
                sw = sea.swim
                yaw, pitch, roll = _angles(sw.R[0])
                mean, was = (sw.X - was)[0] / every * 100, sw.X.copy()
                turned = np.array(sway)
                swing = np.degrees(turned - np.convolve(np.pad(turned, 30, "edge"), np.ones(61) / 61, "valid")) if len(turned) > 61 else np.zeros(1)
                print(f"   t {n * dt:5.1f}  over the last {every:.0f} s {np.linalg.norm(mean):5.2f} cm/s (up {mean[1]:+5.2f})  turned right {np.degrees(turned[-1] - turned[0]) / every:+6.2f} deg/s, the head sways +-{np.abs(swing).max():4.1f}"
                      f"  nose up {pitch:+6.1f} roll {roll:+6.1f}  wave {sea.body.amp[0]:.2f} at {sea.body.hz[0]:.2f}/s curve {sea.body.bias[0]:+.2f}  side fins {sea.body.pect_amp[0, 0]:.2f} {sea.body.pect_amp[0, 1]:.2f}", flush=True)
                sway = []
            sea.step(dt)
            own = sea.swim.R[0].T @ sea.swim.xi[0, 3:]
            sway.append((sway[-1] if sway else 0.0) - own @ sea.swim.R[0][1] * dt)
        DRIFT, EDDY = d, e
        return sea
    print(f"mass {Angler(W.Pieces(np.zeros(PER, int)), slice(0, PER)).mass:.2f} kg, {PER} pieces")
    run(30, label="left alone, 60 degrees head down, wanting to stay so")
    run(40, go=.5, label="60 degrees head down, half effort")
    run(40, go=1.0, label="60 degrees head down, full effort")
    run(40, go=.7, tilt=-15, label="nearly level, seven tenths")
    run(40, go=.7, tilt=25, at=-60, label="from 60 down, wanting 25 up")
    run(30, go=.7, turn=12, tilt=-60, label="60 degrees head down, asked to turn right at 12 degrees a second")
    run(30, go=.7, turn=12, tilt=-10, label="nearly level, the same")
    sea = run(0, label="timing")
    import time
    t0 = time.perf_counter()
    for _ in range(300):
        sea.step(dt)
    print(f"   a step of the world with one fish: {(time.perf_counter() - t0) / 300 * 1000:.2f} ms")


def chatter(seed=3, n=4, settle=15.0, seconds=20.0):
    """The plan's measure (docs/AQUARIUM_DAY.md, "A reflex must not chatter"): over a steady 20 s, the share of steps in which the step-to-step
    change of each control, and of each body's turning (xi[:, 3:6]), reverses sign. Over 10 to 20 % is chatter. Twice: one fish left alone in
    still water with no urges, and the view's world as it is filmed (urges, current, gear, each other). Returns the worst share of each run."""
    dt = 1 / (FPS * SUB)

    def measure(sea, label):
        for _ in range(int(settle / dt)):
            sea.step(dt)
        log = {k: [] for k in ("the wave", "its pace", "its curve", "side fins' wanted push", "side fins' reach", "side fins' plane", "fans", "turning")}
        for _ in range(int(seconds / dt)):
            sea.step(dt)
            b = sea.body
            for k, v in (("the wave", b.amp), ("its pace", b.hz), ("its curve", b.bias), ("side fins' wanted push", np.stack(b.pect_push, -1)),
                         ("side fins' reach", b.pect_amp), ("side fins' plane", b.pect_plane), ("fans", b.fan),
                         ("turning", sea.swim.xi[:, 3:6])):
                log[k].append(np.array(v, float).ravel().copy())
        print(f"-- chatter, {label}: the share of steps in which a thing's change reverses (and the share of steps in which it changes at all)")
        worst = 0.0
        for k, v in log.items():
            a = np.array(v)
            if k == "side fins' plane":
                a = np.unwrap(a, axis=0)
            d = np.diff(a, axis=0)
            moving = (np.abs(d[1:]) > 1e-9) & (np.abs(d[:-1]) > 1e-9)
            rev = ((d[1:] * d[:-1]) < 0) & moving
            share = rev.sum(0) / len(d)                                                  # of all the steps: a thing that rests most of the time and twitches once has not chattered
            worst = max(worst, float(share.max()))
            print(f"   {k:24s} worst {100 * share.max():5.1f} %  mean {100 * share.mean():5.1f} %   (changing in {100 * moving.mean():3.0f} % of steps)", flush=True)
        return worst

    global DRIFT, EDDY
    d, e = DRIFT, EDDY
    DRIFT, EDDY = np.zeros(3), 0.0
    alone = Sea(1, 1, X=[[0, 0, -3.0]], R=W.rodrigues(np.radians([[-63.0, 0, 0]])), habits=False)
    alone.swim.start(np.zeros((1, 3)))
    a = measure(alone, "one fish left alone in still water")
    DRIFT, EDDY = d, e
    b = measure(Sea(n, seed), f"the world as it is filmed ({n} fish, their urges, the current)")
    print(f"   worst: {100 * a:.1f} % alone, {100 * b:.1f} % in the world (over 10 to 20 % is chatter)")
    return a, b


def turned_by(a, b):
    """Degrees between two attitudes: the whole rotation (a head-down fish turns about its own length; its snout hardly swings)."""
    return float(np.degrees(np.arccos(np.clip((np.trace(a.T @ b) - 1) / 2, -1, 1))))


def simulate(seed, seconds, n=4):
    """Step a world of `n` fish from its start, with no picture: the record of every picture's moment."""
    sea = Sea(n, seed)
    dt = 1 / (FPS * SUB)
    recs = []
    for f in range(int(round(seconds * FPS))):
        recs.append(sea.record())
        for _ in range(SUB):
            sea.step(dt)
    return recs


def _seen(panes, recs):
    """For each record, fish and window: across, up, metres behind the glass (nan where its middle is not in that window)."""
    out = np.full((len(recs), len(recs[0]["X"]), 2, 3), np.nan)
    for s, screen in enumerate(SCREENS):
        eye, ll, right, up, toward, width, height, glass = F.frame(panes[screen])
        X = np.stack([r["X"] for r in recs])
        rel = eye - X
        k = rel @ toward
        hit = eye - rel * (glass / np.maximum(k, 1e-3))[..., None] - ll
        a, b = hit @ right / width, hit @ up / height
        ok = (a > .10) & (a < .90) & (b > .12) & (b < .88) & (k > glass)
        out[:, :, s] = np.where(ok[..., None], np.stack([a, b, k - glass], -1), np.nan)
    return out


def scout(seeds=range(1, 9), seconds=80.0, n=4, length=20.0, settle=12.0):
    """Step worlds without drawing and say which 20 seconds are worth filming: a fish close to the glass in one window, one further off in
    view, something in both windows, and the near one turning. Nothing is steered: this only chooses when to look."""
    panes = room_panes()
    best = []
    eyes = [F.frame(panes[s])[0] for s in SCREENS]
    lay = _layout((960, 540))
    from scipy.ndimage import maximum_filter
    gear = [maximum_filter((np.isfinite(lay[s + "__z_set"]) & (lay[s + "__z_set"] > -1e5)).reshape(54, 10, 96, 10).any((1, 3)), size=(13, 15)) for s in SCREENS]
    brow = _unit(np.array([0.0, .15, -.11]))                                           # from its middle to its lure, in its own axes
    for seed in seeds:
        recs = simulate(seed, seconds, n)
        seen = _seen(panes, recs)
        R = np.stack([r["R"] for r in recs])
        Xs = np.stack([r["X"] for r in recs])
        L = int(length * FPS)
        found = 0
        for start in range(int(settle * FPS), len(recs) - L + 1, FPS):                 # the first seconds are the world settling from its start
            part = seen[start:start + L, :, :, 2]                                       # metres behind the glass, where in view
            inview = np.isfinite(part)
            whole = inview.any(2).mean(0)                                               # each fish: the share of the stretch it is in a window
            nearest = np.where(inview, part, np.inf).min(axis=(0, 2))
            mean = np.array([part[:, i][inview[:, i]].mean() if inview[:, i].any() else np.inf for i in range(n)])
            tv = np.array([int(inview[:, i, 1].sum() > inview[:, i, 0].sum()) for i in range(n)])
            there = whole > .80                                                    # it may come in or leave
            near = [i for i in range(n) if there[i] and nearest[i] < 1.6]
            if not near:
                continue
            i = min(near, key=lambda j: nearest[j])
            mine = seen[start:start + L, i, tv[i], :2]                                  # where it is on its window, picture by picture
            apart = lambda j: np.nanmean(np.hypot(*(seen[start:start + L, j, tv[i], :2] - mine).T)) if tv[j] == tv[i] else 1.0
            far = [j for j in range(n) if there[j] and j != i and mean[j] > 2.0 and apart(j) > .25]
            score = 100 - 40 * nearest[i] + min(turned_by(R[start, i], R[start + L - 1, i]), 120) / 2
            score += 60 * whole[i] + 25 * min(np.nanmax(part[:, i]) - nearest[i], 1.5)     # and it comes nearer, or goes: a change of distance to see
            five = 5 * FPS
            swing = max(turned_by(R[f, i], R[f + five, i]) for f in range(start, start + L - five, FPS // 2))
            score += 1.5 * min(swing, 40)                                               # and comes round as the film's does in its turn (40 degrees in 5 s)
            to_eye = eyes[tv[i]] - Xs[start:start + L, i]
            facing = (((R[start:start + L, i] @ brow) * to_eye).sum(1) / np.linalg.norm(to_eye, axis=1) > .2).mean()
            axes, look = R[start:start + L:10, i], to_eye[::10] / np.linalg.norm(to_eye[::10], axis=1)[:, None]
            score += 220 * float(np.mean(np.abs((axes[:, :, 1] * look).sum(1))))         # seen from its brow or its belly the tail's beat shows whole; end on or edge on it hides
            score += 110 * facing                                                       # its face and lure toward the room, not its back
            h_, w_ = gear[tv[i]].shape
            ok = np.isfinite(mine[:, 0])
            across = gear[tv[i]][np.clip(((1 - mine[ok, 1]) * h_).astype(int), 0, h_ - 1), np.clip((mine[ok, 0] * w_).astype(int), 0, w_ - 1)].mean()
            score -= 260 * across                                                        # the sphere's gear crossing it, in front or behind (within a body's width)
            height = np.nanmean(seen[start:start + L, i, tv[i], 1])
            score -= 120 * (height < .42)                                                # low in the window it hangs in front of the sphere's gear
            score += 160 * np.mean([r["amp"][i] for r in recs[start:start + L:10]])     # its tail at work
            score -= 90 * any(there[j] and j != i and apart(j) < .30 for j in range(n))   # another fish behind it muddles its outline
            if far:
                j = max(far, key=lambda q: (tv[q] != tv[i], -abs(mean[q] - 3.0)))
                score += 60 + 40 * (tv[j] != tv[i])
            found += 1
            best.append((float(score), seed, start / FPS, [i], far, [round(float(d), 2) for d in nearest], round(float(facing), 2), round(float(across), 2)))
        print(f"seed {seed}: {found} stretches with a fish near the glass", flush=True)
    best.sort(reverse=True)
    for score, seed, start, near, far, depth, facing, across in best[:12]:
        print(f"  seed {seed} from {start:5.1f} s: near fish {near}, far fish {far}, nearest each comes to the glass in view {depth}, "
              f"face toward the room {facing}, gear across it {across}, score {score:.0f}")
    return best


def film(seed, start, seconds=20.0, width=960, n=4, name=None, frames=None):
    """The clip: both TVs side by side, the left one on the left. Also saves every picture's record, so any moment can be drawn again."""
    size = (width, width * 9 // 16)
    name = name or f"clip_s{seed}_t{int(start)}"
    out = folder() / f"{name}.mp4"
    recs = simulate(seed, start + seconds, n)
    D = Drawer(size, seed=seed)
    dt = 1 / FPS
    keep = recs[int(start * FPS):]
    np.savez_compressed(folder() / f"{name}.npz", **{k: np.stack([r[k] for r in keep]) for k in keep[0]}, seed=seed, start=start)
    if frames == ():                                                                     # the record only: the sheets draw from it
        return
    if frames is not None:                                                               # a few stills first
        from PIL import Image
        for f in frames:
            rec = keep[int(f * FPS)]
            D.drift(start + f)
            things = D.things(rec)
            pic = np.concatenate([D.picture(things, s, f) for s in SCREENS], 1)
            Image.fromarray(pic).save(folder() / f"{name}_{f:04.1f}.jpg", quality=92)
            print("wrote", folder() / f"{name}_{f:04.1f}.jpg", flush=True)
        return
    video = F.Film(out, (2 * size[0], size[1]), FPS)
    for f, rec in enumerate(keep):
        D.drift(start + f * dt)
        things = D.things(rec)
        video.add(np.ascontiguousarray(np.concatenate([D.picture(things, s, f * dt) for s in SCREENS], 1)))
        if f % 60 == 0:
            print(f"picture {f} of {len(keep)}", flush=True)
    video.close()
    print("wrote", out)


FILM = "mbari_black_seadevil_VqPMP9X-89o.mp4"
TWELVE = (8.6, 9.8, 11.0, 12.5, 13.5, 14.5, 17.5, 19.0, 20.5, 23.5, 26.5, 31.5)      # the film sheet's moments (deep-sea.md)
TURN = (22.0, 5.0)                                   # the film's turn: from this second, for this long, at five frames a second


def film_frame(t, size):
    """One frame of the film to match, from the workspace (never the repo)."""
    from aquarium.tools.common import workspace
    src = workspace() / "assets" / "deep-sea" / "references" / "film" / FILM
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(src), "-frames:v", "1", "-vf", f"scale={size[0]}:{size[1]}",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-threads", "1", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(size[1], size[0], 3)


def load(name):
    z = np.load(folder() / f"{name}.npz")
    keys = [k for k in z.files if k not in ("seed", "start")]
    return [{k: z[k][f] for k in keys} for f in range(len(z["X"]))], int(z["seed"]), float(z["start"])


def cast(panes, recs):
    """Who to look at: (fish, window) of the one that comes nearest the glass in view, and of the one furthest off in view."""
    seen = _seen(panes, recs)[..., 2]
    share = np.isfinite(seen).mean(0)
    depth = np.where(share > .5, np.nanmean(np.where(np.isfinite(seen), seen, np.nan), 0), np.nan)
    near, far = np.unravel_index(np.nanargmin(depth), depth.shape), np.unravel_index(np.nanargmax(depth), depth.shape)
    return (int(near[0]), int(near[1])), (int(far[0]), int(far[1])), depth


def sheets(name):
    """The judging sheets for a filmed clip: (1) the film's twelve frames above ours at the same spacing in time, ours framed as the film is
    (a part of the window round the near fish) and then whole, through both TVs; (2) the film's turn at five frames a second beside the five
    seconds in which our near fish turns most; (3) the far fish, closer."""
    from PIL import Image, ImageDraw
    recs, seed, start = load(name)
    D = Drawer((960, 540), seed=seed)
    (hero, hs), (far, fs), depth = cast(D.panes, recs)
    print(f"near fish {hero} in {SCREENS[hs]} at {depth[hero, hs]:.2f} m; far fish {far} in {SCREENS[fs]} at {depth[far, fs]:.2f} m", flush=True)
    font, small = SK.font(17), SK.font(13)
    last = len(recs) - 1

    def part_round(i, s, frames, wide):
        """A part of window s, `wide` of its width, round where fish i is over these frames."""
        w = np.array([D.where(recs[f], i, SCREENS[s])[:2] for f in frames])
        a, b = (w.min(0) + w.max(0)) / 2
        return (float(np.clip(a - wide / 2, 0, 1 - wide)), float(np.clip(b - wide / 2, 0, 1 - wide)), wide, wide)

    def shot(f, s, part, size):
        D.drift(start + f / FPS)
        return D.picture(D.things(recs[f]), SCREENS[s], f / FPS, part, size)

    def whole(f, size):
        D.drift(start + f / FPS)
        things = D.things(recs[f])
        return np.concatenate([D.picture(things, s, f / FPS, (0, 0, 1, 1), (size[0] // 2, size[1])) for s in SCREENS], 1)

    def grid(cells, cols, labels, title, cell):
        rows = -(-len(cells) // cols)
        sheet = Image.new("RGB", (cols * (cell[0] + 4) + 4, rows * (cell[1] + 24) + 30), (16, 16, 18))
        d = ImageDraw.Draw(sheet)
        d.text((6, 5), title, fill=(230, 230, 230), font=font)
        for n, (c, l) in enumerate(zip(cells, labels)):
            x, y = 4 + (n % cols) * (cell[0] + 4), 30 + (n // cols) * (cell[1] + 24)
            sheet.paste(Image.fromarray(c), (x, y))
            d.text((x + 3, y + cell[1] + 3), l, fill=(200, 200, 200), font=small)
        return sheet

    def stack(sheets_):
        out = Image.new("RGB", (max(s.width for s in sheets_), sum(s.height for s in sheets_)), (16, 16, 18))
        y = 0
        for s in sheets_:
            out.paste(s, (0, y))
            y += s.height
        return out

    # 1: the twelve
    cell = (422, 237)
    ours_at = [min(int(round((t - TWELVE[0]) / (TWELVE[-1] - TWELVE[0]) * last)), last) for t in TWELVE]
    part = part_round(hero, hs, ours_at, .5)
    top = grid([film_frame(t, cell) for t in TWELVE], 6, [f"film 0:{t:04.1f}" for t in TWELVE], "The film (MBARI, a black seadevil of 9 cm, the camera a hand's width away and closing in)", cell)
    mid = grid([shot(f, hs, part, cell) for f in ours_at], 6, [f"ours {f / FPS:4.1f} s" for f in ours_at],
               f"Ours, the same spacing in time: half of the {'left' if hs == 0 else 'right'} TV's width, round the near fish (59 cm with its tail, {depth[hero, hs]:.1f} m behind the glass)", cell)
    low = grid([whole(f, cell) for f in ours_at], 6, [f"ours {f / FPS:4.1f} s, both TVs" for f in ours_at], "Ours, both TVs whole", cell)
    stack([top, mid, low]).save(folder() / f"{name}_twelve.jpg", quality=90)
    print("wrote", folder() / f"{name}_twelve.jpg", flush=True)
    # 2: the turn, five frames a second
    R = np.stack([r["R"] for r in recs])
    span = int(TURN[1] * FPS)
    swing = [turned_by(R[f, hero], R[f + span, hero]) for f in range(0, len(recs) - span)]
    f0 = int(np.argmax(swing))
    frames = [f0 + int(i * FPS / 5) for i in range(25)]
    cell = (252, 142)
    part = part_round(hero, hs, frames, .42)
    a = grid([film_frame(TURN[0] + i / 5, cell) for i in range(25)], 5, [f"0:{TURN[0] + i / 5:04.1f}" for i in range(25)], "The film's turn, five frames a second", cell)
    b = grid([shot(f, hs, part, cell) for f in frames], 5, [f"{f / FPS:4.1f} s" for f in frames], f"Ours: the 5 s in which the near fish turns most ({swing[f0]:.0f} degrees)", cell)
    both = Image.new("RGB", (a.width + b.width, max(a.height, b.height)), (16, 16, 18))
    both.paste(a, (0, 0))
    both.paste(b, (a.width, 0))
    both.save(folder() / f"{name}_turn.jpg", quality=90)
    print("wrote", folder() / f"{name}_turn.jpg", flush=True)
    # 3: the far fish
    cell = (422, 237)
    frames = [int(i * last / 5) for i in range(6)]
    part = part_round(far, fs, frames, .5)
    top = grid([film_frame(t, cell) for t in TWELVE[:6]], 6, [f"film 0:{t:04.1f}" for t in TWELVE[:6]], "The film: far off, then the lure shows", cell)
    low = grid([shot(f, fs, part, cell) for f in frames], 6, [f"ours {f / FPS:4.1f} s" for f in frames],
               f"Ours: half of the {'left' if fs == 0 else 'right'} TV's width, round the far fish ({depth[far, fs]:.1f} m behind the glass)", cell)
    stack([top, low]).save(folder() / f"{name}_far.jpg", quality=90)
    print("wrote", folder() / f"{name}_far.jpg", flush=True)


BEAT_STRIP = (16.8, 8, 20)                           # the film's steady beat, face on: from this second, frames a second, how many


def beat(name, at=None, tall=.62):
    """The strip that shows the kind of motion: the film's fish at eight frames a second above our near fish at the same spacing, both framed
    alike (`tall`: the part of the window's height that is shown), from second `at` of the record (default: the second it is nearest)."""
    from PIL import Image, ImageDraw
    recs, seed, start = load(name)
    D = Drawer((960, 540), seed=seed)
    (hero, hs), _, depth = cast(D.panes, recs)
    t0, fps, count = BEAT_STRIP
    step = FPS / fps
    if at is None:
        d = [D.where(r, hero, SCREENS[hs])[2] for r in recs[:len(recs) - int(count * step)]]
        at = int(np.argmin(d)) / FPS
    frames = [int(at * FPS + round(i * step)) for i in range(count)]
    cell = (250, 280)
    wide = tall * cell[0] / cell[1] * 540 / 960
    w = np.array([D.where(recs[f], hero, SCREENS[hs])[:2] for f in frames])
    a, b = (w.min(0) + w.max(0)) / 2
    part = (float(np.clip(a - wide / 2, 0, 1 - wide)), float(np.clip(b - tall / 2, 0, 1 - tall)), wide, tall)
    from aquarium.tools.common import workspace
    src = workspace() / "assets" / "deep-sea" / "references" / "film" / FILM
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{t0}", "-i", str(src), "-frames:v", str(count), "-vf", f"fps={fps},crop=640:716:500:0,scale={cell[0]}:{cell[1]}",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-threads", "1", "-"], capture_output=True, check=True).stdout
    film_ = np.frombuffer(raw, np.uint8).reshape(-1, cell[1], cell[0], 3)
    sheet = Image.new("RGB", (10 * cell[0], 4 * cell[1] + 50), (16, 16, 18))
    d = ImageDraw.Draw(sheet)
    font = SK.font(16)
    d.text((6, 3), f"The film, 0:{t0} on, {fps} frames a second", fill=(230, 230, 230), font=font)
    d.text((6, 2 * cell[1] + 28), f"Ours, the same spacing: the {'left' if hs == 0 else 'right'} TV, from {at:.1f} s, the fish {depth[hero, hs]:.1f} m behind the glass", fill=(230, 230, 230), font=font)
    for i in range(count):
        x, y = (i % 10) * cell[0], (i // 10) * cell[1]
        if i < len(film_):
            sheet.paste(Image.fromarray(film_[i]), (x, y + 25))
        D.drift(start + frames[i] / FPS)
        sheet.paste(Image.fromarray(D.picture(D.things(recs[frames[i]]), SCREENS[hs], frames[i] / FPS, part, cell)), (x, y + 2 * cell[1] + 50))
    sheet.save(folder() / f"{name}_beat.jpg", quality=90)
    print("wrote", folder() / f"{name}_beat.jpg", flush=True)


def closer(name, wide=.5, size=(960, 540), fps=30, seconds=20.0, begin=0.0, out=None, bare=False):
    """A closer view of the near fish, as a clip: `wide` of its TV's width, standing still, round where the fish is over these seconds.
    `bare`: without the sphere's gear, when a cable crosses the fish and the clip is about how it moves."""
    recs, seed, start = load(name)
    D = Drawer((960, 540), seed=seed, bare=bare)
    (hero, hs), _, depth = cast(D.panes, recs)
    frames = range(int(begin * FPS), min(int((begin + seconds) * FPS), len(recs)), FPS // fps)
    eye, ll, right, up, toward, width, height, glass = F.frame(D.panes[SCREENS[hs]])
    lo, hi = np.full(2, np.inf), np.full(2, -np.inf)                                    # its whole outline over these seconds, tail and fins too
    for f in frames[::10]:
        rel = eye - D.things(recs[f])[hero][0]
        hit = eye - rel * (glass / np.maximum(rel @ toward, 1e-3))[:, None] - ll
        at = np.stack([hit @ right / width, hit @ up / height], 1)
        lo, hi = np.minimum(lo, at.min(0)), np.maximum(hi, at.max(0))
    lo, hi = np.maximum(lo, 0), np.minimum(hi, 1)
    wide = float(min(max(wide, (hi - lo).max() + .03), 1))                              # never so close that any of it is cut off
    a, b = (lo + hi) / 2
    w = np.array([lo, hi])
    part = (float(np.clip(a - wide / 2, 0, 1 - wide)), float(np.clip(b - wide / 2, 0, 1 - wide)), wide, wide)
    print(f"fish {hero} in {SCREENS[hs]}, {depth[hero, hs]:.2f} m; its outline covers {np.ptp(w[:, 0]):.2f} x {np.ptp(w[:, 1]):.2f} of the window; part {part}", flush=True)
    path = folder() / (out or f"{name}_closer.mp4")
    video = F.Film(path, size, fps)
    for f in frames:
        D.drift(start + f / FPS)
        video.add(np.ascontiguousarray(D.picture(D.things(recs[f]), SCREENS[hs], f / FPS, part, size)))
    video.close()
    print("wrote", path, flush=True)


def card(name):
    """Card 2's files from a filmed clip: the clip, and its sheets at most 2560 px wide, into <workspace>/review/deep-sea-2-clip/. Its card.json
    is written by hand, for the owner: this leaves one that is there alone."""
    import shutil
    from PIL import Image
    from aquarium.tools.common import workspace
    out = workspace() / "review" / "deep-sea-2-clip"
    out.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(folder() / f"{name}.mp4", out / "clip.mp4")
    for a, b in ((f"{name}_twelve.jpg", "compare.jpg"), (f"{name}_turn.jpg", "turn.jpg"), (f"{name}_far.jpg", "far.jpg")):
        im = Image.open(folder() / a)
        if im.width > 2560:
            im = im.resize((2560, round(im.height * 2560 / im.width)), Image.LANCZOS)
        im.save(out / b, quality=90)
    print(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_name,pix_fmt,width,height,r_frame_rate,nb_frames:format=duration,size",
                          "-of", "default=nw=1", str(out / "clip.mp4")], capture_output=True, text=True).stdout)
    for f in sorted(out.iterdir()):
        print(f.name, f.stat().st_size)


def main():
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == "check":
        check()
        chatter()
    elif a[0] == "chatter":
        chatter()
    elif a[0] == "scout":
        seeds = [int(x) for x in a[1].split(",")] if len(a) > 1 else range(1, 9)
        scout(seeds, float(a[2]) if len(a) > 2 else 80.0)
    elif a[0] in ("film", "stills"):
        seed, start = int(a[1]), float(a[2])
        seconds = float(a[3]) if len(a) > 3 else 20.0
        width = int(a[4]) if len(a) > 4 else 960
        film(seed, start, seconds, width, frames=[0.0, seconds / 2, seconds - .1] if a[0] == "stills" else None)
    elif a[0] == "first":                                                                # scout, then three small stills of the best stretch
        seeds = [int(x) for x in a[1].split(",")] if len(a) > 1 else range(1, 7)
        best = scout(seeds, float(a[2]) if len(a) > 2 else 80.0)
        if best:
            film(best[0][1], best[0][2], 20.0, 480, name="first", frames=[0.0, 10.0, 19.9])
    elif a[0] == "clip":                                                                 # the clip and its judging sheets, under one name
        film(int(a[1]), float(a[2]), 20.0, 960, name=a[3], frames=())                  # the record and the sheets first: they are cheap
        sheets(a[3])
        film(int(a[1]), float(a[2]), 20.0, 960, name=a[3])
    elif a[0] == "round":                                                                # scout, then the record and sheets of the best stretch
        best = scout([int(x) for x in a[2].split(",")], float(a[3]) if len(a) > 3 else 60.0)
        if best:
            print("taking seed", best[0][1], "from", best[0][2], flush=True)
            film(best[0][1], best[0][2], 20.0, 960, name=a[1], frames=())
            sheets(a[1])
    elif a[0] == "final":                                                                # scout, the sheets of the best stretch, then its clip
        best = scout([int(x) for x in a[2].split(",")], float(a[3]) if len(a) > 3 else 60.0)
        if best:
            seed, start = best[0][1], best[0][2]
            print("taking seed", seed, "from", start, flush=True)
            film(seed, start, 20.0, 960, name=a[1], frames=())
            sheets(a[1])
            film(seed, start, 20.0, 960, name=a[1])
    elif a[0] == "judge":                                                                # the record and the judging sheets, no clip: a round of looking
        film(int(a[1]), float(a[2]), 20.0, 960, name=a[3], frames=())
        sheets(a[3])
    elif a[0] == "beat":                                                                 # the film's beat above ours, eight frames a second
        beat(a[1], float(a[2]) if len(a) > 2 else None)
    elif a[0] == "closer":                                                               # a closer view of the near fish: NAME [share of the width] [w] [fps] [seconds] [from]
        w = int(a[3]) if len(a) > 3 else 960
        closer(a[1], float(a[2]) if len(a) > 2 else .5, (w, w * 9 // 16), int(a[4]) if len(a) > 4 else 30, float(a[5]) if len(a) > 5 else 20.0, float(a[6]) if len(a) > 6 else 0.0, bare=len(a) > 7 and a[7] == "bare")
    elif a[0] == "sheets":
        sheets(a[1])
    elif a[0] == "card":
        card(a[1])
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
