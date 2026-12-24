"""A shark by its own code goes straight through five hanging fish: how near does it come to each? Old and new `hang` (24 Dec, 15:10), and a better's warning longer."""
from aquarium.service.tests.test_life import *
small = kind("small", 5, urges={"hang": {"for_s": [3, 6], "hop": [.2, 1]}})
shark = {"name": "shark", "count": 1, "rank": 9, "keeps": {"moves": "cruise", "girth": .12}, "urges": {}}
at = [[.5, .45, -.3], [.7, .5, -.32], [.9, .4, -.28], [1.1, .47, -.3], [.3, .44, -.3], [-.6, .45, -.3]]
new = LF.Hang.go


def old(self, life, i, u, dt):
    return life.t < life.mem[i]["until"] if "until" in life.mem[i] else new(self, life, i, u, dt)


for what, go, look_s in (("old", old, 1.0), ("new", new, 1.0), ("new, looks 2 s ahead", new, 2.0)):
    LF.Hang.go = go
    small["keeps"]["look_s"] = look_s
    all_ = []
    for seed in range(1, 11):
        life, b = world([small, shark], L=[.08] * 5 + [.4], at=at, yaw=[0, 1, 2, 3, -1, math.pi / 2], seed=seed)
        least = np.full(5, 9.0)
        for k in range(60 * 8):
            life.step(DT, b.X, b.fwd, b.vel); b.step(life)
            b.X[5], b.vel[5], b.yaw[5], b.tip[5] = [-.6 + .3 * k * DT, .45, -.3], [.3, 0, 0], math.pi / 2, 0
            least = np.minimum(least, np.where(life.near[:5] == 5, life.gap[:5], 9))
        all_ += least.tolist()
    a = np.array(all_)
    print(what, "| passes", len(a), "touched", int((a < 0).sum()), "| worst", np.round(np.sort(a)[:6], 3), "| median", round(float(np.median(a)), 3), flush=True)
