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
SWING = {"sandtiger": .905, "blacktip": .984}        # the tail's swing as a share of the drawn one (bigtank_shark.AMP): what the measured swing needs
DRAG = {"sandtiger": .008, "blacktip": .010}       # skin friction on the wetted area
LEAST = {"sandtiger": 0.0, "blacktip": .5}         # the share of its cruise it never drops below: a reef shark swims to breathe and to stay up
# The laps of a shark that must turn by bending: no tighter at their ends than about two body lengths (b squared over a: 5.1 m for the 2.3 m sand
# tiger, 2.6 m for a 1.4 m blacktip). The path-moved sharks' ring (bigtank_shark_behave.RING) has 1.75 m ends: a hairpin for a sand tiger.
LAPS = {"sandtiger": (0.0, -8.0, 7.0, 6.0), "blacktip": (0.0, -6.4, 7.4, 4.4)}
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
REACT = 1.5                                        # seconds its body takes to answer a new turn: the water that costs it is counted too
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
    return p, sp, w, m


# ------------------------------------------------------------------------------------------------------- in the tank

class SwimShark(B.Shark):
    """A shark of the tank that moves only by its body. Its behaviour (bigtank_shark_behave.Shark) decides what it wants: a heading, a height, a
    speed. Each step that becomes a turn, a speed and a climb for its motor; where it then is, is the water's answer (Water.step)."""

    in_water = True

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.want, self.amp, self.urge, self.clear, self.side = (0.0, self.base, 0.0), SWING[self.kind], np.zeros(3), np.zeros(3), 1.0
        self.seen, self.count = (0.0, 0.0), int(self.slow[1] * 100) % LOOKS      # each shark looks about on steps of its own
        self.round = 0.0                           # the way round it has chosen for a big turn (+1, -1), or none
        self.lap, self.most, self.met = LAPS[self.kind], self.k.speed / (TIGHTEST * self.k.metres), None
        self.bed, self.top = -1e9, 1e9             # the sand and the surface: its Water says where they are
        self.enter = (-7.5, -3.5, self.lap[1] + .25 * self.lap[3])       # its laps are deeper: it turns in from further back and further upstream

    berth = BERTH                                  # metres of water between its skin and another's at which it starts to get clear (bigtank._apart)

    def _away(self, others, dt):
        """As its kind gives way to anything larger, but a body answers in a second or so and cannot stop. So it looks along both animals'
        curving paths (each keeping its turn), starts with more water in hand, and would sooner pass over or under than round."""
        self.count += 1
        if self.count % LOOKS == 0:                                # ten times a second is plenty for what is seconds off
            self.seen = self._look(others)
        want, sink = self.seen
        self.dodge += (clip(want, -.9, .9) - self.dodge) * dt / .6
        self.sink += ((0.0 if self.managed else clip(sink, -1.2, 1.2)) - self.sink) * dt / 1.0

    def _look(self, others):
        """(aside, up or down): how hard it should give way, for what is on its way in the next LOOK seconds."""
        want = sink = 0.0
        t = np.arange(0.0, LOOK + .01, .5)
        mine = _path(self.pos, self.yaw, self.pitch, self.speed, self.w, t)
        for o in others:
            if o is self or o.rank <= self.rank:
                continue
            fwd = -o.A[:, 2]
            gap = _path(o.pos, float(np.arctan2(fwd[0], -fwd[2])), float(np.arcsin(clip(fwd[1], -1, 1))), o.speed, getattr(o, "w", 0.0), t) - mine
            far = np.linalg.norm(gap, axis=1)
            k = int(np.argmin(far))
            room = .6 * o.span + .75 * self.span + WIDER
            if far[k] < room:
                push, near = 1 - far[k] / room, gap[k]
                side = np.sign(near @ self.A[:, 0] or 1)
                if o.do != getattr(o, "idle", o.do):                 # round one that is performing, only ever away from the glass
                    side = np.sign(np.sin(self.yaw)) or 1
                under = -np.sign(near[1] or 1)                       # over or under, whichever it already is: unless the sand or the air is
                shut = under < 0 and self.pos[1] - self.bed < 1.2 or under > 0 and self.top - self.pos[1] < 1.2     # that way: then round it only
                want -= side * (2.7 if shut else 1.8) * push
                sink += 0.0 if shut else under * 2.4 * push
        return want, sink

    def think(self, others=()):
        """As its kind thinks, but a body cannot spin on the spot: it begins a pass along the glass only when it is already travelling that way,
        and lets one go if it finds itself facing back."""
        along = -self.sense * float(np.sin(self.yaw))
        if self.do == "pass" and along < -.3:
            self.do = "lap"
        if self.do == "lap" and along < .2:
            plan, self.plan = self.plan, ()
            out = super().think(others)
            self.plan = plan
            return out
        return super().think(others)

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
        self._away(others, dt)
        head, high = self.think(others)
        head = wrap(head + self.dodge)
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
        hurry = 1 + min(abs(self.dodge) / .9 + abs(self.sink) / 1.2, 1.0)          # giving way, it may turn and climb harder than it cruises
        turn = float(clip(.8 * swing, -self.most * hurry, self.most * hurry))
        high = float(clip(high + self.sink, self.bed + .25 * self.bl + .2, self.top - .25 * self.bl - .2))       # never a height in the sand or the air
        climb = float(clip((high - self.pos[1]) * (.6 if self.managed else .35 * hurry), -.24 * hurry ** .5, .24 * hurry ** .5))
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
        toward = -float(np.cos(self.yaw))                         # and the glass comes before either: heading at it with less water ahead than
        if toward > .05:                                          # its turning circle needs, it turns along it, the way it already leans
            need = TIGHTEST * self.bl * (1 - np.sqrt(max(1 - toward ** 2, 0.0)))
            water = Water.GLASS - self.pos[2] - (.5 * toward + .2) * self.bl - .2 - REACT * self.speed * toward
            wall = float(clip((GLASS_EARLY * need - water) / (.6 * need + .2), 0, 1))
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
        self.want = (turn, float(speed), climb)
        self.urge = np.zeros(3)

    def record(self) -> dict:
        return {"phase": self.phase, "amp": self.amp, "bend": self.bend / 1.3, "pamp": 0.0, "pect": 0.0}

    def body(self, P):
        return F.swim(P, self.phase, self.amp, self.bend, self.k.wave) * self.bl @ self.A.T + self.pos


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
        for s in order:
            s.bed, s.top = self.floor, self.surface
        self.first = self.p.first
        self.flow = current(tank)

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
