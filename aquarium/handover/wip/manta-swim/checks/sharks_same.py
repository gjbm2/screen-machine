"""Do the live sharks swim the same with the working copy of bigtank_open.py as with the one before the mantas' change (a6d54e9ab)? The whole coming tank, same seed, every animal's
place and attitude each step, to the last bit.
Usage: sharks_same.py [seconds] [seed]     (runs itself twice; COMMITTED=path of the committed file for the first)"""
import hashlib, importlib.util, os, subprocess, sys, tempfile
from pathlib import Path
T, seed = sys.argv[1] if len(sys.argv) > 1 else "60", sys.argv[2] if len(sys.argv) > 2 else "5"
if "ONE" not in os.environ:
    d = Path(tempfile.mkdtemp()); old = d / "bigtank_open.py"
    old.write_bytes(subprocess.run(["git", "show", os.environ.get("BEFORE", "a6d54e9ab") + ":aquarium/tools/bigtank_open.py"], check=True, capture_output=True).stdout)
    out = [subprocess.run([sys.executable, __file__, T, seed], env={**os.environ, "ONE": "1", "COMMITTED": c, "NUMBA_CACHE_DIR": str(d / ("a" if c else "b"))}, check=True, capture_output=True, text=True).stdout for c in (str(old), "")]
    print("before:", out[0], "working:  ", out[1], "THE SAME" if out[0].split("|")[1:] == out[1].split("|")[1:] else "DIFFERENT", sep="\n"); sys.exit()
import aquarium.tools as tools
if os.environ["COMMITTED"]:
    spec = importlib.util.spec_from_file_location("aquarium.tools.bigtank_open", os.environ["COMMITTED"]); m = importlib.util.module_from_spec(spec)
    sys.modules["aquarium.tools.bigtank_open"] = m; spec.loader.exec_module(m); tools.bigtank_open = m
import numpy as np
from aquarium.service.world import bigtank as B
from aquarium.tools import bigtank_open as O, bigtank_shark_swim as SH
assert "last" in dir(O)
w = B.World(None, int(seed), scene=Path("aquarium/handover/wip/manta-swim/runs/glass/scene.json"), propel="shark,trevally")
sharks = [i for i, s in enumerate(w.kind) if s["make"] == "shark"]; h, g = hashlib.sha256(), hashlib.sha256()
for n in range(int(float(T) * 60)):
    w.step()
    for i, a in enumerate(w.animals):
        b = np.asarray(a.pos, float).tobytes() + np.asarray(a.A, float).tobytes(); g.update(b)
        if i in sharks: h.update(b)
print(Path(O.__file__).parent, "|", len(sharks), "sharks", h.hexdigest()[:20], "| all", len(w.animals), g.hexdigest()[:20], "|", [np.round(w.animals[i].pos, 4).tolist() for i in sharks])
