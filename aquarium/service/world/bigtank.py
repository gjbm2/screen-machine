"""The big tank's world: a few large animals, each with its own habits and urges, and what happens when they meet. Nothing is scheduled:
no animal is given a turn, and how often they come to the glass or cross each other follows from the scene file's numbers
(aquarium/tools/bigtank_encounters.py measures it; aquarium/handover/big-tank.md). Written to the scene switch's interface (docs/AQUARIUM_NEW_SCENE.md, section 3): World and Cast.

Frame: the scene's, at scale 1.0, so room metres: glass at z = 0, water at z < 0, x along the wall, y = 0 the TVs' middle.
An animal is an object with pos, A (body axes as columns: right, up, tail), heave, bl, span, speed, do, idle (what it does when nothing is asked of
it), rank, step(dt), tell(do, arg), busy(), record() and hull() (aquarium/tools/bigtank_behave.py is the pattern). MAKE builds each species' own.

A species row with `make: "school"` is not one of those: it is a school of small fish (bigtank_school.py), all of its fish in arrays. It comes after
the big animals (the highest ids), it keeps out of their way by itself, and nothing here that decides for the big animals knows it is there.
"""
from __future__ import annotations

import importlib
import json
from pathlib import Path

import numpy as np
from numba import njit

from aquarium.service import protocol as P
from aquarium.service.world import bigtank_school

SCENE = Path(__file__).resolve().parents[2] / "scene" / "big-tank.json"
DT = 1 / 60
LOOKS = 10                                       # steps between two looks at the same pair of animals (_apart)
UNIT = {"manta": 1.89}                                  # an instance's scale per metre of `length`: the manta's mesh is 1 m of span (2 x bigtank_manta.HALF
                                                        # body lengths), the sharks' 1 m long, the turtle's 1 m of shell
GLASS = ("sweep", "climb", "bank", "pass", "glass")     # what brings an animal to the glass
# Every event any big tank may have, `<species>_<what>`. A scene has those of the species in its own cast: World.events. (The grouper's wait for
# its row: aquarium/handover/wip/grouper/row.json.)
EVENTS = ("manta_sweep", "manta_climb", "manta_bank", "sandtiger_pass", "blacktip_pass", "turtle_glass", "turtle_breathe", "turtle_rest",
          "grouper_cruise", "grouper_glass", "grouper_rise", "grouper_yawn")


def eye() -> tuple:
    """Where a person stands to look in, from the room's own geometry (the deployment's lights/space files): metres back from the glass, and below
    the middle of the TVs. (None, None) where the deployment does not say: the service's own eye then."""
    try:
        from aquarium.tools import bigtank_tank
        e = next(iter(bigtank_tank.panes()[0].values()))["eye"]
        return float(e[2]), float(-e[1])
    except Exception:
        return None, None


def _on_ring(ring, scale, angle, sense, level):
    """A place on an animal's round, and the heading that follows it."""
    cx, cz, a, b = ring
    a, b = a * scale, b * scale
    return (cx + a * np.cos(angle), level, cz + b * np.sin(angle)), np.arctan2(-sense * a * np.sin(angle), -sense * b * np.cos(angle))


def _own_body(tank, make) -> bool:
    """Does this kind move only by its own body here? The tank's "propel": "body" (every kind that can) or kinds by name ("shark", "shark,manta",
    "school")."""
    p = str(tank.get("propel") or "")
    return p == "body" or make in p.split(",")


def _manta(s, k, angle, tank, seed):
    from aquarium.tools import bigtank_behave as B
    pos, yaw = _on_ring(B.RING, 1.0, angle, s["sense"][k], s["level"][k])
    if _own_body(tank, "manta"):                                 # it moves only by its own wings (aquarium/tools/bigtank_manta_swim.py)
        from aquarium.tools import bigtank_manta_swim as MS
        pos, yaw = _on_ring(MS.LAPS, 1.0, angle, s["sense"][k], s["level"][k])
        return MS.SwimManta(pos, yaw, s["length"][k] * 1.89, s["sense"][k], s["level"][k], s["speed"][k], s["variants"][s["variant"][k]])
    return B.Manta(pos, yaw, s["length"][k] * 1.89, s["sense"][k], s["level"][k], s["speed"][k], s["variants"][s["variant"][k]])


