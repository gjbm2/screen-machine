"""hooks.py <world dir>: my calls in brain.py and sim.py"""
import sys,os
os.chdir(sys.argv[1])
def edit(p,pairs):
    s=open(p).read()
    for a,b in pairs:
        assert s.count(a)==1,(p,a,s.count(a)); s=s.replace(a,b)
    open(p,'w').write(s)
edit('brain.py',[
("""class Brain:
    def __init__(self, w):
        self.w, n, rng = w, w.cast.n, w.rng
""","""class Brain:
    def __init__(self, w):
        self.w, n, rng = w, w.cast.n, w.rng
        w.brain = self                                      # features.py fills in its tables while it is being made
"""),
("""        k = np.flatnonzero(a.active)
        self.until[k] = rng.uniform(0, 4, len(k))
""","""        w.features.begin()
        k = np.flatnonzero(a.active)
        self.until[k] = rng.uniform(0, 4, len(k))
"""),
("""        if s["controller"] == "hover":
            reach =""","""        if (own := w.features.settle(s, g, i)) is not None:                      # by a coral of its own
            self.home[i], self.middle[g], at = own, own.mean(0), own
        elif s["controller"] == "hover":
            reach ="""),
("""        if self.w.night.leads(i):
            return
""","""        if self.w.night.leads(i) or self.w.features.decide(i, s):
            return
"""),
("""        ease = self.ease[g]
""","""        ease, middle = self.ease[g], w.features.middle(i, self.middle[g])
"""),
("""        at = self.middle[g] + (self.home[i] - self.middle[g]) *""","""        at = middle + (self.home[i] - middle) *"""),
("""        roams = s.get("roam", 0.0)
""","""        roams = w.features.roam(i, s.get("roam", 0.0))
"""),
("""                self.until[i] = w.t + rng.uniform(0.5, 2.5)
""","""                self.until[i] = w.t + (w.features.hiding(i, still=True) or rng.uniform(0.5, 2.5))
"""),
("""        self.cover[k] = here + to * np.minimum(1.0, 0.9 / (np.linalg.norm(to, axis=1) + 1e-6))[:, None]
""","""        self.cover[k] = w.features.cover(k, here + to * np.minimum(1.0, 0.9 / (np.linalg.norm(to, axis=1) + 1e-6))[:, None])
"""),
("""        self._hold(i, a.base[i].copy(), secs, a.yaw[i], HIDE)

    def _flee""","""        self._hold(i, a.base[i].copy(), w.features.hiding(i) or secs, a.yaw[i], HIDE)

    def _flee"""),
])
edit('sim.py',[
("""from aquarium.service.world.cast import Cast
""","""from aquarium.service.world.cast import Cast
from aquarium.service.world.features import Colonies, Features
"""),
("""        self.brain = Brain(self)
""","""        self.features = Features(self, Colonies.load(scene_dir), seed)
        self.brain = Brain(self)
"""),
])
