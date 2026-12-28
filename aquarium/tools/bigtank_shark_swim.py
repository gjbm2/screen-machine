"""The big tank's sharks as bodies that swim by their own movement (aquarium/service/world/swim.py): the pieces a sand tiger and a blacktip are
cut into, from the same outlines and the same middle line as the mesh and the shader (bigtank_shark.py)."""
from __future__ import annotations

import numpy as np
from numba import njit

from aquarium.service.world import swim as W
from aquarium.tools import bigtank_shark as F
from aquarium.tools import bigtank_shark_behave as B
from aquarium.tools.bigtank_behave import wrap

STATIONS = W.Spine.GRID[::4]
HEAVY = {"sandtiger": 0.0, "blacktip": .025}       # weight in water as a share of weight in air: a sand tiger gulps air and hangs; a reef shark sinks
SWING = {"sandtiger": .905, "blacktip": .984}        # the tail's swing as a share of the drawn one (bigtank_shark.AMP): what the measured swing needs
DRAG = {"sandtiger": .008, "blacktip": .010}       # skin friction on the wetted area
LEAST = {"sandtiger": 0.0, "blacktip": .5}         # the share of its cruise it never drops below: a reef shark swims to breathe and to stay up
# beat and coast: a run of beats to `burst` x the speed it wants, then the tail still until it has slowed to `coast` x. Sharks glide between
# runs of beats, a little downhill; the sand tiger, near neutral with air in its stomach, coasts longer and nearly level (owner, 28 Dec: no animal swims with constant high effort)
COAST = {"sandtiger": (1.12, .80, .03), "blacktip": (1.10, .86, .10)}       # burst, coast, the glide's downhill slope (radians); a kind not here beats steadily (open ocean's whaler)
# Nothing steers it round (owner, 24 Dec: no animal follows a path). It has a whim, a liking and its senses, and what it does comes of them:
#   whim: a slow wandering of how much it would turn, leaning a little to the side its kind keeps for life (Tate 2013);
#   likes: how near a wall it is content to swim, metres, drifting between bold and shy: a bold one follows the glass, a shy one leaves it;
#   curious (the urge "pass"): for a while the glass itself draws it, wherever it is, and it lets go if something larger has the place.
START = {"sandtiger": (0.0, -8.0, 6.0, 4.0), "blacktip": (0.0, -6.4, 6.4, 3.6)}      # where it is put down at the start, somewhere on this oval
ROOM_X, ROOM_Z = (-10.5, 10.5), -15.0              # the tank's side walls and back wall, where the scene does not say (`tank.room`)
WHIM, WHIM_S, HAND = .45, 9.0, .12                 # its whim: spread as a share of its hardest cruising turn, seconds it lasts, lean to its own side
NEAR, NEAR_S = (.15, 2.4), 45.0                    # metres of water it likes beside it at a wall, from bold to shy; seconds a liking lasts
CURIOUS_S = (18.0, 40.0)                           # seconds the glass holds its interest
AHEAD = np.arange(1.0, 13.0, 1.0)                  # seconds ahead it can tell where a turn would bring it
TURNS = np.linspace(-1, 1, 13)                     # the turns it weighs, as shares of its hardest
BERTH = 1.0                                        # metres between skins at which a shark starts to get clear of another animal
HOLD = .6                                          # seconds over which it takes up, and half that to drop, the way it gets clear
CLEAR_FULL = 1.2                                   # the world's wish (m/s, 5 a metre of skin distance inside the berth) at which the lap is forgotten
SHARP = 2.5                                        # times its cruising turn, the hardest it turns to get clear
STEEP = .42                                        # radians: the steepest it climbs or dives to get clear (cruising: .24)
ROOM = .5                                          # metres of water under (or over) it inside which it will not get clear downward (or upward)
BUMP = .25                                         # metres between skins inside which two bodies press each other apart
TIGHTEST = 1.5                                     # body lengths: the smallest turning circle it will ask of itself
LOOKS = 6                                          # steps between two looks at what is on its way
LOOK, WIDER = 9.0, .6                              # seconds it looks ahead for something larger on its way; metres of water beyond a miss it wants
PULL_OUT = .9                                      # body lengths of water it wants under it for each radian of dive (and over it, of climb)
AWAY = .15                                         # radians: how it leaves the sand or the surface when it is nearer than it likes
REACT = 2.4                                        # seconds its body takes to answer a new turn: the water that costs it is counted too
EASE, WISH = .30, .40                              # seconds: the spine's own inertia (swim.Motor.ease), and how what it wants comes and goes. Neither a
#                                                    turn nor a climb is ever set: it is moved by an acceleration that itself begins and ends smoothly
HASTE = 1.0                                        # so much quicker both are with something right beside it or the glass dead ahead
GLASS_EARLY = 1.3                              # it begins to turn off the glass with this many times the water its turning circle needs
METACENTRE = .003                                  # body lengths: how far the buoyancy sits above the weight (small in sharks: they balance by fin)