def _shark(s, k, angle, tank, seed):
    from aquarium.tools import bigtank_shark_behave as B
    pos, yaw = _on_ring(B.RING, s["ring"][k], angle, s["sense"][k], s["level"][k])
    if _own_body(tank, "shark"):                                 # it moves only by its own body (aquarium/service/world/swim.py)
        from aquarium.tools import bigtank_shark_swim as SS
        pos, yaw = _on_ring(SS.START[s["variants"][s["variant"][k]]], s["ring"][k], angle, s["sense"][k], s["level"][k])
        return SS.SwimShark(pos, yaw, s["variants"][s["variant"][k]], s["sense"][k], s["level"][k], s["ring"][k])
    return B.Shark(pos, yaw, s["variants"][s["variant"][k]], s["sense"][k], s["level"][k], s["ring"][k])


def _turtle(s, k, angle, tank, seed):
    from aquarium.tools import bigtank_turtle_behave as B
    pos, yaw = _on_ring(B.RING, 1.0, angle, s["sense"][k], s["level"][k])
    if _own_body(tank, "turtle"):                                # it moves only by its own flippers and lungs (aquarium/tools/bigtank_turtle_swim.py)
        from aquarium.tools import bigtank_turtle_swim as TS
        return TS.SwimTurtle(pos, np.random.default_rng([seed, 7]).uniform(-np.pi, np.pi), s["length"][k], tank["floor"], tank["surface"], seed=seed)
    t = B.Turtle(pos, yaw, s["length"][k], s["sense"][k], s["level"][k], tank["floor"], tank["surface"], seed=seed)
    t.every = 4                                               # its outline every fourth step: 15 times a second
    return t


def _grouper(s, k, angle, tank, seed):
    from aquarium.tools import bigtank_grouper_swim as GS         # it has no other way to move than by its own body
    x, z = 5.0 * np.cos(angle), -4.5 + 2.5 * np.sin(angle)        # it begins somewhere in the front half of the tank; from there it goes as it likes
    return GS.SwimGrouper((x, tank["floor"] + 1.0, z), 2.4 * angle, s["length"][k], act=s["act"], tank=tank, seed=seed)


MAKE = {"manta": _manta, "shark": _shark, "turtle": _turtle, "grouper": _grouper}


class Cast:
    def __init__(self, seed: int, path: Path = SCENE):
        scene = json.loads(Path(path).read_text())
        self.tank, self.species = scene["tank"], sorted(scene["species"], key=lambda s: s["id"])
        self.by_name = {s["name"]: s for s in self.species}
        if any(a["make"] == "school" and b["make"] != "school" for a, b in zip(self.species, self.species[1:])):
            raise ValueError("a school's row comes after the big animals': give it the highest id")
        self.schools, self.world_seed = [s for s in self.species if s["make"] == "school"], seed
        self.first, n = {}, 0
        for s in self.species:
            if s["count"] > s["capacity"]:
                raise ValueError(f"{s['name']}: count {s['count']} is over its capacity {s['capacity']}")
            self.first[s["id"]] = n
            n += s["count"]
        self.n = n
        self.seed = np.random.default_rng([seed, 1]).integers(1, 2**32, n, dtype=np.uint32)

    def rows(self):
        """(slot, species, its place in the species), the big animals only"""
        return [(self.first[s["id"]] + k, s, k) for s in self.species if s["make"] != "school" for k in range(s["count"])]

    def roster(self) -> np.ndarray:
        r = np.zeros(self.n, P.ROST)
        for slot, s, k in self.rows():
            r[slot] = (slot, s["id"], s["variant"][k], s["length"][k] * UNIT.get(s["make"], 1.0), (255, 255, 255, 255), self.seed[slot])
        for s in self.schools:
            at = slice(self.first[s["id"]], self.first[s["id"]] + s["count"])
            r["slot"][at], r["species"][at], r["tint"][at], r["seed"][at] = np.arange(at.start, at.stop), s["id"], 255, self.seed[at]
            r["variant"][at], r["scale"][at] = bigtank_school.members(s, self.world_seed)
        return r

    def control_list(self) -> list[dict]:
        return [{k: s[k] for k in ("id", "name", "mesh", "capacity", "wpo_cm", "extra") if k in s} for s in self.species]


