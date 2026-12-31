"""How an animal decides, where it goes, and how it keeps off things and others: one engine for every scene whose animals have habits.
The interface, with a worked example: aquarium/handover/platform/life.md.

  urges       each animal's own clocks and needs, numbers in the scene's file, choose a habit (`Life._think`, some times a second, staggered);
  habits      small pairs of functions, begin and go, that write only what the animal WANTS: a place, a heading, a pace, what it means to touch;
  look round  life_core.look, compiled: one wanted velocity, clear of the set and of the others, for an animal that can stop;
  bodies      not here (fins.py, swim.py): where the animal then is, is the water's answer.

Nothing here moves a body, gives turns, or knows where a TV is. An event is a change of feeling: the animal takes it up when it can.
"""
from __future__ import annotations

import math
from collections import Counter

import numpy as np

from aquarium.service.world import life_core as C
from aquarium.service.world import solids as SO

SLOW = 8                       # thoughts a second, each animal (never more than ten)
LOOKS = 15                     # looks round a second, each animal
FRIGHT = .5                    # an alarm over this makes it drop what it is doing
NONE = float("nan")


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def nose(yaw, pitch=0.0):
    c = math.cos(pitch)
    return np.array([math.sin(yaw) * c, math.sin(pitch), -math.cos(yaw) * c])


# ---------------------------------------------------------------------------------------------------------------------- places

class Places:
    """Places an animal may choose from: `at` (m, 3); `out` (m, 3) the way out of the surface it is on, zeros in open water; `room` (m,) which tank.
    A scene may change `at` as it goes (specks in the water, the fingers of an anemone)."""

    def __init__(self, at, out=None, room=0):
        self.at = np.asarray(at, float).reshape(-1, 3)
        self.out = np.zeros_like(self.at) if out is None else np.asarray(out, float).reshape(-1, 3)
        self.room = np.broadcast_to(np.asarray(room, np.int64), len(self.at)).copy()

    def __add__(self, o):
        return Places(np.concatenate([self.at, o.at]), np.concatenate([self.out, o.out]), np.concatenate([self.room, o.room]))


def _gap(P, room, S):
    return SO.nearest_many(np.ascontiguousarray(P, float), np.full(len(P), room, np.int64), S)


def _box(S, room, far=6.0):
    b = np.array(S.box[room], float)                                # x0, x1, y0, y1, z0, z1
    for k in range(3):                                              # a side that is not there: so far, and no further
        lo, hi = b[2 * k], b[2 * k + 1]
        lo = lo if np.isfinite(lo) and abs(lo) < 1e6 else (hi if np.isfinite(hi) and abs(hi) < 1e6 else 0.0) - far
        hi = hi if np.isfinite(hi) and abs(hi) < 1e6 else lo + 2 * far
        b[2 * k], b[2 * k + 1] = lo, hi
    return b


def open_water(S, room=0, n=400, clear=.03, seed=0) -> Places:
    """Places in clear water, evenly dealt: `clear` metres at least from everything."""
    b = _box(S, room)
    u = np.random.default_rng([seed, 41, room]).uniform(size=(6 * n, 3))
    P = b[[0, 2, 4]] + u * (b[[1, 3, 5]] - b[[0, 2, 4]])
    return Places(P[_gap(P, room, S)[0] > clear][:n], room=room)


def on_bed(S, room=0, rects=None, n=300, clear=.03, seed=0) -> Places:
    """Places on the bed that nothing stands on. rects: [(x0, x1, z0, z1)] metres of the world, where the bed is open; None: all of it."""
    b = _box(S, room)
    rects = np.array(rects if rects is not None else [(b[0], b[1], b[4], b[5])], float)
    rng = np.random.default_rng([seed, 43, room])
    area = (rects[:, 1] - rects[:, 0]) * (rects[:, 3] - rects[:, 2])
    r = rects[rng.choice(len(rects), 4 * n, p=area / area.sum())]
    x, z = rng.uniform(r[:, 0], r[:, 1]), rng.uniform(r[:, 2], r[:, 3])
    y = C.floors(x, z, room, S)
    P = np.stack([x, y, z], 1)
    gap, way, kind, _ = _gap(P + [0, 1.5 * clear, 0], room, S)
    ok = (gap > clear) & np.isfinite(y)
    _, out, kind, _ = _gap(P + [0, .3 * clear, 0], room, S)         # the way out of the bed there
    out = np.where((kind == SO.BED)[:, None], out, [0.0, 1.0, 0.0])
    return Places(P[ok][:n], out[ok][:n], room)


def on_stones(S, room=0, per=70, clear=.03, lean=-.25, what=None) -> Places:
    """Places on the skins of the set's solids: with water in front of them, not facing further down than `lean`. what: only these (S.what)."""
    k = np.arange(per) + .5
    phi, th = np.arccos(1 - 2 * k / per), np.pi * (1 + 5 ** .5) * k
    ways = np.ascontiguousarray(np.stack([np.sin(phi) * np.cos(th), np.cos(phi), np.sin(phi) * np.sin(th)], 1))
    at, out = [], []
    for m in range(len(S.c)):
        if S.room[m] != room or (what is not None and S.what[m] not in what):
            continue
        p, w = np.zeros((per, 3)), np.zeros((per, 3))
        C.skins(S, m, ways, p, w)
        at.append(p[w[:, 1] > lean]), out.append(w[w[:, 1] > lean])
    if not at:
        return Places(np.zeros((0, 3)), room=room)
    at, out = np.concatenate(at), np.concatenate(out)
    ok = _gap(at + out * 2 * clear, room, S)[0] > clear
    return Places(at[ok], out[ok], room)


# ---------------------------------------------------------------------------------------------------------------------- urges and habits

class Habit:
    """What an urge does. `begin` looks whether the thing is possible, and if it is writes what the animal wants (False: not now; nothing it wrote
    counts). `go`, at each thought after that: True while it is still at it. `stop`: it has ended or was broken off; it writes no wants."""
    ready = False                                  # True: it answers something it sees (a rival, a crowd) and looks for it at every thought
    again = (2.0, 5.0)                             # seconds until it looks again after "not now"
    numbers: dict = {}                             # what its numbers are where the scene's file does not say

    def begin(self, life, i, u) -> bool:
        return True

    def go(self, life, i, u, dt) -> bool:
        return False

    def stop(self, life, i, u) -> None:
        pass


GOING = {"near": 1.0, "ahead": .8, "level": .8, "group": 0.0, "patience_s": 3.0, "most_s": 12.0, "pace": 1.0}


class Hang(Habit):
    """Goes to a place and stays there, where it came to rest: it does not creep to a point."""
    numbers = {**GOING, "at": "open", "hop": [.5, 3], "for_s": [2, 6], "stays": .3, "tilt": [0, 0], "off": .8}

    def begin(self, life, i, u):
        m = life.mem[i]
        m["tilt"] = life.draw(u["tilt"])
        k = -1 if life.rng.uniform() < u["stays"] else life.choose(i, u["at"], u, off=u["off"] * life.L[i])
        if k < 0:
            life.stay_here(i, m["tilt"])
        else:
            life.go_to(i, life.stand(i, u["at"], k, u["off"] * life.L[i]), u["pace"])
        return True

    def go(self, life, i, u, dt):
        m = life.mem[i]
        if "until" not in m:
            if life.there(i) or life.gave_up(i, u):
                life.stay_here(i, m["tilt"])
                m["until"] = life.t + life.draw(u["for_s"])
            return True
        if not life.there(i):                                               # something has pressed it off (its tail lies near the glass, a better came by): here will do,
            life.stay_here(i, m["tilt"])                                    # or it would go back, be pressed off again, and so round and round
        return life.t < m["until"]


