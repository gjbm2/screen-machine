# ------------------------------------------------------------------------------------------------------- in the tank

HABITS = {                                         # what one turtle is like: rates and likings, never a course or a time (measured by bigtank_turtle_life.py)
    "air_s": 230.0,                                # seconds its air lasts at an easy cruise: less when it works hard, about four times as long lying still
    "tired_s": 420.0, "rest_s": 75.0,              # seconds of easy cruising until it is tired, and of lying down until it is not
    "curious": (55.0, .62, 28.0),                  # its interest in the glass: a mood's memory (s), how far moods swing (at 1 it goes), s at the glass until it has seen enough
    "wander": (13.0, .085),                        # its wandering: the memory of a turn (s), how hard it turns (radians a second)
    "depth": (70.0, .1, .95),                      # the depth it feels like: memory (s), its liking (m; 0 is the middle of the TVs), how far that swings
    "pace": (40.0, .10),                           # how briskly it paddles: memory (s), the swing, of its cruise
}


def _outline():
    """A few hundred points that hold its furthest reaches: the shell's edge, the flippers' and the head."""
    P = T.shape(.16)["points"]
    return np.concatenate([P[P[:, 3] == k][::s] for k, s in ((0, 9), (1, 3), (2, 7), (3, 13))])


class SwimTurtle:
    """The tank's turtle. It follows nothing: it has air that runs down (faster when it works), a tiredness, a passing curiosity about the glass, a
    wandering turn and a depth it feels like, and it sees the glass, the sand, the surface and any animal larger than itself. Each step those
    become wants for its reflex (a turn rate, a climb, a speed); where it then is, is the water's answer (Water.step). Breathing, lying on the
    sand and nosing along the glass are what those states lead to; nothing outside says when or where."""

    in_water = sees_others = has_wishes = True     # has_wishes: the world's timetable leaves it alone (bigtank._urges)
    room = (-10.5, 10.5, -15.0)                    # its walls: left, right, back (metres; the glass is z = 0). The world may set it at any time; read afresh each step
    kind, heave = "turtle", 0.0
    berth = 1.2                                    # metres of water between skins at which it is told of another animal (nudge): it needs them to turn in
    CRUISE = .36                                   # m/s for a metre of shell: what the measured beat carries it at (STRIDE)
    PASS = 1.0                                     # shell lengths from the glass to its middle as it goes along it: a flipper's length and a hand
    RISE, CLEAR_OUT = .35, .015                    # it comes up at this angle until its nostrils are this far out (shell lengths)
    GASP = 1.8                                     # seconds of nostrils out that fill its lungs
    LOW, FULL = .20, .97                           # of its air: when it must go up, when it has enough
    LOOK_S, HARD = 8.0, .36                        # seconds ahead it sees a larger animal coming; the hardest it turns of its own accord (radians a second)

    def __init__(self, pos, yaw, shell=1.0, floor=-1.665, surface=3.35, seed=1, habits=None):
        self.habits = HABITS | dict(habits or {})
        self.rng = np.random.default_rng([seed, 5])
        self.pos, self.yaw, self.shell, self.floor, self.surface = np.array(pos, float), float(yaw), float(shell), float(floor), float(surface)
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        self.A = np.array([[c, 0.0, -s], [0.0, 1.0, 0.0], [s, 0.0, c]])
        self.air, self.tired, self.keen = float(self.rng.uniform(.4, 1)), float(self.rng.uniform(0, .8)), float(self.rng.normal(0, .5))
        self.drift, self.mood, self.brisk = 0.0, float(self.rng.normal(0, .6)), 0.0
        self.do, self.stage, self.since, self.t, self.side = "cruise", 0, 0.0, 0.0, 1.0 if s >= 0 else -1.0
        self.speed, self.work, self.pitch, self.bank, self.w, self.climb, self.phase, self.gliding = .30, .5, 0.0, 0.0, 0.0, 0.0, 0.0, False
        self.out, self.nose, self.met, self.down, self.want, self.rec = False, -1e9, None, False, None, None      # `nose`: how high its nostrils are
        self.urge, self.heed, self.eye, self.dodge, self.duck, self.veer = np.zeros(3), {}, 0, 0.0, 0.0, 0.0
        self.level, self.shift, self.back, self.ring, self.rank = float(self.pos[1]), 0.0, 0.0, 1.0, 3.0           # the world writes these on every animal; this one reads none

    # ------------------------------------------------------------------------------------------------ what the world asks of it

    @property
    def idle(self):                                # to the world it is always free to give way, except lying on the sand
        return "cruise" if self.do == "rest" else self.do

    @property
    def span(self):                                # across the flippers: what others keep clear of
        return 1.5 * self.shell

    bl = span

    @property
    def thick(self):
        return .45 * self.shell

    def tell(self, do, arg=None):
        """An event asked for by name: it only changes how the turtle feels. It is short of air, or tired, or curious; the rest is its own doing."""
        if do == "breathe":
            self.air = min(self.air, self.LOW - .01)
        elif do == "rest":
            self.tired, self.air = max(self.tired, 1.2), max(self.air, .6)
        elif do == "glass":
            self.keen = max(self.keen, 1.5)

    def busy(self) -> bool:
        return self.do != "cruise" or self.air < self.LOW or self.tired > 1 or self.keen > 1

    def break_off(self) -> bool:
        self.keen = min(self.keen, 0.0)
        return self.do == "glass"

    def nudge(self, v):
        """The world's last resort (two skins too near): a wish to go that way, not a push."""
        self.urge = np.asarray(v, float)

    def bump(self, way, gap):
        """The nearest other skin: `gap` metres off, `way` pointing from it to this one. Inside BUMP the water between two bodies, and then the
        bodies themselves, press it away (Water.step): a force, as the glass is, and the same one the sharks feel."""
        self.met = (np.asarray(way, float), float(gap))

    def record(self) -> dict:
        return T.record(self.phase, (1.0, 1.0), 1.0, (0.0, 0.0), own=True) if self.rec is None else self.rec

    def body(self, P):
        r = self.record()
        return T.stroke(P, r["phase"], **T.posed(r)) * self.shell @ self.A.T + self.pos

    def hull(self):
        return self.body(OUTLINE)

    # ------------------------------------------------------------------------------------------------ how it feels

    def _feel(self, dt):
        """Its states run on: air and tiredness by what its flippers did, moods by chance with a memory."""
        h, n = self.habits, self.rng.standard_normal(4)
        lying = self.do == "rest" and self.down
        if self.nose > self.surface:
            self.air = min(self.air + dt / self.GASP, 1.0)
        else:
            self.air = max(self.air - dt * (.25 if lying else .4 + .6 * self.work) / h["air_s"], 0.0)
        self.tired = max(self.tired - dt / h["rest_s"], 0.0) if lying else min(self.tired + dt * (.4 + .6 * self.work) / h["tired_s"], 1.5)
        tau, sd = h["wander"]
        self.drift += -self.drift * dt / tau + sd * math.sqrt(2 * dt / tau) * float(n[0])
        tau, like, sd = h["depth"]
        self.mood += (like - self.mood) * dt / tau + sd * math.sqrt(2 * dt / tau) * float(n[1])
        tau, sd = h["pace"]
        self.brisk += -self.brisk * dt / tau + sd * math.sqrt(2 * dt / tau) * float(n[2])
        tau, sd, enough = h["curious"]
        if self.do != "glass":
            self.keen += -self.keen * dt / tau + sd * math.sqrt(2 * dt / tau) * float(n[3])
        elif self.pos[2] > -2.2 * self.shell:                               # at the glass: what it came to see grows stale
            self.keen -= dt / enough
        else:
            self.keen -= dt / (4 * enough)                                  # and it does not want to get there for ever

    def _next(self, do, stage=0):
        self.do, self.stage, self.since = do, stage, 0.0

    def _choose(self):
        """What matters most to it now: air before everything, sleep before curiosity. The stages are where it has got to, by where its body is."""
        y, L = float(self.pos[1]), self.shell
        if self.do == "breathe":
            if self.stage == 0 and y > self.surface - .55 * L:
                self._next("breathe", 1)
            elif self.stage == 1:
                self.out = self.out or self.nose > self.surface + self.CLEAR_OUT * L
                if self.air > self.FULL:
                    self.out = False
                    self.mood = min(self.mood, .5)                          # its lungs full, it goes down again
                    self._next("breathe", 2)
                elif self.out and self.nose < self.surface - .05:           # its head has gone under before it had enough: up once more
                    self.out = False
            elif self.stage == 2 and y < self.surface - 1.3 * L:
                self._next("cruise")
        elif self.do == "rest" and self.stage == 3:
            if y > self.floor + .8 * L:
                self._next("cruise")
        elif self.do == "rest":
            if self.air < self.LOW + .08 or self.stage == 2 and self.tired <= 0:
                self._next("rest", 3)                                       # up off the sand
            elif self.stage == 0 and y < self.floor + .45 * L:
                self._next("rest", 1)
            elif self.stage == 1 and self.down and self.speed < .05:
                self._next("rest", 2)
        elif self.air < self.LOW:
            self._next("breathe")
        elif self.tired > 1 and self.air > .5:
            self._next("rest")
        elif self.do == "glass":
            if self.keen < 0:
                self._next("cruise")
        elif self.keen > 1:
            self._next("glass")

    # ------------------------------------------------------------------------------------------------ what it sees

    def _watch(self, others):
        """One other animal a step, so that no step carries them all: is something larger going to come close, as both go now? Then a lean aside and
        over or under, for that one. The leans of all it has seen add up."""
        if not len(others):
            return
        self.eye = k = (self.eye + 1) % len(others)
        o = others[k]
        self.heed.pop(k, None)
        if o is self or o.span <= self.span or self.do == "rest" and self.stage in (1, 2):
            return
        (ox, oy, oz), (x, y, z), (ax, ay, az), (bx, by, bz) = o.pos.tolist(), self.pos.tolist(), o.A[:, 2].tolist(), self.A[:, 2].tolist()
        gx, gy, gz = ox - x, oy - y, oz - z
        dx, dy, dz = -ax * o.speed + bx * self.speed, -ay * o.speed + by * self.speed, -az * o.speed + bz * self.speed
        when = min(max(-(gx * dx + gy * dy + gz * dz) / max(dx * dx + dy * dy + dz * dz, 1e-3), 0.0), self.LOOK_S)
        cx, cy, cz = gx + dx * when, gy + dy * when, gz + dz * when
        far, room = math.sqrt(cx * cx + cy * cy + cz * cz), .6 * (o.span + self.span) + .6
        if far < room:
            near = 1 - far / room
            right = gx * float(self.A[0, 0]) + gz * float(self.A[2, 0])
            self.heed[k] = (-math.copysign(near, right), -math.copysign(near, cy))

    def _walls(self, x, z, yaw, curious):
        """How hard a wall of the room turns it now (0 not at all, 1 a good turn, 1.6 all it has); `veer` says which way, and it keeps to that way
        until it is clear, so a corner does not catch it. Outside the room (it was made smaller) it heads for the middle, and swims back in."""
        L, (x0, x1, back) = self.shell, self.room
        if x < x0 or x > x1 or z < back:
            off = (math.atan2((x0 + x1) / 2 - x, z - back / 2) - yaw + math.pi) % (2 * math.pi) - math.pi
            self.veer = 1.0 if off > 0 else -1.0
            return min(abs(off), 1.0)
        water, most, which = (-z, x1 - x, z - back, x - x0), 0.0, 0           # ahead of it when it heads pi, pi/2, 0, -pi/2
        for k in range(4):
            rel = yaw - math.pi * (1 - k / 2)
            toward = math.cos(rel)
            if toward > -.1:
                t = max(toward, 0.0)
                need = 1.5 * L * (1 - math.sqrt(max(1 - t * t, 0.0)))
                left = water[k] - (.62 if curious and k == 0 else 1.2) * L - 1.5 * self.speed * t
                s = (1.5 * need + .3 - left) / (need + .3)
                if s > most:
                    most, which = s, k
        if most <= 0:
            self.veer = 0.0
        elif self.veer == 0:
            rel = (yaw - math.pi * (1 - which / 2) + math.pi) % (2 * math.pi) - math.pi
            right, left = water[(which - 1) % 4], water[(which + 1) % 4]    # the water it would turn into
            self.veer = 1.0 if rel > 0 else -1.0
            if abs(rel) < .35 or abs(rel) < 1.1 and (right if rel > 0 else left) < 2.5 * L:
                self.veer = 1.0 if right > left else -1.0
        return min(most, 1.6)

    # ------------------------------------------------------------------------------------------------ what it does about it

    def step(self, dt, others=()):
        self.t += dt
        self.since += dt
        self._feel(dt)
        self._choose()
        self._watch(others)
        x, y, z = self.pos.tolist()
        L, do, stage, yaw = self.shell, self.do, self.stage, self.yaw
        still, top, rising = do == "rest" and stage in (1, 2), do == "breathe" and stage == 1, do == "rest" and stage == 3
        up, calm = top and self.out, do == "rest" and stage == 2
        ahead, across = math.cos(yaw), math.sin(yaw)                        # heading into the tank (+1) or at the glass (-1); to the right (+1) or the left
        if abs(across) > .35:
            self.side = 1.0 if across > 0 else -1.0
        turn, glide, speed = self.drift, None, self.CRUISE * L * (1 + self.brisk)                     # it wanders
        feels = min(max(self.mood, self.floor + .7 * L), self.surface - .9 * L)
        climb = min(max((feels - y) * .30, -.26), .26)
        if do == "glass":                                                   # to the glass on a slant and along it, the way it is going; near the tank's side it turns about
            x0, x1, _ = self.room
            if (x1 - x if self.side > 0 else x - x0) < 2.6 * L:
                self.side = -self.side
            closing = -self.speed * ahead
            aim = self.side * (math.pi / 2 + min(max((-self.PASS * L - z) * .8 - closing, -.45), .95))
            off = (aim - yaw + math.pi) % (2 * math.pi) - math.pi
            if abs(off) > 1.9:                                              # about: by way of the open water, never nose to the glass
                off = -math.copysign(off, across)
            turn = .8 * off + .5 * self.drift
            climb = min(max((min(max(.5 * self.mood, -.5), .5) - y) * .35, -.26), .26)      # what there is to see is at the windows' height
        elif do == "breathe":
            climb, glide = (.33, False) if stage == 0 else (self.RISE, False) if stage == 1 else (-.24, True if self.speed > .28 * L else None)
        elif do == "rest":
            climb, glide = (-.30, True if self.speed > .30 * L else None) if stage == 0 else (0.0, True) if still else (.30, False)
        turn = min(max(turn, -self.HARD), self.HARD)
        # something larger on its way: aside, and over or under it
        aside = duck = 0.0
        for a, b in self.heed.values():
            aside, duck = aside + a, duck + b
        k = min(dt / .6, 1.0)
        self.dodge += (min(max(.55 * aside, -.5), .5) - self.dodge) * k
        self.duck += (min(max(.6 * duck, -.34), .34) - self.duck) * k
        turn += self.dodge
        if not top:
            climb += self.duck
        # another's skin very near: away from it, before anything it had in mind
        ux, uy, uz = self.urge.tolist()
        if ux or uy or uz:
            shy = min(max(.6 * (ux * float(self.A[0, 0]) + uy * float(self.A[1, 0]) + uz * float(self.A[2, 0])), -.6), .6)
            turn, climb = turn * (1 - abs(shy) / .6) + shy, climb + .25 * uy
            self.urge = np.zeros(3)
        # the walls, wherever they are just now: with no more water ahead than its turn needs, it turns along them
        s = self._walls(x, z, yaw, do == "glass")
        if s > 0:
            turn += min(s, 1.0) * (self.veer * .38 * max(s, 1.0) - turn)
        # the sand and the air: no steeper down, or up, than the water left there allows
        soon = y + 1.5 * self.speed * math.sin(self.pitch)
        if do != "rest" or rising:
            climb = max(climb, -max((soon - self.floor - .45 * L) / (1.2 * L), -.15))
        if do != "breathe":
            climb = min(climb, max((self.surface - .55 * L - soon) / (1.2 * L), -.15))
        self.want = {"turn": 0.0 if calm else min(max(turn, -.62), .62), "speed": speed * (1.1 if glide is False else 0.0 if glide else 1.0),
                     "climb": min(max(climb, -.42), .42), "fold": (.8, .8) if still else (0.0, 0.0), "settle": still, "breathe": up, "calm": calm,
                     "gaze": (.35 * math.sin(self.t * .23), .06 + .05 * math.sin(self.t * .4)),
                     "lift": .5 if top or rising else 0.0,                  # it leaves the sand by its lungs first, and floats up the last of the way to the air
                     "room": min(max((y - self.floor) / (.55 * L) - .33, 0.0), max((self.surface - y) / (.5 * L) - .3, .2), 1.0)}


OUTLINE = _outline()


