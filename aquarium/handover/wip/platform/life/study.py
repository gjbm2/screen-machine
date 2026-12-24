"""real.py's measures over seeds and nights, a table a cast: mean and spread between seeds. python study.py MINUTES SEEDS cast ...   (json beside it in the workspace)"""
import sys, json
sys.path.insert(0, "aquarium/handover/wip/platform/life")
import numpy as np, real
from aquarium.tools import common

minutes, seeds = float(sys.argv[1]), int(sys.argv[2])
out = common.workspace() / "platform" / "life"
out.mkdir(parents=True, exist_ok=True)
flat = lambda m: {**{f"time {k} {w}": v for k, d in m["time in each"].items() for w, v in d.items() if w}, **{f"events {k}": v for k, v in m["per animal per 10 min"].items()},      # noqa: E731
                  **{f"touch {k}": v for k, v in m["touches per animal-minute"].items()}, **{k: v for k, v in m.items() if isinstance(v, float)}}
for cast in sys.argv[3:]:
    got = {}
    for night in (0.0, .5, 1.0):
        got[night] = [real.measure(cast, 60 * minutes, s, night) for s in range(1, seeds + 1)]
        json.dump({str(k): v for k, v in got.items()}, open(out / f"study_{cast}.json", "w"))
    print(f"\n{cast}: {seeds} seeds, {minutes} minutes each; mean (spread between seeds) at night 0, 0.5, 1")
    rows = {n: [flat(m) for m in ms] for n, ms in got.items()}
    for key in sorted({k for ms in rows.values() for m in ms for k in m}):
        v = [np.array([m.get(key, 0.0) or 0.0 for m in rows[n]]) for n in rows]
        print(f"  {key:44s}", "   ".join(f"{a.mean():9.3f} ({a.std():.3f})" for a in v), flush=True)