class Roam(Habit):
    """Some places in turn, with or without a pause at each: a patrol of its ground, a lap of the tank, a wander through open water."""
    numbers = {**GOING, "at": "open", "hop": [2, 8], "stops": [1, 3], "pause_s": [0, 1], "off": 1.0}

    def begin(self, life, i, u):
        life.mem[i]["left"] = int(life.rng.integers(u["stops"][0], u["stops"][1] + 1))
        return self.next(life, i, u)

    def next(self, life, i, u):
        k = life.choose(i, u["at"], u, off=u["off"] * life.L[i])
        if k < 0:
            return False
        life.go_to(i, life.stand(i, u["at"], k, u["off"] * life.L[i]), u["pace"], slack=1.5)
        life.mem[i].pop("until", None)
        return True

    def go(self, life, i, u, dt):
        m = life.mem[i]
        if "until" not in m:
            if life.gave_up(i, u):
                return False
            if life.there(i):
                m["until"] = life.t + life.draw(u["pause_s"])
        if "until" in m and life.t >= m["until"]:
            m["left"] -= 1
            return m["left"] > 0 and self.next(life, i, u)
        return True


class Peck(Habit):
    """A bout at a surface: to a place a little off it, from the side it comes from; its nose to the spot; some bites, each a little further along."""
    numbers = {**GOING, "at": "stones", "hop": [.5, 3], "bout": [3, 8], "on_s": [.2, .5], "off_s": [.3, .9], "next": [.1, .5], "back": .15, "steep": .9, "into": .02,
               "reach": .04, "square": .75, "swing": 0.0, "ahead": 1.0, "level": 1.0, "close": .5, "try_s": 3.0, "misses": 2}

    def begin(self, life, i, u):
        k = life.choose(i, u["at"], u, off=(life.pivot[i] + .35) * life.L[i], seen=True)
        if k < 0:
            return False
        life.mem[i].update(k=k, left=int(life.rng.integers(u["bout"][0], u["bout"][1] + 1)), stage="to", misses=0)
        life.go_to(i, life.places[u["at"]].at[k] + self.side(life, i, u, k) * (life.pivot[i] + .35) * life.L[i], u["pace"])
        return True

    def spot(self, life, i, u):
        P = life.places[u["at"]]
        k = life.mem[i]["k"]
        return P.at[k], P.out[k]

    def side(self, life, i, u, k):
        """The way from spot k to where the animal comes from; but no flatter to the surface than `square` (or its brow or its belly is there before its
        mouth), and no steeper than its nose can point."""
        at, out = life.places[u["at"]].at[k], life.places[u["at"]].out[k]
        m = life.X[i] - at
        m /= max(np.linalg.norm(m), 1e-6)
        c = float(m @ out)
        if c < u["square"]:
            side = m - c * out
            side = side if np.linalg.norm(side) > 1e-3 else np.cross(out, [out[1], out[2], out[0]])
            m = u["square"] * out + math.sqrt(1 - u["square"] ** 2) * side / max(np.linalg.norm(side), 1e-6)
        most = math.sin(u["steep"])
        if m[1] > most:
            h = m[[0, 2]] if np.hypot(m[0], m[2]) > .05 else -life.fwd[i][[0, 2]]
            h = h / max(np.hypot(*h), 1e-6) * math.cos(u["steep"])
            m = np.array([h[0], most, h[1]])
        return m

    def aim(self, life, i, u, off, dt):
        """Its nose at the spot, its snout `off` metres short of it. A body leans and creeps only as hard as it is asked to: one that feels its mouth
        still short of the spot, or its nose not yet down, tries harder (`lean`, `press`)."""
        m, L, now = life.mem[i], life.L[i], life.fwd[i]
        at, _ = self.spot(life, i, u)
        to = -self.side(life, i, u, m["k"])
        yaw = math.atan2(to[0], -to[2]) if math.hypot(to[0], to[2]) > .06 else life.yaw(i)
        pitch, has = math.asin(min(max(to[1], -1.0), 1.0)), math.asin(min(max(now[1], -1.0), 1.0))
        m["lean"] = min(max(m.get("lean", 0.0) + 2.0 * (pitch - has) * dt, -.8), .8)
        m["press"] = min(max(m.get("press", 0.0) + 1.0 * float((at - to * off - life.snout(i)) @ now) * dt, 0.0), .35 * L) if m["stage"] == "tip" else 0.0
        life.face[i], life.pitch[i] = yaw, min(max(pitch + m["lean"], -1.3), 1.3)
        line = to + now                                                     # half on the line it has, half on the one it would have
        life.spot[i] = at - line / max(np.linalg.norm(line), 1e-6) * (life.pivot[i] * L + off - m["press"])
        life.slack[i] = .04 * L

    def go(self, life, i, u, dt):
        m, L, t = life.mem[i], life.L[i], life.t
        at, _ = self.spot(life, i, u)
        if m["stage"] == "to":
            if life.there(i):
                m.update(stage="tip", until=t + u["try_s"])
            elif life.gave_up(i, u):
                return False
            else:
                return True
        life.avoid[i], life.work[i] = 0.0, .4
        life.go[i] = u["close"] * life.pace[i]
        if m["stage"] == "tip":                                             # closing on it from wherever it is
            self.aim(life, i, u, -u["into"] * L, dt)
            far = float(np.linalg.norm(at - life.snout(i)))
            if far < m.get("best", 9.0) - .02 * L:                          # it is getting there: it goes on trying
                m.update(best=far, until=max(m["until"], t + .5 * u["try_s"]))
            if far < .3 * L and life.room_at(i, life.snout(i)[None])[0] < u["reach"] * L + life.lips[i]:        # where its mouth lands is where it pecks
                m.update(stage="on", until=t + life.draw(u["on_s"]), press=0.0, mouth=life.snout(i), lay=life.yaw(i), sway=0.0)
                life.face[i], life.spot[i] = life.yaw(i), life.X[i] + life.fwd[i] * u["into"] * L      # it bites as it lies
                life.note("peck", i)
            elif t > m["until"]:                                            # it could not get its mouth there: another spot, or it leaves it
                m["misses"] += 1
                return m["misses"] < u["misses"] and self.along(life, i, u, m)
        elif m["stage"] == "on":
            life.work[i] = 1.0
            if u["swing"] and t > m.get("sway", 0.0):                       # its mouth holds the spot, the rest of it swings round that
                m["sway"] = t + life.rng.uniform(.5, 1.2)
                yaw = m["lay"] + life.rng.uniform(-1, 1) * u["swing"]
                life.face[i] = yaw
                life.spot[i] = m["mouth"] - nose(yaw, math.asin(min(max(life.fwd[i, 1], -1.0), 1.0))) * (life.pivot[i] - max(u["into"], 0.0)) * L
            if t > m["until"]:
                m["left"] -= 1
                if m["left"] <= 0:
                    return False
                m.update(stage="off", until=t + life.draw(u["off_s"]))
        elif m["stage"] == "off":
            self.aim(life, i, u, u["back"] * L, dt)
            if t > m["until"]:
                return self.along(life, i, u, m)
        return True

    def along(self, life, i, u, m):
        k = -1
        for wide in (1, 1.6):                                               # near by, and on a face that lies as this one does: it need not let go and turn round for it
            if k < 0:
                k = life.choose(i, u["at"], {**u, "hop": [u["next"][0], wide * u["next"][1]], "near": 2.0, "like": 4.0, "ahead": 0, "level": 0}, off=(life.pivot[i] + .2) * life.L[i], frm=self.spot(life, i, u)[0], seen=True,
                                near_others=False, like=self.spot(life, i, u)[1])
        if k >= 0:
            m["k"] = k
            m.pop("best", None)
        elif m["misses"]:
            return False
        m.update(stage="tip", until=life.t + u["try_s"])
        return True

    def stop(self, life, i, u):
        life.work[i] = 0.0


