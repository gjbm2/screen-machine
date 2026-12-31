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

seed, T, who = int(sys.argv[2]), float(sys.argv[-2]), int(sys.argv[-1])
w = B.World(None, seed, None, scene=d / "big-tank.json"); s = [s for _, s in w.schools if s.row["name"] == "trevally"][0]
b = boxes
for n in range(int((T + 2.5) * 60)):
    w.step()
    if w.t < T - 5 or n % 12: continue
    e = s.along(9)[who]; g = np.linalg.norm(np.maximum(np.maximum(b[:, None, ::2] - e[None], e[None] - b[:, None, 1::2]), 0), axis=-1); o = np.unravel_index(g.argmin(), g.shape)
    f = s.fwd()[who]; near = np.sort(np.linalg.norm(s.pos - s.pos[who], axis=1))[1:4]
    print(f"{w.t:.1f} pos {s.pos[who].round(2)} dir {f.round(2)} wish yaw {np.degrees(s.wish[0][who]):.0f} want yaw {np.degrees(s.want_yaw[who]):.0f} yaw {np.degrees(np.arctan2(f[0], -f[2])):.0f} depth wish {s.wish[1][who]:.2f} want {s.want_depth[who]:.2f} speed {s.speed[who]:.2f} want {s.want_speed[who]:.2f} hurry {s.hurry[who]:.1f} alarm {s.alarm[who]:.1f} gap {float(g[o] - .5 * np.max(s.wide_m)):.2f} box {o[0]} at {o[1]} nearest {near.round(2)}", flush=True)
