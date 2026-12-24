"""The terrarium's river turtle as a body that moves only by what its legs push on: water, wood, sand (24 Dec 2026, Run 2, stage "motion").

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_motion trace OUT.npz [seconds] [cast]   # run the world, keep 30 states a second
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_motion tell OUT.npz                     # the trace in words, a line a second
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_motion sticks OUT.npz PIC.jpg [who] [t0] [t1]   # stick figures from the side

Nothing here sets where a turtle is or how fast it goes. A turtle is one stiff shell (a frame in aquarium/service/world/swim.py, imported, never
copied) with a head on a neck and four legs. The legs run ONE programme in water, on wood and on sand: reach forward, sweep back, bring the foot
forward again folded. What that does is the result:
- In open water the spread foot is a plate dragged back through the water: swim.py's cross-flow drag on the foot's piece is the thrust, the
  folded foot coming forward costs little, and the sum moves and turns the shell. That is rowing, as freshwater turtles swim.
- A foot that meets wood, rock or sand during its reach or sweep takes hold there (claws). From then on the foot stays where it is in the world
  and the leg is a spring between that hold and where the programme has the foot by now: the programme sweeps on, the spring pulls the shell
  after it. A leg is only so strong (`STRONG`), and a muscle under load shortens slowly (Hill's curve, `hill`): weightless in water a stroke
  takes half a second, hauling the whole weight up a log it takes seconds. A hold only bears what claws and friction bear (`HOOK`, `GRIP`).
- Above the waterline nothing holds the turtle up: every piece that is out of the water weighs what it weighs (swim.py takes a body as weightless
  in water; the lost buoyancy is added here, piece by piece, through `push`). The shell's underside and rim rest and scrape on whatever they
  meet: springy contact with real sticking friction (`touch`, `Contacts`). So the shell tips over an edge as one piece when its weight passes
  the edge, and lies still when the legs stop.
- Effort is paid for: the legs' pull, as a share of its weight, runs up a debt; at its limit the turtle stops and holds, and goes on when it has
  its breath back (a pause drawn afresh each time: `Mind.rest`). In water the debt never builds: it swims without stopping. Half out, hanging
  on its front claws, it builds in a second or two: heaves and rests are the result of that, not a timetable.

Reflexes (what a turtle does with its body): row at a rate, row harder on one side to turn, shift the air in its lungs and tilt the front
feet's stroke to pitch, hold more or less air to rise or sink, stretch the neck toward where it is going, reach higher with the front feet when
its front is stopped by something (`lift`), stretch the hind legs out behind when it lies in the warm. Urges choose among them: bask (go to the
warm place under the lamp), roam (swim to somewhere else in the pool), breathe (go up, hang, look round), rest. No turtle knows where the glass is
except by touching it.

What swim.py does not cover and this file adds through `push` (reported in the stage note): pieces above the water (weight, no water forces:
the water numbers of each piece are scaled by how much of it is under), contact with solids, legs that hold.

Frames: each enclosure's own, as terrarium_sketch: x to the viewer's right from the middle of its pane, y up from the pane's middle, the glass
at z = 0 and the enclosure behind it (z < 0). A body's axes are swim.py's: the columns of R are right, up, tail; the nose looks along -z.
Sizes are in shell lengths (the carapace, 0.36 m for a grown yellow-spotted river turtle) unless they say metres.
"""
from __future__ import annotations

import sys

import numpy as np
from numba import njit

from aquarium.service.world import swim as W
from aquarium.tools import terrarium_sketch as S

SHELL = 0.36                                   # metres: the carapace of a grown female (30 to 40 cm: the view's note)
RHO = 1000.0                                   # fresh water
# -- the shell, from the photographs (side: 1, 2; above: 9, 10; below: 11): a low dome, widest behind the middle, a flat plastron
WIDE, RIM_Y, DOME, FLOOR_Y = .76, -.045, .27, -.135        # width; the rim's height; the dome above the rim; the plastron
STA = np.array([-.38, -.19, 0.0, .19, .38])                # where the shell is cut, along its length (nose at -0.5)
STA_DS = .20
STA_WIDE = np.array([.50, .70, .76, .74, .52])
STA_TALL = np.array([.21, .33, .37, .34, .22])
STA_MID = FLOOR_Y + STA_TALL / 2
FULL = .52                                     # how much of its box a station's flesh and bone fill (a 0.36 m turtle: about 4.8 kg)
CROSS, BLUNT, ROUND = 1.0, .32, .60            # cross-flow drag; drag along itself on the frontal area (a blunt shell with limbs: GUESS); as the big tank's turtle
METACENTRE = .050                              # shell lengths: buoyancy above weight (lungs under the dome, heavy plastron below: GUESS)
ROLL_DRAG = 5.0                                # a wide flat rim with four limbs out resists rolling far more than a round body of its width (GUESS)
# -- head and neck (photograph 2: the neck stretched is a third of the shell, the head a sixth)
NECK_AT = np.array([0.0, -.035, -.46])
NECK, HEAD = .34, .17
# -- legs: front left, front right, hind left, hind right
SIDE = np.array([-1.0, 1.0, -1.0, 1.0])
HIP = np.array([[-.27, -.075, -.31], [.27, -.075, -.31], [-.25, -.075, .33], [.25, -.075, .33]])
LEG = np.array([.36, .36, .40, .40])
FOOT_AREA = np.array([.022, .022, .034, .034])            # shell lengths squared: the spread foot and the lower leg behind it (hind feet are the big paddles)
AZ0 = np.radians([28.0, 28.0, 78.0, 78.0])                # the foot's place round the hip, seen from above: 0 is straight ahead, 90 straight out
AZ1 = np.radians([128.0, 128.0, 166.0, 166.0])
EL_DOWN = np.radians(-27.0)                               # the sweep runs this far below level: on land that puts the feet under the shell and lifts it
EL_LIFT = np.radians(30.0)                                # the foot's arc on its way forward
STROKE = 1.0                                              # strokes a second, unloaded, at full effort
WALK = .45                                                # a foot that has a hold is drawn back this much slower than it rows: deliberate, 15 cm/s unloaded,
                                                          # 3 to 5 under the load of walking (the view's note), 1 or less hauling its weight up
STRONG = np.array([.85, .85, 1.0, 1.0])                   # a leg's greatest pull, as a share of the turtle's weight (GUESS: it can hang on its front two)
HILL = .25                                                # the curvature of a muscle's force-speed curve (Hill 1938: 0.15 to 0.35)
SPRING, DAMP = 30.0, 1.6                                  # a holding leg along the ground: weights per metre of stretch, weights per m/s
STAND, STAND_DAMP, CARRY = 25.0, 3.0, .45                 # a holding leg off the ground: it holds its hip STAND_AT above its hold, with at most CARRY of the weight
SIDEWAYS = .25                                            # a holding leg's stiffness across the shell, as a share of that along it
RAISE = .06                                               # metres a second: how fast a leg lifts or lowers the shell on its hold, unloaded
STAND_AT = .10                                            # shell lengths: the hip above the foot's hold when it walks: the plastron a thumb clear of the ground
INWARD = .78                                              # how far the feet come in under the shell when it feels something under or before it
HOOK = np.array([.60, .60, .45, .45])                     # what claws hold along the surface with no weight on them, as a share of weight (wood, rock)
GRIP = 1.0                                                # a clawed foot's friction on what it stands on
AFLOAT_PULL = .10                                         # weightless in the water a leg pulls with this share of its strength; the more of the
                                                          # shell is out, the more it must carry and the harder the legs work (GUESS at the floor)
TENSE = .35                                               # seconds for a leg to come to its full pull on a new hold (turtle muscle is slow)
LONE = 3.0                                                # seconds a foot keeps a hold that its partner across never joins
PULL_OFF = .15                                            # how hard claws hold against being lifted straight off, as a share of weight
LIFT_MOST = np.radians(62.0)                              # how much higher the front feet reach when the front of the shell is stopped
# -- contact of the shell with what it lies on
RUB = {"sand": .55, "wood": .45, "rock": .45, "glass": .12}        # friction of wet shell
GIVE = .004                                               # metres a point sinks in under a third of the turtle's weight


def _contacts():
    """The points of the shell that can touch something: the plastron's middle line and edges, the rim, the sides, the top."""
    pts = [(0, FLOOR_Y, z) for z in (-.36, -.12, .12, .36)]
    pts += [(s * .24, FLOOR_Y + .012, z) for s in (-1, 1) for z in (-.30, -.10, .10, .30)]
    pts += [(0, RIM_Y, -.50), (0, RIM_Y, .50)] + [(s * .21, RIM_Y, z) for s in (-1, 1) for z in (-.43, .43)]
    pts += [(-.38, RIM_Y, .04), (.38, RIM_Y, .04), (0, RIM_Y + DOME, .02)]
    return np.array(pts, float)


TOUCH = _contacts()
FRONT = np.array([0, 4, 8, 12, 14, 16])                   # of TOUCH: the points that meet what the turtle walks into
N_STA, HEAD_AT, FEET, CON = len(STA), len(STA), len(STA) + 1, len(STA) + 5
PER = CON + len(TOUCH)


def hill(load):
    """How fast a muscle shortens under a load (a share of the most it can hold), as a share of its unloaded speed."""
    load = np.clip(load, 0, 1)
    return (1 - load) / (1 + load / HILL)


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def yawed(yaw, pitch=0.0):
    """A body's axes (columns right, up, tail) looking along `yaw` (0: away from the glass, +90 degrees: to the viewer's right), nose up by `pitch`."""
    c, s, cp, sp = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch)
    fwd = np.array([s * cp, sp, -c * cp])
    right = np.array([c, 0.0, s])
    return np.stack([right, np.cross(-fwd, right), -fwd], 1)


# ---------------------------------------------------------------------------------------------------------------- what an enclosure is made of

@njit(cache=True, fastmath=True)
def _touch(P, H, u0, d0, cell, capA, capB, capR, rockC, rockR, rockRot, box, hard, depth, way, kind):
    """Pool.touch, compiled: the ground from its grid, then every log, rock and wall; the deepest wins."""
    nd, nu = H.shape
    for i in range(len(P)):
        x, y, z = P[i, 0], P[i, 1], P[i, 2]
        gu, gd = min(max((x - u0) / cell, 1.0), nu - 3.0), min(max((-z - d0) / cell, 1.0), nd - 3.0)
        j, k = int(gu), int(gd)
        fu, fd = gu - j, gd - k
        h = (H[k, j] * (1 - fu) + H[k, j + 1] * fu) * (1 - fd) + (H[k + 1, j] * (1 - fu) + H[k + 1, j + 1] * fu) * fd
        hx = ((H[k, j + 1] - H[k, j]) * (1 - fd) + (H[k + 1, j + 1] - H[k + 1, j]) * fd) / cell
        hd = ((H[k + 1, j] - H[k, j]) * (1 - fu) + (H[k + 1, j + 1] - H[k, j + 1]) * fu) / cell      # per metre behind the glass: -z
        ny = 1 / np.sqrt(hx * hx + 1 + hd * hd)
        best, bx, by, bz, bk = (h - y) * ny, -hx * ny, ny, hd * ny, 0
        for c in range(len(capR)):
            ax, ay, az = capA[c, 0], capA[c, 1], capA[c, 2]
            ex, ey, ez = capB[c, 0] - ax, capB[c, 1] - ay, capB[c, 2] - az
            qx, qy, qz = x - ax, y - ay, z - az
            t = min(max((qx * ex + qy * ey + qz * ez) / (ex * ex + ey * ey + ez * ez), 0.0), 1.0)
            ox, oy, oz = qx - t * ex, qy - t * ey, qz - t * ez
            dist = max(np.sqrt(ox * ox + oy * oy + oz * oz), 1e-9)
            if capR[c] - dist > best:
                best, bx, by, bz, bk = capR[c] - dist, ox / dist, oy / dist, oz / dist, 1
        for c in range(len(rockC)):
            qx, qy, qz = x - rockC[c, 0], y - rockC[c, 1], z - rockC[c, 2]
            R = rockRot[c]
            lx, ly, lz = qx * R[0, 0] + qy * R[1, 0] + qz * R[2, 0], qx * R[0, 1] + qy * R[1, 1] + qz * R[2, 1], qx * R[0, 2] + qy * R[1, 2] + qz * R[2, 2]
            rx, ry, rz = rockR[c, 0], rockR[c, 1], rockR[c, 2]
            k0 = np.sqrt((lx / rx) ** 2 + (ly / ry) ** 2 + (lz / rz) ** 2)
            gx, gy, gz = lx / rx ** 2, ly / ry ** 2, lz / rz ** 2
            k1 = max(np.sqrt(gx * gx + gy * gy + gz * gz), 1e-9)
            d = -k0 * (k0 - 1) / k1
            if d > best:
                gx, gy, gz = gx / k1, gy / k1, gz / k1
                best, bk = d, 2
                bx, by, bz = R[0, 0] * gx + R[0, 1] * gy + R[0, 2] * gz, R[1, 0] * gx + R[1, 1] * gy + R[1, 2] * gz, R[2, 0] * gx + R[2, 1] * gy + R[2, 2] * gz
        if hard:
            B = box[0]
            back = min(max(-z / B, 0.0), 1.0)
            if z > best:                                                   # the glass
                best, bx, by, bz, bk = z, 0.0, 0.0, -1.0, 3
            if -B - z > best:
                best, bx, by, bz, bk = -B - z, 0.0, 0.0, 1.0, 3
            d = box[1] + (box[2] - box[1]) * back - x
            if d > best:
                best, bx, by, bz, bk = d, 1.0, 0.0, 0.0, 3
            d = x - (box[3] + (box[4] - box[3]) * back)
            if d > best:
                best, bx, by, bz, bk = d, -1.0, 0.0, 0.0, 3
        depth[i], kind[i] = best, bk
        way[i, 0], way[i, 1], way[i, 2] = bx, by, bz