class LookAbout(Habit):
    """It turns where it hangs, and looks another way."""
    numbers = {"turn": 1.2, "for_s": [1, 3]}

    def begin(self, life, i, u):
        if not life.there(i):
            return False
        life.stay_here(i, life.pitch[i])
        life.face[i] = wrap(life.yaw(i) + life.rng.choice([-1, 1]) * life.rng.uniform(.3, 1) * u["turn"])
        life.mem[i]["until"] = life.t + life.draw(u["for_s"])
        return True

    def go(self, life, i, u, dt):
        return life.t < life.mem[i]["until"]


class SeeOff(Habit):
    """At a junior that stays too near. `dash`: a short burst at it. `show`: broadside to it with its fins spread, then slowly at it."""
    ready, again = True, (.2, .5)
    numbers = {"within": 1.5, "patience_s": .5, "manner": "dash", "for_s": [.5, 1.1], "show_s": [2, 4], "whom": None, "behind": -.3}

    def rival(self, life, i, u) -> int:
        """Whom it goes at now, or -1. A kind that guards something puts its own in here."""
        j = int(life.junior[i])
        if j < 0 or life.close_s[i] < u["patience_s"] or life.name[j] not in (u["whom"] or [life.name[i]]):
            return -1
        to = life.X[j] - life.X[i]
        far = float(np.linalg.norm(to))
        return -1 if far > u["within"] * life.L[i] or to @ life.fwd[i] < u["behind"] * far else j

    def begin(self, life, i, u):
        j = self.rival(life, i, u)
        if j < 0 or life.t < life.left_alone[j]:
            return False
        life.mem[i].update(j=j, side=life.rng.choice([-1.0, 1.0]))
        if u["manner"] == "show":
            life.stay_here(i)
            life.show[i] = 1.0
            life.mem[i].update(stage="show", until=life.t + life.draw(u["show_s"]))
            life.note("shows", i, loud=True)
        else:
            self.dash(life, i, u)
        return True

    def dash(self, life, i, u):
        m = life.mem[i]
        m.update(stage="dash", until=life.t + 1.2, off=False)               # its burst counts from when it faces the other: first it turns
        life.after[i], life.hang[i] = m["j"], False
        life.startle(m["j"], life.X[i].copy(), .9, by=i)
        life.left_alone[m["j"]] = life.t + 4.0                              # it has made its point: nobody goes at that one again at once
        life.note("sees off", i, loud=True)

    def go(self, life, i, u, dt):
        m = life.mem[i]
        j = m["j"]
        to = life.X[j] - life.X[i]
        far = max(float(np.linalg.norm(to)), 1e-6)
        if m["stage"] == "show":
            life.face[i] = wrap(math.atan2(to[0], -to[2]) + m["side"] * math.pi / 2)
            if far > 2.2 * u["within"] * life.L[i]:                         # it has gone by itself
                return False
            if life.t > m["until"]:
                life.show[i] = .5
                m.update(stage="press", until=life.t + 4.0)
                life.press_on(j, i)
            return True
        if m["stage"] == "press":
            life.face[i], life.after[i], life.go[i] = NONE, j, .8 * life.pace[i]
            life.spot[i] = life.X[j] - to / far * .5 * life.L[i]
            if life.t > m["until"] and far < u["within"] * life.L[i]:       # it will not go: then in earnest
                life.show[i] = 0.0
                self.dash(life, i, u)
            return life.t < m["until"] and far < 1.5 * u["within"] * life.L[i]
        life.go[i], life.face[i] = life.fastest[i], NONE
        life.spot[i] = life.X[j] + to / far * .2 * life.L[i]
        if not m["off"] and to @ life.fwd[i] > .75 * far:
            m.update(off=True, until=life.t + life.draw(u["for_s"]))
        return life.t < m["until"] and far < 2.5 * u["within"] * life.L[i]

    def stop(self, life, i, u):
        life.show[i] = 0.0


class Yields(Habit):
    """A better has stayed too near for too long: it goes elsewhere, quietly, away from it."""
    ready, again = True, (.3, .8)
    numbers = {**GOING, "after_s": 2.5, "hop": [.8, 2.0], "at": "open", "for_s": [1, 3], "away": 2.0}

    def begin(self, life, i, u):
        j = int(life.senior[i])
        if j < 0 or life.crowd_s[i] < u["after_s"]:
            return False
        k = life.choose(i, u["at"], u, away=life.X[j], off=.8 * life.L[i])
        if k < 0:
            return False
        life.go_to(i, life.stand(i, u["at"], k, .8 * life.L[i]), u["pace"])
        life.crowd_s[i] = 0.0
        life.note("gives way", i)
        return True

    def go(self, life, i, u, dt):
        m = life.mem[i]
        if "until" not in m:
            if life.there(i) or life.gave_up(i, u):
                life.stay_here(i)
                m["until"] = life.t + life.draw(u["for_s"])
            return True
        return life.t < m["until"]


class Flee(Habit):
    """Away from what frightened it, to clear water, as fast as it can, and a little aside from the line it comes on (one that flees along that line
    ends beside whoever chased it); and a moment until it has got over it."""
    numbers = {"hop": [1.5, 3.5], "for_s": [.6, 1.5], "at": "open", "near": .3, "ahead": .3, "level": .6, "group": 0.0, "away": 2.5, "across": 2.0, "off": .8}

    def begin(self, life, i, u):
        k = life.choose(i, u["at"], u, away=life.cause[i], off=u["off"] * life.L[i])
        if k >= 0:
            life.go_to(i, life.stand(i, u["at"], k, u["off"] * life.L[i]), 1.0)
            life.go[i] = life.fastest[i]
        life.mem[i]["until"] = life.t + life.draw(u["for_s"])
        life.note("flees", i, loud=True)
        return True

    def go(self, life, i, u, dt):
        if life.alarm[i] < .3:
            life.go[i] = min(life.go[i], life.pace[i])
        return life.t < life.mem[i]["until"] or life.alarm[i] > .3 and life.t < life.mem[i]["until"] + 2.0