def clip(v, low, high):
    """One number kept between two (numpy's costs twenty times as much for one number, and a shark asks thirty times a step)."""
    return low if v < low else high if v > high else v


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
    m.burst, m.coast, m.dip = COAST.get(kind, (1.0, 0.0, 0.0))
    return p, sp, w, m


# ------------------------------------------------------------------------------------------------------- in the tank

class SwimShark(B.Shark):
    """A shark of the tank that moves only by its body. Its behaviour (bigtank_shark_behave.Shark) decides what it wants: a heading, a height, a
    speed. Each step that becomes a turn, a speed and a climb for its motor; where it then is, is the water's answer (Water.step)."""

    in_water = True
    steepest, lag, ahead, steering = STEEP, 2.1, None, (0.0, 0.0)      # what it can do about something in its way (bigtank_ahead.py)
    idle, moods = "roam", ("pass",)                # a mood takes nothing from its giving way (World._urges)

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.do = self.idle
        self.want, self.amp, self.urge, self.clear, self.side = (0.0, self.base, 0.0), SWING[self.kind], np.zeros(3), np.zeros(3), 1.0
        self.count = int(self.slow[1] * 100) % LOOKS      # each shark looks about on steps of its own
        self.round = 0.0                           # the way round it has chosen for a big turn (+1, -1), or none
        self.most, self.met = self.k.speed / (TIGHTEST * self.k.metres), None
        self.hardest, self.half = SHARP * self.most, (.20 * self.bl, .18 * self.bl, .56 * self.bl)
        self.room = (*ROOM_X, ROOM_Z)              # its Water says where the walls are
        self.rng = np.random.default_rng([int(self.slow[0] * 1e6), 11])
        self.turning, self.climbing, self.ease = [0.0, 0.0], [0.0, 0.0], EASE      # what it wants, and how fast that is changing
        self.whim, self.likes, self.chosen, self.until = 0.0, float(self.rng.uniform(*NEAR)), 0.0, 0.0
        self.bed, self.top = -1e9, 1e9             # the sand and the surface: its Water says where they are

    berth = BERTH                                  # metres of water between its skin and another's at which it starts to get clear (bigtank._apart)

    def think(self, others=()):
        """(heading, height) it would have now. Nothing here knows a course: of the turns it could make, it takes the one nearest its whim that
        keeps the water it likes between it and every wall."""
        if self.do == "pass" and (self.t > self.until or self._taken(others)):
            self.do = self.idle
        if self.do == self.idle and self.plan and self.t >= self.plan[0][0]:
            _, self.do, self.arg = self.plan.pop(0)
            self.until = self.t + self.rng.uniform(*CURIOUS_S)
        if self.count % LOOKS == 0:
            dt = LOOKS / 60
            self.whim += (HAND * self.sense - self.whim) * dt / WHIM_S + WHIM * np.sqrt(2 * dt / WHIM_S) * self.rng.standard_normal()
            mid = sum(NEAR) / 2
            self.likes = clip(self.likes + (mid - self.likes) * dt / NEAR_S + (NEAR[1] - NEAR[0]) / 3 * np.sqrt(2 * dt / NEAR_S) * self.rng.standard_normal(), *NEAR)
            curious = self.do == "pass"
            body = .24 * self.bl + .12                             # its flank and fin: no wish takes it nearer than that
            self.chosen = float(_choose(self.pos[0], self.pos[2], self.yaw, self.speed, self.most, clip(self.whim, -1, 1), self.chosen, body + (0.0 if curious else self.likes),
                                        body + .5 * self.bl + .5 * self.likes, 1.0 if curious else 0.0, np.asarray(self.room, float), AHEAD, TURNS))
        height = self.arg if self.do == "pass" and self.pos[2] > -3.5 else self.level + (0.0 if self.managed else .25 * np.sin(self.t * .05 + self.slow[0]))
        return self.yaw + self.chosen * self.most / .8, height

    def _taken(self, others):
        """Something larger has the place by the glass it is making for."""
        return any(o is not self and o.rank > self.rank and o.pos[2] > -3.0 and abs(o.pos[0] - self.pos[0]) < .5 * (o.span + self.span) + 1.5
                   and self.pos[2] > -5.0 for o in others)

    def nudge(self, v):
        """The world's last resort (two skins too near; `v` points away from the other's nearest skin): a wish to get clear, not a push."""
        self.urge = np.asarray(v, float)

    def open_way(self, way):
        """`way` (a unit vector away from another animal) with what would take it into the sand or out of the water left out: within ROOM of
        either it goes aside instead, on the side it has chosen."""
        way = np.array(way, float)
        room = (self.pos[1] - .15 * self.bl - self.bed) if way[1] < 0 else (self.top - self.pos[1] - .15 * self.bl)
        keep = float(clip(room / ROOM, 0, 1))
        lost = abs(way[1]) * (1 - keep)
        way[1] *= keep
        if lost > 0:
            flat = np.array([way[0], 0.0, way[2]])
            if np.linalg.norm(flat) < .2:
                flat = self.side * self.A[:, 0] * [1, 0, 1]
            way += flat / max(np.linalg.norm(flat), 1e-6) * lost
        return way / max(np.linalg.norm(way), 1e-6)

    def bump(self, way, gap):
        """The nearest other skin: `gap` metres off, `way` pointing from it to this one. Inside BUMP the water between two bodies, and then
        the bodies themselves, press them apart (Water.step): a force, as the glass is."""
        self.met = (np.asarray(way, float), float(gap))

    def step(self, dt, others=()):
        self.t += dt
        self.count += 1
        head, high = self.think(others)
        head = wrap(head)
        # the snout goes ahead: never point it further towards the glass than there is water for it
        most_in = np.arcsin(clip(.8 * (-self.pos[2] - .20 * self.bl - .14) / (.40 * self.bl), 0, 1))
        if -np.cos(head) > np.sin(most_in):
            head = (1 if np.sin(head) >= 0 else -1) * (np.pi / 2 + most_in)
        swing = wrap(head - self.yaw)                            # a big turn: it picks its way round once and keeps to it. The short way, unless
        if self.round and abs(swing) < 1.0:                      # that swings its head past the glass with less than two turning circles of water
            self.round = 0.0
        if not self.round and abs(swing) > 2.0:
            tight = Water.GLASS - self.pos[2] < (2 * TIGHTEST + .7) * self.bl
            self.round = float(-np.sign(swing) if abs(self.yaw + swing) > np.pi and tight else np.sign(swing))
        if self.round and np.sign(swing) != self.round:
            swing += self.round * 2 * np.pi
        turn = float(clip(.8 * swing, -self.most, self.most))
        high = float(clip(high, self.bed + .25 * self.bl + .2, self.top - .25 * self.bl - .2))       # never a height in the sand or the air
        climb = float(clip((high - self.pos[1]) * (.6 if self.managed else .35), -.24, .24))
        if self.ahead is not None:                                # what is coming: the least it must do about it, long before it is near
            turn, climb = self.ahead.steer(self, turn, climb)
        self.steering = (turn, climb)
        speed = self.base * (1 + .05 * np.sin(self.t * .31 + self.slow[1]) + .03 * np.sin(self.t * .83 + self.slow[2]))
        # something at its flank: it gets clear, and that comes before its lap. It holds the way it chose for about a second (the nearest point
        # of the other flips from side to side as it slides past: an animal does not dither), and may turn and climb harder than it cruises.
        self.clear += (self.urge - self.clear) * min(dt / (HOLD if self.urge.any() else HOLD / 2), 1.0)
        near = float(clip(np.linalg.norm(self.clear) / CLEAR_FULL, 0, 1))
        if near > .02:
            way = self.open_way(self.clear / max(np.linalg.norm(self.clear), 1e-6))
            aside, ahead = float(way @ self.A[:, 0]), float(way @ -self.A[:, 2])
            if abs(aside) > .25:
                self.side = np.sign(aside)
            elif ahead < 0:                                       # it is dead ahead: round it, on the side already chosen
                aside = self.side * np.sqrt(max(1 - way[1] ** 2, 0))
            clear = float(clip(1.6 * aside, -1, 1)) * SHARP * self.most
            if clear * np.sin(self.yaw) > 0 and np.cos(self.yaw) < .5:     # that turn swings its head towards the glass: only as far as there is water
                clear *= float(clip((Water.GLASS - self.pos[2] - .7 * self.bl) / (2 * TIGHTEST * self.bl), 0, 1))
            turn += near * (clear - turn)
            climb += near * (float(clip(1.4 * way[1], -1, 1)) * STEEP - climb)
            speed *= 1 + .25 * near * max(ahead, 0)               # and a little quicker if the way out is ahead
        haste, toward = near, -float(np.cos(self.yaw))            # and the glass comes before either: heading at it with less water ahead than
        if toward > .05:                                          # its turning circle needs, it turns along it, the way it already leans
            need = TIGHTEST * self.bl * (1 - np.sqrt(max(1 - toward ** 2, 0.0)))
            water = Water.GLASS - self.pos[2] - (.5 * toward + .2) * self.bl - .2 - REACT * self.speed * toward
            wall = float(clip((GLASS_EARLY * need - water) / (.6 * need + .2), 0, 1))
            haste = max(haste, wall)
            if wall > 0:
                lean = -np.sign(np.sin(self.yaw)) or self.side
                if wall > .5 and abs(swing) > 1.2:                # and whatever big turn it had in mind now goes round this way too
                    self.round = float(lean)
                turn += wall * (lean * SHARP * self.most - turn)
                climb *= 1 - .5 * wall
        # and the sand and the air likewise: no steeper down (or up) than the water under (or over) it leaves room to pull out of, counted from
        # where it will be when its body has answered; with none left, it comes away from it
        soon = self.pos[1] + REACT * self.speed * np.sin(self.pitch)
        under, over = (soon - self.bed - .25 * self.bl) / (PULL_OUT * self.bl), (self.top - soon - .25 * self.bl) / (PULL_OUT * self.bl)
        climb = float(clip(climb, -clip(under, -AWAY, STEEP), clip(over, -AWAY, STEEP)))
        tail = (self.pos[1] - self.bed - .12 * self.bl) / (.5 * self.bl)               # nose up near the sand, its tail goes down into it: only as
        climb = min(climb, float(clip(tail, .04, STEEP)))                         # steep as the water under the tail allows
        quick = 1 / (1 + HASTE * haste)
        self.ease = EASE * quick
        self.want = (self._come(self.turning, turn, WISH * quick, dt), float(speed), self._come(self.climbing, climb, WISH * quick, dt))
        self.urge = np.zeros(3)

    @staticmethod
    def _come(state, goal, ease, dt):
        """Towards `goal` as a mass on a well damped spring goes: `state` is [where it is, how fast it moves], `ease` the spring's time, seconds."""
        state[1] += ((goal - state[0]) / ease - 2 * state[1]) * dt / ease
        state[0] += state[1] * dt
        return state[0]

    def record(self) -> dict:
        return {"phase": self.phase, "amp": self.amp, "bend": self.bend / 1.3, "pamp": 0.0, "pect": 0.0}

    def body(self, P):
        return F.swim(P, self.phase, self.amp, self.bend, self.k.wave) * self.bl @ self.A.T + self.pos