class Pool:
    """One enclosure's solid things, from the sketch tool's own layout: what a point touches, how deep, and which way out."""

    CELL, U0, D0 = .005, -1.40, -.02

    def __init__(self, e: dict, wl: float):
        self.e, self.wl = e, wl
        self.room = S.Room(e, wl, animals=False)
        caps = [s for s in self.room.solids if s["k"] == "cap" and s["cls"] == S.SET and s["r"] >= .03]
        rocks = [s for s in self.room.solids if s["k"] == "ell" and s["cls"] == S.SET and s["r"].min() >= .05]
        self.capA, self.capB, self.capR = (np.array([c[k] for c in caps], float) for k in ("a", "b", "r"))
        self.rockC, self.rockR, self.rockRot = (np.array([c[k] for c in rocks], float) for k in ("c", "r", "rot"))
        us = self.U0 + self.CELL * np.arange(int(2.8 / self.CELL))
        ds = self.D0 + self.CELL * np.arange(int((e["back"] + .04) / self.CELL))
        gu, gd = np.meshgrid(us, ds)
        self.H = self.room.height(np.stack([gu.ravel(), 0 * gu.ravel(), -gd.ravel()], 1)).reshape(gu.shape)      # the ground, every 5 mm
        self.box = np.array([e["back"], e["left"][0], e["left"][1], e["right"][0], e["right"][1]], float)

    def top(self, u, d):
        """The height of the highest solid thing at (u, d behind the glass), and its slope along +u and along +d."""
        def one(u, d):
            ys = np.linspace(self.wl + .7, self.wl - .6, 521)
            dep = self.touch(np.stack([np.full(521, u), ys, np.full(521, -d)], 1), hard=False)[0]
            k = int(np.argmax(dep > 0))
            return float(ys[k] + dep[k]) if dep[k] > 0 else float(ys[-1])
        y = one(u, d)
        return y, (one(u + .03, d) - one(u - .03, d)) / .06, (one(u, d + .03) - one(u, d - .03)) / .06

    def touch(self, P, hard=True):
        """For points (m, 3): how deep each is in the nearest solid (metres, negative: clear), the way out, and what it is
        (0 sand, 1 wood, 2 rock, 3 glass or wall). `hard` False: only what a foot can hold (no glass, no walls)."""
        P = np.ascontiguousarray(P, np.float64)
        depth, way, kind = np.empty(len(P)), np.empty((len(P), 3)), np.empty(len(P), np.int64)
        _touch(P, self.H, self.U0, self.D0, self.CELL, self.capA, self.capB, self.capR, self.rockC, self.rockR, self.rockRot, self.box, hard, depth, way, kind)
        return depth, way, kind


# ---------------------------------------------------------------------------------------------------------------- the body

class Turtles:
    """`n` turtles in pieces[at]: the adapter that writes each one's slice of swim.Pieces from the shape it makes, and the legs' programme.
    Pieces of each: N_STA stations of the shell, the head, four feet, then the shell's touch points (which carry nothing; forces are put on them)."""

    WATER = ("mn", "mb", "kn", "kb", "kt", "sn", "sb", "kroll")

    def __init__(self, pieces: W.Pieces, at: slice, n: int, shell, rng):
        self.p, self.at, self.n = pieces, at, n
        self.L = np.broadcast_to(np.asarray(shell, float), (n,)).copy()
        L = self.L[:, None]
        k = {f: np.zeros((n, PER)) for f in W.Pieces.FIELDS}
        s = slice(0, N_STA)
        ds, wide, tall = STA_DS * L, STA_WIDE[None] * L, STA_TALL[None] * L
        body = RHO * FULL * wide * tall * ds
        k["mu"][:, s] = body
        k["mn"][:, s] = RHO * np.pi / 4 * tall ** 2 * ds
        k["mb"][:, s] = ROUND * RHO * np.pi / 4 * wide ** 2 * ds
        k["kn"][:, s] = .5 * RHO * CROSS * tall * ds
        k["kb"][:, s] = .5 * RHO * CROSS * wide * ds
        front = np.pi / 4 * (wide * tall).max(1, keepdims=True)
        k["kt"][:, s] = .5 * RHO * BLUNT * front / N_STA
        lost = lambda m: np.concatenate([np.maximum(m[:, :-1] - m[:, 1:], 0), m[:, -1:]], 1)      # noqa: E731
        k["sb"][:, s] = lost(ROUND * RHO * np.pi / 4 * wide ** 2)
        k["sn"][:, s] = lost(RHO * np.pi / 4 * tall ** 2)
        k["kroll"][:, s] = ROLL_DRAG * .5 * RHO * CROSS * wide ** 4 / 32 * ds
        self.roll_body = np.zeros((n, PER))
        self.roll_water = np.zeros((n, PER))
        self.roll_body[:, s] = body * (wide ** 2 + tall ** 2) / 16
        self.roll_water[:, s] = RHO * np.pi / 128 * (wide ** 2 - tall ** 2) ** 2 * ds
        h = HEAD_AT                                                                                 # the head and neck: a small plate both ways
        hl, hh, hw = (NECK * .6 + HEAD) * self.L, .09 * self.L, .11 * self.L
        k["mu"][:, h] = RHO * .8 * hl * hh * hw
        k["mn"][:, h] = RHO * np.pi / 4 * hh ** 2 * hl
        k["mb"][:, h] = RHO * np.pi / 4 * hw ** 2 * hl
        k["kn"][:, h] = .5 * RHO * 1.1 * hl * hh
        k["kb"][:, h] = .5 * RHO * 1.1 * hl * hw
        f = slice(FEET, FEET + 4)                                                                   # the feet: plates, broadside in the sweep
        area = FOOT_AREA[None] * L ** 2
        k["mu"][:, f] = RHO * area * .05 * L
        k["mn"][:, f] = RHO * np.pi / 4 * area * .12 * L
        k["kn"][:, f] = .5 * RHO * 1.2 * area
        k["kb"][:, f] = .5 * RHO * .12 * area
        k["kt"][:, f] = .5 * RHO * .05 * area
        self.base = k
        for name in ("mu",):
            getattr(pieces, name)[at] = k[name].ravel()
        self.mass = k["mu"].sum(1)
        self.weight = self.mass * W.G
        # the legs' programme
        self.mode = np.tile([0, 1, 1, 0], (n, 1))                 # 0: the sweep back; 1: the foot coming forward. Diagonal pairs together
        self.s = np.tile([0.0, 0.0, 0.0, 0.0], (n, 1)) + rng.uniform(0, .3, (n, 1))
        self.amp = np.ones((n, 4))                                # each leg's sweep as a share of the full one
        self.backing = np.zeros((n, 4))                           # 0..1: the foot spread on its way forward and folded on its way back (to turn on the spot)
        self.tilt = np.zeros(n)                                   # the front feet's stroke tilted to press down (nose up), the hind feet's the other way
        self.lift = np.zeros(n)                                   # the front feet reaching higher
        self.go = np.zeros(n)                                     # effort, 0..1
        self.sprawl = np.zeros(n)                                 # hind legs let go and stretched out behind (lying in the warm)
        self.feel = np.zeros(n)                                   # 0..1: it feels something solid: the feet come in under the shell to find it
        self.drop = np.zeros((n, 4))                              # radians: a foot let down further, feeling for the ground, while the turtle is still
        self.held = np.zeros((n, 4), bool)                        # the foot has a hold
        self.hold = np.zeros((n, 4, 3))                           # where, in the world
        self.way = np.zeros((n, 4, 3))                            # the surface's way out there
        self.on = np.zeros((n, 4), int)                           # what it is
        self.slack = np.zeros((n, 4, 3))                          # a foot let go, on its way back to where the programme has it
        self.load = np.zeros((n, 4))                              # each leg's pull as a share of its strength, last step
        self.slip = np.zeros((n, 4))                              # seconds the hold has been asked for more than it bears
        self.stall = np.zeros((n, 4))                             # seconds the leg has pulled on its hold and got nowhere
        self.high = np.zeros((n, 4))                              # metres: how high above its hold the leg now holds its hip
        self.alone = np.zeros((n, 4))                             # seconds a leg has held while its partner across has not
        self.ease = np.zeros((n, 4, 3))                           # body frame: at rest a holding leg goes slack to where its foot is; it tightens again to go on
        self.turn = np.zeros(n)                                   # -1..1: on a hold, the legs on the outside of the turn sweep faster
        self.side = np.zeros(n)                                   # shell lengths: the feet set down to one side and swept across (a step sideways, uphill)
        self.fresh = np.zeros((n, 4), bool)                       # the foot has just let go: it starts back from exactly where it is
        self.tense = np.zeros((n, 4))                             # 0..1: how far the leg's pull has built up on this hold
        self.bear = np.zeros((n, 4))                              # each leg's push off the ground as a share of what it carries, last step
        self.pull = np.zeros((n, 4, 3))                           # newtons on the shell from each leg, last step
        # the neck
        self.out = np.full(n, .7)                                 # how far the neck is out, 0..1
        self.look = np.zeros((n, 2))                              # the head turned right, and up (radians)
        self.foot = np.zeros((n, 4, 3))                           # where each foot is, body frame, metres
        self.spread = np.ones((n, 4))
        self.wet = np.ones((n, PER))
        self.under = np.ones(n)                                   # how much of the shell is under water
        self.where()

    # -- the legs

    def _dir(self, az, el):
        return np.stack([SIDE * np.sin(az) * np.cos(el), np.sin(el), -np.cos(az) * np.cos(el)], -1)

    def where(self):
        """Where the programme has each foot now (body frame, metres), its angles, and how spread it is."""
        g = (1 - np.cos(np.pi * np.clip(self.s, 0, 1))) / 2
        u = np.where(self.mode == 0, g, 1 - g)                                       # 0 at full reach, 1 at the end of the sweep
        arc = np.sin(np.pi * np.clip(self.s, 0, 1)) * (self.mode == 1)
        mid, half = (AZ0 + AZ1) / 2, (AZ1 - AZ0) / 2
        az = mid + half * self.amp * (2 * u - 1)
        front = np.array([1.0, 1.0, 0.0, 0.0])
        el = EL_DOWN + (self.lift[:, None] * front) * (1 - u) + EL_LIFT * arc + self.tilt[:, None] * (front * 2 - 1) * (.5 - u) * .9 - self.drop
        ext = 1 - .30 * arc
        sp = self.sprawl[:, None] * (1 - front)                                      # hind legs out behind, flat
        az = az + (np.radians(170.0) - az) * sp
        el = el + (np.radians(-8.0) - el) * sp
        self.az, self.el = az, el
        fold = np.minimum(arc * 1.6, 1)                                              # 1 through the middle of the way forward
        self.spread = np.clip(1 - .78 * (fold * (1 - self.backing) + (1 - fold) * self.backing), .22, 1)
        reach = (LEG * ext)[..., None] * self._dir(az, el)
        inn = self.feel[:, None] * (1 - sp)
        reach[..., 0] *= 1 - INWARD * inn
        reach[..., 0] += self.side[:, None] * (1 - 2 * u)
        hip = np.broadcast_to(HIP, reach.shape).copy()
        hip[..., 0] -= SIDE * .07 * inn
        self.set = (hip + reach) * self.L[:, None, None]
        return self.set

    def advance(self, dt):
        """The programme goes on: the sweep at the speed its load allows, the foot forward at its own speed; who may lift a foot now."""
        go = self.go[:, None]
        anyheld = self.held.any(1)
        pace = np.where(anyheld[:, None], np.where(self.held, WALK, .45), 1.0)          # with a hold, every leg goes at the walking pace
        # the legs that hold sweep together, at the pace the load on all of them allows (each at its own, they pull against each other)
        shared = (self.load * self.held).sum(1) / np.maximum(self.held.sum(1), 1)
        speed = hill(np.where(self.held, shared[:, None], 0.0))
        # a leg with a hold does not pull until its partner across has one too, or has felt for one and found none: or the turtle swings round
        partner = self.held[:, [1, 0, 3, 2]]
        self.alone = np.where(self.held & ~partner, self.alone + dt, 0.0)
        speed = np.where(self.held & ~partner & (self.alone < 1.4), 0.0, speed)
        steer = np.where(self.held, np.clip(1 + .5 * self.turn[:, None] * np.array([1.0, -1.0, 1.0, -1.0]), .5, 1.5), 1.0)
        rate = np.where(self.mode == 0, 2 * STROKE * go * speed * pace * steer / np.maximum(self.amp, .3),
                        2 * STROKE * 1.25 * np.maximum(go, .5) * np.where(anyheld[:, None], .6, 1.0))
        # a hold that the leg cannot move the shell from is given up after a while, and the foot reaches again
        self.stall = np.where(self.held & (speed < .08) & (go > .5) & (partner | (self.alone >= 1.4)), self.stall + dt, 0.0)
        for j in range(4):
            tired = self.stall[:, j] > 1.5
            if tired.any():
                self.let_go(tired, j)
                self.mode[tired, j], self.s[tired, j], self.stall[tired, j] = 1, 0.0, 0.0
        for j in range(4):                                                           # a hold nobody joins is only a touch: the foot goes on
            lone = self.held[:, j] & (self.alone[:, j] > LONE)
            if lone.any():
                self.let_go(lone, j)
                self.mode[lone, j], self.s[lone, j], self.alone[lone, j] = 1, 0.0, 0.0
        rate = np.where((self.mode == 0) & (self.sprawl[:, None] > .5) & (np.arange(4) >= 2), 0.0, rate)
        self.s = np.minimum(self.s + rate * dt, 1.0)
        anyheld = self.held.any(1)
        done = self.s >= 1.0
        for j in range(4):
            back = done[:, j] & (self.mode[:, j] == 1)
            self.mode[back, j], self.s[back, j] = 0, 0.0
            # a foot on land lifts only when its partner across is down and at most one other foot is in the air
            up = done[:, j] & (self.mode[:, j] == 0) & ~back & (self.go > .02)
            air = (self.mode == 1).sum(1)
            ok = ~anyheld | ((self.mode[:, j ^ 1] == 0) & (air < 2))
            up &= ok
            if up.any():
                self.let_go(up, j)
                self.mode[up, j], self.s[up, j] = 1, 0.0
        self.slack *= np.exp(-dt / .20)
        for j in (2, 3):                                                             # lying in the warm, the hind feet let go
            self.let_go((self.sprawl > .3) & self.held[:, j], j)
        # still, on something solid: a foot with no hold is let down until it finds one; moving again, it is taken up
        still = (self.go < .05)[:, None] & (self.feel > .5)[:, None] & ~self.held & (self.mode == 0) & ~((self.sprawl > .5)[:, None] & (np.arange(4) >= 2))
        self.drop = np.clip(self.drop + np.where(still, .9 * dt, np.where(self.held, 0.0, -2.5 * dt)), 0, np.radians(55.0))

    def let_go(self, who, j):
        w = who & self.held[:, j]
        if w.any():
            self.slack[w, j] = self.foot[w, j] - self.set[w, j]
            self.held[w, j] = False
            self.fresh[w, j] = True
        self.load[who, j], self.slip[who, j] = 0.0, 0.0

    # -- the pieces

    def shape(self, swim: W.Swim, who, wl):
        """Write this step's pieces: where each is, which way it faces, and how much water each still moves (what is out of the water moves none)."""
        n, L = self.n, self.L[:, None]
        X, R = swim.X[who], swim.R[who]
        self.where()
        if self.fresh.any():                                     # the programme may have moved on (a hold given up in mid sweep): the foot does not jump
            self.slack[self.fresh] = self.foot[self.fresh] - self.set[self.fresh]
            self.fresh[:] = False
        foot = self.set + self.slack
        if self.held.any():
            pinned = np.einsum("nji,nkj->nki", R, self.hold - X[:, None])
            foot = np.where(self.held[..., None], pinned, foot)
        self.foot = foot
        r, t, nn, b = (np.zeros((n, PER, 3)) for _ in range(4))
        t[..., 2], nn[..., 0], b[..., 1] = 1, 1, 1
        r[:, :N_STA, 1], r[:, :N_STA, 2] = STA_MID[None] * L, STA[None] * L
        nd = self.neck_dir()
        r[:, HEAD_AT] = NECK_AT * L + nd * ((self.out * NECK * .6 + HEAD * .5) * self.L)[:, None]
        t[:, HEAD_AT] = -nd
        side = np.cross(nd, [0.0, 1.0, 0.0])
        side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-9)
        nn[:, HEAD_AT], b[:, HEAD_AT] = side, np.cross(-nd, side)
        d = self._dir(self.az, self.el)
        face = np.stack([SIDE * np.cos(self.az), 0 * self.az, np.sin(self.az)], -1)                  # the web faces along the sweep
        r[:, FEET:FEET + 4], t[:, FEET:FEET + 4], nn[:, FEET:FEET + 4] = foot, d, face
        b[:, FEET:FEET + 4] = np.cross(d, face)
        r[:, CON:] = TOUCH[None] * L[:, None]
        # how much of each piece is out of the water
        y = X[:, None, 1] + np.einsum("nj,nkj->nk", R[:, 1], r)
        tallv = (np.abs(R[:, 1, 1])[:, None] * STA_TALL[None] / 2 + .7 * np.abs(R[:, 1, 0])[:, None] * STA_WIDE[None] / 2 + np.abs(R[:, 1, 2])[:, None] * STA_DS / 2) * L
        half = np.full((n, PER), 1e-3)
        half[:, :N_STA] = tallv
        half[:, HEAD_AT] = .05 * self.L
        half[:, FEET:FEET + 4] = .03 * L
        self.wet = 1 - np.clip((y + half - wl) / (2 * half), 0, 1)
        self.under = (self.wet[:, :N_STA] * self.base["mu"][:, :N_STA]).sum(1) / self.base["mu"][:, :N_STA].sum(1)
        p, at = self.p, self.at
        for f in self.WATER:
            v = self.base[f] * self.wet
            if f == "kn":
                v[:, FEET:FEET + 4] *= self.spread
            getattr(p, f)[at] = v.ravel()
        p.iroll[at] = (self.roll_body + self.roll_water * self.wet).ravel()
        for name, a in (("r", r), ("t", t), ("n", nn), ("b", b)):
            getattr(p, name)[at] = a.reshape(-1, 3)
        return r

    def neck_dir(self):
        yaw, up = self.look[:, 0], self.look[:, 1]
        return np.stack([np.sin(yaw) * np.cos(up), np.sin(up), -np.cos(yaw) * np.cos(up)], 1)