class Breathe(Habit):
    """Up to the surface where it is, a breath, and on with its life. One that cannot stop climbs to it."""
    numbers = {**GOING, "for_s": [1, 3], "under_m": .02, "pace": 1.2, "climb": .6, "most_s": 40.0}

    def begin(self, life, i, u):
        top = life.box[life.room[i], 3] - u["under_m"] - life.high[i]
        if life.hovers[i]:
            up = top - life.X[i, 1]
            p = life.X[i] + life.fwd[i] * [1, 0, 1] * min(up, 2 * life.L[i])
            p[1] = top
            P = Places(np.concatenate([p[None], p + life.rng.normal(0, 1.5, (12, 3)) * [1, 0, 1] * life.L[i]]), room=life.room[i])
            k = life.choose(i, P, {**u, "hop": [0, 1e9]}, banded=False, near_others=False)
            if k < 0:
                return False
            life.go_to(i, P.at[k], u["pace"])
        life.mem[i]["top"] = top
        life.note("goes up", i)
        return True

    def go(self, life, i, u, dt):
        m = life.mem[i]
        up = life.there(i) if life.hovers[i] else life.X[i, 1] > m["top"] - .1 * life.L[i]
        if not life.hovers[i]:
            life.turn[i], life.speed[i], life.climb[i] = 0.0, u["pace"] * life.pace[i], 0.0 if up else u["climb"]
        if "until" not in m:
            if up:
                m["until"] = life.t + life.draw(u["for_s"])
                life.note("breathes", i, loud=True)
            return up or not life.gave_up(i, u)
        return life.t < m["until"]

    def stop(self, life, i, u):
        if "until" in life.mem[i]:
            life.note("goes down", i)


class Rest(Habit):
    """Lies up somewhere: by a stone, in a hole, on the bed; until it wakes, or for a time. Now and then it shifts."""
    numbers = {**GOING, "at": "stones", "hop": [0, 12], "for_s": None, "on": False, "off": .5, "tilt": [0, 0], "pace": .7, "shift_s": 600.0, "near": .3}

    def begin(self, life, i, u):
        off = life.high[i] if u["on"] else u["off"] * life.L[i]
        k = life.choose(i, u["at"], u, off=off, banded=False)
        if k < 0:
            return False
        life.mem[i].update(shift=life.rng.exponential(u["shift_s"]), p=life.stand(i, u["at"], k, off))
        life.go_to(i, life.mem[i]["p"], u["pace"])
        return True

    def go(self, life, i, u, dt):
        m = life.mem[i]
        if "until" not in m:
            if life.there(i) or life.gave_up(i, u):
                life.stay_here(i, life.draw(u["tilt"]))
                if u["on"] and life.there(i):
                    life.spot[i], life.avoid[i], life.still[i], life.folded[i], life.slack[i] = m["p"], 0.0, True, True, .3 * life.L[i]
                m["until"] = life.t + life.draw(u["for_s"]) if u["for_s"] else math.inf
                m["shift"] += life.t
                life.note("rests", i)
            return True
        return life.t < min(m["until"], m["shift"]) and (u["for_s"] is not None or life.asleep[i])


class Cruise(Habit):
    """For one that cannot stop: easy curves at its own depth, both wandering slowly. What it asks goes through Ahead before it reaches the body."""
    numbers = {"tau_s": 12.0, "sway": .2, "pace": 1.0, "for_s": [6, 14], "steep": .3}

    def begin(self, life, i, u):
        life.mem[i].update(until=life.t + life.draw(u["for_s"]), level=life.rng.uniform(*life.band[i]))
        return True

    def go(self, life, i, u, dt):
        d = life.drift[i]
        d += -d * dt / u["tau_s"] + math.sqrt(2 * dt / u["tau_s"]) * life.rng.standard_normal(2)
        life.turn[i], life.speed[i] = u["sway"] * d[0], u["pace"] * life.pace[i] * (1 + .15 * float(np.clip(d[1], -2, 2)))
        life.climb[i] = float(np.clip((life.mem[i]["level"] - life.X[i, 1]) / (4 * life.L[i]), -1, 1)) * u["steep"]
        return life.t < life.mem[i]["until"]


HABITS = {"hang": Hang(), "roam": Roam(), "peck": Peck(), "look_about": LookAbout(), "see_off": SeeOff(), "yields": Yields(), "flee": Flee(), "breathe": Breathe(),
          "rest": Rest(), "cruise": Cruise()}

CLOCK, NEED, ASLEEP, IDLE, READY = range(5)


class Urge:
    """One row of a kind's `urges`, read once."""

    def __init__(self, kind: str, name: str, u: dict, habits: dict):
        do = u.get("do", name)
        self.name = name
        self.habit = habits.get(f"{kind}.{do}") or habits.get(do)
        if self.habit is None:
            raise ValueError(f"{kind}: the urge {name!r} calls the habit {do!r}, and there is none of that name")
        need = u.get("need")
        self.time = CLOCK if "gap_s" in u or "mean_s" in u else NEED if need else ASLEEP if u.get("asleep") else READY if self.habit.ready else IDLE
        if "gap_s" in u and "mean_s" in u or need and ("gap_s" in u or "mean_s" in u):
            raise ValueError(f"{kind}.{name}: one time only: gap_s, mean_s or need")
        self.gap, self.mean, self.rise = u.get("gap_s"), u.get("mean_s"), float(need["rise_s"]) if need else 0.0
        self.at = need["at"] if need else 1.0
        self.full = 1.2 * float(np.max(self.at))                             # a need grows no further than this: it must always be able to ripen
        self.first, self.weight, self.always = float(u.get("first", 0)), float(u.get("weight", 1.0)), bool(u.get("always"))
        self.again = tuple(u.get("again_s", self.habit.again))
        self.u = {**self.habit.numbers, **u}


class Seen:
    """One animal of a Life by the names that looking ahead (bigtank_ahead.Ahead, for animals that cannot stop) reads of everybody."""
    bank, w, lag = 0.0, 0.0, .4

    def __init__(self, life, i):
        self.life, self.i = life, i
        self.half = np.array([life.wide[i], life.high[i], .5 * life.L[i]])

    pos = property(lambda s: s.life.X[s.i] - s.life.fwd[s.i] * (.5 - s.life.pivot[s.i]) * s.life.L[s.i])
    yaw = property(lambda s: s.life.yaw(s.i))
    pitch = property(lambda s: math.asin(min(max(s.life.fwd[s.i, 1], -1.0), 1.0)))
    speed = property(lambda s: float(s.life.vel[s.i] @ s.life.fwd[s.i]))
    rank = property(lambda s: float(s.life.rank[s.i]))
    steering = property(lambda s: (0.0, s.pitch))


# ---------------------------------------------------------------------------------------------------------------------- the engine

