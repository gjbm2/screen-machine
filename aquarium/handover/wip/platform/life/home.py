"""home_reef.py's clownfish and tangs, once by its own minds and once by life.py on the same bodies: the same counts of each habit an hour?
    python .../home.py MINUTES SEED [night]   -> one line a mind, json"""
import sys, json, math
from collections import Counter
import numpy as np
from aquarium.service.world import home_reef as H, life as LF, solids as SO

DT = H.DT


class In(LF.Habit):
    """At home among the fingers: another place there every second or so."""
    def begin(self, life, i, u):
        w, m = life.scene, life.scene.old[i]
        m.nem = m.home
        life.go_to(i, m.spot() - w.look[i] * .25 * w.L[i])
        w.lie[i] = np.clip(life.rng.normal(size=2) * m.u["lie"], -1.15, 1.15)
        life.avoid[i], life.mem[i]["until"] = 0.0, life.t + life.draw(u["for_s"])
        return True

    def go(self, life, i, u, dt):
        return life.t < life.mem[i]["until"]


class Out(LF.Habit):
    """A dash for a speck, perhaps another, and home; and home at once when the water gusts."""
    def begin(self, life, i, u):
        w = life.scene
        if np.linalg.norm(w.felt[i]) > .5 * u["gust"]:
            return False
        life.go_to(i, w.old[i].speck())
        life.mem[i]["until"] = life.t + u["most_s"]
        w.lie[i] = 0.0
        return True

    def go(self, life, i, u, dt):
        w, m = life.scene, life.mem[i]
        if np.linalg.norm(w.felt[i]) > u["gust"]:
            life.note("in for gust", i)
            return False
        if w.far[i] < .25 * w.L[i]:
            if life.rng.uniform() > u["again"]:
                return False
            life.spot[i] = w.old[i].speck()
        return life.t < m["until"]


class Guard(LF.SeeOff):
    """At a tang that comes too near its anemone: it does not ask who is the bigger."""
    def rival(self, life, i, u):
        w = life.scene
        for j in range(life.n):
            if life.name[j] == "tang" and np.linalg.norm(w.X[j] - w.nem_c[w.old[i].nem] - [0, .04, 0]) < u["guard_m"]:
                return j
        return -1

    def go(self, life, i, u, dt):
        w = life.scene
        return super().go(life, i, u, dt) and np.linalg.norm(w.X[life.mem[i]["j"]] - w.nem_c[w.old[i].nem]) < 2.2 * u["guard_m"]


class Dodge(LF.Habit):
    """A bigger one is coming at it: round to another side of the crown."""
    ready, again = True, (.2, .4)

    def begin(self, life, i, u):
        w, j = life.scene, int(life.senior[i])
        if j < 0 or life.name[j] != "clown" or life.t < w.dodged[i] + 1.1 or life.on[i] not in ("in", ""):
            return False
        apart = w.X[j] - w.X[i]
        gap = float(np.linalg.norm(apart))
        if gap > u["within_m"] or (w.V[j] - w.V[i]) @ apart > -.05 * gap:
            return False
        w.dodged[i] = life.t
        life.go_to(i, w.old[i].spot(away=w.X[j]))
        life.avoid[i], life.mem[i]["until"] = 0.0, life.t + life.draw(u["for_s"])
        return True

    def go(self, life, i, u, dt):
        return life.t < life.mem[i]["until"]


class Clean(LF.Habit):
    """Holds still before a cleaner shrimp, fins out."""
    def begin(self, life, i, u):
        w = life.scene
        j = int(life.rng.integers(w.n_shrimp))
        life.mem[i]["j"] = j
        life.go_to(i, w.sh_pos[j] + w.sh_normal[j] * (u["off_m"] + .15 * w.L[i]) + [0, .02, 0])
        return True

    def go(self, life, i, u, dt):
        m = life.mem[i]
        if "until" not in m:
            if life.there(i):
                life.show[i], m["until"] = .7, life.t + life.draw(u["for_s"])
            return not life.gave_up(i, {"patience_s": 9, "most_s": 27})
        return life.t < m["until"]