class Contacts:
    """The shell's touch points on solids: a spring out of the solid, and friction that truly sticks (each point remembers where it took hold and
    is pulled back there, up to what friction bears; past that it slides and the memory follows)."""

    def __init__(self, n):
        self.at = np.zeros((n, len(TOUCH), 3))
        self.has = np.zeros((n, len(TOUCH)), bool)

    def forces(self, P, V, depth, way, kind, weight, dt):
        """P, V (n, k, 3): the points and their velocities; -> newtons on each."""
        stiff = (weight / 3 / GIVE)[:, None]
        damp = 2 * np.sqrt(stiff * (weight / W.G / 3)[:, None]) * .7
        vn = np.einsum("nki,nki->nk", V, way)
        press = np.where(depth > 0, np.maximum(stiff * depth - damp * vn, 0), 0.0)
        on = depth > 0
        new = on & ~self.has
        self.at[new] = P[new]
        self.has = on
        d = P - self.at
        d -= np.einsum("nki,nki->nk", d, way)[..., None] * way
        vt = V - vn[..., None] * way
        f = -stiff[..., None] * d - (.5 * damp)[..., None] * vt
        mu = np.array([RUB["sand"], RUB["wood"], RUB["rock"], RUB["glass"]])[kind]
        cap = mu * press
        size = np.linalg.norm(f, axis=-1)
        over = size > cap
        f = np.where(over[..., None], f * (cap / np.maximum(size, 1e-9))[..., None], f)
        slide = on & over                                                                    # it slides: the memory follows, a spring's length behind
        self.at[slide] = (P + (f + (.5 * damp)[..., None] * vt) / stiff[..., None])[slide]
        return np.where(on[..., None], press[..., None] * way + f, 0.0)


# ---------------------------------------------------------------------------------------------------------------- what a turtle wants

