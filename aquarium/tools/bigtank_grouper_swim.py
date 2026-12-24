"""The big tank's giant grouper as a body that moves only by what it does to the water (aquarium/service/world/swim.py), and how it behaves.

Its pieces: the spine's stations (the same outline and middle line as the mesh and the shader, bigtank_grouper.py), the belly fins as two small
plates, and each side fin as three strips of blade that sweep and turn exactly as bigtank_grouper.fin_frame draws them. Nothing here sets a place
or a speed: the fins' strokes and the tail's beat push on the water and the core answers with where the animal now is.

How it gets about (bigtank_grouper.py has the sources): it HOVERS on its side fins. Each fin rows: broadside on the half of its sweep that pushes,
edge on coming back; rowing both the same way drives it forward or backs it, rowing them against each other turns it on the spot, flapping them
up and down (flat going down, edge on coming up) lifts it. It does one or the other at a time, as a fish does. To TRAVEL it sweeps the fins back
flat and beats its tail (the core's Motor); the fins are then its planes: tilted, they lift or sink it as it goes. Its swim bladder keeps it level and weightless; nothing else holds it.

How it behaves, as its kind: long spells hovering low over the sand at one of a few favoured places; now and then (its row's `act`) it moves to
another, rises to mid water for a while, comes to the glass and hangs there side on, or yawns. It gives way, slowly, to anything of a higher rank.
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
DRAG = .012                                    # skin friction on the wetted area: a rough, mucous skin and big fins
EDGE = .8                                      # the theory's pull at the tail's edge, discounted (a rounded fan, not a blade)
METACENTRE = .012                              # body lengths: how far the swim bladder's lift sits above the weight
FIN_U = np.array([1 / 6, .5, 5 / 6])           # where along the side fin its three strips are
FIN_CHORD = np.array([.085, .125, .130])       # how wide the blade is there, body lengths
FIN_LONG = G.PECT["long"] * .85                # the fan's mean reach
FIN_DRAG, FIN_MASS, FIN_LIFT = 2.2, .6, 1.5    # a plate swung broadside (more than a steady plate's 1.2: it meets its own wake); the water it carries, as a share of an endless strip's; its lift slope (a low fan)
SCULL_HZ = (.55, .65)                          # sculling beats a second: idling, and what full work adds
TAKE_UP = .25                                  # seconds over which the fins take up a new stroke
SWITCH = .5                                    # seconds to change between rowing and flapping
BERTH, BUMP = 1.0, .30                         # metres between skins at which it starts to get clear; inside which the water between two bodies presses them apart
PRESS, YIELD = 4.0, 16.0                       # that press on the whole body: a second squared a metre inside BUMP (its square), a second of the gap's own closing. Much
                                               # more damping than spring: it is brought to the other's pace, not thrown off it
ARRIVE, LEAVE = .7, 1.3                        # metres from its place inside which it hovers; beyond which it travels there
BRAKE = .010                                   # m/s2: what its fins can take off its speed; it comes in no faster than it can stop
LEAD = (2.4, -1.7)                             # coming to the glass: it first makes for a place this far short along it and this far off it, and so arrives side on
HANG = {"rise": (15, 40), "glass": (20, 50)}   # seconds it stays, by what it is doing (the row's `act` may give its own)
YAWN = (1.3, 1.4, 1.5)                         # seconds: opening, held, closing
GLASS_AT = -.62                                # where its middle hangs when it is side on at the glass, metres
ROUND = 1.7                                    # metres: the circle it turns on when travelling (0.3 m/s at about 10 degrees a second)
SNOUT = .26                                    # body lengths from its middle to its snout
_IN = np.linspace(0, np.pi / 2, 91)            # angles toward the glass, for `most_in`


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
    area = .55 * G.PELVIC["long"] * G.PELVIC["long"] * .8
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
        self.hover, self.fold = np.array(G.SCULL["hover"], float), np.array(G.SCULL["fold"], float)
        self.scull(0.0, (0.0, 0.0), 0.0)

    def scull(self, pect, rows, flap):
        """Write the side fins' strips as they are now: `rows` (left, right) and `flap` as bigtank_grouper.fin_frame has them."""
        p, k = self.p, G.SCULL
        _strips(float(pect), float(rows[1]), float(rows[0]), float(flap), float(min(max(self.spine.amp[0], 0.0), 1.0)), FIN_U, FIN_LONG, self.bases, float(self.L),
                self.hover, self.fold, k["swing"], k["lag"], k["feather"], k["flutter"], k["plane"], int(self.fin[0]), p.r, p.t, p.n, p.b)