class Life:
    def __init__(self, rows: list[dict], lengths, solids, seed: int = 0, tank=None, places: dict | None = None, habits: dict | None = None, night: float = 0.0):
        self.rows, self.S, self.rng = rows, solids, np.random.default_rng([seed, 71])
        L = self.L = np.asarray(lengths, float).copy()
        n = self.n = len(L)
        self.kind = np.concatenate([np.full(r["count"], k, np.int64) for k, r in enumerate(rows)])
        if len(self.kind) != n:
            raise ValueError(f"the rows count {len(self.kind)} animals, the lengths {n}")
        self.names = [r["name"] for r in rows]
        self.name = [self.names[k] for k in self.kind]
        self.who = [np.flatnonzero(self.kind == k) for k in range(len(rows))]
        self.room = self.tank = np.asarray(np.zeros(n) if tank is None else np.broadcast_to(tank, n), np.int64).copy()
        self.box = np.stack([_box(solids, r) for r in range(len(solids.box))])
        keeps = lambda name, other: np.concatenate([np.full(r["count"], float(r.get("keeps", {}).get(name, other))) for r in rows])      # noqa: E731
        shape = [np.max(np.asarray(r.get("body", {}).get("outline", [[0, .15, .15, .3, 0]]), float), 0) for r in rows]      # station, over, under, width, soft
        girth = [np.broadcast_to(r.get("keeps", {}).get("girth", (g[3] / 2, max(g[1], g[2]))), 2) for r, g in zip(rows, shape)]
        self.wide, self.high = (np.array([girth[k][q] for k in self.kind], float) * L for q in (0, 1))
        self.pace, self.fastest = keeps("pace_bl", 1.0) * L, keeps("hurry_bl", 3.0) * L
        self.apart, self.clear, self.ease, self.ahead_s = keeps("apart", .4) * L, keeps("clear", .15) * L, keeps("slack", .25) * L, keeps("look_s", 1.0)
        self.lips = np.array([max(np.asarray(rows[k].get("body", {}).get("outline", [[0, .01, .01, 0, 0]]), float)[0, 1:3]) for k in self.kind]) * L      # how thick its mouth is
        # where along it, from the snout, the point is that its body calls its place (fins.py, swim.py: the row's body.pivot)
        self.pivot = np.array([rows[k].get("keeps", {}).get("pivot", rows[k].get("body", {}).get("pivot", .3)) for k in self.kind], float)
        self.slope = keeps("slope", .7)                                      # how steep a way it takes nose first (rise over run); steeper ones it rows, as it lies
        self.easy = np.array([rows[k].get("keeps", {}).get("close_bl", .75 * rows[k].get("body", {}).get("does", {}).get("pace", 1.0)) for k in self.kind]) * L      # slow enough for its side fins alone
        self.hovers = np.array([rows[k].get("keeps", {}).get("moves", "hover") != "cruise" for k in self.kind], bool)
        self.band = np.zeros((n, 2))
        for i in range(n):
            lo, hi = rows[self.kind[i]].get("keeps", {}).get("band", (0, 1))
            y0, y1 = self.box[self.room[i], 2:4]
            self.band[i] = y0 + lo * (y1 - y0), y0 + hi * (y1 - y0)
        # rank: the kind's, or each one's own; of equals the longer is above
        self.rank = np.concatenate([np.broadcast_to(np.asarray(r.get("rank", 0), float), r["count"]) for r in rows]) + .5 * L / (L + 1)
        self.flee = np.zeros((len(rows), len(rows)))
        for k, r in enumerate(rows):
            for name, metres in r.get("fears", {}).items():
                if name in self.names:                                       # a fear of a kind that is not in this tank costs nothing
                    self.flee[k, self.names.index(name)] = metres
        # ---- what a habit writes
        self.spot, self.go, self.slack = np.zeros((n, 3)), self.pace.copy(), self.ease.copy()
        self.face, self.pitch, self.avoid, self.after = np.full(n, NONE), np.zeros(n), np.ones(n), np.full(n, -1, np.int64)
        self.show, self.work, self.still, self.folded = np.zeros(n), np.zeros(n), np.zeros(n, bool), np.zeros(n, bool)
        self.turn, self.climb, self.speed = np.zeros(n), np.zeros(n), self.pace.copy()
        # ---- what the look round gives
        self.want, self.head, self.tip, self.flags = np.zeros((n, 3)), np.zeros(n), np.zeros(n), np.zeros((n, 2), bool)
        self.hang, self.stay = self.flags[:, C.HANG], self.flags[:, C.STAY]
        self.alarm, self.scarer, self.gap, self.near = np.zeros(n), np.full(n, -1, np.int64), np.full(n, 9.0), np.full(n, -1, np.int64)
        self.crowd_s, self.senior, self.close_s, self.junior = np.zeros(n), np.full(n, -1, np.int64), np.zeros(n), np.full(n, -1, np.int64)
        self.blocked, self.side = np.zeros(n), np.zeros(n)
        self._still_water, self._lift = np.zeros((n, 3)), None
        # ---- its mind
        table = {**HABITS, **(habits or {})}
        table = {k: h() if isinstance(h, type) else h for k, h in table.items()}
        self.urges = [[Urge(r["name"], name, u, table) for name, u in r["urges"].items() if name != "flee"] for r in rows]
        self.fright = [Urge(r["name"], "flee", r["urges"].get("flee", {}), table) for r in rows]
        self.temper = np.ones(n)
        most = max(max(len(u) for u in self.urges), 1)
        self.taste, self.level, self.ripe, self.later = np.ones((n, most)), np.zeros((n, most)), np.ones((n, most)), np.zeros((n, most))
        for k, r in enumerate(rows):
            t, m = r.get("temper", {}), len(self.who[k])
            spread, by_rank = float(t.get("spread", .25)), float(t.get("rank", 0.0))
            place = np.argsort(np.argsort(self.rank[self.who[k]])) / max(m - 1, 1) - .5
            self.temper[self.who[k]] = np.exp(.6 * spread * self.rng.standard_normal(m) + by_rank * place)
            self.taste[self.who[k]] = np.exp(.8 * spread * self.rng.standard_normal((m, most)))
        self.does = [None] * n                                               # the Urge each is at
        self.mem: list[dict] = [{} for _ in range(n)]
        self.asked: list[str | None] = [None] * n
        self.cause, self.left, self.left_alone = np.zeros((n, 3)), np.zeros(n), np.zeros(n)
        self.drift = self.rng.standard_normal((n, 2))
        self._frights: list[tuple] = []                                      # (when, whom, where from, how much, by whom)
        for i in range(n):
            for q, u in enumerate(self.urges[self.kind[i]]):
                self._again(i, q, u)
                self.level[i, q] *= self.rng.uniform()                       # each begins somewhere in the middle of its day
        # ---- the night
        at = [r.get("night", {}).get("at", (.4, .8)) for r in rows]
        self.bed_at = np.array([self.rng.uniform(*at[k]) for k in self.kind])
        self.asleep, self.dark = np.zeros(n, bool), np.zeros(n)
        self.by_night = [[float(r.get("night", {}).get(u.name, 1.0)) for u in self.urges[k]] for k, r in enumerate(rows)]
        self.set_night(night)
        # ---- places
        self.places = {**{f"open{r}": open_water(solids, r, seed=seed) for r in range(len(solids.box))}, **(places or {})}
        self.places.setdefault("open", _joined([self.places.pop(f"open{r}") for r in range(len(solids.box))]))
        self.ground = [None] * n
        self._deal_ground()
        # ---- the count
        self.t, self.tick = 0.0, 0
        self.next = self.rng.uniform(0, 1 / SLOW, n)
        self.last = np.zeros(n)
        self.counts: Counter = Counter()
        self.history: list[tuple] = []
        self._news: list[tuple] = []
        self._spent: Counter = Counter()
        self.X = self.fwd = self.vel = np.zeros((n, 3))

    # ------------------------------------------------------------------------------------------------ where each begins

    def __setstate__(self, d):
        """Brought back from a pickle (aquarium/tools/kept.py): `hang` and `stay` are views of `flags` again. Pickle gives a view back as a copy, and then
        the look round writes the flags and a habit reads stale ones: a kept world went on differently after two ticks (terrarium, 60 s of seed 3, 25 Dec)."""
        self.__dict__.update(d)
        self.hang, self.stay = self.flags[:, C.HANG], self.flags[:, C.STAY]

    def _deal_ground(self):
        """Each animal of a kind that holds ground gets its own round a place: of the places there are, one far from the grounds already dealt."""
        for k, r in enumerate(self.rows):
            g = r.get("ground")
            if not g:
                continue
            P = self.places[g["at"]]
            for room in np.unique(self.room[self.who[k]]):
                at = P.at[P.room == room]
                taken = []
                for i in self.who[k][self.room[self.who[k]] == room][::1]:
                    if not taken:
                        c = at[self.rng.integers(len(at))]
                    else:
                        far = np.min([np.linalg.norm((at - q) * [1, .5, 1], axis=1) for q in taken], 0)
                        c = at[self.rng.choice(np.flatnonzero(far >= .6 * far.max()))]
                    taken.append(c)
                    self.ground[i] = (c.copy(), float(g["radius_m"]))

    def deal(self) -> tuple[np.ndarray, np.ndarray]:
        """A free place and a heading for each to begin at: on its own ground, at its own height, clear of the others."""
        X, yaw = np.zeros((self.n, 3)), self.rng.uniform(-math.pi, math.pi, self.n)
        P = self.places["open"]
        gap = SO.nearest_many(P.at, P.room, self.S)[0]
        for i in range(self.n):
            ok = (P.room == self.room[i]) & (gap > .6 * self.L[i])
            ok = ok if ok.any() else (P.room == self.room[i]) & (gap > max(self.wide[i], self.high[i]))
            ok = ok if ok.any() else P.room == self.room[i]
            bad = np.maximum(self.band[i, 0] - P.at[:, 1], 0) + np.maximum(P.at[:, 1] - self.band[i, 1], 0)
            if self.ground[i]:
                bad = bad + np.maximum(np.linalg.norm(P.at - self.ground[i][0], axis=1) - self.ground[i][1], 0)
            same = np.flatnonzero(self.room[:i] == self.room[i])
            if len(same):
                d = np.linalg.norm(P.at[:, None] - X[same][None], axis=2)
                bad = bad + 3 * np.maximum(.6 * (self.L[i] + self.L[same])[None] - d, 0).sum(1)
            bad = np.where(ok, bad + self.rng.uniform(0, .05, len(bad)), np.inf)
            X[i] = P.at[int(np.argmin(bad))]
        return X, yaw

    def begin(self, X, yaw=None) -> None:
        self.X = np.asarray(X, float)
        self.spot[:] = self.X
        if yaw is not None:
            self.head[:] = yaw
            self.fwd = np.stack([nose(a) for a in self.head])
        self.hang[:] = True

    # ------------------------------------------------------------------------------------------------ a tick

    def step(self, dt, X, fwd, vel, flow=None, ride=None) -> None:
        """flow (n, 3): the water each is in, that carries things away for good: it swims against it. A swell that brings them back is not flow;
        ride (n, 3): how far such a swell has carried the water it is in, and its place with it."""
        self.t += dt
        self.tick += 1
        self.X, self.fwd, self.vel = X, fwd, vel
        while self._frights and self._frights[0][0] <= self.t:
            _, j, where, how, by = self._frights.pop(0)
            self.alarm[j], self.cause[j], self.scarer[j] = max(self.alarm[j], how), where, by
            self.next[j] = min(self.next[j], self.t)
        for i in np.flatnonzero(self.next <= self.t):
            self._think(int(i), self.t - self.last[i])
            self.last[i], self.next[i] = self.t, self.t + 1 / SLOW
        of = max(int(round(1 / (dt * LOOKS))), 1)
        C.look(of * dt, self.tick % of, of, X, fwd, vel, self._still_water if flow is None else flow, self.L, self.pivot, self.wide, self.high, self.rank, self.kind, self.room, self.hovers,
               self.spot if ride is None else self.spot + ride, self.go, self.slack, self.avoid, self.after, self.clear, self.apart, self.ahead_s, self.pace, self.fastest, self.easy, self.slope,
               self.flee, self.pitch, self.face, self.S, self.want, self.head, self.tip, self.flags, self.alarm, self.scarer, self.gap, self.near, self.crowd_s, self.senior,
               self.close_s, self.junior, self.blocked, self.side)

    def give(self, b) -> None:
        """All it wants, written into a `fins.Bodies` whose fish are its own, in the same order. Call it after `step`.
        fins.py rows as if its fish lay level: with its nose far down, one that wants to sink would go as far aside as down. Until fins.py turns a wanted
        velocity to the body as it lies (and says so: `b.tilts = True`), that is done here."""
        b.want[:], b.face[:], b.tip[:], b.urgent[:], b.stay[:], b.still[:], b.folded[:], b.spread[:] = (
            self.want, self.head, self.tip, np.maximum(self.alarm, np.where(self.go > .8 * self.fastest, .8, 0.0)), self.stay, self.still, self.folded, self.show)
        if not getattr(b, "tilts", False):
            k = np.flatnonzero(self.stay & (np.abs(self.fwd[:, 1]) > .15))
            f, w, v = self.fwd[k], self.want[k], self.vel[k]
            level = np.maximum(np.hypot(f[:, 0], f[:, 2]), .05)
            hx, hz = f[:, 0] / level, f[:, 2] / level
            on, aside = (w * f).sum(1), w[:, 2] * hx - w[:, 0] * hz
            b.want[k, 0], b.want[k, 2] = hx * on - hz * aside, hz * on + hx * aside
            b.want[k, 1] = v[:, 1] + ((w - v) * np.stack([-hx * f[:, 1], level, -hz * f[:, 1]], 1)).sum(1)

    def _again(self, i, q, u):
        """Its clock or its need begins anew."""
        self.level[i, q] = 0.0
        if u.time == CLOCK:
            self.level[i, q] = self.rng.uniform(*u.gap) if u.gap else self.rng.exponential(u.mean)
        elif u.time == NEED:
            self.level[i, q], self.ripe[i, q] = 0.0, self.draw(u.at)

    def _think(self, i, dt):
        k = self.kind[i]
        urges, does = self.urges[k], self.does[i]
        self._spent[(k, does.name if does else "")] += dt
        self._sleepy(i)
        # ---- its clocks and needs run on
        idle = does is None or does.time == IDLE
        level, night, dark = self.level[i], self.by_night[k], self.dark[i]
        rate = dt * self.temper[i]
        for q, u in enumerate(urges):
            if u.time == NEED:
                level[q] = min(level[q] + rate * self.taste[i, q] * (1 + (night[q] - 1) * dark) / u.rise, u.full)
            elif u.time == CLOCK and (idle or u.always) and u is not does:
                level[q] -= rate * self.taste[i, q] * (1 + (night[q] - 1) * dark)
        # ---- a fright comes before everything
        if self.alarm[i] > FRIGHT and (does is None or does.name != "flee"):
            if self.scarer[i] >= 0:
                self.cause[i] = self.X[self.scarer[i]]
            self._take(i, None, self.fright[k])
            return
        # ---- still at what it was doing, unless something more urgent has come up
        held = does is not None and does.name != "flee"
        if does is not None:
            if held and self._pick(i, urges, above=does.first):
                return
            if self.does[i].habit.go(self, i, does.u, dt):
                return
            self._end(i)
        if self._pick(i, urges, above=-math.inf):
            return
        # ---- nothing is ripe: one of the idle things
        rest = [(q, u) for q, u in enumerate(urges) if u.time == IDLE and u.weight > 0]
        w = np.array([u.weight * self.taste[i, q] * (1 + (night[q] - 1) * dark) for q, u in rest])
        while len(rest) and w.sum() > 0:
            m = int(self.rng.choice(len(rest), p=w / w.sum()))
            if self._take(i, *rest[m]):
                return
            w[m] = 0.0
        self.stay_here(i)

    def _ripe(self, i, q, u) -> bool:
        if self.t < self.later[i, q]:
            return False
        if self.asked[i] == u.name:
            return True
        if u.time == CLOCK:
            return self.level[i, q] <= 0
        if u.time == NEED:
            return self.level[i, q] >= self.ripe[i, q]
        if u.time == READY:
            return self.rng.uniform() < 1 + (self.by_night[self.kind[i]][q] - 1) * self.dark[i]
        return u.time == ASLEEP and bool(self.asleep[i])

    def _pick(self, i, urges, above) -> bool:
        """Take up the first of the ripe urges that is more urgent than `above` and turns out to be possible."""
        does = self.does[i]
        ripe = [(q, u) for q, u in enumerate(urges) if u.first > above and u is not does and u.weight > 0 and self._ripe(i, q, u)]
        if len(ripe) > 1:                                                    # the most urgent first; of equals, by weight and chance
            dice = self.rng.exponential(1, len(ripe))
            ripe = [ripe[m] for m in sorted(range(len(ripe)), key=lambda m: (-ripe[m][1].first, dice[m] / ripe[m][1].weight))]
        for q, u in ripe:
            if self._take(i, q, u):
                return True
            self.later[i, q] = self.t + self.rng.uniform(*u.again)
        return False

    def _wants(self, i):
        return (self.spot[i].copy(), self.go[i], self.slack[i], self.face[i], self.pitch[i], self.avoid[i], self.after[i], self.show[i], self.work[i], self.still[i], self.folded[i],
                self.turn[i], self.climb[i], self.speed[i], self.hang[i], self.left[i])

    def _put(self, i, w):
        (self.spot[i], self.go[i], self.slack[i], self.face[i], self.pitch[i], self.avoid[i], self.after[i], self.show[i], self.work[i], self.still[i], self.folded[i],
         self.turn[i], self.climb[i], self.speed[i], self.hang[i], self.left[i]) = w

    def _take(self, i, q, u) -> bool:
        """Begin a habit, if it is possible; what it was doing is then broken off. If not, nothing has changed."""
        was, mem, does = self._wants(i), self.mem[i], self.does[i]
        self.mem[i] = {}
        self.face[i], self.pitch[i], self.avoid[i], self.after[i], self.still[i], self.folded[i] = NONE, 0.0, 1.0, -1, False, False
        self.show[i] = self.work[i] = 0.0
        self.go[i], self.slack[i] = self.pace[i], self.ease[i]
        if not u.habit.begin(self, i, u.u):
            self._put(i, was)
            self.mem[i] = mem
            return False
        if does is not None:                                                 # broken off: it comes back to it later
            new, self.mem[i] = self.mem[i], mem
            does.habit.stop(self, i, does.u)
            self.mem[i] = new
            for p, o in enumerate(self.urges[self.kind[i]]):
                if o is does:
                    self.later[i, p] = self.t + self.rng.uniform(*does.again)
        self.does[i] = u
        if self.asked[i] == u.name:
            self.asked[i] = None
        self.counts[(self.name[i], u.name)] += 1
        return True

    def _end(self, i):
        u = self.does[i]
        u.habit.stop(self, i, u.u)
        for q, o in enumerate(self.urges[self.kind[i]]):
            if o is u:
                self._again(i, q, o)
        self.does[i], self.after[i], self.still[i], self.folded[i] = None, -1, False, False
        self.avoid[i], self.work[i], self.show[i] = 1.0, 0.0, 0.0
        self.go[i] = self.pace[i]

    def _sleepy(self, i):
        self.asleep[i] = self.night > self.bed_at[i] - (.05 if self.asleep[i] else 0.0)
        self.dark[i] = min(max((self.night - self.bed_at[i]) / .3 + .5, 0.0), 1.0) if self.night > 0 else 0.0

    # ------------------------------------------------------------------------------------------------ what a habit may use

    def draw(self, r) -> float:
        return float(self.rng.uniform(*r)) if np.ndim(r) else float(r)

    def yaw(self, i) -> float:
        return math.atan2(self.fwd[i, 0], -self.fwd[i, 2])

    def snout(self, i) -> np.ndarray:
        return self.X[i] + self.fwd[i] * self.pivot[i] * self.L[i]

    def go_to(self, i, place, pace=1.0, slack=1.0) -> None:
        """It makes for a place, at `pace` times its easy pace; `slack` times its own looseness is near enough."""
        self.spot[i], self.go[i], self.slack[i] = place, pace * self.pace[i], slack * self.ease[i]
        self.hang[i], self.left[i], self.blocked[i] = False, self.t, 0.0

    def stay_here(self, i, tilt=0.0) -> None:
        """Its place is where it will come to rest just now."""
        p = self.X[i] + .3 * self.vel[i]
        self.spot[i] = p if self.room_at(i, p[None])[0] > .5 * self.high[i] else self.X[i]
        self.slack[i], self.face[i], self.pitch[i], self.hang[i], self.left[i], self.blocked[i] = self.ease[i], NONE, tilt, True, self.t, 0.0
        self.head[i] = self.yaw(i)

    def there(self, i) -> bool:
        return bool(self.hang[i])

    def gave_up(self, i, u) -> bool:
        return self.blocked[i] > u.get("patience_s", 3.0) or self.t - self.left[i] > u.get("most_s", 12.0)

    def room_at(self, i, P) -> np.ndarray:
        """Metres from each point of its tank to the nearest thing."""
        return _gap(P, self.room[i], self.S)[0]

    def way(self, i, place) -> bool:
        """Could it go straight there?"""
        return bool(C.clear_way(self.X[i], np.asarray(place, float).reshape(1, 3), .5 * (self.wide[i] + self.high[i]), self.room[i], self.S)[0])

    def stand(self, i, places, k, off) -> np.ndarray:
        """The place `off` metres out from place k (k itself, in open water)."""
        P = self.places[places] if isinstance(places, str) else places
        return P.at[k] + P.out[k] * off

    def choose(self, i, places, u, off=0.0, frm=None, away=None, seen=False, banded=True, near_others=True, like=None) -> int:
        """One of the places: within the urge's `hop`, on its own ground, at its own heights, not where another is or is going, with room for its body and
        a clear way there. Of those, by chance: nearer ones, ones ahead of its nose, level ones, ones by its own kind come first, as strongly as `u` says.
        off: metres it stands off the place; frm: the hop is counted from here; away: rather away from this point; seen: only faces that are turned to it;
        like: rather faces that lie this way."""
        P = self.places[places] if isinstance(places, str) else places
        L, X = self.L[i], self.X[i]
        at = P.at + P.out * off
        d = at - X
        far = np.sqrt((d * d).sum(1))
        hop = far if frm is None else np.sqrt(((P.at - frm) ** 2).sum(1))
        lo, hi = u.get("hop", (0, 1e9))
        ok = (P.room == self.room[i]) & (hop >= lo * L) & (hop <= hi * L)
        if banded:
            ok &= (at[:, 1] >= self.band[i, 0]) & (at[:, 1] <= self.band[i, 1])
        if self.ground[i] and frm is None and away is None:
            ok &= ((P.at - self.ground[i][0])[:, [0, 2]] ** 2).sum(1) < self.ground[i][1] ** 2
        if seen:
            ok &= ((X - P.at) * P.out).sum(1) > .25 * np.sqrt(((X - P.at) ** 2).sum(1))
        ok = np.flatnonzero(ok)
        if not len(ok):
            return -1
        d, far, at = d[ok], np.maximum(far[ok], 1e-6), at[ok]
        others = np.flatnonzero((self.room == self.room[i]) & self.hovers)
        others = others[others != i]
        if near_others and len(others):
            need = .5 * (L + self.L[others]) + self.apart[i]
            free = ((((at[:, None] - self.spot[others][None]) ** 2).sum(2)) > need ** 2).all(1) & (((at[:, None] - self.X[others][None]) ** 2).sum(2) > (.8 * need) ** 2).all(1)
            d, far, at, ok = d[free], far[free], at[free], ok[free]
            if not len(ok):
                return -1
        flat = np.maximum(np.hypot(d[:, 0], d[:, 2]), 1e-6)
        n = self.fwd[i]
        score = self.rng.gumbel(size=len(ok)) - u.get("near", 1.0) * hop[ok] / max(hi * L, 1e-6) * 2 - u.get("level", .8) * 2 * np.abs(d[:, 1]) / far
        score -= 4 * np.maximum(np.abs(d[:, 1]) - self.slope[i] * flat - .5 * L, 0) / far                  # a way steeper than it can point itself is slow
        score += u.get("ahead", .8) * (d[:, 0] * n[0] + d[:, 2] * n[2]) / flat / max(math.hypot(n[0], n[2]), 1e-6)
        if like is not None:
            score += u.get("like", 1.0) * (P.out[ok] @ like)
        if u.get("group"):
            kin = others[self.kind[others] == self.kind[i]]
            if len(kin):
                score -= u["group"] * np.linalg.norm(at - self.X[kin].mean(0), axis=1) / (3 * L)
        if away is not None:
            w = X - away
            c = (d @ w) / far / max(np.linalg.norm(w), 1e-6)
            score += u.get("away", 2.0) * c + u.get("across", 0.0) * np.sqrt(np.maximum(1 - c * c, 0))
        best = np.argsort(-score)[:10]
        thick = .5 * (self.wide[i] + self.high[i])
        clear = C.clear_way(X, np.ascontiguousarray(at[best]), thick, self.room[i], self.S)
        if off or not P.out.any():                                           # there must be room for it where it will hang
            clear &= self.room_at(i, at[best]) > max(self.wide[i], .8 * min(off, self.high[i]) if off else self.high[i])
        return int(ok[best[np.argmax(clear)]]) if clear.any() else -1

    # ------------------------------------------------------------------------------------------------ feelings of others, and events

    def startle(self, i, where, how=1.0, after_s=.12, by=-1) -> None:
        """Something at `where` frightens it (how: 0..1; over 0.5 it drops everything and flees), a moment later."""
        self._frights.append((self.t + after_s, int(i), np.asarray(where, float), float(how), int(by)))
        self._frights.sort(key=lambda f: f[0])

    def press_on(self, j, i) -> None:
        """Animal i is coming on at j: j feels crowded now, whatever its patience."""
        self.crowd_s[j], self.senior[j] = max(self.crowd_s[j], 60.0), i

    def event(self, name: str, where=None) -> bool:
        """`<kind>_<urge>`: that urge comes up in one animal of the kind. A name in the rows' `events`: it stirs every animal of those kinds, each
        after a moment of its own. Nobody is made to do anything: it is taken up when the animal can. False: there is nobody it could stir."""
        for k, kind in enumerate(self.names):
            what = name[len(kind) + 1:]
            if not name.startswith(kind + "_") or what not in [u.name for u in self.urges[k]]:
                continue
            q = [u.name for u in self.urges[k]].index(what)
            free = [i for i in self.who[k] if self.asked[i] is None and (self.does[i] is None or self.does[i].name not in (what, "flee")) and self.can(i, self.urges[k][q])]
            if not free:
                return False
            i = int(self.rng.choice(free))
            self.asked[i] = what
            self.later[i, q] = self.t
            self.note("asked " + what, i)
            return True
        hit = False
        for k, r in enumerate(self.rows):
            for what, much in r.get("events", {}).get(name, {}).items():
                hit = True
                for i in self.who[k]:
                    if what == "startle":
                        p = self.X[i] + self.rng.normal(0, 1, 3) * self.L[i] if where is None else where
                        self.startle(i, p, float(much) * self.rng.uniform(.8, 1.2), after_s=self.rng.exponential(.25))
                    else:
                        self._stir(i, what, float(much))
        return hit

    def can(self, i, u) -> bool:
        """Could animal i ever take up urge u where it is: the places its habit goes to (`at`), if it names a set, has some in its own tank.
        An ask it never could take up would wait for ever (the goldfish's arch, which only the castle tank has). A set that is empty just now
        (one a scene fills as it goes) does not say no."""
        at = u.u.get("at")
        P = self.places.get(at) if isinstance(at, str) else None
        return P is None or not len(P.room) or bool(np.any(P.room == self.room[i]))

    def _stir(self, i, what, much):
        for q, u in enumerate(self.urges[self.kind[i]]):
            if u.name == what:
                much *= self.rng.uniform(.7, 1.3)
                if u.time == NEED:
                    self.level[i, q] += much
                elif u.time == CLOCK:
                    self.level[i, q] = self.level[i, q] * max(1 - much, 0.0) + self.rng.uniform(0, 3)
                elif self.rng.uniform() < much and self.can(i, u):           # one of its idle things: the next it does
                    self.asked[i], self.later[i, q] = what, self.t

    # ------------------------------------------------------------------------------------------------ the night, the count

    def set_night(self, level: float) -> None:
        self.night = float(np.clip(level, 0, 1))
        for i in range(self.n):
            self._sleepy(i)

    def note(self, what: str, i: int, loud: bool = False) -> None:
        self.counts[(self.name[i], what)] += 1
        self._news.append((self.t, what, int(i)))
        if len(self._news) > 2000:                                           # nobody is asking
            del self._news[:1000]
        if loud:
            self.history.append((round(self.t, 2), self.name[i], what, int(i)))
            if len(self.history) > 4000:
                del self.history[:2000]

    def news(self) -> list[tuple]:
        """What has happened since this was last asked: [(time, what, which animal)]."""
        out, self._news = self._news, []
        return out

    @property
    def on(self) -> list[str]:
        """What each animal is doing."""
        return [u.name if u else "" for u in self.does]

    def seen(self, who=None) -> list:
        """Its animals as `Ahead` takes them: those that cannot stop then look ahead for these as well."""
        return [Seen(self, int(i)) for i in (range(self.n) if who is None else who)]

    def spent(self) -> dict:
        """The share of its time each kind has given to each of its urges."""
        out = {}
        for k, name in enumerate(self.names):
            all_ = sum(v for (q, _), v in self._spent.items() if q == k)
            out[name] = {w: round(v / max(all_, 1e-9), 4) for (q, w), v in sorted(self._spent.items(), key=lambda a: -a[1]) if q == k}
        return out

    def report(self) -> dict:
        return {"doing": dict(Counter(f"{self.name[i]} {w}" for i, w in enumerate(self.on))), "asleep": int(self.asleep.sum()), "alarmed": int((self.alarm > .3).sum()),
                "last": self.history[-5:]}


def _joined(all_):
    out = all_[0]
    for p in all_[1:]:
        out = out + p
    return out