class Mind:
    """One turtle's urges and reflexes. It decides what the legs, neck and lungs do; never where the shell goes."""

    def __init__(self, urge, rng, pool: Pool, warm, shell):
        self.urge, self.rng, self.pool, self.warm, self.L = urge, rng, pool, np.asarray(warm, float), shell
        self.goal = None
        self.t, self.debt, self.limit, self.until = 0.0, 0.0, rng.uniform(1.4, 2.6), 0.0
        self.work, self.worked = 0.0, 0.0
        self.heaving = True
        self.air = 0.0                                           # weight less buoyancy, as a share of weight: what the lungs hold
        self.next_look, self.gaze = rng.uniform(1, 6), np.zeros(2)
        self.breath = rng.uniform(25, 70)                        # seconds until it wants air
        self.hang = 0.0
        self.bump, self.stuck = 0.0, 0.0
        self.way_up, self.found, self.swum, self.turned = None, False, 0.0, 0.0

    def rest(self, effort):
        """How long it holds still after a heave: its breath back, drawn afresh each time (the film: 2 to 20 s between heaves)."""
        return float(np.clip(self.rng.lognormal(np.log(2.4), .75), 1.0, 20.0) * np.clip(effort, 0, 1))

    def somewhere(self):
        """A place in the pool's open water, for a turtle that roams."""
        e, wl = self.pool.e, self.pool.wl
        for _ in range(60):
            u = self.rng.uniform(e["left"][0] + .25, e["right"][0] - .25)
            d = self.rng.uniform(.14, e["back"] - .3)
            p = np.array([[u, wl, -d]])
            floor = float(self.pool.room.height(p)[0])
            if floor < wl - .22:
                y = self.rng.uniform(floor + .10, wl - .07)
                q = np.array([[u, y, -d]])
                if self.pool.touch(q)[0][0] < -.12:
                    return q[0]
        return np.array([0.0, wl - .15, -.3])

    def think(self, dt, X, R, xi, body: Turtles, i, effort, bumped):
        """-> (go, turn, pitch wanted, lungs wanted, neck out, look)."""
        self.t += dt
        wl = self.pool.wl
        fwd = -R[:, 2]
        yaw, pitch = np.arctan2(fwd[0], -fwd[2]), np.arcsin(np.clip(fwd[1], -1, 1))
        under, held = body.under[i], body.held[i]
        afloat = under > .5 and held.sum() < 2                   # one foot touching something is still swimming
        self.breath -= dt
        # -- urges
        if self.urge == "roam":
            if self.breath < 0:
                self.urge, self.hang = "breathe", self.rng.uniform(3, 7)
            elif self.goal is None or np.linalg.norm(self.goal - X) < .16 or self.t > self.until or (self.bump > .6 and self.t > self.turned):
                self.goal, self.until = self.somewhere(), self.t + self.rng.uniform(8, 20)      # there, or tired of it, or stopped by something
                self.turned = self.t + 2.5
        if self.urge == "breathe":
            self.goal = np.array([X[0] + .3 * fwd[0], wl + .05, X[2] + .3 * fwd[2]])
            if X[1] > wl - .14 * self.L:
                self.hang -= dt
                if self.hang < 0:
                    self.urge, self.goal, self.breath = "roam", None, self.rng.uniform(40, 90)
        if self.urge == "bask":
            # it knows its log: afloat and away from it, it swims first to where the log runs down into the water, and climbs from there
            self.swum = self.swum + dt if afloat else 0.0
            if self.way_up is not None:
                if not afloat or float(np.hypot(*(self.way_up - X)[[0, 2]])) < .12:
                    self.found = True
                elif self.swum > 25.0:                         # long adrift again: back to the way up
                    self.found = False
            self.goal = self.warm if (self.found or self.way_up is None) else self.way_up
            near = float(np.hypot(*(self.warm - X)[[0, 2]]))
            self.stuck = self.stuck + dt if (under < .03 and np.linalg.norm(xi[:3]) < .01) else 0.0
            if under < .03 and (near < .14 or (near < .5 and self.stuck > 25.0)):          # warm enough, or it can get no nearer: it lies where it is
                self.urge = "lie"
        if self.urge == "lie":
            go, turn, want_pitch, air = 0.0, 0.0, 0.0, 0.0
            body.turn[i], body.side[i] = 0.0, 0.0
            body.sprawl[i] = min(body.sprawl[i] + dt / 2.5, 1.0)
        else:
            to = self.goal - X
            flat = float(np.hypot(to[0], to[2]))
            err = wrap(np.arctan2(to[0], -to[2]) - yaw)
            turn = float(np.clip(1.6 * err, -1, 1))
            roll = float(np.arcsin(np.clip(R[1, 0], -1, 1)))
            if not afloat:                                       # on something: it turns and steps toward the side that is higher, and so stays on a log
                turn = float(np.clip(turn + np.clip(1.2 * roll, -.7, .7), -1, 1))
            body.side[i] += ((0.0 if afloat else float(np.clip(.3 * roll, -.10, .10))) - body.side[i]) * min(dt / .5, 1)
            body.turn[i] = 0.0 if afloat else turn
            if afloat:
                # rise or sink by the air it holds; pitch by where the air sits and how the front feet stroke
                level = min(self.goal[1], wl - .10 * self.L)
                air = float(np.clip(.04 * np.tanh((X[1] - level) / .06) + .12 * xi[1], -.035, .035))
                want_pitch = float(np.clip(np.arctan2(level - X[1], max(flat, .25)), -.5, .5))
                go = .8 if flat > .3 else .5
                if self.urge == "breathe":
                    go = .25 if X[1] < wl - .2 * self.L else 0.0
                    turn = 0.0
            else:
                air, want_pitch = 0.0, 0.0
                # effort is paid for: the legs' pull as a share of its weight runs up a debt; at its limit it holds still and gets its breath back
                if self.heaving:
                    self.debt += effort * dt
                    self.work += effort * dt
                    self.worked += dt
                    if self.debt > self.limit:
                        self.heaving = False
                        self.until = self.t + self.rest(self.work / max(self.worked, 1e-6))
                elif self.t > self.until:
                    self.heaving, self.debt, self.limit, self.work, self.worked = True, 0.0, self.rng.uniform(1.4, 2.6), 0.0, 0.0
                go = 1.0 if self.heaving else 0.0
        self.air += float(np.clip(air - self.air, -dt * .03, dt * .03))
        # -- reflexes of the legs
        mid = turn
        body.amp[i] = np.clip(1 + np.array([1, -1, 1, -1]) * .75 * mid, .25, 1.0)
        inner = np.array([-1, 1, -1, 1]) * np.sign(mid) > 0                              # the legs on the inside of the turn
        body.backing[i] = np.where(inner & afloat, np.clip((abs(mid) - .3) / .4, 0, 1), 0.0)
        body.amp[i] = np.where(body.backing[i] > .3, .9, body.amp[i])
        body.go[i] += (go - body.go[i]) * min(dt / .25, 1)
        body.tilt[i] = float(np.clip(1.5 * (want_pitch - pitch), -.5, .5)) if afloat else 0.0
        # the front of the shell is stopped by something: reach higher
        self.bump += ((1.0 if bumped else 0.0) - self.bump) * min(dt / .3, 1)
        body.lift[i] = float(np.clip(body.lift[i] + (1.1 if self.bump > .5 and go > 0 else -.35) * dt, 0, LIFT_MOST))
        # -- the neck: out toward where it is going when it works; when still, it looks round now and then, quickly, and holds
        if go > .1:
            out = 1.0
            look = np.array([np.clip(.6 * turn, -.6, .6), np.clip(.25 + .5 * body.lift[i] - .3 * pitch + (0.0 if afloat else .15), -.2, .9)])
            self.next_look = self.t + self.rng.uniform(2, 8)
        else:
            out = .85 if self.urge in ("lie", "breathe") or not afloat else .6
            if self.t > self.next_look:
                self.gaze = np.array([self.rng.uniform(-.75, .75), self.rng.uniform(.15, .55)])
                self.next_look = self.t + self.rng.uniform(5, 20)
            look = self.gaze if (self.gaze != 0).any() else np.array([0.0, .3])
        body.out[i] += (out - body.out[i]) * min(dt / .6, 1)
        body.look[i] += np.clip(look - body.look[i], -dt * 2.5, dt * 2.5)
        return want_pitch if afloat else None


# ---------------------------------------------------------------------------------------------------------------- the world

CASTS = {
    # each: (room 0 south / 1 north, where (u, metres above the waterline, metres behind the glass), yaw in degrees, urge, shell in metres)
    "clip": [
        (0, (-.72, -.10, .26), -25.0, "bask", .36),         # the one that climbs: from the cove, close to the glass, to the log's sunk end and up
        (0, (.64, .30, .455), 100.0, "lie", .33),           # one already up on the log, by the bank
        (1, (-.55, -.20, .22), 80.0, "roam", .36),          # one that swims, along the glass
    ],
    "clipB": [
        (0, (-.85, -.10, .64), 82.0, "bask", .36),          # the one that climbs, starting at the log's sunk end
        (0, (.64, .30, .455), 100.0, "lie", .33),
        (1, (-.55, -.20, .22), 80.0, "roam", .36),
    ],
    "one": [(0, (-.72, -.10, .26), 20.0, "bask", .36)],
    "ramp": [(0, (-.85, -.10, .64), 82.0, "bask", .36)],          # along the log from its sunk end
    "flank": [(0, (-.45, -.10, .20), 60.0, "bask", .36)],         # at the log's near side
    "beach": [(1, (.10, -.12, .50), 60.0, "bask", .38)],
    "swim": [(1, (-.55, -.20, .30), 80.0, "roam", .36)],
    "three": [(0, (-.85, -.10, .64), 82.0, "bask", .36), (1, (.10, -.12, .50), 60.0, "bask", .38), (1, (-.55, -.20, .22), 80.0, "roam", .36)],
}


WAY_UP = {0: (-.88, .64)}                      # (u, metres behind the glass): the water just off the sunk end of the south pool's log


def warm_place(e, wl):
    """Where a turtle lies in the warm: under the first lamp, on whatever is there."""
    (u, y, d), _ = e["lamps"][0]
    return np.array([u, wl + .25, -d])