@njit(cache=True)
def _nearest(a, b):
    """The nearest two places of two sets (n by 3, m by 3): how far apart, and which."""
    best, p, q = 1e18, 0, 0
    for i in range(len(a)):
        x, y, z, least = a[i, 0], a[i, 1], a[i, 2], 1e18
        for j in range(len(b)):
            d = (x - b[j, 0]) ** 2 + (y - b[j, 1]) ** 2 + (z - b[j, 2]) ** 2
            least = d if d < least else least
        if least < best:
            best, p = least, i
    for j in range(len(b)):
        if (a[p, 0] - b[j, 0]) ** 2 + (a[p, 1] - b[j, 1]) ** 2 + (a[p, 2] - b[j, 2]) ** 2 <= best:
            q = j
            break
    return np.sqrt(best), p, q


def quat(A: np.ndarray) -> np.ndarray:
    """Body axes (columns right, up, tail; scene frame) -> x y z w in Unreal's frame, as protocol.unreal_quat gives for yaw, pitch, roll."""
    return _quat(np.ascontiguousarray(A, float), _C)


_C = np.ascontiguousarray(P.C, float)


@njit(cache=True)
def _quat(A, C):
    m = np.empty((3, 3))
    for r in range(3):                                             # Unreal's forward, right, up
        for c, (k, sign) in enumerate(((2, -1.0), (0, 1.0), (1, 1.0))):
            m[r, c] = sign * (C[r, 0] * A[0, k] + C[r, 1] * A[1, k] + C[r, 2] * A[2, k])
    t, q = m[0, 0] + m[1, 1] + m[2, 2], np.empty(4)
    if t > 0:
        s = np.sqrt(t + 1) * 2
        q[0], q[1], q[2], q[3] = (m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, s / 4
    else:
        i = 0
        for k in (1, 2):
            i = k if m[k, k] > m[i, i] else i
        j, k = (i + 1) % 3, (i + 2) % 3
        s = np.sqrt(max(m[i, i] - m[j, j] - m[k, k] + 1, 1e-12)) * 2
        q[i], q[j], q[k], q[3] = s / 4, (m[j, i] + m[i, j]) / s, (m[k, i] + m[i, k]) / s, (m[k, j] - m[j, k]) / s
    return q if q[3] >= 0 else -q


ROOM = {"x": [-10.5, 10.5], "z": -15.0}           # the walls the animals keep to, where the scene does not say (`tank.room`)


class World:
    dt = DT

    def __init__(self, scene_dir=None, seed: int = 0, views: list[dict] | None = None, night: float = 0.0, scene: Path = SCENE, propel: str | None = None):
        self.cast = Cast(seed, scene)
        self.rng = np.random.default_rng([seed, 2])
        self.tank = dict(self.cast.tank)
        if propel:                                                # "body" or kinds by name (_own_body). The scene file says; this is for the checks
            self.tank["propel"] = propel
        if "floor" not in self.tank:                              # the room's own floor, below the middle of the TVs
            from aquarium.tools import bigtank_tank
            self.tank["floor"] = bigtank_tank.panes()[1]
        views = views or [{"ll": [-.825, -.464, 0], "lr": [.825, -.464, 0], "ul": [-.825, .464, 0]}]        # one plain 75-inch pane
        self.windows = sorted((v["ll"][0] + v["lr"][0]) / 2 for v in views)
        self.tick, self.t, self.night = 0, 0.0, float(night)
        self.animals, self.kind, self.place, self.next, self.asked, self.history = [], [], [], {}, {}, []
        self.teleported, self.shove, self.met, self.lift = np.ones(self.cast.n, bool), {}, {}, {}
        self._close, self._shapes = {}, {}         # the pairs now too near, and each animal's skin in its own axes (_apart)
        for slot, s, k in self.cast.rows():                       # each begins on its round, where it is furthest from those before it
            tries = [MAKE[s["make"]](s, k, q, self.tank, int(self.cast.seed[slot])) for q in self.rng.uniform(0, 2 * np.pi, 16)]
            a = max(tries, key=lambda t: min([np.linalg.norm(t.pos - o.pos) for o in self.animals] or [0.0]))
            a.rank = s["rank"][k]
            if "levels" in s and hasattr(a, "managed"):
                a.managed = True
            self.animals.append(a)
            self.kind.append(s)
            self.place.append(k)
            self.next[len(self.animals) - 1] = self.rng.uniform(0, s["act"]["gap_s"][1])     # it begins somewhere in the middle of its day (by its
                                                                                             # place among the animals, as _urges reads it: not its slot)
        # those that move only by their bodies: each kind of body has its own water (its class's `Water(animals, tank, seed)`, with `step(dt)`),
        # which answers each step with where its animals now are
        self.waters = []
        for make in dict.fromkeys(type(a).Water for a in self.animals if getattr(a, "in_water", False)):
            self.waters.append(make([a for a in self.animals if getattr(a, "in_water", False) and type(a).Water is make], self.tank, seed))
        here = {s["name"] for s in self.kind}
        self.events = tuple(e for e in EVENTS if e.split("_", 1)[0] in here)      # this scene's: only those of the species in its cast
        self.home = [a.level for a in self.animals]
        self.habit = [[a.shift, a.back, a.ring, a.level] for a in self.animals]
        for _ in range(30):
            self._move()
        for a in self.animals:                                    # each outline is built the first time it is asked for (1.7 s together): now,
            a.hull()                                              # not in the step in which two first come near
        if self.animals:                                          # and the compiled search and packing too, in case their code is new
            _nearest(self.animals[0].hull()[:, :3], self.animals[-1].hull()[:, :3])
            quat(self.animals[0].A)
        self.schools, taken = [], [a.pos for a in self.animals]
        for s in self.cast.schools:                                # (`propel` "school": every school on its own body; a school's name: that one)
            school = bigtank_school.School(s, self.tank, seed, [k["name"] for k in self.kind], others=taken,
                                           body=_own_body(self.tank, "school") or _own_body(self.tank, s["name"]))
            self.schools.append((self.cast.first[s["id"]], school))
            taken = [*taken, *school.pos]
        bigtank_school.meet([school for _, school in self.schools])  # they keep clear of each other, and look about them on different steps
        self.set_size(self.tank.get("size", 0.0))
        from aquarium.tools.bigtank_ahead import Ahead
        self.ahead = Ahead([a for a in self.animals if hasattr(a, "half")], self.tank["floor"], self.tank["surface"],
                           self.tank.get("rocks", ()))
        for a in self.ahead.animals:
            a.ahead = self.ahead

    def setting(self, name: str, value) -> None:
        """One of the scene's own settings, as a viewer has it (stream_service/plugins/sources/aquarium.presets.yaml). A name that is not ours is no fault."""
        if name == "tank_size":
            size = float(value)
            if not np.isfinite(size):
                raise ValueError(f"a tank of size {value!r}")
            self.set_size(size)

    def set_size(self, size: float) -> None:
        """How large the tank is, live: 0 the scene's `room`, 1 its `roomiest`. It grows mostly away from the viewer (owner, 24 Dec: "that allows
        animals to retreat into the gloom and emerge from it naturally"). Only the walls the animals keep to move: the glass stays, the set
        reaches past the largest, and one left outside swims back in."""
        self.size = float(np.clip(size, 0.0, 1.0))
        small, large = self.tank.get("room") or ROOM, self.tank.get("roomiest") or self.tank.get("room") or ROOM
        (a, b), (c, d) = small["x"], large["x"]
        k = self.size
        self.room = (a + (c - a) * k, b + (d - b) * k, small["z"] + (large["z"] - small["z"]) * k)
        for one in (*self.animals, *(school for _, school in self.schools)):
            one.room = self.room

    # ------------------------------------------------------------------------------------------------ the programme

    def _ask(self, i: int, do: str) -> bool:
        a, s = self.animals[i], self.kind[i]
        if a.busy() or do not in s["act"]["do"]:
            return False
        if do == "sweep":                                         # along the glass, the way it is going anyway, with enough of it ahead. (Towards the
            arg = 1 if np.sin(a.yaw) > 0 else -1                  # emptier side, as it was, it had to turn round first: beside a wall that took it
            if arg * a.pos[0] > 0:                                # 2 m outside the tank and a wing through the glass, 24 Dec)
                return False
        elif do in ("climb", "bank"):
            arg = self._spot(s)
        elif do == "pass":                                        # a shark, along the glass at this height
            arg = float(self.rng.uniform(*s["act"]["pass_height"]))
        elif do == "glass":                                       # the turtle: at a window, and on the way it was going
            at = self._spot(s)
            arg = (at, 1 if a.pos[0] < at else -1)
        elif do == "rest":
            r = s["act"]["rest"]
            arg = tuple(float(self.rng.uniform(*r[k])) for k in ("x", "z", "seconds"))
        else:
            arg = None
        a.tell(do, arg)
        self.asked[i] = do
        self.history.append((round(self.t, 1), f"{s['name']}_{do}", i))
        return True

    def _spot(self, s: dict) -> float:
        """Where along the glass it goes: anywhere. It does not know where the TVs are (owner, 24 Dec: a zoo does not get to control its animals;
        if the windows are empty too long, the tank needs more life in it)."""
        return float(self.rng.uniform(*self.tank["glass"]))

    def _way_clear(self, i: int, do: str) -> bool:
        """What the animal sees before it goes to the glass: whether another is already where it means to be. A shark judges that for itself
        (bigtank_shark_behave); a sweep takes the whole length of the glass, the rest the stretch in front of them."""
        a = self.animals[i]
        if do not in GLASS or do == "pass":
            return True
        for o in self.animals:
            if o is a or o.pos[2] < -4.0:
                continue
            if do == "sweep" or abs(o.pos[0] - a.pos[0]) < 3.0 + .5 * (o.span + a.span):
                return False
        return True

    def _urges(self) -> None:
        """Each animal on its own clock: when the urge comes it looks, and goes if its way is clear; if not it looks again in a few seconds.
        Nobody is given a turn, and several may be at the glass at once."""
        for i, a in enumerate(self.animals):
            if not a.busy():
                self.asked.pop(i, None)
            a.rank = self.kind[i]["rank"][self.place[i]] + (10 if a.do != a.idle and a.do not in getattr(a, "moods", ()) else 0)      # one committed to a manoeuvre cannot give way: the rest keep clear of it
            if self.t < self.next[i] or a.busy() or getattr(a, "has_wishes", False):      # one with its own wishes needs no clock
                continue
            act = self.kind[i]["act"]
            names = list(act["do"])
            do = str(self.rng.choice(names, p=np.array([act["do"][k] for k in names]) / sum(act["do"].values())))
            if not self._way_clear(i, do):
                self.next[i] = self.t + self.rng.uniform(5, 12)
            elif self._ask(i, do):
                self.next[i] = self.t + self.rng.uniform(*act["gap_s"])
        # two that are committed and about to meet: the one of lower rank breaks off, if it still can
        for i, a in enumerate(self.animals):
            if a.do == a.idle or a.do in getattr(a, "moods", ()):
                continue
            for o in self.animals[i + 1:]:
                if o.do == o.idle or o.do in getattr(o, "moods", ()):
                    continue
                gap, drift = o.pos - a.pos, -o.A[:, 2] * o.speed + a.A[:, 2] * a.speed
                when = np.clip(-(gap @ drift) / max(drift @ drift, 1e-3), 0, 8)           # as they go now, how near in the next eight seconds
                if np.linalg.norm(gap + drift * when) < .6 * (a.span + o.span) + .5:
                    low, high = (a, o) if a.rank < o.rank else (o, a)
                    if not low.break_off():
                        high.break_off()

    def _wander(self, dt: float) -> None:
        """Habits drift: where each one's rounds lie, how wide they are and the level it favours wander slowly inside the species' own limits
        (`wander` in the scene file), so that paths cross differently every time."""
        for i, a in enumerate(self.animals):
            w = self.kind[i].get("wander")
            if not w:
                continue
            for k, name in enumerate(("shift", "back", "ring", "level")):
                lo, hi = w[name]
                mid, sd = (lo + hi) / 2, (hi - lo) / 4
                x = self.habit[i][k]
                x += (mid - x) * dt / w["tau_s"] + sd * np.sqrt(2 * dt / w["tau_s"]) * self.rng.standard_normal()
                self.habit[i][k] = float(np.clip(x, lo, hi))
            a.shift, a.back, a.ring = self.habit[i][:3]
            self.home[i] = self.habit[i][3]

    def _give_way(self, dt: float) -> None:
        """An animal that is only going round finds free water: of the heights it may take, the one that is clearest of every animal of a higher rank
        within reach (the nearer and the faster they close, the further that reach), a little in favour of where it is and where it likes to be. It
        reckons with where each will be when they meet (one going round that is off its own level is on its way back to it: a manta comes down
        from its loop; one in a manoeuvre goes on as it is going), with how far each reaches above and below its middle (a manta's upstroke is
        higher than its downstroke is deep), and takes no height that it cannot reach by then. Once alongside one of them it never crosses that one's level. Mantas and the turtle also turn aside from the nearest; alone, each drifts back to
        its own level."""
        for i, a in enumerate(self.animals):
            band = self.kind[i].get("levels")
            if not band or a.do != a.idle:
                continue
            near, most, aside, soonest = [], 0.0, 0.0, 12.0
            up, down = self._tall(a)
            for o in self.animals:
                if o is a or o.rank <= a.rank:
                    continue
                gap, drift = (o.pos - a.pos)[[0, 2]], (-o.A[:, 2] * o.speed + a.A[:, 2] * a.speed)[[0, 2]]
                far = max(float(np.hypot(*gap)), .1)
                closing = max(-(gap @ drift) / far, 0.0)
                reach = .6 * (o.span + a.span) + 1.0 + 8.0 * closing
                if far >= reach:
                    continue
                dy = a.pos[1] - o.pos[1]
                side = np.sign(dy) if far < .6 * (o.span + a.span) + 1.0 and abs(dy) >= .3 else 0.0      # alongside: it keeps this side
                soon = min(far / max(closing, .05), 12.0)        # seconds until they meet
                if o.do == o.idle:
                    then = o.pos[1] + float(np.clip(getattr(o, "level", o.pos[1]) - o.pos[1], -.25 * soon, .25 * soon))
                else:
                    then = o.pos[1] - o.A[1, 2] * o.speed * min(soon, 8.0)      # a turtle going up to breathe crosses every level above it
                oup, odown = self._tall(o)
                near.append((o.pos[1], then, down + oup + .25, up + odown + .25, side))
                soonest = min(soonest, soon)
                if 1 - far / reach > most:
                    most = 1 - far / reach
                    right = gap @ a.A[[0, 2], 0]                  # the other is on this side of it: it turns to the other side
                    aside = -(np.sign(right) if abs(right) > .3 else (np.sign(getattr(a, "dodge", 0.0)) or 1.0)) * .7 * min(2 * most, 1.0)
                    if o.do != o.idle:                            # round one that is performing, only ever away from the glass
                        aside = -(np.sign(np.sin(a.yaw)) or 1.0) * abs(aside)
            if near:
                ys = np.arange(band[0], band[1] + .01, .1)
                clear = np.full(len(ys), 9.0)
                for oy, then, above, below, side in near:
                    c = np.minimum(np.maximum(np.maximum((min(oy, then) - ys) / below, (ys - max(oy, then)) / above), 0.0), 1.5)
                    if side:
                        c = np.where(np.sign(ys - oy) == side, c, -1.0)
                    clear = np.minimum(clear, c)
                late = np.maximum(np.abs(ys - a.pos[1]) - .18 * soonest - .2, 0.0)       # further than it can climb or sink before they meet
                a.level = float(ys[np.argmax(clear - .05 * np.abs(ys - self.home[i]) - .08 * np.abs(ys - a.pos[1]) - late)])
            else:
                a.level += float(np.clip(self.home[i] - a.level, -.1 * dt, .1 * dt))
            if hasattr(a, "dodge") and not getattr(a, "sees_others", False):
                a.dodge += float(np.clip((0.0 if getattr(a, "ahead", None) else aside) - a.dodge, -.5 * dt, .5 * dt))      # (what looks ahead turns aside by itself)

    @staticmethod
    def _tall(a) -> tuple:
        """How far it reaches above and below its middle as it lies now."""
        if not hasattr(a, "extent"):
            return a.thick, a.thick
        side, along, up, down = a.extent()
        flat = side * abs(a.A[1, 0]) + along * abs(a.A[1, 2])
        return flat + (up if a.A[1, 1] > 0 else down) * abs(a.A[1, 1]), flat + (down if a.A[1, 1] > 0 else up) * abs(a.A[1, 1])

    def _move(self) -> None:
        floor, surface = self.tank["floor"] + .18, self.tank["surface"] - .18      # (it feels them coming, 12 cm before the least water it keeps)
        for i, a in enumerate(self.animals):
            if getattr(a, "sees_others", False):
                a.step(DT, self.animals)
            else:
                a.step(DT)
            if hasattr(a, "extent") and not getattr(a, "in_water", False):      # nothing goes into the sand or out of the water (the turtle sees to itself)
                side, along, up, down = a.extent()
                flat = side * abs(a.A[1, 0]) + along * abs(a.A[1, 2])
                low = a.pos[1] - flat - (down if a.A[1, 1] > 0 else up) * abs(a.A[1, 1])
                high = a.pos[1] + flat + (up if a.A[1, 1] > 0 else down) * abs(a.A[1, 1])
                want = np.clip((floor - low) * 2.5, 0, .6) - np.clip((high - surface) * 2.5, 0, .6)
                self.lift[i] = self.lift.get(i, 0.0) + (want - self.lift.get(i, 0.0)) * DT / .3      # metres a second, up: it gathers and fades, nothing is moved at once
                a.pos[1] += self.lift[i] * DT
        for water in self.waters:
            water.step(DT)

    def _apart(self) -> None:
        """The last resort: two whose skins are within 60 cm all the same (or within the lower one's own `berth`: an animal that moves by its
        body needs the water to turn in). The one of lower rank is told which way is clear (`nudge`), if it swims by its
        own body, and gets there by itself. Nobody is ever moved (owner, 24 Dec: they slid sideways): what keeps them apart is that each sees
        the others coming (bigtank_ahead.py). Each pair is looked at six times
        a second, a pair or two on each step: all of them on one step held that step for 6 to 13 ms, a hitch six times a second (24 Dec)."""
        n, changed = len(self.animals), False
        for at, (i, j) in enumerate((i, j) for i in range(n) for j in range(i + 1, n)):
            if at % LOOKS != self.tick % LOOKS:
                continue
            a, o = self.animals[i], self.animals[j]
            lo, hi = (i, j) if (a.rank, -i) < (o.rank, -j) else (j, i)
            reach, gap = getattr(self.animals[lo], "berth", .6), a.pos - o.pos
            far = .6 * (a.span + o.span) + reach
            found = None
            if gap @ gap <= far * far:
                mine, its = self._skin(lo), self._skin(hi)
                d, p, q = _nearest(mine, its)
                if d < reach:
                    way = mine[p] - its[q]
                    if d < .02:                                   # touching: straight up or down, to the side it is on
                        way = np.array([0.0, 1.0 if self.animals[lo].pos[1] >= self.animals[hi].pos[1] else -1.0, 0.0])
                    way = way / max(np.linalg.norm(way), 1e-6)
                    way[2] = min(way[2], 0.0)
                    found = lo, way, float(d), reach
            if found or (i, j) in self._close:
                changed = True
                if found:
                    self._close[i, j] = found
                else:
                    del self._close[i, j]
        if changed:
            self.shove, self.met = {}, {}
            for lo, way, d, reach in self._close.values():
                self.shove[lo] = self.shove.get(lo, 0.0) + way * min(5.0 * (reach - d), 2.0)
                if d < self.met.get(lo, (0, 9.0))[1]:
                    self.met[lo] = way, d

    def _skin(self, k: int) -> np.ndarray:
        """Places on an animal's skin where they are now. Its shape is worked out afresh six times a second at most; between, it is carried along."""
        a, kept = self.animals[k], self._shapes.get(k)
        if kept is None or self.tick - kept[0] >= LOOKS:
            kept = self._shapes[k] = self.tick, (a.hull()[:, :3] - a.pos) @ a.A
        return kept[1] @ a.A.T + a.pos

    # ------------------------------------------------------------------------------------------------ the interface

    def step(self) -> None:
        self.tick += 1
        self.t = self.tick * DT
        if self.tick % 30 == 0:
            self._urges()
            self._wander(.5)
            self._give_way(.5)
        self._move()
        self._apart()
        for i, v in self.shove.items():
            if hasattr(self.animals[i], "nudge"):
                self.animals[i].nudge(v)
                if hasattr(self.animals[i], "bump"):               # and how near the nearest skin is: a body is pressed off it
                    self.animals[i].bump(*self.met[i])
        for _, school in self.schools:
            school.step(DT, self.animals, self.tick, self._skin)

    def event(self, name: str) -> bool:
        """`<species>_<what>`: the first free animal of that species does it now. False where this scene's cast has no such species (an event of
        EVENTS that is not in self.events): there is nobody to do it."""
        if name not in EVENTS:
            raise ValueError(f"no event {name!r}: one of {', '.join(self.events)}")
        species, do = name.split("_", 1)
        return any(self._ask(i, do) for i, s in enumerate(self.kind) if s["name"] == species and not self.animals[i].busy())

    def set_night(self, level: float) -> None:
        self.night = float(level)

    def message(self, seq: int, time: float, epoch: int = 1) -> bytes:
        rec = np.zeros(self.cast.n, P.REC)
        n = len(self.animals)
        if n:
            kept = [a.record() for a in self.animals]
            of = lambda name: [float(r.get(name, 0.0)) for r in kept]      # noqa: E731
            share = lambda name: [int(round(min(max(v, 0.0), 1.0) * 255)) for v in of(name)]      # noqa: E731
            rec["p"][:n] = P.unreal_pos(np.array([a.pos + a.A[:, 1] * a.heave for a in self.animals]))
            rec["q"][:n] = np.rint(np.array([_quat(np.ascontiguousarray(a.A, float), _C) for a in self.animals]) * 32767)
            for name in ("phase", "pect"):
                rec[name][:n] = [int(v % 1.0 * 65536) & 0xFFFF for v in of(name)]
            for name in ("amp", "pamp"):
                rec[name][:n] = share(name)
            rec["bend"][:n] = [int(round(min(max(v, -1.0), 1.0) * 127)) for v in of("bend")]
            rec["k"][:n] = [[int(round(min(max(v, -1.0), 1.0) * 127)) for v in r.get("k", (0.0, 0.0, 0.0))] for r in kept]      # slow values, each animal's own
            rec["flags"][:n] = np.where(self.teleported[:n], P.TELEPORT, 0)
        for at, school in self.schools:
            school.write(rec[at:at + school.n], self.teleported[at:at + school.n])
        self.teleported[:] = False
        first = self.cast.first
        groups = []
        for s in self.cast.species:
            at = first[s["id"]]
            one = rec[at:at + s["count"]]
            if s.get("extra"):                                         # with numbers of its own after them: the manta's tail (record()'s x)
                own = np.zeros(len(one), P.rec_with(s["extra"]))
                for name in P.REC.names:
                    own[name] = one[name]
                own["x"] = np.rint(np.clip([kept[at + j]["x"] for j in range(len(one))], -1, 1) * 127)
                one = own
            groups.append((s["id"], at, one))
        return P.pack_state(groups, (0.0,) * 8, seq=seq, time=time, epoch=epoch)

    def report(self) -> dict:
        return {"active": self.cast.n, "on": [f"{s['name']}_{a.do}" for a, s in zip(self.animals, self.kind) if a.do != a.idle],
                "night": self.night, "events": self.history[-5:], "next_s": {str(k): round(v - self.t) for k, v in self.next.items()},
                **({"schools": [school.report() for _, school in self.schools]} if self.schools else {})}