@njit(cache=True)
def _strips(pect, row_r, row_l, flap, fold, us, long, base, L, hover, fold_at, swing, lag, feather, flutter, plane, at, r, t, n, b):
    """The side fins' strips now: bigtank_grouper.fin_frame for each, as plain loops (the test holds the two together)."""
    held = 1.0 - fold
    for k in range(2):
        side = 1.0 if k == 0 else -1.0
        row = row_r if k == 0 else row_l
        gear = min(max(row - flap, -1.0), 1.0)
        for j in range(us.shape[0]):
            u = us[j]
            ph = 2 * np.pi * (pect - lag * u)
            reach = (.55 + .45 * u) * swing * held
            phi = hover[0] + (fold_at[0] - hover[0]) * fold + reach * abs(row) * np.sin(ph)
            th = hover[1] + (fold_at[1] - hover[1]) * fold + reach * abs(flap) * np.sin(ph)
            tw = plane * flap * fold + side * (np.pi / 4 * held + np.pi / 2 * fold + (feather * gear * np.tanh(3 * np.cos(ph)) + flutter * u * np.sin(2 * ph + 1.3)) * held)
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


def _smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------------------------------------------- in the tank

@functools.lru_cache(None)
def _coarse():
    return G.coarse()


@functools.lru_cache(None)
def _whole():
    return G.shape()


