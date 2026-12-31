"""the side copy in place of the tree's files, and the live scene with row keys changed: load(folder), scene(["trevally.apart=0.9", ...])"""
import sys, os, json, tempfile, importlib.util
from pathlib import Path
here = Path(__file__).resolve().parent
def load(folder):
    if folder == "live": return
    d = here / folder
    import aquarium.service.world as pkg, aquarium.tools as tk
    for name, home in (("bigtank_jack_swim", tk), ("bigtank_school", pkg)):
        if not (d / f"{name}.py").exists(): continue
        full = f"{home.__name__}.{name}"; sp = importlib.util.spec_from_file_location(full, d / f"{name}.py"); m = importlib.util.module_from_spec(sp); sys.modules[full] = m; sp.loader.exec_module(m); setattr(home, name, m)
def scene(args):
    sc = json.loads(Path("aquarium/scene/big-tank.json").read_text())
    for a in args:
        k, v = a.split("=", 1); k = k.split("."); o = sc["tank"] if k[0] == "tank" else [r for r in sc["species"] if r["name"] == k[0]][0]
        for q in k[1:-1]: o = o[q]
        try: v = json.loads(v)
        except ValueError: pass
        o[k[-1]] = v
    p = Path(tempfile.mkdtemp()) / "big-tank.json"; p.write_text(json.dumps(sc)); return p
VIEWS = [{"eye": [x - .9, -.07, 2.5], "ll": [x - .825, -.464, 0], "lr": [x + .825, -.464, 0], "ul": [x - .825, .464, 0]} for x in (-1.99, 1.99)]
