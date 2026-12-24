"""rocks.py MINUTES SEEDS [low] [paths] [none]: the example scene with its rocks. How near bodies come to a box, whether any is in one, who is stuck."""
import sys, os, json, tempfile, importlib.util, numpy as np
from pathlib import Path
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
if "tree" not in sys.argv:
    spec = importlib.util.spec_from_file_location("aquarium.service.world.bigtank_school", here + "/new/bigtank_school.py"); mod = importlib.util.module_from_spec(spec); sys.modules[spec.name] = mod; spec.loader.exec_module(mod)
    import aquarium.service.world as pkg; pkg.bigtank_school = mod
    import aquarium.tools as tk; sp = importlib.util.spec_from_file_location('aquarium.tools.bigtank_jack_swim', '/tmp/claude-1000/s/509632751876/scratchpad/school/r4/new/bigtank_jack_swim.py'); js = importlib.util.module_from_spec(sp); sys.modules[sp.name] = js; sp.loader.exec_module(js); tk.bigtank_jack_swim = js
from aquarium.service.world import bigtank as B
sc = json.loads(Path("/tmp/claude-1000/s/509632751876/scratchpad/rocks/scene.json").read_text()); boxes = np.array(sc["tank"]["rocks"])
if "none" in sys.argv: sc["tank"].pop("rocks")
if "paths" in sys.argv: sc["tank"]["propel"] = "shark"
for r in sc["species"]:
    if r.get("make") == "school" and "low" in sys.argv: r["level"] = [-1.15, -.6]; r["walls"]["sand"] = .5; r["weights"]["level"] = 1.5
d = Path(tempfile.mkdtemp(dir=here)); (d / "big-tank.json").write_text(json.dumps(sc))
import mk
row = json.loads(Path(mk.scene(open(here + "/bolt.txt").read().split())).read_text())
for r in sc["species"]:
    if r["name"] == "trevally":
        lv, sd, wl = r["level"], r["walls"], r["weights"]["level"]; r.update([x for x in row["species"] if x["name"] == "trevally"][0])
        if "low" in sys.argv: r["level"] = [-1.15, -.6]; r["weights"]["level"] = 1.5
(d / "big-tank.json").write_text(json.dumps(sc))
for seed in [int(x) for x in sys.argv[2].split(",")]:
    w = B.World(None, seed, None, scene=d / "big-tank.json"); st = {}
    for n in range(int(float(sys.argv[1]) * 3600)):
        w.step()
        if n % 6: continue
        for _, s in w.schools:
            q = st.setdefault(s.row["name"], dict(near=9.0, inside=0, looks=0, close=0, worst=None, by=np.zeros(s.n), was=[], stuck=0, cont=0, asked=0, slow=0))
            e = s.along(9); g = np.maximum(np.maximum(boxes[:, None, None, ::2] - e[None], e[None] - boxes[:, None, None, 1::2]), 0); gap = np.linalg.norm(g, axis=-1).min((0, 2)) - .5 * s.wide_m
            q["looks"] += 1; q["asked"] += len(getattr(s, "near_rocks", ())); q["close"] += int((gap < .3).sum()); q["inside"] += int((gap < 0).sum()); q["cont"] += bool((gap < 0).any())
            if gap.min() < q["near"]: i = int(gap.argmin()); q["near"] = gap.min(); q["worst"] = (round(w.t, 1), i, "pilot" if s.pilot[i] else "", s.pos[i].round(2).tolist(), "alarm %.1f" % s.alarm[i], "speed %.2f" % s.speed[i])
            q["was"].append(s.pos.copy())
            if len(q["was"]) > 50:
                far = np.linalg.norm(s.pos - q["was"].pop(0), axis=1); hold = (gap < .8) & (far < .5); q["stuck"] += int(hold.sum()); q["by"] = (q["by"] + .1) * hold; q["slow"] = max(q["slow"], q["by"].max())
    for k, q in st.items():
        s = [s for _, s in w.schools if s.row["name"] == k][0]
        print(f"seed {seed} {k}: nearest skin to a rock {q['near']:.2f} m {q['worst']}; fish-looks in a rock {q['inside']} ({q['cont']} looks), under 0.3 m {100 * q['close'] / q['looks'] / s.n:.2f}% of fish-time; hanging by a rock (under 0.5 m in 5 s) {q['stuck']}, longest {q['slow'] and q['slow'] + 5:.1f} s; boxes asked {q['asked'] / q['looks']:.1f}; {s.report()['stopped per fish-minute']}", flush=True)