class SwimGrouper:
    """A grouper of the tank. Each step it decides what it wants: where to be, which way to face; and turns that into what its body does: the
    tail's beat for a journey (`want`, for its motor), or its side fins' strokes to hover (`rows`, `flap`). Where it then is, is the water's
    answer (Water.step)."""

    in_water, sees_others, managed, idle, kind = True, True, False, "hover", "grouper"
    berth, heave = BERTH, 0.0                # (heave: the world's lift of the drawn body off its place; a grouper has none)

    def __init__(self, pos, yaw, metres=G.METRES, places=(), level=(.45, .8), act=None, tank=None, seed=0):
        self.rng = np.random.default_rng([seed, 31])
        self.pos, self.yaw, self.bl, self.span = np.array(pos, float), float(yaw), float(metres), float(metres)
        self.A = axes(self.yaw, 0, 0)
        self.places, self.act, self.tank = [np.array(p, float) for p in places], dict(act or {}), dict(tank or {})
        self.at, self.face, self.do, self.arg, self.until, self.t = self.pos.copy(), None, "hover", None, 0.0, 0.0
        self.want, self.rows, self.flap, self.mode, self.pect, self.yawn = (0.0, -1.0, 0.0), np.zeros(2), 0.0, 0.0, float(self.rng.uniform()), 0.0
        self.u = self.vy = self.w = self.pitch = self.bank = self.phase = self.bend = self.amp = 0.0
        self.speed, self.travel, self.urge, self.clear, self.met, self.give = 0.0, False, np.zeros(3), np.zeros(3), None, np.zeros(3)
        self.pace, self.seen, self.told = None, (0.0, 0.0, None), 0.0
        self.bed, self.top = -1e9, 1e9
        self.most = G.SPEED / (.75 * self.bl)                            # radians a second: its tightest travelling turn, three quarters of a body length
        self.shift = self.back = self.dodge = 0.0                      # (the world reads these of every animal; a grouper keeps to its places)
        self.ring, self.level, self.rank = 1.0, float(self.pos[1]), 2.5
        self.plan, self.via = [], []

    # -------------------------------------------------------------------------------------------- what the world asks of it
    def tell(self, do, arg=None):
        self.plan.append((do, arg))

    def busy(self) -> bool:
        return self.do != "hover" or bool(self.plan)

    def break_off(self) -> bool:
        if self.do in ("glass", "rise", "cruise"):
            self._home()
            return True
        return False

    @property
    def thick(self):
        return .22 * self.bl

    def extent(self):
        return .26 * self.bl, .64 * self.bl, .22 * self.bl, .23 * self.bl

    def nudge(self, v):
        """The world's last resort (two skins too near; `v` points away from the other's nearest skin): a wish to get clear, not a push."""
        self.urge = np.asarray(v, float)

    def bump(self, way, gap):
        """The nearest other skin, as the world last measured it (six times a second; the same figures between). How fast the other comes is worked
        out from one measure to the next: Water.step presses against the gap's closing, not against this one's own speed alone."""
        way, gap = np.asarray(way, float), float(gap)
        if self.met is None:
            self.pace, self.seen = None, (self.t, gap, self.pos.copy())
        elif gap != self.met[1]:
            t, was, at = self.seen
            if self.t > t:
                mine = float((self.pos - at) @ way) / (self.t - t)
                now = float(np.clip(mine - (gap - was) / (self.t - t), -1.0, 1.0))             # the other's speed along the way between them; evened
                self.pace = now if self.pace is None else .5 * (self.pace + now)               # out, because the nearest point jumps about on two skins
            self.seen = (self.t, gap, self.pos.copy())
        self.met, self.told = (way, gap), self.t

    def record(self) -> dict:
        """The wire record: phase the tail's beat (turns), amp its strength (1 = travelling; the side fins are laid back by as much), bend as the
        sharks'; pect the side fins' sculling beat (turns); k: the left fin's rowing, the right's, both fins' flapping, each -1..1
        (bigtank_grouper.fin_frame); pamp: the yawn, 0 shut .. 1 wide."""
        return {"phase": self.phase, "amp": self.amp, "bend": self.bend / G.BEND, "pect": self.pect, "pamp": self.yawn,
                "k": (float(self.rows[0]), float(self.rows[1]), float(self.flap))}

    def body(self, m):
        """A mesh's points now, in the tank. `m`: a mesh of bigtank_grouper.shape (or its points: the whole mesh's)."""
        if not isinstance(m, dict):
            m = _whole()
        P = G.pose(m, self.phase, self.amp, self.bend, self.pect, (float(self.rows[0]), float(self.rows[1])), float(self.flap), self.yawn)
        return P * self.bl @ self.A.T + self.pos

    def hull(self):
        return self.body(_coarse())

    # ------------------------------------------------------------------------------------------------------ what it does
    def _pick(self):
        """Another of its favoured places, by chance: the nearer ones a little likelier."""
        if not self.places:
            return self.at.copy()
        far = np.array([np.linalg.norm(p[:3] - self.at) for p in self.places])
        odds = np.where(far < .5, 0, 1 / (2 + far))
        p = self.places[int(self.rng.choice(len(self.places), p=odds / odds.sum()))]
        return np.array([p[0], self.bed + p[1], p[2]])

    def _home(self):
        self.at, self.face, self.do, self.via = self._pick(), None, "hover", []

    def _begin(self, do, arg):
        floor, surface = self.bed, self.top
        if do == "cruise":
            self.at, self.face = self._pick(), None
        elif do == "rise":                                              # up into mid water, over where it is or a little off
            lo, hi = self.act.get("rise_height", (.30, .60))
            self.at = np.array([self.pos[0] + self.rng.uniform(-1.5, 1.5), floor + (surface - floor) * self.rng.uniform(lo, hi), min(self.pos[2] + self.rng.uniform(-1, 1), -1.5)])
            self.face = None
        elif do == "glass":                                             # side on at the glass, at the place the world names
            x, way = arg if arg is not None else (self.pos[0], 1)
            lo, hi = self.act.get("glass_height", (-.45, .25))
            self.at, self.face = np.array([x, self.rng.uniform(lo, hi), GLASS_AT]), way * np.pi / 2
            self.via = [np.array([x - way * LEAD[0], self.at[1], LEAD[1]])]
        elif do == "yawn":
            self.until = self.t + sum(YAWN)
        self.do, self.arg = do, arg
        if do in HANG:
            self.until = None                                           # the stay begins when it has arrived

    def think(self, dt, others):
        if self.plan and self.do == "hover":
            do, arg = self.plan.pop(0)
            if do != "yawn" or not self.travel:                         # it does not yawn on the move
                self._begin(do, arg)
        if self.via and np.linalg.norm((self.via[0] - self.pos)[[0, 2]]) < LEAVE:
            self.via.pop(0)
        near = not self.via and np.linalg.norm(self.at - self.pos) < ARRIVE + .3
        if self.do == "cruise" and near:
            self.do = "hover"
        elif self.do in HANG and near:
            if self.until is None:
                self.until = self.t + self.rng.uniform(*self.act.get(self.do + "_s", HANG[self.do]))
            elif self.t > self.until:
                self._home()
        elif self.do == "yawn":
            a, b, c = YAWN
            left = self.until - self.t
            self.yawn = float(np.clip(min((a + b + c - left) / a, left / c), 0, 1) ** 1.5) if left > 0 else 0.0
            if left <= 0:
                self.do = "hover"
        # anything of a higher rank that will pass close: it eases its place away from where that one goes, and drifts back afterwards
        push = np.zeros(3)
        for o in others:
            if o is self or o.rank <= self.rank:
                continue
            gap, drift = o.pos - self.pos, -o.A[:, 2] * o.speed
            when = np.clip(-(gap @ drift) / max(drift @ drift, 1e-3), 0, 10)
            close = gap + drift * when
            room = .6 * o.span + .6 * self.span + .6
            far = float(np.linalg.norm(close))
            if far < room:
                away = -close / max(far, 1e-3)
                if far < .35 * room:                                     # it will come nearly straight through here: aside from its path, to the hand
                    side = np.array([-drift[2], 0.0, drift[0]])          # this one can swim to soonest, which is the way it faces
                    side /= max(np.linalg.norm(side), 1e-3)
                    side *= 1.0 if side @ -self.A[:, 2] + .5 * side @ away >= 0 else -1.0
                    away = side + .5 * away
                    away /= max(np.linalg.norm(away), 1e-3)
                away[2] = min(away[2], 0.0)                              # never toward the glass
                push += away * min(1.6 * (1 - far / room), 1.0)
        self.give += (np.clip(push, -1, 1) * 1.8 - self.give) * min(dt / (1.2 if push.any() else 6.0), 1.0)

    def step(self, dt, others=()):
        self.t += dt
        self.think(dt, others)
        goal = (self.via[0] if self.via else self.at) + self.give
        goal[1] = float(np.clip(goal[1], self.bed + .32 * self.bl, self.top - .30 * self.bl))
        # something at its flank (the world's last resort): it moves its place straight away from it for the moment
        self.clear += (self.urge - self.clear) * min(dt / .5, 1.0)
        self.urge = np.zeros(3)
        goal = goal + np.clip(self.clear, -1.5, 1.5) * .6
        gap = goal - self.pos
        flat = float(np.hypot(gap[0], gap[2]))
        fwd = np.array([np.sin(self.yaw), 0.0, -np.cos(self.yaw)])
        dodge = float(np.linalg.norm(self.give)) > .7               # getting out of a bigger one's way: by the tail, and at once
        if flat > (.45 if dodge else LEAVE) or self.via:
            self.travel = True
        elif flat < (.3 if dodge else ARRIVE):
            self.travel = False
        if self.travel:
            head = float(np.arctan2(gap[0], -gap[2]))
            # never point further toward the glass than there is water to turn along it in: what the turn takes, and its snout ahead of it
            most_in = float(np.interp(-self.pos[2] - .11 * self.bl - .15, ROUND * (1 - np.cos(_IN)) + SNOUT * self.bl * np.sin(_IN), _IN))
            if -np.cos(head) > np.sin(most_in):
                head = (1 if np.sin(head) >= 0 else -1) * (np.pi / 2 + most_in)
            off = wrap(head - self.yaw)
            turn = float(np.clip(.9 * off, -self.most, self.most))
            # slower coming in. Not slower to turn about: its turning is its body's bend times its speed (measured: half the speed, half the turn;
            # at half speed it held a full bend for half a minute to come round)
            speed = G.SPEED * float(np.clip(flat / 2.5, .45, 1.0) if abs(off) < .6 else 1.0)
            if dodge:
                speed = 1.3 * G.SPEED
            climb = float(np.clip(gap[1] / max(flat, 1.5), -.22, .22))
            v_want = float(np.clip(.6 * gap[1], -.08, .08))             # its fins, swept back, are planes: tilted to hold the height it means to keep
            self.want, S, N, H = (turn, speed, climb), 0.0, 0.0, float(np.clip((v_want - self.vy) / .05, -1, 1))
        else:
            face = self.yaw if self.face is None else self.face
            ahead = float(gap @ fwd)
            u_want = float(np.sign(ahead) * min(.12, np.sqrt(2 * BRAKE * abs(ahead))))
            if fwd[2] > .1:                                             # its snout is toward the glass: no nearer than a hand's breadth, and back if it is
                u_want = min(u_want, float(np.clip(.5 * (-self.pos[2] - SNOUT * self.bl * fwd[2] - .22) / fwd[2], -.12, .12)))
            w_want = float(np.clip(1.0 * wrap(face - self.yaw), -.30, .30))
            v_want = float(np.clip(.8 * gap[1], -.12, .12))
            S = float(np.clip((u_want - self.u) / .08, -1, 1))
            N = float(np.clip((w_want - self.w) / .20, -1, 1))
            H = float(np.clip((v_want - self.vy) / .04, -1, 1))
            self.want = (0.0, -1.0, 0.0)                                # the tail lies still
        # the fins: rowing (the same way: forward or back; against each other: a turn) or flapping (up or down), one at a time
        quiet = lambda x: x * _smooth(.05, .15, abs(x))                   # noqa: E731: a fish does not answer every hair's breadth
        row = np.array([quiet(float(np.clip(S + N, -1, 1))), quiet(float(np.clip(S - N, -1, 1)))])
        H = quiet(H)
        flap = 1.0 if abs(H) > 1.2 * np.abs(row).max() + .05 else 0.0
        self.mode += float(np.clip(flap - self.mode, -dt / SWITCH, dt / SWITCH))
        k = min(dt / TAKE_UP, 1.0)
        self.rows += (row * (1 - self.mode) - self.rows) * k
        self.flap += (H * self.mode - self.flap) * k
        self.pect = (self.pect + (SCULL_HZ[0] + SCULL_HZ[1] * max(float(np.abs(self.rows).max()), abs(self.flap))) * dt) % 1.0


