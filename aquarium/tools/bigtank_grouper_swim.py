"""The big tank's giant grouper as a body that moves only by what it does to the water (aquarium/service/world/swim.py), and how it behaves.

Its pieces: the spine's stations (the same outline and middle line as the mesh and the shader, bigtank_grouper.py), the belly fins as two small
plates, and each side fin as three strips of blade that sweep and turn exactly as bigtank_grouper.fin_frame draws them. Nothing here sets a place
or a speed: the fins' strokes and the tail's beat push on the water and the core answers with where the animal now is.

How it gets about (bigtank_grouper.py has the sources): it HOVERS on its side fins. Each fin rows: broadside on the half of its sweep that pushes,
edge on coming back; rowing both the same way drives it forward or backs it, rowing them against each other turns it on the spot, flapping them
up and down (flat going down, edge on coming up) lifts it. It does one or the other at a time, as a fish does. To TRAVEL it sweeps the fins back
flat and beats its tail (the core's Motor); the fins are then its planes: tilted, they lift or sink it as it goes. Its swim bladder keeps it level and weightless; nothing else holds it.

How it behaves, as its kind: it hangs, most of its life, on its side fins, breathing, looking about it: a stay as long as it happens to feel
like. Then it looks for other water it would like to be in (open, low over the sand more than high, a little drawn to the lit front, clear of
whoever is coming), turns to it on the spot with its fins and a curled tail, swims there, brakes with its fins and hangs again. There are no
places it is sent to and no timetable: where it goes is chosen from what is round it (`_look_about`). It is big and slow, and the others see it
and go round (bigtank_ahead.py: `half`); for them it holds its place, or backs a little. Nothing shoves it.
"""
from __future__ import annotations

import functools

import numpy as np
from numba import njit

from aquarium.service.world import swim as W
from aquarium.tools import bigtank_grouper as G
from aquarium.tools.bigtank_behave import turn as axes
from aquarium.tools.bigtank_behave import wrap

STATIONS = W.Spine.GRID[::4]
TAIL_FROM = 0.80                               # from here back the body is the tail fin: what it sheds is what pushes
SWING = 0.82                                   # the tail's swing as a share of the drawn one (bigtank_grouper.AMP)
DRAG = .006                                    # skin friction on the wetted area: a rough, mucous skin and big fins
# DRAG is half the figure it had (owner, 27 Dec: 'extremely efficient swimmers ... increase max speed AND reduce average effort'; half of the measured figure)
EDGE = .8                                      # the theory's pull at the tail's edge, discounted (a rounded fan, not a blade)
METACENTRE = .010                              # body lengths: how far the swim bladder's lift sits above the weight
FIN_U = np.array([1 / 6, .5, 5 / 6])           # where along the side fin its three strips are
FIN_CHORD = np.array([.085, .125, .130])       # how wide the blade is there, body lengths
FIN_LONG = G.PECT["long"] * .85                # the fan's mean reach
FIN_DRAG, FIN_MASS, FIN_LIFT = 2.2, .6, 1.5    # a plate swung broadside (more than a steady plate's 1.2: it meets its own wake); the water it carries, as a share of an endless strip's; its lift slope (a low fan)
SCULL_HZ = (.50, .75)                          # sculling beats a second: idling, and what full work adds
TAKE_UP = .35                                  # seconds over which the fins take up a new stroke
EASE, WISH = .20, .80                          # seconds: the spine's own inertia (swim.Motor.ease), and how whatever it wants comes and goes: a turn, a
#                                                climb, a drift ahead or back. None is ever set, or run at a rate that starts and stops dead: it is moved by
#                                                an acceleration that itself begins and ends smoothly (owner, 24 Dec). WISH is twice a shark's: slow and heavy.
#                                                EASE is no more than this on purpose: at .55 the two together made it hunt left and right as it travelled
LEAD, AHEAD = 2.0, 3.0                         # seconds ahead that it feels its own turn, on the spot and travelling: it begins to stop before it is there, or it would swing past
SETTLE, STEER = .35, .30                       # radians a second it turns at for each radian still to go, on the spot and travelling
SWITCH = .5                                    # seconds to change between rowing and flapping
TRIM = 2.5                                     # how much of that curl for each radian it is off the way it means to face
UNEVEN = .10                                   # its two fins never work quite alike as it hangs: this much more on one, then on the other (GUESS)
CURL = .75                                     # radians from snout to tail while it turns on the spot: the tail curled to the inside
TURN = .20                                     # radians a second it means to turn at there, at most (about 11 degrees: its fins hard over manage .22; a GUESS)
TOUCH, OFF = .05, .12                          # another's skin nearer than this many metres is contact; how fast (m/s) it then lets itself be moved off
BRAKE = .035                                   # m/s2: what its fins can take off its speed (measured: checks in test_bigtank_grouper.py); it begins to stop in time
HOLD = .12                                     # metres off its place that it does not mind
SNOUT, STERN = G.PIVOT, 1 - G.PIVOT            # body lengths from its middle (what it turns about) to its snout and to its tail's edge
ROCK, UNDER = .12, .24                         # metres it keeps from a rock beside it; body lengths from its middle to under its belly fins, and a hand more
WALL = .15                                     # metres it keeps its snout and its tail from the glass and the walls
YAWN = (1.3, 1.4, 1.5)                         # seconds: opening, held, closing
BREATH = .2                                    # the share of the record's pamp that is breathing (bigtank_grouper.pose); the rest is the yawn
BREATHS = (.32, .22)                           # breaths a second hanging still, and what hard work adds (GUESS: about twenty a minute, a big fish at rest)
ACT = {"hang_s": (35, 100), "go_m": (1.5, 5.0), "height": (.55, 1.9), "look_s": (10, 35), "yawn_s": 240.0, "front": .8, "low": .5, "whim": .6}
# what its row's `act` may set: seconds it hangs, metres it goes, metres above the sand it likes, seconds between two looks round, seconds between
# two yawns (about), and how strongly it likes the lit front water and the water low over the sand, beside plain whim