@njit(cache=True)
def _choose(x, z, yaw, speed, most, whim, last, glass, wall, curious, room, ahead, turns):
    """The turn it takes, as a share of its hardest. For each it could make: where that brings it over the next seconds, how far that is into
    the water it would keep to a wall (`glass`, `wall`: metres from its middle; the sooner, the worse), how far from its whim, and how much a
    change of mind. `curious`: how strongly the glass draws it."""
    best, take = 1e18, 0.0
    for share in turns:
        w, cost = share * most, .9 * (share - whim) ** 2 + .35 * (share - last) ** 2
        for t in ahead:
            if abs(w) < 1e-3:
                px, pz = x + speed * np.sin(yaw) * t, z - speed * np.cos(yaw) * t
            else:
                px, pz = x + speed / w * (np.cos(yaw) - np.cos(yaw + w * t)), z + speed / w * (np.sin(yaw) - np.sin(yaw + w * t))
            into = max(pz + glass, 0.0) + max(room[0] + wall - px, 0.0) + max(px - room[1] + wall, 0.0) + max(room[2] + wall - pz, 0.0)
            cost += 3.0 * into * (1.5 - t / ahead[-1])
            if curious > 0:
                cost += curious * .035 * max(-glass - pz, 0.0)
        if cost < best:
            best, take = cost, share
    return take