HABITS = {"in": In, "out": Out, "guard": Guard, "dodge": Dodge, "clean": Clean}
KEEPS = {"clown": {"pace_bl": 1.5, "hurry_bl": 4.5, "apart": .15, "clear": .1, "slack": .2, "girth": [.09, .2]},
         "tang": {"pace_bl": 1.3, "hurry_bl": 3.2, "apart": .4, "clear": .15, "slack": .3, "girth": [.08, .27], "band": [.15, .9]}}
URGES = {"clown": {"in": {"for_s": [.4, 2.6]},
                   "out": {"mean_s": 11.0, "first": 1, "gust": .1, "again": .35, "most_s": 3.0},
                   "see_off": {"need": {"rise_s": 26, "at": [.3, 1.7]}, "first": 2, "within": 1.4, "patience_s": .3, "for_s": [.5, 1.1], "behind": -1},
                   "guard": {"need": {"rise_s": 1.2, "at": [.3, 1.7]}, "first": 2, "guard_m": .20, "for_s": [.5, 1.1]},
                   "dodge": {"first": 2, "within_m": .1, "for_s": [.4, 2.6]}},
         "tang": {"graze": {"do": "peck", "weight": 5.6, "at": "rock", "hop": [0, 12], "near": .3, "bout": [5, 20], "on_s": .25, "off_s": [.25, .6], "next": [0, .3], "back": .15, "steep": .75, "reach": .35, "square": .3},
                  "lap": {"do": "roam", "weight": 4, "stops": [3, 9], "hop": [3.5, 11], "near": 0, "pause_s": 0},
                  "hang": {"weight": .45, "for_s": [2, 6], "stays": 0, "hop": [0, 9]},
                  "clean": {"weight": .32, "off_m": .05, "for_s": [6, 16]},
                  "sleep": {"do": "rest", "asleep": True, "first": 3, "at": "rock"}}}


class Stub:
    def __init__(self, old, does):
        self.s, self.k, self.i, self.slot, self.asked, self._does = old.s, old.k, old.i, getattr(old, "slot", -1), None, does
        self.foe = -1

    do = property(lambda s: s._does())

    def think(self, t, dt):
        pass