def outline():
    """At STATIONS, in body lengths: the whole silhouette's depth (fins and tail in), the body's width, the body's own height, the tail's wake."""
    form, sta = G.Form(), STATIONS
    body = sta <= G.END
    up, down = np.where(body, form.up(np.minimum(sta, G.END)), 0), np.where(body, form.down(np.minimum(sta, G.END)), 0)
    wide = np.where(body, 2 * form.wide(np.minimum(sta, G.END)), .006)
    tall = np.maximum(up + down, .004)
    top, low = up.copy(), -down.copy()
    for way, root, edge, high in G.MEDIAN.values():
        on = (sta >= root[0]) & (sta <= edge[-1])
        h = np.interp(sta[on], edge, high) * .7
        if way > 0:
            top[on] += h
        else:
            low[on] -= h
    at, half, back, high = G.TAIL
    fan = sta >= at
    reach = np.interp(sta[fan], [at, at + .45 * back, at + .85 * back, 1.0], [half, high, .8 * high, .25 * high])
    top[fan], low[fan] = np.maximum(top[fan], reach), np.minimum(low[fan], -reach)
    span = top - low
    tail = sta >= TAIL_FROM
    span[tail] = np.maximum.accumulate(top[tail]) - np.minimum.accumulate(low[tail])
    return top - low, wide, tall, span


def pelvic():
    """The belly fins as lifting plates: (along, out from the middle, up, area, lift slope), body lengths."""
    at, up, out = G.PELVIC["base"]
    form = G.Form()
    area = G.PELVIC["fan"] * G.PELVIC["long"] ** 2 * np.cos(G.PELVIC["turn"]) ** 2      # (as much of it as lies flat)
    return [(at + .03, float(form.wide(at)) * out + .02, float(form.mid(at) + up * form.high(at)) - .02, area, 1.8)]


NS = len(STATIONS) + 2                         # a grouper's pieces: its spine and belly fins, then six strips of side fin
PER = NS + 6


class Body:
    """One grouper's pieces in a Pieces that holds `PER` for each: its spine, its motor (what it does with the tail) and its side fins."""

    def __init__(self, pieces, first, metres=G.METRES):
        self.p, self.L = pieces, metres
        depth, wide, tall, span = outline()
        self.spine = W.Spine(pieces, slice(first, first + NS), 1, metres, tuple(SWING * a for a in G.AMP), G.PIVOT, G.WAVE, STATIONS, depth, wide, tall,
                             drag=DRAG, fins=pelvic(), tail_from=TAIL_FROM, span=span, edge=EDGE)
        self.motor = W.Motor(self.spine, G.HERTZ, G.SPEED, arch_most=.06)
        self.motor.trim = (-.03, .03)                                   # weightless: it has no need to swim tilted
        self.motor.ease[:] = EASE
        self.motor.lean_most = 0.0                                      # weightless and slow, it climbs on its tilted side fins; leaning its tail pressed the whole fish the wrong way
        self.motor.least = -10.0                                        # asked a speed below nought, its tail lies still: it hovers on its fins
        self.mass = float(self.spine.mass[0])
        self.fin = np.arange(first + NS, first + PER)                   # right fin's three strips, then the left's
        chord, long = np.tile(FIN_CHORD, 2) * metres, FIN_LONG / 3 * metres
        area = chord * long
        p = pieces
        p.mu[self.fin] = area * .006 * 1050
        p.mn[self.fin] = FIN_MASS * W.RHO * np.pi / 4 * chord ** 2 * long
        p.kn[self.fin] = .5 * W.RHO * FIN_DRAG * area
        p.ln[self.fin] = .5 * W.RHO * FIN_LIFT * area
        p.kt[self.fin] = .5 * W.RHO * .02 * 2 * area
        self.bases = np.stack([G.fin_base(1), G.fin_base(-1)])            # the right fin's root, the left's
        self.rest, self.hover, self.fold = (np.array(G.SCULL[q], float) for q in ("rest", "hover", "fold"))
        self.scull(0.0, (0.0, 0.0), 0.0)

    def scull(self, pect, rows, flap):
        """Write the side fins' strips as they are now: `rows` (left, right) and `flap` as bigtank_grouper.fin_frame has them."""
        p, k = self.p, G.SCULL
        _strips(float(pect), float(rows[1]), float(rows[0]), float(flap), float(min(max(self.spine.amp[0], 0.0), 1.0)), FIN_U, FIN_LONG, self.bases, float(self.L),
                self.rest, self.hover, self.fold, k["swing"], k["lag"], k["feather"], k["flutter"], *k["plane"], int(self.fin[0]), p.r, p.t, p.n, p.b)


