"""Run a check (or pytest) with the files that wait in ready/ in place of the repo's: the manta's drawing, its swimming, the way through open water.
Usage: mine.py script.py args... | mine.py pytest args...       READY=folder: another set"""
import importlib.util, os, runpy, sys
from pathlib import Path
import aquarium.tools as T
R = Path(os.environ.get("READY") or Path(__file__).resolve().parents[1] / "ready")
ONLY = os.environ.get("ONLY", "").split(",") if os.environ.get("ONLY") else None         # ONLY=bigtank_ahead,bigtank: just these of them
for n in ("bigtank_manta", "bigtank_ahead", "bigtank_open", "bigtank_manta_swim"):
    if (R / f"{n}.py").exists() and (not ONLY or n in ONLY):
        name = "aquarium.tools." + n; sp = importlib.util.spec_from_file_location(name, R / f"{n}.py"); m = importlib.util.module_from_spec(sp); sys.modules[name] = m; setattr(T, n, m); sp.loader.exec_module(m)
if (R / "bigtank.py").exists() and (not ONLY or "bigtank" in ONLY):                                       # the world too: under its own path, for it finds the scene from there
    import types, aquarium.service.world as SW
    f = Path(SW.__file__).parent / "bigtank.py"; b = types.ModuleType("aquarium.service.world.bigtank"); b.__file__, b.__package__ = str(f), "aquarium.service.world"
    sys.modules[b.__name__] = b; SW.bigtank = b; exec(compile((R / "bigtank.py").read_text(), str(f), "exec"), b.__dict__)
for kv in filter(None, os.environ.get("SET", "").split(",")):                 # SET=EAGER=12,SPARE=.2 : numbers of bigtank_manta_swim to try
    k, v = kv.split("="); assert hasattr(m, k), k; setattr(m, k, float(v))
sys.argv = sys.argv[1:]
if sys.argv[0] == "pytest": import pytest; sys.exit(pytest.main(sys.argv[1:]))
sys.path.insert(0, str(Path(sys.argv[0]).parent)); runpy.run_path(sys.argv[0], run_name="__main__")