class World:
    """Every turtle of both enclosures: one swim.Pieces, one swim.Swim. step(dt) is everything."""

    def __init__(self, cast="clip", seed=5):
        ps = S.panes()
        self.wl = float(-ps[S.SCREENS[0]]["height"] / 2 + S.WATER_SHARE * ps[S.SCREENS[0]]["height"])
        self.pools = [Pool(S.SOUTH, self.wl), Pool(S.NORTH, self.wl)]
        rows = CASTS[cast] if isinstance(cast, str) else cast
        n = len(rows)
        self.n, self.room = n, np.array([r[0] for r in rows])
        self.rng = np.random.default_rng(seed)
        self.p = W.Pieces(np.repeat(np.arange(n), PER))
        self.body = Turtles(self.p, slice(0, n * PER), n, [r[4] for r in rows], self.rng)
        X = np.array([[r[1][0], self.wl + r[1][1], -r[1][2]] for r in rows])
        R = np.array([yawed(np.radians(r[2])) for r in rows])
        for i, r in enumerate(rows):                              # a turtle that starts out of the water starts lying on whatever is there
            if r[3] == "lie":
                y, su, sd = self.pools[r[0]].top(r[1][0], r[1][2])
                yaw = np.radians(r[2])
                pitch = np.arctan(su * np.sin(yaw) + sd * np.cos(yaw))
                R[i] = yawed(yaw, pitch)
                X[i, 1] = y + (.139 * np.cos(pitch) + .004) * r[4]
        self.swim = W.Swim(self.p, X, R, sink=np.zeros(n), righting=np.zeros(n))
        self.who = np.arange(n)
        self.minds = [Mind(r[3], np.random.default_rng([seed, i]), self.pools[r[0]], warm_place(self.pools[r[0]].e, self.wl), r[4]) for i, r in enumerate(rows)]
        for i, r in enumerate(rows):
            if r[0] in WAY_UP and r[3] == "bask":
                u, d = WAY_UP[r[0]]
                self.minds[i].way_up = np.array([u, self.wl - .10, -d])
                self.minds[i].found = float(np.hypot(X[i, 0] - u, X[i, 2] + d)) < .15
        self.contacts = Contacts(n)
        self.effort, self.bumped = np.zeros(n), np.zeros(n, bool)
        self.t = 0.0
        self.pressed = 0.0
        for i, r in enumerate(rows):                              # a turtle that starts out of the water starts lying there: let it down gently
            if r[3] == "lie":
                self.body.sprawl[i] = 1.0
        self.body.shape(self.swim, self.who, self.wl)

    def step(self, dt):
        sw, b, p, n = self.swim, self.body, self.p, self.n
        X, R, xi = sw.X, sw.R, sw.xi
        # -- what each wants
        couple = np.zeros(n)
        for i, m in enumerate(self.minds):
            wp = m.think(dt, X[i], R[i], xi[i], b, i, self.effort[i], self.bumped[i])
            fwd = -R[i][:, 2]
            pitch = np.arcsin(np.clip(fwd[1], -1, 1))
            if wp is not None:                                    # afloat: the air shifted forward or back in the lungs
                rate = float(R[i][:, 0] @ xi[i, 3:])
                couple[i] = np.clip(.030 * wp + .05 * (wp - pitch) - .012 * rate, -.022, .022) * b.weight[i]
            sw.sink[i] = m.air * b.weight[i] * b.under[i]
        sw.righting[:] = b.weight * METACENTRE * b.L * b.under
        b.advance(dt)
        r = b.shape(sw, self.who, self.wl)
        # -- where the pieces are and how they move
        P = X[:, None] + np.einsum("nij,nkj->nki", R, r)
        V = xi[:, None, :3] + np.cross(xi[:, None, 3:], P - X[:, None])
        hips = X[:, None] + np.einsum("nij,kj->nki", R, HIP) * b.L[:, None, None]
        push = np.zeros((n, PER, 3))
        push[:, :, 1] -= b.base["mu"] * W.G * (1 - b.wet)                       # out of the water a piece weighs what it weighs
        push[:, 0, 1] += couple / (STA[-1] - STA[0]) / b.L
        push[:, N_STA - 1, 1] -= couple / (STA[-1] - STA[0]) / b.L
        # -- feet: take a hold where the programme's foot meets something; a held leg pulls the shell toward where the programme has the foot
        self.effort[:] = 0
        for k, pool in enumerate(self.pools):
            here = np.flatnonzero(self.room == k)
            if not len(here):
                continue
            feet = P[here, FEET:FEET + 4].reshape(-1, 3)
            depth, way, kind = pool.touch(feet, hard=False)
            depth, way, kind = depth.reshape(-1, 4), way.reshape(-1, 4, 3), kind.reshape(-1, 4)
            free = ~b.held[here]
            lying = (b.sprawl[here] > .5)[:, None] & (np.arange(4) >= 2)[None]
            may = free & ((b.mode[here] == 0) | (b.s[here] > .7)) & (depth > 0) & ~lying
            if may.any():
                ii, jj = np.nonzero(may)
                b.held[here[ii], jj] = True
                b.hold[here[ii], jj] = feet.reshape(-1, 4, 3)[ii, jj] + depth[ii, jj, None] * way[ii, jj]
                b.way[here[ii], jj], b.on[here[ii], jj] = way[ii, jj], kind[ii, jj]
                b.slip[here[ii], jj] = 0.0
                b.high[here[ii], jj] = np.einsum("ki,ki->k", hips[here[ii], jj] - b.hold[here[ii], jj], way[ii, jj])
            # the glass: a free foot folds against it
            # the shell on solids
            pts = P[here, CON:].reshape(-1, 3)
            d2, w2, k2 = pool.touch(pts)
            shape = (len(here), len(TOUCH))
            f = self.contacts_forces(here, pts.reshape(*shape, 3), V[here, CON:], d2.reshape(shape), w2.reshape(*shape, 3), k2.reshape(shape), dt)
            push[here, CON:] += f
            ahead = -R[here][:, :, 2]
            facing = np.einsum("nki,ni->nk", w2.reshape(*shape, 3)[:, FRONT], ahead)                     # -1: a wall straight ahead
            self.bumped[here] = ((d2.reshape(shape)[:, FRONT] > 0) & (facing < -.6)).any(1)
            touching = (d2.reshape(shape)[:, :12] > 0).any(1) | b.held[here].any(1)
            b.feel[here] = np.clip(b.feel[here] + np.where(touching, dt / .3, -dt / 1.5), 0, 1)
        held = b.held
        if held.any():
            Wt = b.weight[:, None]
            v_hip = xi[:, None, :3] + np.cross(xi[:, None, 3:], hips - X[:, None])
            # off the ground: the leg holds its hip a set height above its hold, as far as it can carry; claws hold a little against being lifted off
            high = np.einsum("nki,nki->nk", hips - b.hold, b.way)
            stand = (HIP[0, 1] - FLOOR_Y + (STAND_AT - (HIP[0, 1] - FLOOR_Y)) * b.go)[:, None] * b.L[:, None]      # still, it lies on its plastron
            roll = np.arcsin(np.clip(R[:, 1, 0], -1, 1))[:, None]                                     # the right side raised: the legs level the shell
            stand = stand - SIDE[None] * np.clip(.27 * roll, -.07, .07) * b.L[:, None]
            b.high = np.where(held, b.high + np.clip(stand - b.high, -RAISE * dt, RAISE * dt * b.go[:, None] * hill(b.bear)), 0.0)   # lifted at a walking pace
            stand = b.high
            b.tense = np.where(held, np.minimum(b.tense + dt / TENSE, 1.0), 0.0)
            power = np.clip(1.25 * (1 - b.under) + AFLOAT_PULL, AFLOAT_PULL, 1.0)[:, None] * b.tense    # weightless below the line, heavy above it
            fn = np.clip(STAND * Wt * (stand - high) - STAND_DAMP * Wt * np.einsum("nki,nki->nk", v_hip, b.way), 0.0, CARRY * Wt * power)                      # a leg pushes off the ground; it does not pull the shell down
            # along the ground: a spring from the hold to where the programme has the foot by now, as far as the leg is strong and the hold bears
            resting = (b.go < .05)[:, None, None] | ((b.s >= 1.0) & held)[..., None]          # at rest, or done and waiting its turn to lift: slack
            b.ease += (np.where(resting, b.foot - b.set, 0.0) - b.ease) * np.where(resting, min(dt / .6, 1), min(dt / .3, 1))
            b.ease = np.where(held[..., None], b.ease, 0.0)
            at_set = X[:, None] + np.einsum("nij,nkj->nki", R, b.set + b.ease)
            v_set = xi[:, None, :3] + np.cross(xi[:, None, 3:], at_set - X[:, None])
            ft = SPRING * Wt[..., None] * (b.hold - at_set) - DAMP * Wt[..., None] * v_set
            ft -= np.einsum("nki,nki->nk", ft, b.way)[..., None] * b.way
            # the sweep pulls along the shell's own length; sideways a sprawled leg only steadies (or the two sides would squeeze against each other)
            along = -R[:, None, :, 2] - np.einsum("ni,nki->nk", -R[:, :, 2], b.way)[..., None] * b.way
            along /= np.maximum(np.linalg.norm(along, axis=-1, keepdims=True), 1e-9)
            fa = np.einsum("nki,nki->nk", ft, along)[..., None] * along
            ft = fa + SIDEWAYS * (ft - fa)
            most = np.sqrt(np.maximum((STRONG[None] * Wt * power) ** 2 - fn ** 2, 1e-6))
            size = np.linalg.norm(ft, axis=-1)
            ft *= np.minimum(1, most / np.maximum(size, 1e-9))[..., None]
            cap = GRIP * np.maximum(fn, 0) + HOOK[None] * Wt * (b.on != 0)                   # claws hook wood and rock; on sand only friction
            st = np.linalg.norm(ft, axis=-1)
            over = st > cap
            ft *= np.minimum(1, cap / np.maximum(st, 1e-9))[..., None]
            f = np.where(held[..., None], ft + fn[..., None] * b.way, 0.0)
            push[:, FEET:FEET + 4] += f
            b.pull = f
            b.load = np.where(held, np.minimum(size / most, 1.0), 0.0)
            b.bear = np.where(held, np.clip(fn / np.maximum(CARRY * Wt * power, 1e-9), 0, 1), 0.0)
            b.slip = np.where(held & over, b.slip + dt, 0.0)
            self.effort = np.linalg.norm(f, axis=-1).sum(1) / b.weight
            # a hold is lost when it slips, or when the shell has gone on past the leg's reach
            far = np.linalg.norm(b.hold - hips, axis=-1) > 1.15 * LEG[None] * b.L[:, None]
            for j in range(4):
                gone = held[:, j] & ((b.slip[:, j] > .15) | far[:, j])
                if gone.any():
                    b.let_go(gone, j)
                    b.mode[gone, j], b.s[gone, j] = 1, 0.0
        else:
            b.load[:] = 0
            b.tense[:] = 0
        self.pressed = float(np.abs(push).max())
        sw.step(dt, push=push.reshape(-1, 3))
        self.t += dt

    def contacts_forces(self, here, P, V, depth, way, kind, dt):
        c = self.contacts
        sub = Contacts(len(here))
        sub.at, sub.has = c.at[here], c.has[here]
        f = sub.forces(P, V, depth, way, kind, self.body.weight[here], dt)
        c.at[here], c.has[here] = sub.at, sub.has
        return f

    def state(self):
        """What a film needs of this moment."""
        b, sw = self.body, self.swim
        P = sw.X[:, None] + np.einsum("nij,nkj->nki", sw.R, self.p.r.reshape(self.n, PER, 3))
        return {"X": sw.X.copy(), "R": sw.R.copy(), "foot": b.foot.copy(), "az": b.az.copy(), "spread": b.spread.copy(), "out": b.out.copy(),
                "look": b.look.copy(), "held": b.held.copy(), "P": P, "go": b.go.copy(), "under": b.under.copy(), "load": b.load.copy(),
                "lift": b.lift.copy(), "xi": sw.xi.copy(), "effort": self.effort.copy(),
                "pull": b.pull.copy() / b.weight[:, None, None], "way": b.way.copy(), "s": b.s.copy(), "mode": b.mode.copy()}


def trace(path, seconds=30.0, cast="clip", seed=5, dt=1 / 240, fps=30):
    """Run the world and keep `fps` states a second in an .npz."""
    w = World(cast, seed)
    per = int(round(1 / dt / fps))
    keep = []
    for k in range(int(round(seconds * fps))):
        keep.append(w.state())
        for _ in range(per):
            w.step(dt)
    out = {k: np.array([s[k] for s in keep]) for k in keep[0]}
    np.savez(path, fps=fps, room=w.room, L=w.body.L, wl=w.wl, **out)
    return out


def tell(path, every=1.0):
    d = np.load(path)
    fps = int(d["fps"])
    wl = float(d["wl"])
    for i in range(len(d["L"])):
        print(f"turtle {i}, room {d['room'][i]}, shell {d['L'][i]:.2f} m")
        for k in range(0, len(d["X"]), int(fps * every)):
            X, R = d["X"][k, i], d["R"][k, i]
            fwd = -R[:, 2]
            print(f"  {k / fps:5.1f} s  u {X[0]:+.3f} above water {X[1] - wl:+.3f} behind glass {-X[2]:.3f}  yaw {np.degrees(np.arctan2(fwd[0], -fwd[2])):+6.1f} "
                  f"pitch {np.degrees(np.arcsin(np.clip(fwd[1], -1, 1))):+5.1f} roll {np.degrees(np.arcsin(np.clip(R[1, 0], -1, 1))):+5.1f}  speed {np.linalg.norm(d['xi'][k, i, :3]) * 100:5.1f} cm/s  "
                  f"under {d['under'][k, i]:.2f} go {d['go'][k, i]:.2f} held {''.join('x' if h else '.' for h in d['held'][k, i])} effort {d['effort'][k, i]:.2f} lift {np.degrees(d['lift'][k, i]):.0f}"
                  + "  legs off/along " + " ".join(f"{(d['pull'][k, i, j] @ d['way'][k, i, j]):+.2f}/{np.linalg.norm(d['pull'][k, i, j] - (d['pull'][k, i, j] @ d['way'][k, i, j]) * d['way'][k, i, j]):.2f}" if d['held'][k, i, j] else "  -  " for j in range(4)))


# ---------------------------------------------------------------------------------------------------------------- hauling out, in one plane

# What the round-log climb taught (the stage note has it): the body above, in all six freedoms on a round log, grounds, rolls off the log's
# side and drifts away; two hours of its numbers never got a turtle out. So the climb is modelled here with fewer freedoms and the same kind
# of forces: the turtle in ONE upright plane along its way up (along, up, pitch), sideways balance not modelled. Nothing in the plane is
# set: weight where it is out of the water, the water's drag, the shell scraping on wood, and four legs that take holds and pull.
FLOAT = .035                                   # lungs full, the whole turtle under: buoyancy over weight (it floats with the top of the shell awash)
ADDED = .7                                     # the water a moving shell carries with it, as a share of its mass
CALM = .25                                     # 1/s: slow water's own friction on the shell (keeps a floating body from rocking for ever)
ROW_F = np.array([.88, .88, .20, .20])         # a rowing foot's reach ahead of its hip, leg lengths (cos of AZ0)
ROW_R = np.array([-.62, -.62, -.97, -.97])     # and behind it at the end of the stroke (cos of AZ1)
ROW_DIP, DUTY = .40, .45                       # the stroke dips this far below the hip (leg lengths); the share of a cycle that is the stroke back
V_HOLD = .30                                   # m/s: how fast a leg draws its hold back under no load (Hill's curve slows it: 3 to 5 cm/s walking, under 1 hauling)
V_REACH = .40                                  # m/s: a free foot going to a new hold
FAN = (np.radians(np.linspace(80, -115, 27)), np.radians(np.linspace(-55, -172, 23)))      # where a front foot, a hind foot feels for a hold: angles from straight ahead, up positive
SHELL_TOUCH = np.array([(FLOOR_Y, z) for z in (-.38, -.26, -.13, 0.0, .13, .26, .38)] + [(RIM_Y - .035, -.46), (RIM_Y, -.50), (RIM_Y - .035, .46), (RIM_Y, .50), (RIM_Y + DOME, .02)])
ROW, REACH, HOLD = 0, 1, 2