@njit(cache=True)
def _strips(pect, row_r, row_l, flap, fold, us, long, base, L, rest, hover, fold_at, swing, lag, feather, flutter, plane, aside, at, r, t, n, b):
    """The side fins' strips now: bigtank_grouper.fin_frame for each, as plain loops (the test holds the two together)."""
    held = 1.0 - fold
    for k in range(2):
        side = 1.0 if k == 0 else -1.0
        row = row_r if k == 0 else row_l
        work = min(abs(row) + abs(flap), 1.0)
        out, gear = work * (2 - work), min(max(row - flap, -1.0), 1.0) * (2 - work)
        phi0, th0, tw0 = [(rest[i] + (hover[i] - rest[i]) * out) * held + fold_at[i] * fold for i in range(3)]
        for j in range(us.shape[0]):
            u = us[j]
            ph = 2 * np.pi * (pect - lag * u)
            reach = (.55 + .45 * u) * swing * held
            phi = phi0 + reach * abs(row) * np.sin(ph) + aside * abs(flap) * fold
            th = th0 + reach * abs(flap) * np.sin(ph)
            tw = tw0 - plane * flap * fold + (feather * gear * np.tanh(3 * np.cos(ph)) + flutter * u * np.sin(2 * ph + 1.3)) * held
            sp, cp, st, ct, sn, cn = np.sin(phi), np.cos(phi), np.sin(th), np.cos(th), np.sin(tw), np.cos(tw)
            ex, ey, ez = side * sp * ct, st, cp * ct
            fx, fy, fz = side * cp, 0.0, -sp
            gx, gy, gz = -side * sp * st, ct, -cp * st
            i = at + 3 * k + j
            r[i, 0], r[i, 1], r[i, 2] = (base[k, 0] + u * long * ex) * L, (base[k, 1] + u * long * ey) * L, (base[k, 2] + u * long * ez) * L
            nx, ny, nz = cn * fx + sn * gx, cn * fy + sn * gy, cn * fz + sn * gz
            # the blade's own lengthwise direction, for the lift of a plate: the body's long axis laid in the blade's plane
            tx, ty, tz = -nz * nx, -nz * ny, 1.0 - nz * nz
            d = np.sqrt(tx * tx + ty * ty + tz * tz)
            if d < .05:                                                # broadside to the body's axis: any direction in the plane does
                tx, ty, tz, d = ex, ey, ez, 1.0
            tx, ty, tz = tx / d, ty / d, tz / d
            t[i, 0], t[i, 1], t[i, 2] = tx, ty, tz
            n[i, 0], n[i, 1], n[i, 2] = nx, ny, nz
            b[i, 0], b[i, 1], b[i, 2] = ny * tz - nz * ty, nz * tx - nx * tz, nx * ty - ny * tx


def alone(metres=G.METRES):
    """One grouper by itself in open water, for the checks: (pieces, body, swim)."""
    p = W.Pieces(np.zeros(PER, int))
    b = Body(p, 0, metres)
    w = W.Swim(p, [[0, 0, 0]], [np.eye(3)], sink=[0.0], righting=[b.mass * W.G * METACENTRE * metres])
    return p, b, w


def _clip(x, a, b):
    """np.clip, the smooth step and the sign, of one number: numpy takes several microseconds over each, and there are thirty a step."""
    return a if x < a else b if x > b else x


def _ease(a, b, x):
    t = _clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _sign(x):
    return (x > 0) - (x < 0)


def _come(state, goal, dt):
    """Towards `goal` as a mass on a well damped spring goes: `state` is [where it is, how fast it moves]."""
    state[1] += ((goal - state[0]) / WISH - 2 * state[1]) * dt / WISH
    state[0] += state[1] * dt
    return state[0]


@njit(cache=True)
def _press(past, off, stiff, damp):
    """How hard a wall presses a piece `past` metres into it that moves off it at `off` metres a second: a spring, and never a pull."""
    return max(stiff * past - damp * off, 0.0) if past > 0 else 0.0


@njit(cache=True)
def _walls(push, X, R, r, xi, room, per, side, vert, stiff, damp, glass, floor, surface):
    """What the glass, the walls, the sand and the surface press on each piece (one left outside when the tank was made smaller is not thrown in: it
    swims in). Gives the hardest."""
    most = 0.0
    for i in range(r.shape[0]):
        e = i // per
        x0, x1, back = room[e]
        x = X[e, 0] + R[e, 0, 0] * r[i, 0] + R[e, 0, 1] * r[i, 1] + R[e, 0, 2] * r[i, 2]
        y = X[e, 1] + R[e, 1, 0] * r[i, 0] + R[e, 1, 1] * r[i, 1] + R[e, 1, 2] * r[i, 2]
        z = X[e, 2] + R[e, 2, 0] * r[i, 0] + R[e, 2, 1] * r[i, 1] + R[e, 2, 2] * r[i, 2]
        k, c = stiff[i], damp[i]
        push[i, 0] += _press(x0 - (x - side[i]), xi[e, 0], k, c) if X[e, 0] > x0 + .3 else 0.0
        push[i, 0] -= _press(x + side[i] - x1, -xi[e, 0], k, c) if X[e, 0] < x1 - .3 else 0.0
        push[i, 1] += _press(floor - (y - vert[i]), xi[e, 1], k, c) - _press(y + vert[i] - surface, -xi[e, 1], k, c)
        push[i, 2] += _press(back - (z - side[i]), xi[e, 2], k, c) if X[e, 2] > back + .3 else 0.0
        push[i, 2] -= _press(z + side[i] - glass, -xi[e, 2], k, c)
        most = max(most, abs(push[i, 0]), abs(push[i, 1]), abs(push[i, 2]))
    return most