def _path(pos, yaw, pitch, speed, w, t):
    """Where an animal will be at the times `t` if it keeps its speed, its climb and its turning rate `w`: an arc."""
    level = speed * np.cos(pitch)
    if abs(w) < 1e-3:
        x, z = level * np.sin(yaw) * t, -level * np.cos(yaw) * t
    else:
        x, z = level / w * (np.cos(yaw) - np.cos(yaw + w * t)), level / w * (np.sin(yaw) - np.sin(yaw + w * t))
    return np.asarray(pos, float) + np.stack([x, speed * np.sin(pitch) * t, z], 1)


def self_way(s):
    return s.open_way(s.met[0])


class Water:
    """All the swimming sharks of a tank as one set of bodies, stepped together once a tick. The glass, the sand and the surface are what a body
    meets if its steering failed: a springy wall on each piece of it, never a move."""

    GLASS, WALL = -.10, 9.0                        # metres: where the glass begins to press; how stiff a wall is (radians a second, critically damped; at 5 a snout went 17 cm into it, 24 Dec)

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
            motor.burst, motor.coast, motor.dip = COAST.get(k, (1.0, 0.0, 0.0))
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
        for s in order:
            s.bed, s.top = self.floor, self.surface
            room = tank.get("room") or {}
            s.room = (*room.get("x", ROOM_X), room.get("z", ROOM_Z))
        self.first = self.p.first
        self.flow = current(tank)

    def step(self, dt):
        sw, p = self.swim, self.p
        for mine, sp, motor, who in self.groups:
            for j, s in enumerate(mine):
                (motor.turn[j], motor.speed[j], motor.climb[j]), motor.ease[j] = s.want, s.ease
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
        for mine, sp, motor, who in self.groups:                 # another animal's skin within BUMP: pressed apart, the whole body alike
            for j, s in enumerate(mine):
                if s.met is not None and s.met[1] < BUMP:
                    way, gap = self_way(s), s.met[1]
                    e = slice(self.first[who[j]], self.first[who[j]] + sp.per)
                    closing = min(float(v[e.start] @ way), 0.0)
                    push[e] += way * (self.stiff[e] * 4 / sp.per * (BUMP - gap) - self.damp[e] * 4 / sp.per * closing)[:, None]
                s.met = None
        sw.step(dt, water=self.flow, push=push)
        for mine, sp, motor, who in self.groups:
            for j, s in enumerate(mine):
                b = who[j]
                s.pos, s.A = sw.X[b].copy(), sw.R[b].copy()
                fwd = motor.fwd[j]                  # where it is heading, the beat's swing evened out: what it steers by
                s.yaw, s.pitch, s.bank, s.w = float(np.arctan2(fwd[0], -fwd[2])), float(motor.pitch[j]), float(-motor.roll[j]), float(motor.yawing[j])
                s.speed, s.phase, s.bend, s.amp = float(max(motor.u[j], .05)), float(sp.phase[j]), float(sp.bend[j]), float(SWING[s.kind] * sp.amp[j])


def current(tank):
    """The tank's own slow circulation, if the scene gives one (`tank.current`: speed m/s at `radius` m from `about` (x, z), `sense` +1 or -1):
    a level gyre, fastest at that radius and dying away toward the walls. A function of places (n by 3) giving the water's velocity there, or
    None. A body in it is carried and sheared by it like anything else in the water: nothing steers the animal for it."""
    c = tank.get("current")
    if not c or not c.get("speed"):
        return None
    mid, R, top, sense = np.asarray(c.get("about", (0.0, -6.5)), float), float(c.get("radius", 5.0)), float(c["speed"]), float(c.get("sense", 1))

    def flow(at):
        d = at[:, [0, 2]] - mid
        r = np.maximum(np.linalg.norm(d, axis=1), 1e-6)
        v = sense * top * (r / R) * np.exp(1 - r / R) / r
        out = np.zeros_like(at)
        out[:, 0], out[:, 2] = -d[:, 1] * v, d[:, 0] * v
        return out
    return flow


SwimShark.Water = Water
