"""judge.py OUT-LABEL tree|new|PATH MINUTES seed=N key=value...  Contacts, slip, animals' skins, cohesion, cost: every school in the tank."""
import sys, os, time, importlib.util, numpy as np
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
import mk
label, which, minutes = sys.argv[1], sys.argv[2], float(sys.argv[3]); rest = sys.argv[4:]
seed = int(dict(x.split("=", 1) for x in rest).get("seed", 1)); rest = [x for x in rest if not x.startswith("seed=")]
from scipy.spatial import cKDTree
if which != "tree":
    path = here + "/new/bigtank_school.py" if which == "new" else which
    spec = importlib.util.spec_from_file_location("aquarium.service.world.bigtank_school", path)
    mod = importlib.util.module_from_spec(spec); sys.modules[spec.name] = mod; spec.loader.exec_module(mod)
    import aquarium.service.world as pkg; pkg.bigtank_school = mod
from aquarium.service.world import bigtank as B
w = B.World(None, seed, None, scene=mk.scene(rest))
assert which == "tree" or B.bigtank_school is mod
cost = []
def timed(o, n):
    f = getattr(o, n)
    def g(*a, **k):
        c = time.thread_time_ns()
        try: return f(*a, **k)
        finally: cost[-1] += (time.thread_time_ns() - c) / 1e6
    setattr(o, n, g)
S = [s for _, s in w.schools]
for s in S: timed(s, "step"); timed(s, "write")
R = {s.row["name"]: dict(slip=[], slow=[], body=[], pol=[], spread=[], skin=[], n20=[], hurry=[], pit=[]) for s in S}
cross = {}
for n in range(int(minutes * 3600)):
    was = [s.pos.copy() for s in S]
    cost.append(0.0); w.step(); w.message(1, 0.0)
    for s, q in zip(S, was):
        r = R[s.row["name"]]; v = (s.pos - q) * 60
        if s.body is None:
            right = np.stack([np.cos(s.yaw), np.zeros(s.n), np.sin(s.yaw)], 1)
        else:
            right = s.body.swim.R[:, :, 0]; f = s.body.motor.fwd; h = np.stack([-f[:, 2], np.zeros(s.n), f[:, 0]], 1); h /= np.linalg.norm(h, axis=1)[:, None]
            r["slow"].append(np.abs((s.body.motor.vel * h).sum(1)))
        r["slip"].append(np.abs((v * right).sum(1)))
        if n % 10 == 0 and n > 60:
            D = np.linalg.norm(s.pos[:, None] - s.pos[None], axis=-1); np.fill_diagonal(D, 9e9)
            i, j = np.nonzero(np.triu(D < 1.4 * s.len.max())); e = s.along(9)
            if len(i): r["body"].append((float((dd := np.linalg.norm(e[i][:, :, None] - e[j][:, None], axis=-1).min((1, 2))).min()), int((dd < .03).sum()), int((dd < s.row.get("body", (.12,))[0] * s.len.mean()).sum())))
            pts = np.concatenate([e[:, 0], s.pos, e[:, -1]])
            for k, a in enumerate(w.animals):
                m = np.linalg.norm(pts - a.pos, axis=1) < .7 * a.span + .8
                if m.any():
                    d = cKDTree(w._skin(k)).query(pts[m])[0].min()
                    r["skin"].append((float(d), w.kind[k]["name"], round(w.t, 1)))
        if n % 30 == 0 and n > 600:
            f = s.fwd(); g = f[~s.pilot]; r["pol"].append(float(np.linalg.norm(g.mean(0)))); r["spread"].append(float(np.linalg.norm(s.pos - s.pos.mean(0), axis=1).mean()))
            j = D.argmin(1) if n % 10 == 0 else None
            if j is not None: r["n20"].append(float(((f * f[j]).sum(1) > .94).mean()))
            r["hurry"].append(float((getattr(s, "hurry", np.zeros(1)) > .3).mean())); r["pit"].append(float((np.abs(s.pitch) > .35).mean()))
    if len(S) > 1 and n % 10 == 0 and n > 60:
        for a in range(len(S)):
            for b in range(a + 1, len(S)):
                d = cKDTree(S[a].along(7).reshape(-1, 3)).query(S[b].along(5).reshape(-1, 3))[0].reshape(S[b].n, -1).min(1)
                cross.setdefault(f"{S[b].row['name']} by {S[a].row['name']}", []).append((float(d.min()), int((d < .3).sum()), int((d < .05).sum())))
c = np.array(cost[120:])
print(f"== {label} ({which}) seed {seed} {' '.join(rest)}; {minutes:g} min; load {os.getloadavg()[0]:.0f}")
print(f"  schools' cost ms a step (process time): p5 {np.percentile(c,5):.2f} p50 {np.percentile(c,50):.2f} mean {c.mean():.2f} p99 {np.percentile(c,99):.2f} max {c.max():.1f}")
for s in S:
    r = R[s.row["name"]]; sl = np.array(r["slip"]); b = np.array(r["body"]) if r["body"] else np.zeros((1, 3)); sk = sorted(r["skin"])[:3]
    print(f"  {s.row['name']} {s.n}{' on bodies' if s.body else ''}: slip over 5 cm/s {100*(sl>.05).mean():.3f}% of fish-time, most {sl.max():.3f} m/s" + (f" (evened over a beat: {100*(np.array(r['slow'])>.05).mean():.2f}%, most {np.max(r['slow']):.2f})" if r["slow"] else "")
          + f"; two of its fish nearest {b[:,0].min():.3f} m, a pair under 3 cm in {100*(b[:,1]>0).mean():.2f}% of looks, skins touching in {100*(b[:,2]>0).mean():.2f}%"
          + f"; polarisation {np.mean(r['pol']):.2f}, neighbour within 20 deg {100*np.mean(r['n20']):.0f}%, spread {np.mean(r['spread']):.2f}; flicking {100*np.mean(r['hurry']):.1f}%; pitched over 20 deg {100*np.mean(r['pit']):.1f}%; nearest to an animal's skin {[(round(a,3),b_,c_) for a,b_,c_ in sk]}; {s.report()['stopped per fish-minute']}")
for k, v in cross.items():
    v = np.array(v); print(f"  {k}: nearest {v[:,0].min():.3f} m; within 0.3 m {v[:,1].mean():.2f} at a time; body lines under 5 cm in {100*(v[:,2]>0).mean():.2f}% of looks")