# ------------------------------------------------------------------------------------------------------- in the tank

@functools.lru_cache(None)
def _coarse():
    return G.coarse()


@functools.lru_cache(None)
def _whole():
    return G.shape()


class SwimGrouper:
    """A grouper of the tank. Each step it decides what it wants: to hang here, to face there, to go to that water; and turns that into what its
    body does: the tail's beat for a journey (`want`, for its motor), its side fins' strokes to hang, turn and brake (`rows`, `flap`), its tail's
    curl. Where it then is, is the water's answer (Water.step)."""

    in_water = sees_others = has_wishes = True                       # has_wishes: the world's timetable leaves it alone (bigtank._urges)
    managed, idle, kind = False, "hover", "grouper"
    moods = ("cruise", "glass", "rise", "yawn")                      # none of what it does is a manoeuvre the others must make way for
    berth, heave = TOUCH, 0.0                # (heave: the world's lift of the drawn body off its place; a grouper has none)
    ahead, hardest, steepest, lag = None, .16, .30, 3.0              # for bigtank_ahead.py: what it can do about something in its way when it swims
    room = (-10.5, 10.5, -15.0)                                      # its walls: left, right, back. The world sets it at any time; read afresh each step

    def __init__(self, pos, yaw, metres=G.METRES, act=None, tank=None, seed=0):
        self.rng = np.random.default_rng([seed, 31])
        self.pos, self.yaw, self.bl, self.span = np.array(pos, float), float(yaw), float(metres), float(metres)
        self.A = axes(self.yaw, 0, 0)
        self.act, self.tank = {**ACT, **(act or {})}, dict(tank or {})
        self.half = (.20 * self.bl, .20 * self.bl, .60 * self.bl)       # what the others see of it: side fins out, back fin up, its long hind end
        self.at, self.face, self.do, self.stage, self.t = self.pos.copy(), self.yaw, "hover", "hang", 0.0
        self.goal, self.way, self.since = self.pos.copy(), 1.0, 0.0
        self.want, self.curl = (0.0, -1.0, 0.0), 0.0
        self.rows, self.flap, self.mode, self.pect, self.yawn, self.air = np.zeros(2), 0.0, 0.0, float(self.rng.uniform()), 0.0, float(self.rng.uniform())
        self.u = self.vy = self.w = self.pitch = self.bank = self.phase = self.bend = self.amp = 0.0
        self.turning, self.climbing, self.rising, self.going = ([0.0, 0.0] for _ in range(4))      # what it wants of each now, and how fast that is changing
        self.speed, self.steering, self.met, self.told, self.wary = 0.0, (0.0, 0.0), None, 0.0, 0.0
        self.bed, self.top, self.lowest, self.felt = -1e9, 1e9, -1e9, 0.0
        self.leave = float(self.rng.uniform(5, self.act["hang_s"][1]))      # it begins somewhere in the middle of a stay
        self.look = float(self.rng.uniform(*self.act["look_s"]))
        self.gape = float(self.rng.exponential(self.act["yawn_s"]))
        self.gaped = -99.0
        self.shift = self.back = self.dodge = 0.0                      # (the world reads these of every animal; a grouper has no rounds)
        self.ring, self.level, self.rank = 1.0, float(self.pos[1]), 5.0
        self.plan = []

    # -------------------------------------------------------------------------------------------- what the world asks of it
    def tell(self, do, arg=None):
        """What the panel asks of it (nothing else does): it goes when it next may, its own way."""
        self.plan.append((do, arg))

    def busy(self) -> bool:
        return self.do != "hover" or bool(self.plan)

    def break_off(self) -> bool:
        return False

    @property
    def travel(self) -> bool:
        return self.stage == "go"

    @property
    def thick(self):
        return .22 * self.bl

    def extent(self):
        return .26 * self.bl, .64 * self.bl, .22 * self.bl, .23 * self.bl

    def nudge(self, v):
        """The world's hint of the way clear of another: it holds its place, and leaves it to them."""

    def bump(self, way, gap):
        """Another's skin nearer than its `berth`: contact, or as good as."""
        self.met, self.told = (np.asarray(way, float), float(gap)), self.t

    def record(self) -> dict:
        """The wire record: phase the tail's beat (turns), amp its strength (1 = travelling; the side fins are laid back by as much), bend as the
        sharks'; pect the side fins' sculling beat (turns); k: the left fin's rowing, the right's, both fins' flapping, each -1..1
        (bigtank_grouper.fin_frame); pamp: up to BREATH a breath (0 the mouth a little open, BREATH shut with the gill covers out), above it the yawn."""
        breath = (.5 - .5 * np.cos(2 * np.pi * self.air)) ** 1.3
        pamp = BREATH * (breath + (1 - breath) * min(4 * self.yawn, 1.0)) + (1 - BREATH) * self.yawn
        return {"phase": self.phase, "amp": self.amp, "bend": self.bend / G.BEND, "pect": self.pect, "pamp": float(pamp),
                "k": (float(self.rows[0]), float(self.rows[1]), float(self.flap))}

    def body(self, m):
        """A mesh's points now, in the tank. `m`: a mesh of bigtank_grouper.shape (or its points: the whole mesh's)."""
        if not isinstance(m, dict):
            m = _whole()
        r = self.record()
        P = G.pose(m, self.phase, self.amp, self.bend, self.pect, (float(self.rows[0]), float(self.rows[1])), float(self.flap), r["pamp"])
        return P * self.bl @ self.A.T + self.pos

    def hull(self):
        return self.body(_coarse())

    # --------------------------------------------------------------------------------------------------------- what it sees
    def _rocky(self, p, near):
        """Has each of these places (n, 3) a rock within `near` metres to the side that stands higher than its belly there? (The rocks are the
        look-ahead's: boxes x0, x1, y0, y1, z0, z1.)"""
        r = getattr(self.ahead, "rocks", None)
        if r is None or not len(r):
            return np.zeros(len(p), bool)
        x, y, z = p[:, 0, None], p[:, 1, None], p[:, 2, None]
        off = np.hypot(np.maximum(np.maximum(r[:, 0] - x, x - r[:, 1]), 0), np.maximum(np.maximum(r[:, 4] - z, z - r[:, 5]), 0))
        return ((off < near) & (y - UNDER * self.bl < r[:, 3])).any(1)

    def _lowest(self):
        """How low it may sink where it is: over a rock that its snout or its tail could come above as it turns, no lower than clear of that."""
        r = getattr(self.ahead, "rocks", None)
        if r is None or not len(r):
            return -1e9
        x, _, z = self.pos
        off = np.hypot(np.maximum(np.maximum(r[:, 0] - x, x - r[:, 1]), 0), np.maximum(np.maximum(r[:, 4] - z, z - r[:, 5]), 0))
        # a rock it is already beside, and lower than the top of, is one it hangs next to: it keeps off that by not turning into it
        under = (off < STERN * self.bl + ROCK) & (self.pos[1] - .8 * UNDER * self.bl > r[:, 3])
        return float(r[under, 3].max() + UNDER * self.bl) if under.any() else -1e9

    def _fits(self, yaw, pos=None) -> bool:
        """Is there water for its snout and its tail, facing that way here?"""
        x, _, z = self.pos if pos is None else pos
        s, c = np.sin(yaw), -np.cos(yaw)                                 # which way its snout is: along the glass, toward it
        thick, x0, x1, back = .16 * self.bl, *self.room
        nose, tail = SNOUT * self.bl, -STERN * self.bl
        ends = [(x + s * q, z + c * q) for q in (nose, tail)]
        side_x, side_z = WALL + thick * abs(c), WALL + thick * abs(s)
        y = self.pos[1] if pos is None else pos[1]
        if self._rocky(np.array([[ex, y, ez] for ex, ez in ends + [(x, z)]]), thick + ROCK).any():
            return False
        return all(x0 + side_x < ex < x1 - side_x and back + side_z < ez < -side_z for ex, ez in ends)

    def _swing(self, to):
        """(the heading it can turn to on the spot, the way round): the shorter way if snout and tail have the water for it, else the other, else
        as far as there is water for."""
        best = self.yaw, 1.0, 9.0
        for way in ((1, -1) if wrap(to - self.yaw) >= 0 else (-1, 1)):
            full = (way * (to - self.yaw)) % (2 * np.pi)
            turns = np.arange(0, full + .12, .12)
            turns[-1] = full
            ok = [self._fits(self.yaw + way * q) for q in turns]
            stop = len(turns) if all(ok) else next((k for k in range(len(turns)) if not ok[k] and k >= (0 if ok[0] else 3)), len(turns))
            got = turns[max(stop - 1, 0)]
            if stop == len(turns):
                return self.yaw + way * full, float(way)
            left = abs(wrap(to - self.yaw - way * got))
            if left < best[2] - .2:
                best = self.yaw + way * got, float(way), left
        return best[:2]

    def _likes(self, p, others, away=True):
        """How much it would like to be at each of these places (n, 3)."""
        a = self.act
        lo, hi = a["height"]
        front = np.exp(p[:, 2] / 3.5)
        low = 1 - np.clip((p[:, 1] - self.bed - lo) / max(hi - lo, .1), 0, 1)
        off = np.abs(wrap(np.arctan2(p[:, 0] - self.pos[0], self.pos[2] - p[:, 2]) - self.yaw)) / np.pi
        like = a["front"] * front + a["low"] * low - .3 * off + a["whim"] * self.rng.gumbel(size=len(p))
        for o in others:                                                  # not where somebody is, or is on its way to
            if o is self:
                continue
            then = o.pos + -o.A[:, 2] * o.speed * np.linspace(0, 10, 6)[:, None]
            d = np.linalg.norm(p[:, None] - then[None], axis=2).min(1)
            like -= 2.0 * np.clip(1 - d / (1.2 + .6 * (o.span + self.span)), 0, 1)
        return like

    def _look_about(self, do, arg, others):
        """Other water it would like to be in: of a few dozen places round it that it could go to, the one it likes best just now."""
        rng, n, (x0, x1, back) = self.rng, 40, self.room
        lo, hi = self.act["height"]
        near = .75 + WALL
        r, q = rng.uniform(*self.act["go_m"], n), rng.uniform(-np.pi, np.pi, n)
        p = np.stack([self.pos[0] + r * np.sin(q), self.bed + rng.uniform(lo, hi, n), self.pos[2] - r * np.cos(q)], 1)
        if do == "glass":                                                 # the panel asked for the glass: anywhere near there
            x = arg[0] if arg is not None else self.pos[0]
            p[:, 0], p[:, 2] = x + rng.uniform(-1, 1, n), -rng.uniform(near, near + .5, n)
            p[:, 1] = rng.uniform(-.35, .2, n)
        elif do == "rise":
            p[:, 1] = self.bed + (self.top - self.bed) * rng.uniform(.35, .6, n)
        p[:, 1] = np.clip(p[:, 1], self.bed + .32 * self.bl, self.top - .30 * self.bl)
        rim = STERN * self.bl + WALL
        inside = (p[:, 0] > x0 + rim) & (p[:, 0] < x1 - rim) & (p[:, 2] > back + rim) & (p[:, 2] < -near)
        if not inside.any():                                              # outside its walls (the tank was made smaller), or in a corner: inwards
            p[:, 0], p[:, 2] = np.clip(p[:, 0], x0 + rim, x1 - rim), np.clip(p[:, 2], back + rim, -near)
            inside[:] = True
        rocky = self._rocky(p, STERN * self.bl + ROCK)                    # there it could not turn
        return p[np.argmax(self._likes(p, others) - 1e3 * ~inside - 5e2 * rocky)]

    def _coming(self, others) -> float:
        """0..1: is something about to pass close ahead of its snout?"""
        snout, most = self.pos - self.A[:, 2] * SNOUT * self.bl, 0.0
        for o in others:
            if o is self:
                continue
            gap, drift = o.pos - snout, -o.A[:, 2] * o.speed
            when = float(np.clip(-(gap @ drift) / max(drift @ drift, 1e-3), 0, 6))
            close = gap + drift * when
            if close @ -self.A[:, 2] > 0:
                most = max(most, 1 - float(np.linalg.norm(close)) / (.5 * o.span + .5))
        return float(np.clip(1.5 * most, 0, 1))

    # ------------------------------------------------------------------------------------------------------ what it does
    def _hang(self, others):
        self.stage, self.do = "hang", "hover" if self.do != "yawn" else "yawn"
        fwd = -self.A[:, 2] * np.array([1, 0, 1])
        self.at = self.pos + fwd * np.clip(self.u * abs(self.u) / (2 * BRAKE), -.6, 1.4)      # where its fins will have stopped it
        self.at[1] = self.goal[1]
        self.face = self.yaw
        self.leave = self.t + float(self.rng.uniform(*self.act["hang_s"]))
        self.look = self.t + float(self.rng.uniform(*self.act["look_s"])) * .5

    def think(self, dt, others):
        since = self.t - self.gaped
        self.yawn = float(_clip(min(since / YAWN[0], (sum(YAWN) - since) / YAWN[2]), 0, 1) ** 1.5) if since < sum(YAWN) else 0.0
        if self.do == "yawn" and since >= sum(YAWN):
            self.do = "hover"
        self.wary += (self._coming(others) - self.wary) * min(dt * 6 / .8, 1.0) if int(self.t / dt + .5) % 6 == 0 else 0.0
        if self.stage == "hang":
            ask = self.plan[0] if self.plan and self.do == "hover" else None
            if (ask and ask[0] == "yawn") or (self.t > self.gape and self.do == "hover"):
                self.do, self.gaped, self.gape = "yawn", self.t, self.t + 30 + float(self.rng.exponential(self.act["yawn_s"]))
                if ask:
                    self.plan.pop(0)
            elif self.do == "hover" and (ask or self.t > self.leave) and self.wary < .2:
                self.do, arg = self.plan.pop(0) if ask else ("cruise", None)
                self.goal, self.stage, self.since = self._look_about(self.do, arg, others), "turn", self.t
            elif self.t > self.look:                                      # it looks another way: a small turn, more often than a large one
                self.look = self.t + float(self.rng.uniform(*self.act["look_s"]))
                self.face, self.way = self._swing(self.yaw + float(_clip(self.rng.normal(0, .7), -1.6, 1.6)))
        if self.stage == "turn":
            gap = self.goal - self.pos
            head = float(np.arctan2(gap[0], -gap[2]))
            if self.t - self.since < dt * 1.5 or int(self.t / dt + .5) % 30 == 0:
                self.face, self.way = self._swing(head)
            if abs(wrap(self.face - self.yaw)) < .22 and self.wary < .4:      # as near as there is water to turn in: off it goes, and it turns the rest later
                self.stage, self.since = "go", self.t
            elif self.t - self.since > 60:
                self._hang(others)
        elif self.stage == "go":
            gap = self.goal - self.pos
            flat, off = float(np.hypot(gap[0], gap[2])), wrap(float(np.arctan2(gap[0], -gap[2])) - self.yaw)
            stop = self.u * abs(self.u) / (2 * BRAKE)
            s, c = np.sin(self.yaw), -np.cos(self.yaw)                   # water ahead of its snout, to the wall it is heading for
            x0, x1, back = self.room
            left = min((x1 - self.pos[0]) / s if s > .05 else (x0 - self.pos[0]) / s if s < -.05 else 99.0, -self.pos[2] / c if c > .05 else (back - self.pos[2]) / c if c < -.05 else 99.0)
            inside = x0 < self.pos[0] < x1 and self.pos[2] > back
            if flat < stop + .25 or (inside and left < SNOUT * self.bl + WALL + .2 + stop) or self.t - self.since > 45:
                if flat > 1.2 + stop and self.t - self.since < 45:         # it only ran out of water that way: turn again, and on
                    self.stage, self.since = "turn", self.t
                    self.at = self.pos + -self.A[:, 2] * np.array([1, 0, 1]) * min(stop, 1.4)
                else:
                    self._hang(others)
            elif abs(off) > 1.0 and self.t - self.since > 3:
                self.stage, self.since = "turn", self.t
                self.at = self.pos + -self.A[:, 2] * np.array([1, 0, 1]) * min(stop, 1.4)

    def step(self, dt, others=()):
        self.t += dt
        self.think(dt, others)
        fwd = np.array([np.sin(self.yaw), 0.0, -np.cos(self.yaw)])
        work = max(abs(float(self.rows[0])), abs(float(self.rows[1])), abs(self.flap), self.amp)
        self.air = (self.air + (BREATHS[0] + BREATHS[1] * work) * dt) % 1.0
        if self.stage == "go":
            gap = self.goal - self.pos
            flat = max(float(np.hypot(gap[0], gap[2])), .3)
            turn = float(_clip(STEER * (wrap(float(np.arctan2(gap[0], -gap[2])) - self.yaw) - AHEAD * self.w), -self.hardest, self.hardest))
            climb = float(_clip(gap[1] / flat, -.22, .22))
            if self.ahead is not None:
                turn, climb = self.ahead.steer(self, turn, climb)
            self.steering = turn, climb
            speed = G.SPEED * float(_clip(1 - .7 * self.wary, .4, 1.0))
            self.want, self.curl = (_come(self.turning, turn, dt), speed, _come(self.climbing, climb, dt)), 1.3
            _come(self.going, 0.0, dt)
            S, N, H = 0.0, 0.0, float(_clip((_come(self.rising, _clip(.6 * gap[1], -.08, .08), dt) - self.vy) / .05, -1, 1))      # its fins, laid back, are planes
        else:
            if self.stage == "hang" and self.wary > .3 and self._fits(self.yaw, self.pos - .3 * fwd) and (self.at - self.pos) @ fwd > -.25:
                self.at = self.at - fwd * .06 * self.wary * dt            # somebody passes close ahead: it backs a little
            gap = self.at - self.pos
            if self.t > self.felt:
                self.lowest, self.felt = self._lowest(), self.t + .25
            gap[1] = max((self.goal if self.stage == "turn" else self.at)[1], self.lowest) - self.pos[1]
            ahead = float(gap @ fwd)
            if self.stage == "hang" and abs(self.u) < .03 and np.hypot(gap[0], gap[2]) > .5:      # drifted off: here is as good
                self.at[[0, 2]] = self.pos[[0, 2]]
            ahead = _sign(ahead) * max(abs(ahead) - HOLD, 0.0)
            u_want = _come(self.going, float(_sign(ahead) * min(.08, np.sqrt(BRAKE * abs(ahead)))), dt)
            off = (self.face - self.yaw) % (2 * np.pi) if self.way > 0 else -((self.yaw - self.face) % (2 * np.pi))      # the way round it chose
            if abs(off) > 2 * np.pi - .6 or abs(wrap(off)) < .25:         # there, or a little past it
                off = wrap(off)
            quiet = self.stage == "hang" and abs(off) < .10
            w_want = _come(self.turning, 0.0 if quiet else TURN * float(np.tanh(SETTLE * (off - LEAD * self.w) / TURN)), dt)
            idle = .16 * np.sin(2 * np.pi * self.t / 6.3) * _ease(.10, .02, abs(self.u))      # it sculls as it hangs, a little forward, a little back
            S = float(_clip((u_want - self.u) / .06 + idle, -1, 1))
            N = float(_clip((w_want - self.w) / .10 + UNEVEN * np.sin(2 * np.pi * self.t / 8.7 + 1.0) * _ease(.10, .02, abs(self.u)), -1, 1))
            _come(self.climbing, 0.0, dt)
            v_want = _come(self.rising, float(_clip(.6 * gap[1], -.08, .08)) if abs(gap[1]) > .06 else 0.0, dt)
            H = float(_clip((v_want - self.vy) / .05, -1, 1)) if abs(gap[1]) > .06 or abs(self.vy) > .02 else 0.0
            curling = float(_clip(TRIM * (off - .5 * LEAD * self.w), -1, 1))      # hanging, the tail trims what the fins, never quite in step, turn it by
            self.want, self.curl = (.2 * _sign(curling), -1.0, 0.0), max(CURL * abs(curling), 1e-3)      # the tail does not beat: it is curled to the inside
            self.steering = self.w, 0.0
        # the fins: rowing (the same way: forward or back; against each other: a turn) or flapping (up or down), one at a time
        row = np.array([float(_clip(S + N, -1, 1)), float(_clip(S - N, -1, 1))])
        row = row * np.array([_ease(.03, .10, abs(q)) for q in row])                        # a fish does not answer every hair's breadth
        H = H * _ease(.05, .15, abs(H))
        flap = 1.0 if abs(H) > 1.2 * max(abs(float(row[0])), abs(float(row[1]))) + .05 else 0.0
        self.mode += float(_clip(flap - self.mode, -dt / SWITCH, dt / SWITCH))
        k = min(dt / TAKE_UP, 1.0)
        self.rows += (row * (1 - self.mode) - self.rows) * k
        self.flap += (H * self.mode - self.flap) * k
        self.pect = (self.pect + (SCULL_HZ[0] + SCULL_HZ[1] * max(abs(float(self.rows[0])), abs(float(self.rows[1])), abs(self.flap))) * dt) % 1.0