class World(H.World):
    def __init__(self, seed, night=0.0):
        super().__init__(None, seed, None, night=night)
        self.mine = [b for b in range(self.F) if self.kind_of[b] in ("clown", "tang")]
        assert self.mine == list(range(len(self.mine))), self.kind_of
        n = len(self.mine)
        self.old = [self.minds[b] for b in self.mine]
        lo, hi = self.box_lo[0], self.box_hi[0]
        o = self.origin[0]
        S = SO.make([{"box": (lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]), "bed": (float(self.floor(hi[2], 0)), float(self.floor(lo[2], 0)))}],
                    [{"at": self.sol_c[m], "half": self.sol_r[m], "what": int(self.sol_kind[m])} for m in self.rocks_of_tank[0]])
        rows = [{"name": k, "count": sum(self.kind_of[b] == k for b in self.mine), "rank": self.cast.by_name[k]["rank"], "keeps": {**KEEPS[k], "pivot": self.cast.by_name[k]["body"]["pivot"]},
                 "urges": URGES[k], "temper": {"spread": .1}, "night": {"at": [.4, .8], "out": .3}} for k in ("clown", "tang")]
        keep = self.cast.by_name["tang"]["reacts"]["anemone_keep_m"]
        rock, opened = LF.on_stones(S, clear=.03), LF.open_water(S, clear=.06, seed=seed)
        for P in (rock, opened):                                             # a tang is stung there: no places of its own near it
            ok = np.all([np.linalg.norm(P.at - c - [0, .04, 0], axis=1) > keep for c in self.nem_c[self.nem_k == 0]], 0)
            P.at, P.out, P.room = P.at[ok], P.out[ok], P.room[ok]
        self.life = LF.Life(rows, self.L[:n], S, seed=seed, places={"rock": rock, "open": opened}, habits=HABITS, night=night)
        self.life.scene, self.dodged = self, np.zeros(n)
        self.life.begin(self.X[:n].copy(), np.arctan2(self.look[:n, 0], -self.look[:n, 2]))
        for b in self.mine:
            self.minds[b] = Stub(self.old[b], lambda b=b: self.life.on[b])

    def step(self):
        l, n = getattr(self, "life", None), len(getattr(self, "mine", []))
        if l is not None:
            for b in np.flatnonzero(self.stung[:n]):
                if l.name[b] == "tang" and l.alarm[b] < .3:
                    l.startle(b, self.nem_c[0], .8, after_s=0)
            l.set_night(self.night) if l.night != self.night else None
            l.step(DT, self.X[:n], self.look[:n], np.ascontiguousarray(self.V[:n]))
            look = self.look[:n]
            self.target[:n] = l.spot + look * .25 * self.L[:n, None]
            for b in range(n):
                pecks = l.name[b] == "tang" and l.on[b] == "graze" and l.work[b] > 0
                if pecks:
                    m = l.mem[b]
                    at, out = l.places["rock"].at[m["k"]], l.places["rock"].out[m["k"]]
                    self.target[b] = at if m["stage"] in ("tip", "on") else at + out * .05
                self.nose_to[b] = pecks
                self.avoid[b] = 0.0 if pecks else .035
                self.pose[b] = l.show[b]
                self.hurry[b] = 1.5 if l.go[b] > 1.5 * l.pace[b] else 1.0
        super().step()


def run(which, minutes, seed, night=0.0):
    w = World(seed, night) if which == "life" else H.World(None, seed, None, night=night)
    F = [b for b in range(w.F) if w.kind_of[b] in ("clown", "tang")]
    for _ in range(3600):
        w.step()
    w.counts = {}
    if which == "life":
        w.life.counts.clear()
    time_in, dist, touch = Counter(), Counter(), Counter()
    N = int(minutes * 3600)
    for k in range(N):
        w.step()
        if k % 6 == 0:
            for b in F:
                do = w.minds[b].do
                time_in[f"{w.kind_of[b]} {do}"] += 1
                if w.kind_of[b] == "clown":
                    near = min(np.linalg.norm(w.X[b] - c - [0, .04, 0]) for c in w.nem_c)
                    dist["clown within 13 cm of a crown"] += near < .13
                dist[w.kind_of[b] + " bl/s"] += np.linalg.norm(w.V[b]) / w.L[b]
    c = Counter()
    if which == "life":
        for (a, what), v in w.life.counts.items():
            c[f"{a} {what}"] += v
    else:
        c.update({k.replace("_", " ", 1): v for k, v in w.counts.items() if k.startswith(("clown", "tang"))})
    per = {k: sum(w.kind_of[b] == k for b in F) for k in ("clown", "tang")}
    return {"by": which, "seed": seed, "night": night, "an hour, each": {k: round(v / minutes * 60 / per[k.split()[0]], 1) for k, v in sorted(c.items())},
            "share of time": {k: round(v / (N / 6) / per[k.split()[0]], 3) for k, v in sorted(time_in.items())}, "other": {k: round(v / (N / 6) / per[k.split()[0]], 3) for k, v in dist.items()}}


if __name__ == "__main__":
    minutes, night = float(sys.argv[1]), float(sys.argv[3]) if len(sys.argv) > 3 else 0.0
    for seed in sys.argv[2].split(","):
        for which in ("own", "life"):
            print(json.dumps(run(which, minutes, int(seed), night)), flush=True)
