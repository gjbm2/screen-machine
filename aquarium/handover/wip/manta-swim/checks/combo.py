"""What rolls it and holds a bank: controls held by hand, eased in over 3 s from a settled cruise. Each row: (name, lean, roll twist, extra pull,
righting kept). Usage: combo.py [row,row,...] where a row is lean/twist/pull/righting."""
import sys, numpy as np
from aquarium.tools import bigtank_manta_swim as MS
rows = [tuple(float(v) for v in r.split("/")) for r in (sys.argv[1] if len(sys.argv) > 1 else ".3/0/0/1,.3/.2/0/1,.4/.3/0/1,.4/.3/.15/1,.3/0/.15/1,.4/.3/.15/.25").split(",")]
n = len(rows); p, wg, sw, mo = MS.alone(n=n); who = np.arange(n); dt = 1 / 60; t0 = 24.0; ramp = 0.0
sw.righting = sw.righting * np.array([r[3] for r in rows])
def hands(m):
    s = m.s
    for j, (lean, twist, pull, _) in enumerate(rows):
        s.left[j], s.right[j] = 1 + lean * ramp, 1 - lean * ramp
        s.roll_trim[j] = twist * ramp
        if FROZEN and ramp > 0: m.trim[j] = trim0[j]; s.pitch_trim[j] = trim0[j] + pull * ramp     # no reflex at all: the pull is the cruise's own and this
        elif pull and ramp > 0: s.pitch_trim[j] = m.trim[j] + pull * ramp
mo.hands = hands; log = []; FROZEN = len(sys.argv) > 2; trim0 = None       # a second argument: what the nose had learnt is frozen at the start
for i in range(int((t0 + 22) / dt)):
    t = i * dt; ramp = float(np.clip((t - t0) / 3, 0, 1))
    if trim0 is None and t >= t0: trim0 = mo.trim.copy(); print("cruise pull", np.round(trim0, 3))
    mo.sense(sw, who, dt); mo.act(dt)
    push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    fwd = -sw.R[:, :, 2]
    log.append(np.stack([np.arctan2(fwd[:, 0], -fwd[:, 2]), mo.roll, np.arcsin(np.clip(fwd[:, 1], -1, 1)), np.einsum("fi,fi->f", sw.xi[:, :3], sw.R[:, :, 0]), np.einsum("fi,fi->f", sw.xi[:, :3], fwd), sw.X[:, 1]], 1))
log = np.array(log); i0 = int(t0 / dt); d = np.degrees
for j, r in enumerate(rows):
    q = log[i0:, j]; head = np.unwrap(q[:, 0]); late = slice(int(10 / dt), None); tt = np.arange(len(q)) * dt
    print("lean %.2f twist %.2f pull %.2f righting x%.2f | bank at 4, 8, 12, 16, 20 s: %s | last 12 s: bank %5.1f (%.0f..%.0f) turn %+5.1f deg/s slip %+.2f pitch %+5.1f speed %.2f height %+.2f m/s" % (
        *r, " ".join("%+4.0f" % d(q[int(s / dt), 1]) for s in (4, 8, 12, 16, 20)), d(q[late, 1].mean()), d(q[late, 1].min()), d(q[late, 1].max()),
        d(np.polyfit(tt[late], head[late], 1)[0]), q[late, 3].mean(), d(q[late, 2].mean()), q[late, 4].mean(), np.polyfit(tt[late], q[late, 5], 1)[0]))