class Water:
    """All the groupers of a tank as one set of bodies, stepped together once a tick. The glass, the walls, the sand and the surface are what a
    body meets if its steering failed: a springy wall on each piece of it, never a move."""

    GLASS, WALL = -.10, 9.0                        # metres: where the glass begins to press; how stiff a wall is (radians a second, critically damped)

    def __init__(self, animals, tank, seed=0):
        self.animals = list(animals)
        n = len(self.animals)
        self.p = W.Pieces(np.repeat(np.arange(n), PER))
        self.bodies = [Body(self.p, j * PER, a.bl) for j, a in enumerate(self.animals)]
        self.who = [np.array([j]) for j in range(n)]
        self.swim = W.Swim(self.p, [a.pos for a in self.animals], [a.A for a in self.animals], sink=np.zeros(n),
                           righting=[b.mass * W.G * METACENTRE * b.L for b in self.bodies])
        depth, wide, tall, span = outline()
        self.side = np.concatenate([np.concatenate([wide / 2, [.03, .03], np.full(6, .04)]) * b.L for b in self.bodies])
        self.vert = np.concatenate([np.concatenate([depth / 2, [.03, .03], np.full(6, .04)]) * b.L for b in self.bodies])
        mass = np.concatenate([np.full(PER, b.mass) for b in self.bodies])
        self.heft = mass / PER                     # (times 1.8 where it is used: a body broadside takes nearly its own weight of water with it)
        self.stiff, self.damp = mass * self.WALL ** 2 / 4, mass * 2 * self.WALL / 4      # a body meets a wall with about four of its pieces
        self.floor, self.surface = tank["floor"] + .06, tank["surface"] - .06
        self.pressed = 0.0                         # for the checks: the hardest any wall pressed last step, newtons
        for a in self.animals:
            a.bed, a.top = self.floor, self.surface
            a.at[1] = a.goal[1] = float(np.clip(a.at[1], a.bed + .32 * a.bl, a.top - .3 * a.bl))

    def step(self, dt):
        sw, p = self.swim, self.p
        for a, b, who in zip(self.animals, self.bodies, self.who):
            m = b.motor
            m.bend_most, m.bend_rate = a.curl, 1.2 if a.travel else .5
            m.turn[0], m.speed[0], m.climb[0] = a.want
            if not a.travel:
                m.more[0] = 0.0                                  # its fins turn it now: nothing for the tail to make up for when it sets off
            m.sense(sw, who, dt)
            m.act(dt)
            b.scull(a.pect, a.rows, a.flap)
        push = np.zeros_like(p.r)
        room = np.array([a.room for a in self.animals], float)
        self.pressed = _walls(push, sw.X, sw.R, p.r, sw.xi, room, PER, self.side, self.vert, self.stiff, self.damp, self.GLASS, self.floor, self.surface)
        for j, a in enumerate(self.animals):                     # contact: another's skin on its own. It gives, slowly, and no faster than OFF
            if a.met is None:
                continue
            if a.t - a.told > .05 or a.met[1] >= TOUCH:          # the world has stopped telling it: that one has gone
                a.met = None
                continue
            way, gap = a.met
            e = slice(j * PER, (j + 1) * PER)
            slow = OFF * (1 - max(gap, 0) / TOUCH) - float(sw.xi[j, :3] @ way)
            push[e] += way * (1.8 * self.heft[e] * max(slow, 0.0) / .5)[:, None]
        sw.step(dt, push=push)
        k = min(dt / .25, 1.0)
        for j, (a, b) in enumerate(zip(self.animals, self.bodies)):
            m, sp, R, xi = b.motor, b.spine, sw.R[j], sw.xi[j]
            a.pos, a.A = sw.X[j].copy(), R.copy()
            a.yaw = float(np.arctan2(-R[0, 2], R[2, 2]))            # where its nose points (at a hover there is no beat to even out)
            a.u += (float(-xi[:3] @ R[:, 2]) - a.u) * k             # what it feels of its own movement: forward, up, turning to the right
            a.vy += (float(xi[1]) - a.vy) * k
            a.w += (float(-xi[4]) - a.w) * k
            a.pitch, a.bank, a.speed = float(m.pitch[0]), float(-m.roll[0]), max(a.u, 0.0)
            a.phase, a.bend, a.amp, a.level = float(sp.phase[0]), float(sp.bend[0]), float(np.clip(sp.amp[0], 0, 1)), float(a.pos[1])


SwimGrouper.Water = Water
