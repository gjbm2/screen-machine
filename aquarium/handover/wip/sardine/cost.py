"""What a step costs the schools, without what a busy machine adds: the same seconds of the same tank are run several times over (one seed, so the
same fish do the same things) and each step keeps its lowest time.

    aquarium/tools/bigtank_cpu.sh python aquarium/handover/wip/sardine/cost.py [sardines=200] [fusiliers=120] [seconds=40] [times=5] [room depth=15]
"""
import json
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

from aquarium.service.world import bigtank as B

WIP = Path(__file__).resolve().parents[1]
a = [float(v) for v in sys.argv[1:]] + [200, 120, 40, 5, 15][len(sys.argv) - 1:]
sardines, fusiliers, seconds, times, deep = int(a[0]), int(a[1]), a[2], int(a[3]), a[4]
d = json.loads(Path(B.SCENE).read_text())
rows = [json.loads((WIP / n / "row.json").read_text()) | {"count": c} for n, c in (("fusilier", fusiliers), ("sardine", sardines)) if c]
d["species"] = [s for s in d["species"] if s["id"] not in (5, 6)] + rows
if deep != 15:
    d["tank"]["room"] = {"x": [-10.5, 10.5], "z": -deep}
path = Path(tempfile.mkdtemp(prefix="cost-")) / "big-tank.json"
path.write_text(json.dumps(d))
runs, ends = [], []
for _ in range(times):
    w = B.World(None, 1, None, scene=path)
    schools = [s for _, s in w.schools]
    own = np.zeros((int(seconds * 60), len(schools)))
    now = [0]

    def timed(j, step):
        def run(*q, **k):
            c = time.perf_counter()
            out = step(*q, **k)
            own[now[0], j] += time.perf_counter() - c
            return out
        return run
    for j, s in enumerate(schools):
        s.step = timed(j, s.step)
    for i in range(len(own)):
        now[0] = i
        w.step()
    runs.append(own * 1e3)
    ends.append(schools[-1].pos.copy())
same = max(float(np.abs(e - ends[0]).max()) for e in ends)
low = np.min(runs, 0)[300:]
say = lambda v: f"mean {v.mean():.2f} ms, p50 {np.median(v):.2f}, p99 {np.percentile(v, 99):.2f}, worst {v.max():.2f}"      # noqa: E731
print(f"{', '.join(f'{s.n} ' + s.row['name'] for s in schools)}; room {schools[0].room}; {times} runs of {seconds:g} s, which end {same:.1e} m apart")
print("  all the schools, a step:", say(low.sum(1)))
for j, s in enumerate(schools):
    print(f"  {s.row['name']}:", say(low[:, j]))
