"""tankcheck.py on several seeds with the code as it is now (all in one process, so that later edits do not reach a run half way).
Usage: seeds.py outdir minutes seed,seed,...     (SCENE as for tankcheck.py). Writes outdir/seed<N>.txt"""
import contextlib, runpy, sys, traceback
from pathlib import Path
out, mins, seeds = Path(sys.argv[1]), sys.argv[2], sys.argv[3].split(",")
from aquarium.service.world import bigtank                          # noqa: F401  (loaded once)
from aquarium.tools import bigtank_manta_swim                       # noqa: F401
out.mkdir(parents=True, exist_ok=True)
for s in seeds:
    with open(out / f"seed{s}.txt", "w", buffering=1) as f, contextlib.redirect_stdout(f):
        sys.argv = ["tankcheck.py", s, mins, "shark,manta"]
        try: runpy.run_path(str(Path(__file__).with_name("tankcheck.py")))
        except Exception: traceback.print_exc(file=f)