class Haul:
    """One turtle in the upright plane through `origin` (u, metres behind the glass) along `heading` (a level unit vector, (du, dd)).
    `s` is along the plane, `y` the world's height, `th` the nose's pitch. step(dt) is everything; nothing sets s, y or th but the forces."""

    def __init__(self, pool: Pool, origin, heading, s, shell, warm, rng, urge="bask", wait=0.0):
        self.pool, self.wl, self.L, self.rng = pool, pool.wl, float(shell), rng
        self.O, self.e = np.asarray(origin, float), np.asarray(heading, float) / np.linalg.norm(heading)
        L = self.L
        self.mi = RHO * FULL * STA_WIDE * STA_TALL * STA_DS * L ** 3
        self.m = float(self.mi.sum())
        self.weight = self.m * W.G
        self.inertia = float((self.mi * ((STA * L) ** 2 + (STA_TALL * L) ** 2 / 12)).sum())
        self.front = np.pi / 4 * float((STA_WIDE * STA_TALL).max()) * L * L
        self.hip = np.stack([-HIP[:, 2] * L, HIP[:, 1] * L], 1)                  # (forward, up) of each hip from the shell's middle
        self.leg = LEG * L
        self.s, self.y, self.th = float(s), self.wl - .068 * L / .36, 0.0
        self.vs = self.vy = self.om = 0.0
        self.q = self.hip + np.stack([ROW_F * self.leg, -.15 * self.leg], 1)     # where each foot is, in the shell's frame (forward, up)
        self.qd = np.zeros((4, 2))
        self.state = np.full(4, ROW)
        self.ph = np.array([0.0, .5, .5, 0.0]) + rng.uniform(0, .2)              # rowing: diagonal pairs together
        self.H, self.nH, self.on = np.zeros((4, 2)), np.zeros((4, 2)), np.zeros(4, int)
        self.q0, self.q1, self.ru, self.rT = np.zeros((4, 2)), np.zeros((4, 2)), np.zeros(4), np.ones(4)
        self.tense, self.load, self.slip, self.stall, self.done = np.zeros(4), np.zeros(4), np.zeros(4), np.zeros(4), np.zeros(4)
        self.spread = np.ones(4)
        self.feel_in = rng.uniform(0, .06)
        self.anchor, self.has = np.zeros((len(SHELL_TOUCH), 2)), np.zeros(len(SHELL_TOUCH), bool)
        self.go, self.urge, self.warm, self.wait = 0.0, urge, float(warm), float(wait)
        self.debt, self.limit, self.until, self.heaving, self.work, self.worked = 0.0, rng.uniform(1.4, 2.6), 0.0, True, 0.0, 0.0
        self.t, self.effort, self.under, self.sprawl, self.stuck = 0.0, 0.0, 1.0, 0.0, 0.0
        self.out, self.look, self.gaze, self.next_look = .6, np.array([0.0, .2]), np.array([0.0, .3]), rng.uniform(2, 8)
        self.grounded = 0
        self.pull = np.zeros((4, 2))

    # -- the plane and the world

    def to3(self, p):
        p = np.atleast_2d(p)
        return np.stack([self.O[0] + self.e[0] * p[:, 0], p[:, 1], -(self.O[1] + self.e[1] * p[:, 0])], 1)

    def touch(self, p):
        """Points of the plane (k, 2) -> how deep in a solid, the way out in the plane, what it is."""
        depth, way, kind = self.pool.touch(self.to3(p), hard=False)
        n2 = np.stack([way[:, 0] * self.e[0] - way[:, 2] * self.e[1], way[:, 1]], 1)
        n2 /= np.maximum(np.linalg.norm(n2, axis=1, keepdims=True), 1e-6)
        return depth, n2, kind

    def axes(self):
        c, s = np.cos(self.th), np.sin(self.th)
        return np.array([c, s]), np.array([-s, c])

    def world(self, q):
        f, n = self.axes()
        q = np.atleast_2d(q)
        return np.array([self.s, self.y]) + q[:, :1] * f + q[:, 1:] * n

    def feel(self, j):
        """Where leg j could take a hold now: the place on a solid within its reach that is furthest ahead and up. -> (point, way out, kind) or None."""
        f, n = self.axes()
        hip = self.world(self.hip[j])[0]
        ang = FAN[j // 2]
        rad = np.linspace(.30, 1.0, 9) * self.leg[j]
        d = np.cos(ang)[:, None] * f + np.sin(ang)[:, None] * n
        P = hip + rad[None, :, None] * d[:, None, :]
        depth, n2, kind = self.touch(P.reshape(-1, 2))
        depth = depth.reshape(len(ang), len(rad))
        hit = depth > -.003
        if not hit.any():
            return None
        k = np.argmax(hit, 1)
        rows = np.flatnonzero(hit.any(1))
        idx = rows * len(rad) + k[rows]
        pts = P.reshape(-1, 2)[idx] + n2[idx] * np.maximum(depth.reshape(-1)[idx], -.003)[:, None]
        rel = pts - hip
        a, b = rel @ f, rel @ n
        ok = (np.linalg.norm(rel, axis=1) < 1.02 * self.leg[j]) & (a > (ROW_R[j] + .40 * (ROW_F[j] - ROW_R[j])) * self.leg[j])
        if not ok.any():
            return None
        score = np.where(ok, a + .5 * rel[:, 1] + .2 * b, -9.0)       # ahead along the shell, and up in the world: claws go for the high hold
        i = int(np.argmax(score))
        return pts[i], n2[idx][i], int(kind[idx][i])

    def let_go(self, j, to=ROW):
        self.state[j], self.tense[j], self.load[j], self.slip[j], self.stall[j], self.done[j] = to, 0.0, 0.0, 0.0, 0.0, 0.0
        self.pull[j] = 0.0

    def reach(self, j, found):
        f, n = self.axes()
        rel = found[0] - np.array([self.s, self.y])
        self.q0[j], self.q1[j], self.ru[j] = self.q[j], np.array([rel @ f, rel @ n]), 0.0
        self.rT[j] = float(np.linalg.norm(self.q1[j] - self.q0[j])) / V_REACH + .14
        self.let_go(j, REACH)

    # -- what it wants

    def think(self, dt):
        self.t += dt
        held = self.state == HOLD
        afloat = self.under > .6 and held.sum() < 2
        if self.t < self.wait:
            go = 0.0
        elif self.urge == "lie":
            go = 0.0
            self.sprawl = min(self.sprawl + dt / 2.5, 1.0)
        elif afloat:
            go = .8
            self.heaving, self.debt = True, max(self.debt - dt, 0.0)
        else:
            # effort is paid for: the legs' pull, as a share of its weight, runs up a debt; at its limit it holds still and gets its breath back
            if self.heaving:
                self.debt += self.effort * dt
                self.work += self.effort * dt
                self.worked += dt
                if self.debt > self.limit:
                    self.heaving = False
                    self.until = self.t + float(np.clip(self.rng.lognormal(np.log(2.4), .75), 1.0, 20.0) * np.clip(self.work / max(self.worked, 1e-6), .3, 1))
            elif self.t > self.until:
                self.heaving, self.debt, self.limit, self.work, self.worked = True, 0.0, self.rng.uniform(1.4, 2.6), 0.0, 0.0
            go = 1.0 if self.heaving else 0.0
        if self.urge == "bask":
            self.stuck = self.stuck + dt if (self.under < .03 and abs(self.vs) < .004) else 0.0
            if self.under < .03 and (self.s > self.warm - .04 or self.stuck > 30.0):      # warm enough, or it can get no further: it lies where it is
                self.urge = "lie"
        self.go += (go - self.go) * min(dt / .25, 1)
        # the neck: out and up toward where it is going while it works; still, it looks round now and then, quickly, and holds
        if go > .1:
            out, look = 1.0, np.array([0.0, np.clip(.30 - .25 * self.th + (0.0 if afloat else .15), -.1, .6)])
            self.next_look = self.t + self.rng.uniform(2, 8)
        else:
            out = .9 if not afloat else .6
            if self.t > self.next_look:
                self.gaze = np.array([self.rng.uniform(-.75, .75), self.rng.uniform(.10, .50)])
                self.next_look = self.t + self.rng.uniform(5, 20)
            look = self.gaze
        self.out += (out - self.out) * min(dt / .6, 1)
        self.look = self.look + np.clip(look - self.look, -dt * 2.5, dt * 2.5)

    # -- a step

    def step(self, dt):
        self.think(dt)
        L, Wt, wl, go = self.L, self.weight, self.wl, self.go
        f, n = self.axes()
        c, v, om = np.array([self.s, self.y]), np.array([self.vs, self.vy]), self.om
        F, T = np.zeros(2), 0.0

        def vel(p):
            r = p - c
            return v + om * np.stack([-r[..., 1], r[..., 0]], -1)

        def torque(p, force):
            r = p - c
            return float((r[..., 0] * force[..., 1] - r[..., 1] * force[..., 0]).sum())

        # the shell in and out of the water: what is out weighs what it weighs, what is under floats
        ps = c + (-STA * L)[:, None] * f + (STA_MID * L)[:, None] * n
        half = (abs(f[0]) * STA_TALL / 2 + abs(f[1]) * STA_DS / 2) * L
        wet = np.clip((wl - (ps[:, 1] - half)) / (2 * half), 0, 1)
        self.under = float((wet * self.mi).sum() / self.m)
        up = np.array([0.0, 1.0])
        weight = -(self.mi * W.G)[:, None] * up
        buoy = (self.mi * W.G * (1 + FLOAT) * wet)[:, None] * up
        vsn = vel(ps)
        vn, va = vsn @ n, vsn @ f
        drag = -(.5 * RHO * CROSS * STA_WIDE * STA_DS * L * L * np.abs(vn) * vn * wet)[:, None] * n \
               - (.5 * RHO * BLUNT * self.front / N_STA * np.abs(va) * va * wet)[:, None] * f - (CALM * self.mi * wet)[:, None] * vsn
        F += (weight + buoy + drag).sum(0)
        T += torque(ps, weight + drag) + torque(ps + n * METACENTRE * L, buoy)
        # the shell on solids: a spring out of the solid, and friction that truly sticks
        P = c + (-SHELL_TOUCH[:, 1] * L)[:, None] * f + (SHELL_TOUCH[:, 0] * L)[:, None] * n
        depth, n2, kind = self.touch(P)
        V = vel(P)
        stiff = Wt / 3 / GIVE
        damp = 2 * np.sqrt(stiff * self.m / 3) * .7
        on = depth > 0
        vnn = (V * n2).sum(1)
        press = np.where(on, np.maximum(stiff * depth - damp * vnn, 0), 0.0)
        t2 = np.stack([n2[:, 1], -n2[:, 0]], 1)
        new = on & ~self.has
        self.anchor[new] = P[new]
        self.has = on
        vt = (V * t2).sum(1)
        ft = -stiff * ((P - self.anchor) * t2).sum(1) - .5 * damp * vt
        cap = np.array([RUB["sand"], RUB["wood"], RUB["rock"], RUB["glass"]])[kind] * press
        over = np.abs(ft) > cap
        ft = np.clip(ft, -cap, cap)
        slide = on & over
        self.anchor[slide] = (P + t2 * ((ft + .5 * damp * vt) / stiff)[:, None])[slide]
        fc = np.where(on[:, None], press[:, None] * n2 + ft[:, None] * t2, 0.0)
        F += fc.sum(0)
        T += torque(P, fc)
        self.grounded = int((press[:7] > .02 * Wt).sum())
        # the legs
        partner = np.array([1, 0, 3, 2])
        self.feel_in -= dt
        feeling = self.feel_in <= 0
        if feeling:
            self.feel_in = .06
        self.effort = 0.0
        for j in range(4):
            lying = self.sprawl > .3 and j >= 2
            if self.state[j] == ROW:
                # one programme in water: reach forward folded, sweep back spread. A foot that can reach wood or sand goes for a hold instead
                if lying:
                    target = self.hip[j] + np.array([-.92 * self.leg[j], -.01 * L])
                    new_q = self.q[j] + np.clip(target - self.q[j], -.08 * dt, .08 * dt)
                    self.spread[j] = .6
                else:
                    self.ph[j] = (self.ph[j] + STROKE * go * dt) % 1.0
                    ph = self.ph[j]
                    if ph < DUTY:
                        u = ph / DUTY
                        g = (1 - np.cos(np.pi * u)) / 2
                        a, b = ROW_F[j] + (ROW_R[j] - ROW_F[j]) * g, -.12 - ROW_DIP * np.sin(np.pi * u)
                        self.spread[j] = 1.0
                    else:
                        u = (ph - DUTY) / (1 - DUTY)
                        g = (1 - np.cos(np.pi * u)) / 2
                        a, b = ROW_R[j] + (ROW_F[j] - ROW_R[j]) * g, -.12 + .10 * np.sin(np.pi * u)
                        self.spread[j] = .22
                    target = self.hip[j] + np.array([a, b]) * self.leg[j]
                    new_q = self.q[j] + np.clip(target - self.q[j], -1.2 * dt, 1.2 * dt)          # (it joins its programme smoothly after a hold)
                    if feeling and go > .3 and self.state[partner[j]] != REACH:
                        found = self.feel(j)
                        if found is not None:
                            self.reach(j, found)
                self.qd[j] = (new_q - self.q[j]) / dt
                self.q[j] = new_q
            elif self.state[j] == REACH:
                self.ru[j] = min(self.ru[j] + dt * max(go, .6) / self.rT[j], 1.0)
                u = self.ru[j]
                g = (1 - np.cos(np.pi * u)) / 2
                new_q = self.q0[j] + (self.q1[j] - self.q0[j]) * g + np.array([-.25, .30]) * self.leg[j] * np.sin(np.pi * u) * min(self.rT[j] / .5, 1)
                self.qd[j] = (new_q - self.q[j]) / dt
                self.q[j] = new_q
                self.spread[j] = .5
                if u >= 1.0:
                    found = self.feel(j)
                    if found is None:
                        self.let_go(j, ROW)
                        self.ph[j] = 0.0
                    else:
                        self.state[j] = HOLD
                        self.H[j], self.nH[j], self.on[j] = found
                        rel = self.H[j] - c
                        self.q[j] = np.array([rel @ f, rel @ n])
                        self.tense[j] = self.slip[j] = self.stall[j] = self.done[j] = 0.0
            if self.state[j] == HOLD:
                # the foot stays where it is in the world; the programme draws it back along the shell and down under the hip, as fast as the
                # load lets the muscle shorten; the leg is a spring between the two, as strong as a leg is, held by what claws and friction bear
                self.spread[j] = 1.0
                end = self.hip[j, 0] + ROW_R[j] * self.leg[j]
                rate = V_HOLD * go * hill(self.load[j])
                stand = self.hip[j, 1] - (STAND_AT * go + (HIP[0, 1] - FLOOR_Y) * (1 - go)) * L
                self.q[j, 0] = max(self.q[j, 0] - rate * dt, end)
                self.q[j, 1] += np.clip(stand - self.q[j, 1], -RAISE * dt * go * hill(self.load[j]), RAISE * dt * go)
                self.qd[j] = 0.0
                at = c + self.q[j, 0] * f + self.q[j, 1] * n
                self.tense[j] = min(self.tense[j] + dt / TENSE, 1.0)
                most = STRONG[j] * Wt * self.tense[j]
                force = SPRING * Wt * (self.H[j] - at) - DAMP * Wt * vel(at)
                size = float(np.linalg.norm(force))
                self.load[j] = min(size / max(most, 1e-9), 1.0)
                force *= min(1.0, most / max(size, 1e-9))
                nh = self.nH[j]
                fn = max(float(force @ nh), -PULL_OFF * Wt)
                tang = force - float(force @ nh) * nh
                bear = GRIP * max(fn, 0.0) + (HOOK[j] * Wt if self.on[j] != 0 else 0.0)
                st = float(np.linalg.norm(tang))
                self.slip[j] = self.slip[j] + dt if st > bear * 1.001 else 0.0
                tang *= min(1.0, bear / max(st, 1e-9))
                force = tang + fn * nh
                F += force
                T += torque(self.H[j], force)
                self.pull[j] = force / Wt
                self.effort += float(np.linalg.norm(force)) / Wt
                # when it lets go: the stroke is done and its partner across has a hold (or the shell lies on something, or floats); the hold
                # slips; the shell has gone on past its reach; it has pulled with all it has and got nowhere
                hipw = c + self.hip[j, 0] * f + self.hip[j, 1] * n
                far = float(np.linalg.norm(self.H[j] - hipw)) > 1.12 * self.leg[j]
                finished = self.q[j, 0] <= end + 1e-4
                self.done[j] = self.done[j] + dt if finished else 0.0
                self.stall[j] = self.stall[j] + dt if (self.load[j] > .93 and go > .5 and abs(self.vs) + abs(self.vy) < .006) else 0.0
                p = partner[j]
                steady = (self.state[p] == HOLD and self.q[p, 0] > self.hip[p, 0] + (ROW_R[p] + .3 * (ROW_F[p] - ROW_R[p])) * self.leg[p]) \
                    or (self.state[p] != REACH and (self.grounded >= 2 or self.under > .6 or self.done[j] > .5))
                if lying or self.slip[j] > .15 or far or (go > .3 and ((finished and steady) or (self.stall[j] > 2.5 and self.state[p] == HOLD))):
                    found = None if (lying or go < .3) else self.feel(j)
                    if found is not None and float(np.linalg.norm(found[0] - self.H[j])) > .02:
                        self.reach(j, found)
                    else:
                        self.let_go(j, ROW)
                        self.ph[j] = DUTY
            else:
                # a free foot in the water is a plate: broadside on the stroke back, folded coming forward. Its drag is the thrust
                pf = c + self.q[j, 0] * f + self.q[j, 1] * n
                if pf[1] < wl:
                    vf = vel(pf) + self.qd[j, 0] * f + self.qd[j, 1] * n
                    area = FOOT_AREA[j] * L * L
                    va_, vn_ = float(vf @ f), float(vf @ n)
                    force = -.5 * RHO * 1.2 * area * self.spread[j] * abs(va_) * va_ * f - .5 * RHO * .25 * area * abs(vn_) * vn_ * n
                    F += force
                    T += torque(pf, force)
        m = self.m * (1 + ADDED * self.under)
        inertia = self.inertia * (1 + ADDED * self.under)
        self.vs += F[0] / m * dt
        self.vy += F[1] / m * dt
        self.om += T / inertia * dt
        self.s += self.vs * dt
        self.y += self.vy * dt
        self.th += self.om * dt

    # -- what a film needs of this moment (the same things as World.state, for one turtle)

    def state3(self):
        L = self.L
        f, n = self.axes()
        c = np.array([self.s, self.y])
        X = self.to3(c)[0]
        R = yawed(np.arctan2(self.e[0], self.e[1]), self.th)
        lat = .30 * L
        foot = np.zeros((4, 3))
        for j in range(4):
            out = lat + (.05 * L if self.state[j] != HOLD else 0.0) + .10 * self.leg[j] * (self.sprawl if j >= 2 else 0.0)
            foot[j] = (SIDE[j] * out, self.q[j, 1], -self.q[j, 0])
            if self.state[j] == HOLD:
                # the plane's hold is on the shell's middle line; the foot itself stands a hand to the side: set it down on the wood there
                hs = np.linspace(.05, -.13, 19)
                P = X + (R @ np.stack([np.full(19, foot[j, 0]), self.q[j, 1] + hs, np.full(19, -self.q[j, 0])], 1).T).T
                dep, way, _ = self.pool.touch(P, hard=False)
                k = int(np.argmax(dep > 0))
                if dep[k] > 0:
                    foot[j] = R.T @ (P[k] + way[k] * dep[k] - X)
        ps = c + (-STA * L)[:, None] * f + (STA_MID * L)[:, None] * n
        head = c + (.46 + self.out * NECK * .6 + HEAD * .5) * L * f + .0 * n
        feet = X + foot @ R.T
        P = np.concatenate([self.to3(ps), self.to3(head[None]), feet])
        return {"X": X, "R": R, "foot": foot, "az": np.full(4, np.pi / 2), "spread": self.spread.copy(), "out": self.out, "look": self.look.copy(),
                "held": self.state == HOLD, "P": P, "go": self.go, "under": self.under, "load": self.load.copy(), "effort": self.effort,
                "plane": np.array([self.s, self.y - self.wl, self.th, self.vs, self.vy]), "q": self.q.copy(), "leg": self.state.copy(),
                "debt": self.debt}


def log_plane():
    """The upright plane along the south pool's log: its origin (u, d) under the log's low end, and its heading up the log."""
    lo, hi = np.array(S.LOG_LOW), np.array(S.LOG_HIGH)
    e = np.array([hi[0] - lo[0], hi[2] - lo[2]])
    return lo[[0, 2]], e / np.linalg.norm(e)


HAULS = {
    # each: (where it starts along the log's plane, metres from the log's low end; its shell; where on the log it lies in the warm; seconds before it sets off)
    "climb": [(-.62, .36, .30, 0.0)],
    "two": [(-.62, .33, .58, 0.0), (-.62, .36, .22, 34.0)],
    "three": [(-.62, .33, .62, 0.0), (-.62, .36, .30, 40.0), (-.62, .30, .0, 95.0)],
}


class Hauls:
    """Turtles of the south pool that leave the water up its log, one behind another, each in the log's plane."""

    def __init__(self, cast="climb", seed=5):
        ps = S.panes()
        self.wl = float(-ps[S.SCREENS[0]]["height"] / 2 + S.WATER_SHARE * ps[S.SCREENS[0]]["height"])
        self.pool = Pool(S.SOUTH, self.wl)
        o, e = log_plane()
        rows = HAULS[cast] if isinstance(cast, str) else cast
        self.all = [Haul(self.pool, o, e, r[0], r[1], r[2], np.random.default_rng([seed, i]), wait=r[3]) for i, r in enumerate(rows)]
        self.room, self.L = np.zeros(len(rows), int), np.array([r[1] for r in rows])

    def step(self, dt):
        for h in self.all:
            h.step(dt)

    def state(self):
        each = [h.state3() for h in self.all]
        return {k: np.array([s[k] for s in each]) for k in each[0]}


def haul(path, seconds=60.0, cast="climb", seed=5, dt=1 / 480, fps=30):
    """Run the haul-out and keep `fps` states a second in an .npz (the same things as `trace`, and the plane's own)."""
    w = Hauls(cast, seed)
    per = int(round(1 / dt / fps))
    keep = []
    for _ in range(int(round(seconds * fps))):
        keep.append(w.state())
        for _ in range(per):
            w.step(dt)
    out = {k: np.array([s[k] for s in keep]) for k in keep[0]}
    np.savez(path, fps=fps, room=w.room, L=w.L, wl=w.wl, **out)
    return out


def tell_haul(path, every=1.0):
    d = np.load(path)
    fps = int(d["fps"])
    for i in range(len(d["L"])):
        print(f"turtle {i}, shell {d['L'][i]:.2f} m")
        for k in range(0, len(d["X"]), int(fps * every)):
            s, y, th, vs, vy = d["plane"][k, i]
            print(f"  {k / fps:5.1f} s  along {s:+.3f} above water {y:+.3f} pitch {np.degrees(th):+5.1f}  speed {np.hypot(vs, vy) * 100:5.1f} cm/s  under {d['under'][k, i]:.2f} "
                  f"go {d['go'][k, i]:.2f} legs {''.join('rRH'[int(x)] for x in d['leg'][k, i])} load {' '.join(f'{x:.2f}' for x in d['load'][k, i])} effort {d['effort'][k, i]:.2f} debt {d['debt'][k, i]:.2f}")


def join(out, *paths):
    """Several traces of the same length as one (turtles of both enclosures), with what a film needs."""
    ds = [dict(np.load(p)) for p in paths]
    n = min(len(d["X"]) for d in ds)
    keep = {k: np.concatenate([d[k][:n] if k != "P" else d[k][:n, :, :CON] for d in ds], 1) for k in ("X", "R", "foot", "az", "spread", "out", "look", "P")}
    np.savez(out, fps=ds[0]["fps"], wl=ds[0]["wl"], room=np.concatenate([d["room"] for d in ds]), L=np.concatenate([d["L"] for d in ds]), **keep)


def sticks2(path, out, who=0, t0=0.0, t1=None, cols=8, rows=4, every=None):
    """One hauling turtle from the side, in its plane, with the wood and sand it is on and the waterline: a quick look, no drawing cost."""
    from PIL import Image, ImageDraw
    d = np.load(path)
    fps, wl, L = int(d["fps"]), float(d["wl"]), float(d["L"][who])
    w = Hauls([(0.0, L, 0.0, 0.0)])
    h = w.all[0]
    n = len(d["X"])
    k0, k1 = int(t0 * fps), n - 1 if t1 is None else min(int(t1 * fps), n - 1)
    ks = np.linspace(k0, k1, cols * rows).astype(int) if every is None else (k0 + np.arange(cols * rows) * int(round(every * fps))).clip(0, n - 1)
    cw, ch, sc = 300, 230, 380.0
    s0 = float(np.median(d["plane"][ks, who, 0]))
    gs, gy = np.meshgrid(s0 + (np.arange(cw // 3) * 3 + 1.5 - cw / 2) / sc, wl + (ch * .62 - np.arange(ch // 3) * 3 - 1.5) / sc)
    solid = (h.touch(np.stack([gs.ravel(), gy.ravel()], 1))[0] > 0).reshape(gs.shape)
    back = np.zeros((ch, cw, 3), np.uint8) + 22
    back[np.repeat(np.repeat(solid, 3, 0), 3, 1)[:ch, :cw]] = (92, 78, 56)
    sheet = Image.new("RGB", (cols * cw, rows * ch), (20, 20, 20))
    dr = ImageDraw.Draw(sheet)
    for q, k in enumerate(ks):
        ox, oy = (q % cols) * cw, (q // cols) * ch
        sheet.paste(Image.fromarray(back), (ox, oy))
        s, y, th = d["plane"][k, who, :3]
        f, nn = np.array([np.cos(th), np.sin(th)]), np.array([-np.sin(th), np.cos(th)])
        c = np.array([s, y + wl])
        to = lambda p: (ox + cw / 2 + (p[0] - s0) * sc, oy + ch * .62 - (p[1] - wl) * sc)      # noqa: E731
        at = lambda a, b: c + a * f + b * nn                                                    # noqa: E731
        dr.line([ox, oy + ch * .62, ox + cw, oy + ch * .62], fill=(70, 110, 170))
        dome = [at(.5 * L * np.cos(a), (RIM_Y + DOME * np.sin(a)) * L) for a in np.linspace(0, np.pi, 13)]
        dr.line([to(p) for p in dome + [at(-.4 * L, FLOOR_Y * L), at(.4 * L, FLOOR_Y * L), dome[0]]], fill=(225, 225, 225), width=2)
        look = d["look"][k, who]
        base = at(.46 * L, -.035 * L)
        tip = base + (np.cos(look[1]) * f + np.sin(look[1]) * nn) * (d["out"][k, who] * NECK + HEAD) * L * np.cos(look[0])
        dr.line([to(base), to(tip)], fill=(240, 200, 120), width=4)
        for j in range(4):
            hip = at(-HIP[j, 2] * L, HIP[j, 1] * L)
            foot = at(*d["q"][k, who, j])
            col = ((255, 120, 120), (255, 220, 90), (120, 255, 120))[int(d["leg"][k, who, j])]
            dr.line([to(hip), to(foot)], fill=col, width=3 if j % 2 else 1)
        dr.text((ox + 4, oy + 3), f"{k / fps:.1f}s go {d['go'][k, who]:.1f} out {1 - d['under'][k, who]:.2f} eff {d['effort'][k, who]:.1f}", fill=(235, 235, 235))
    sheet.save(out, quality=88)
    print(out)


# ---------------------------------------------------------------------------------------------------------------- the grey shape

def _ring_faces(a, b, n):
    """Faces between two rings of n points starting at indices a and b."""
    j = np.arange(n)
    k = (j + 1) % n
    return np.concatenate([np.stack([a + j, a + k, b + k], 1), np.stack([a + j, b + k, b + j], 1)])


def _tube(points, radii, n=8, up=(0.0, 1.0, 0.0)):
    """A tube through `points` (m, 3) with `radii` (m,), closed at both ends."""
    points, radii = np.asarray(points, float), np.asarray(radii, float)
    m = len(points)
    tang = np.gradient(points, axis=0)
    tang /= np.maximum(np.linalg.norm(tang, axis=1, keepdims=True), 1e-9)
    side = np.cross(tang, up)
    bad = np.linalg.norm(side, axis=1) < 1e-3
    side[bad] = np.cross(tang[bad], (1.0, 0.0, 0.0))
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    other = np.cross(tang, side)
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    P = (points[:, None] + radii[:, None, None] * (np.cos(a)[None, :, None] * side[:, None] + np.sin(a)[None, :, None] * other[:, None])).reshape(-1, 3)
    F = [_ring_faces(i * n, (i + 1) * n, n) for i in range(m - 1)]
    P = np.concatenate([P, points[:1], points[-1:]])
    j = np.arange(n)
    F.append(np.stack([np.full(n, m * n), (j + 1) % n, j], 1))
    F.append(np.stack([np.full(n, m * n + 1), (m - 1) * n + j, (m - 1) * n + (j + 1) % n], 1))
    return P, np.concatenate(F)


def _blob(centre, axes, nu=10, nv=6):
    """An ellipsoid: `axes` (3, 3), its half axes as columns."""
    v, u = np.meshgrid(np.linspace(0, np.pi, nv), np.linspace(0, 2 * np.pi, nu, endpoint=False), indexing="ij")
    Q = np.stack([np.sin(v) * np.cos(u), np.sin(v) * np.sin(u), np.cos(v)], -1).reshape(-1, 3)
    F = [_ring_faces(i * nu, (i + 1) * nu, nu) for i in range(nv - 1)]
    return Q @ np.asarray(axes, float).T + centre, np.concatenate(F)


def _shell_mesh(nu=32):
    """The carapace and plastron, shell lengths: a low dome, widest a little behind the middle, the rim flared at the back, flat below."""
    a = np.linspace(0, 2 * np.pi, nu, endpoint=False)
    out = lambda k: np.stack([WIDE / 2 * k * np.cos(a) * (1 + .09 * np.sin(a)), 0 * a, .5 * (k ** .9) * np.sin(a)], 1)      # noqa: E731
    rings = []
    for e in np.radians([0.0, 14, 30, 48, 66, 80]):                 # the dome
        r = out(np.cos(e) ** .85)
        r[:, 1] = RIM_Y + DOME * np.sin(e) ** 1.1 - .012 * (np.sin(a) > 0) * np.sin(a) * np.cos(e)        # the back rim sits a touch lower: flared
        rings.append(r)
    rings.reverse()
    low = out(.93)
    low[:, 1] = RIM_Y - .03
    bottom = out(.80)
    bottom[:, 1] = FLOOR_Y
    rings += [low, bottom]
    P = np.concatenate(rings + [[[0, RIM_Y + DOME, 0.0]], [[0, FLOOR_Y, 0.0]]])
    m = len(rings)
    F = [_ring_faces(i * nu, (i + 1) * nu, nu)[:, ::-1] for i in range(m - 1)]
    j = np.arange(nu)
    F.append(np.stack([np.full(nu, m * nu), j, (j + 1) % nu], 1))
    F.append(np.stack([np.full(nu, m * nu + 1), (m - 1) * nu + (j + 1) % nu, (m - 1) * nu + j], 1))
    return P, np.concatenate(F)


_SHELL = _shell_mesh()


def mesh(L, foot, az, spread, out, look):
    """One turtle's grey shape in its body frame, metres: (points, faces). The shell is stiff; the neck, the legs and the feet are separate parts."""
    parts = [(_SHELL[0] * L, _SHELL[1])]
    nd = np.array([np.sin(look[0]) * np.cos(look[1]), np.sin(look[1]), -np.cos(look[0]) * np.cos(look[1])])
    base = NECK_AT * L + np.array([0, 0, .06 * L])
    reach = (.05 + out * NECK) * L
    mid = base + np.array([0, 0, -1.0]) * reach * .45 + np.array([0, .01 * L, 0])
    end = mid + nd * reach * .62
    parts.append(_tube([base, (base + mid) / 2, mid, (mid + end) / 2, end], np.array([.075, .068, .058, .052, .05]) * L))
    side = np.cross(nd, [0.0, 1.0, 0.0])
    side /= max(np.linalg.norm(side), 1e-9)
    hc = end + nd * HEAD * .36 * L
    parts.append(_blob(hc, np.stack([side * .062 * L, np.cross(side, nd) * .05 * L, nd * HEAD * .52 * L], 1)))
    for j in range(4):
        hip = HIP[j] * L + np.array([-SIDE[j] * .05 * L, .01 * L, 0])
        f = np.asarray(foot[j], float)
        d = f - hip
        far = np.linalg.norm(d)
        l1 = max(LEG[j] * L * .55, far * .5 + 1e-4)                 # two bones; the elbow or knee bends up and out
        bend = np.sqrt(max(l1 ** 2 - (far / 2) ** 2, 0.0))
        pole = np.array([SIDE[j] * .5, .8, .3 if j < 2 else -.3])
        pole -= (pole @ d) / max(far ** 2, 1e-9) * d
        pole /= max(np.linalg.norm(pole), 1e-9)
        knee = hip + d / 2 + pole * bend
        parts.append(_tube([hip, (hip + knee) / 2, knee, (knee + f) / 2, f], np.array([.068, .062, .052, .045, .04]) * L))
        toe = d / max(far, 1e-9)
        face = np.array([SIDE[j] * np.cos(az[j]), 0.0, np.sin(az[j])])
        face -= (face @ toe) * toe
        face /= max(np.linalg.norm(face), 1e-9)
        wide = np.cross(toe, face)
        size = (.09 if j < 2 else .105) * L
        parts.append(_blob(f + toe * size * .55, np.stack([wide * size * (.38 + .5 * spread[j]), face * .022 * L, toe * size], 1), 8, 5))
    tail = np.array([0, RIM_Y - .01, .49]) * L
    parts.append(_tube([tail, tail + np.array([0, -.01, .05]) * L, tail + np.array([0, -.02, .10]) * L], np.array([.035, .022, .006]) * L, 6))
    P, F, n0 = [], [], 0
    for p, f in parts:
        P.append(p)
        F.append(f + n0)
        n0 += len(p)
    return np.concatenate(P), np.concatenate(F)


def sticks(path, out, who=0, t0=0.0, t1=None, cols=6, rows=4):
    """Stick figures of one turtle from the side it shows the glass, with the waterline and the nearest solids' cut: a quick look, no drawing cost."""
    from PIL import Image, ImageDraw
    d = np.load(path)
    fps, wl, L = int(d["fps"]), float(d["wl"]), float(d["L"][who])
    pool = Pool((S.SOUTH, S.NORTH)[int(d["room"][who])], wl)
    n = len(d["X"])
    k0, k1 = int(t0 * fps), n - 1 if t1 is None else min(int(t1 * fps), n - 1)
    ks = np.linspace(k0, k1, cols * rows).astype(int)
    cw, ch, sc = 300, 210, 420.0
    sheet = Image.new("RGB", (cols * cw, rows * ch), (20, 20, 20))
    dr = ImageDraw.Draw(sheet)
    for q, k in enumerate(ks):
        X, R = d["X"][k, who], d["R"][k, who]
        ox, oy = (q % cols) * cw, (q // cols) * ch
        to = lambda p: (ox + cw / 2 + (p[0] - X[0]) * sc, oy + ch * .55 - (p[1] - wl) * sc)      # noqa: E731
        dr.line([ox, oy + ch * .55, ox + cw, oy + ch * .55], fill=(60, 90, 140))
        # the solids' surface under the turtle's own depth: sample the highest solid along x at its z
        xs = np.linspace(X[0] - cw / 2 / sc, X[0] + cw / 2 / sc, 80)
        top = []
        for x in xs:
            ys = np.linspace(wl - .5, wl + .45, 96)
            dep = pool.touch(np.stack([np.full(96, x), ys, np.full(96, X[2])], 1), hard=False)[0]
            inside = np.flatnonzero(dep > 0)
            top.append(ys[inside.max()] if len(inside) else wl - .6)
        dr.line([to((x, y)) for x, y in zip(xs, top)], fill=(120, 100, 70), width=2)
        w = lambda p: X + R @ (np.asarray(p, float))                                           # noqa: E731
        rim = [w(np.array([0, RIM_Y, z]) * L) for z in (-.5, .5)]
        dome = [w(np.array([0, RIM_Y + DOME * np.sin(a), -.5 * np.cos(a)]) * L) for a in np.linspace(0, np.pi, 13)]
        dr.line([to(p) for p in dome + [w(np.array([0, FLOOR_Y, .4]) * L), w(np.array([0, FLOOR_Y, -.4]) * L), dome[0]]], fill=(220, 220, 220), width=2)
        look = d["look"][k, who]
        nd = np.array([np.sin(look[0]) * np.cos(look[1]), np.sin(look[1]), -np.cos(look[0]) * np.cos(look[1])])
        base = NECK_AT * L
        dr.line([to(w(base)), to(w(base + nd * (d["out"][k, who] * NECK + HEAD) * L))], fill=(240, 200, 120), width=4)
        for j in range(4):
            col = (120, 255, 120) if d["held"][k, who, j] else (255, 120, 120)
            dr.line([to(w(HIP[j] * L)), to(w(d["foot"][k, who, j]))], fill=col, width=3 if j % 2 else 1)
        dr.text((ox + 4, oy + 3), f"{k / fps:.1f}s go {d['go'][k, who]:.1f} eff {d['effort'][k, who]:.1f}", fill=(230, 230, 230))
        del rim
    sheet.save(out, quality=88)
    print(out)


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) >= 2 and a[0] == "trace":
        import time
        t0 = time.time()
        trace(a[1], float(a[2]) if len(a) > 2 else 30.0, a[3] if len(a) > 3 else "clip", int(a[4]) if len(a) > 4 else 5)
        print("wrote", a[1], "in %.0f s" % (time.time() - t0))
        tell(a[1], 1.0)
    elif len(a) >= 2 and a[0] == "tell":
        tell(a[1], float(a[2]) if len(a) > 2 else 1.0)
    elif len(a) >= 2 and a[0] == "haul":
        import time
        t0 = time.time()
        haul(a[1], float(a[2]) if len(a) > 2 else 60.0, a[3] if len(a) > 3 else "climb", int(a[4]) if len(a) > 4 else 5)
        print("wrote", a[1], "in %.0f s" % (time.time() - t0))
        tell_haul(a[1], 1.0)
    elif len(a) >= 3 and a[0] == "sticks2":
        sticks2(a[1], a[2], int(a[3]) if len(a) > 3 else 0, float(a[4]) if len(a) > 4 else 0.0, float(a[5]) if len(a) > 5 else None,
                every=float(a[6]) if len(a) > 6 else None)
    elif len(a) >= 4 and a[0] == "join":
        join(a[1], *a[2:])
    elif len(a) >= 3 and a[0] == "sticks":
        sticks(a[1], a[2], int(a[3]) if len(a) > 3 else 0, float(a[4]) if len(a) > 4 else 0.0, float(a[5]) if len(a) > 5 else None)
    else:
        raise SystemExit(__doc__)
