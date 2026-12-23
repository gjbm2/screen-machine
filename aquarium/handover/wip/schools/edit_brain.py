import sys
from pathlib import Path
p=Path(sys.argv[1]); s=p.read_text()
def r(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a); s=s.replace(a,b)
r("""        self.client = -1                                    # who is""","""        self.cover, self.peek = np.zeros((n, 3)), np.zeros(n, bool)     # where it dives to; on its way out again
        self.shift: dict[int, tuple] = {}                   # a group that has slid off: (until when, which way, its middle)
        self.client = -1                                    # who is""")
r("""        if "under" in s:
            return self.home[i]
        lift = (0.35 + 0.9 * self.lift[g](w.t)) * self.rise[i] ** 2 * 0.45 * s["height"][1] * (1 - 2 * w.fear[i])
        at = self.home[i] + [0, lift, 0]
        d, n = w.terrain.sample(at)
        low = 0.5 * w.animals.L[i] + s["height"][0] * 0.5
        return at + n * max(0.0, low - d)""","""        if "under" in s:
            until, way, middle = self.shift.get(g, (0, 0, 0))
            return self.home[i] if until < w.t else middle + 0.8 * (self.home[i] - middle) + way
        lift = (0.35 + 0.9 * self.lift[g](w.t)) * self.rise[i] ** 2 * 0.45 * s["height"][1]
        at = self.home[i] + [0, lift, 0]
        d, n = w.terrain.sample(at)
        low = 0.5 * w.animals.L[i] + s["height"][0] * 0.5
        return at + n * (max(low, d * (1 - 0.33 * w.school.shy[i])) - d)""")
r("""        L, m, spot = a.L[i], self.mode[i], self._spot(i)
        if m == DIVE:
            return self._hold(i, a.base[i], rng.uniform(1.0, 3.0) + rng.exponential(3.5), a.yaw[i], HIDE)
        if m == HIDE:
            if w.fear[i] > 0.05:
                self.until[i] = w.t + rng.uniform(0.5, 2.5)
                return
            return self._go(i, spot, L * rng.uniform(0.7, 1.3), MOVE)
""","""        L, m, spot = a.L[i], self.mode[i], self._spot(i)
        if m == DIVE:
            return self._hide(i)
        if m == HIDE:
            if w.school.close[i] < SAFE:
                self.until[i] = w.t + rng.uniform(0.5, 2.5)
                return
            self.peek[i] = True                             # out to the edge, a look round, and then up
            return self._go(i, a.base[i] + 0.4 * (spot - a.base[i]), L * rng.uniform(0.9, 1.6), MOVE)
        if self.peek[i]:
            self.peek[i] = False
            return self._hold(i, a.base[i].copy(), rng.uniform(1.0, 5.0), a.yaw[i] + rng.normal(0, 0.8))
""")
i=s.index("    # ------------------------------------------------------------------ fright\n")
s=s[:i]+'''    # ------------------------------------------------------------------ fright
    def hiding(self, k: np.ndarray) -> np.ndarray:
        return (self.mode[k] == DIVE) | (self.mode[k] == HIDE)

    def frightened(self, k: np.ndarray, away: np.ndarray, dart: np.ndarray) -> None:
        """These have just bolted (school.py): when the start is over they make for cover, each as its kind does."""
        w, a, rng = self.w, self.w.animals, self.w.rng
        if self.client in k:
            self.client = -1
        self.has_then[k], self.peek[k], self.alarm[k] = False, False, True
        self.until[k] = w.t + np.where(dart, 0.2, 0.0) + rng.uniform(0, 0.2, len(k))
        here, L = a.base[k], a.L[k]                         # into the coral, by the shortest way
        to = w.terrain.to_height(here + rng.normal(0, 0.06, (len(k), 3)), 0.4 * L + 0.01, 4) - here
        self.cover[k] = here + to * np.minimum(1.0, 0.9 / (np.linalg.norm(to, axis=1) + 1e-6))[:, None]
        for g in np.unique(w.cast.group[k[~dart]]):         # snappers: the whole shoal a little further off, closer together
            i = self.groups[g]
            if len(i) > 4 and self.shift.get(g, (0,))[0] < w.t:
                way = away[w.cast.group[k] == g].mean(0) * [1, 0, 1] + rng.normal(0, 0.05, 3) * [1, 0, 1]
                way *= 0.8 / (np.linalg.norm(way) + 1e-6)
                middle = self.home[i].mean(0)
                room = w.terrain.sample(middle + 0.8 * (self.home[i] - middle) + way)[0].min()
                self.shift[g] = w.t + rng.uniform(20, 40), way if room > 0.4 * a.L[i].max() else 0 * way, middle
                self.until[i], self.alarm[i] = np.minimum(self.until[i], w.t + rng.uniform(0, 0.8, len(i))), True

    def _hide(self, i) -> None:
        """24 s in the middle, 11% less for each mate that hides near by (Ashabranner 2026, a damselfish), small ones first."""
        w, a = self.w, self.w.animals
        mates = w.near[i, :6]
        company = min(4, int(((self.mode[mates] == HIDE) & (w.cast.group[mates] == w.cast.group[i])).sum()))
        size = a.L[i] / w.cast.species[w.cast.sp[i]]["length"]
        secs = min(60.0, max(4.0, size ** 2 * w.rng.lognormal(math.log(24) - 0.12 * company, 0.8)))
        self._hold(i, a.base[i].copy(), secs, a.yaw[i], HIDE)

    def _flee(self, i, s) -> None:
        w, a, rng = self.w, self.w.animals, self.w.rng
        L, here, dash = a.L[i], a.base[i], s["dash"] * a.L[i]
        if s["name"] == "snapper" and s["controller"] == "hover":
            return self._go(i, self._spot(i), 0.4 * dash, MOVE)
        if s["controller"] == "anemone":
            to = self.home[i] + self._dome(0.5 * s["range"], 1)[0]
        elif s["controller"] == "resident":
            away = w.school.away[i] * [1, 0.2, 1] + rng.normal(0, 0.25, 3)
            to = here + away / (np.linalg.norm(away) + 1e-6) * rng.uniform(0.4, 0.8) * (1 + L)
            d, n = w.terrain.sample(to)
            to = to + n * (max(0.45 * L, 0.5 * s["height"][1]) - d) * (1 if d < 0.45 * L else 0.5)
        else:
            to = self.cover[i]
        self._go(i, self._inside(i, to), dash * rng.uniform(0.6, 1.0), DIVE, dive=True)
'''
r("""    def alarm_in(self, k: np.ndarray, delay: np.ndarray) -> None:
        self.alarm[k] = True
        self.until[k] = np.minimum(self.until[k], self.w.t + delay)

""","")
r("from aquarium.service.world.terrain import SURFACE_Y\n","from aquarium.service.world.school import SAFE\nfrom aquarium.service.world.terrain import SURFACE_Y\n")
p.write_text(s)