class Water:
    """All the groupers of a tank as one set of bodies, stepped together once a tick. The glass, the walls, the sand and the surface are what a
    body meets if its steering failed: a springy wall on each piece of it, never a move."""

    GLASS, WALL = -.10, 5.0                        # metres: where the glass begins to press; how stiff a wall is (radians a second, critically damped)
    SIDES, FAR = 9.6, -12.6                        # the tank's side walls and its back, metres (the school's own walls are just inside these)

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
            a.at[1] = float(np.clip(a.at[1], a.bed + .32 * a.bl, a.top - .3 * a.bl))

    def step(self, dt):
        sw, p = self.swim, self.p
        for a, b, who in zip(self.animals, self.bodies, self.who):
            m = b.motor
            m.turn[0], m.speed[0], m.climb[0] = a.want
            m.sense(sw, who, dt)
            m.act(dt)
            b.scull(a.pect, a.rows, a.flap)
        o = p.owner
        at = sw.X[o] + np.einsum("eij,ej->ei", sw.R[o], p.r)
        v = sw.xi[o, :3]
        push = np.zeros_like(at)
        for axis, way, past in ((2, -1.0, at[:, 2] + self.side - self.GLASS), (2, 1.0, self.FAR - (at[:, 2] - self.side)),
                                (0, -1.0, at[:, 0] + self.side - self.SIDES), (0, 1.0, -self.SIDES - (at[:, 0] - self.side)),
                                (1, 1.0, self.floor - (at[:, 1] - self.vert)), (1, -1.0, at[:, 1] + self.vert - self.surface)):
            push[:, axis] += way * np.where(past > 0, np.maximum(self.stiff * past - self.damp * way * v[:, axis], 0), 0)
        self.pressed = float(np.abs(push).max())
        for j, a in enumerate(self.animals):                     # another animal's skin within BUMP: pressed apart, the whole body alike
            if a.met is None:
                continue
            if a.t - a.told > .05:                               # the world has stopped telling it: that one has gone
                a.met = None
                continue
            way, gap = a.met
            e = slice(j * PER, (j + 1) * PER)
            opening = float(v[e.start] @ way) - (a.pace or 0.0)
            gap += opening * (a.t - a.seen[0])                   # since it was measured
            if gap < BUMP and opening < .12:                     # already moving off faster than the other comes: the water has no more to press with
                # not against the sand, the surface, the glass or a wall that is right there: the water between holds it off those as well
                room = np.array([self.SIDES - abs(a.pos[0]) - .4 * a.bl, a.pos[1] - .25 * a.bl - self.floor if way[1] < 0 else self.surface - a.pos[1] - .25 * a.bl,
                                 self.GLASS - a.pos[2] - .2 * a.bl if way[2] > 0 else a.pos[2] - .4 * a.bl - self.FAR])
                toward = np.array([way[0] * a.pos[0] > 0, True, True])
                way = np.where(toward, way * np.clip(room / .3, 0, 1), way)
                push[e] += way * (1.8 * self.heft[e] * max(PRESS ** 2 * (BUMP - max(gap, -.1)) - YIELD * opening, 0.0))[:, None]
        sw.step(dt, push=push)
        k = min(dt / .25, 1.0)
        for j, (a, b) in enumerate(zip(self.animals, self.bodies)):
            m, sp, R, xi = b.motor, b.spine, sw.R[j], sw.xi[j]
            a.pos, a.A = sw.X[j].copy(), R.copy()
            a.yaw = float(np.arctan2(-R[0, 2], R[2, 2]))            # where its nose points (at a hover there is no beat to even out)
            a.u += (float(-xi[:3] @ R[:, 2]) - a.u) * k             # what it feels of its own movement: forward, up, turning to the right
            a.vy += (float(xi[1]) - a.vy) * k
            a.w += (float(-xi[4]) - a.w) * k
            a.pitch, a.bank, a.speed = float(m.pitch[0]), float(-m.roll[0]), abs(a.u)
            a.phase, a.bend, a.amp, a.level = float(sp.phase[0]), float(sp.bend[0]), float(np.clip(sp.amp[0], 0, 1)), float(a.pos[1])


SwimGrouper.Water = Water
