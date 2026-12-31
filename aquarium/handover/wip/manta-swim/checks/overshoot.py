"""Does a turn go past the one asked for? Lone mantas in open water at a cruise: a turn asked for at 25 s, held 25 s, then none for 20 s. The turn it makes is taken
over one whole beat (a single stroke swings the body either way). Usage: overshoot.py [the module's file: another version of bigtank_manta_swim.py]
SETS: the motor's numbers to try."""
import sys, importlib.util, numpy as np
from aquarium.tools import bigtank_manta as M
if len(sys.argv) > 1:
    sp = importlib.util.spec_from_file_location("manta_other", sys.argv[1]); MS = importlib.util.module_from_spec(sp); sys.modules["manta_other"] = MS; sp.loader.exec_module(MS)
else:
    from aquarium.tools import bigtank_manta_swim as MS
import itertools, os
sets = [eval("dict(%s)" % v) for v in os.environ.get("SETS", "").split(";")]                                      # e.g. SETS="due_lag=1;due_lag=2,round=1"
cs = list(itertools.product(sets, (.06, .14, .22, .28))); asks = [t for _, t in cs]; n = len(asks)
p, wg, sw, mo = MS.alone(metres=3.0 / (2 * M.HALF), cruise=.78, n=n)
for j, (v, _) in enumerate(cs):
    for k, x in v.items(): mo.S[k][j] = x
who, dt, N = np.arange(n), 1 / 60, 70 * 60; H, B = np.zeros((N, n)), np.zeros((N, n)); now, pace = np.zeros(n), np.zeros(n); f = getattr(MS, "_follow", None)
for i in range(N):
    to = np.array(asks) if 25 <= i * dt < 50 else np.zeros(n)
    for j in range(n):
        if f: now[j], pace[j] = f(now[j], pace[j], to[j], .5, .5, dt)      # as SwimManta.step asks it, nothing being close
        else: now[j] = to[j]
    mo.turn[:] = now
    mo.sense(sw, who, dt); mo.act(dt); push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    H[i] = np.arctan2(-sw.R[:, 0, 2], sw.R[:, 2, 2]); B[i] = np.degrees(mo.roll)
H = np.unwrap(H, axis=0)
print("smooth" if f else "as it was", "| asked: settled turn (rad/s, 40-50 s) | most in one beat, and how much past the settled | after it is let go: most the other way | 63 % there after | bank")
for j, a in enumerate(asks):
    if j % 4 == 0: print(cs[j][0])
    beat = max(int(round(60 / mo.S["hz"][j])), 30); s = np.sign(a); w = s * (H[beat:, j] - H[:-beat, j]) / (beat * dt); at = lambda t: int(t * 60) - beat // 2
    base = w[at(15):at(24)].mean(); w = w - base; settled = w[at(40):at(50)].mean(); peak = w[at(25):at(50)].max(); back = w[at(51):at(69)].min(); there = np.flatnonzero(w[at(25):at(50)] > .63 * settled)
    print("  %+.2f: %.3f | %.3f  %+4.0f %% (%+4.0f %% of the asked) | %+.3f | %4.1f s | %3.0f" % (a, settled, peak, 100 * (peak / settled - 1), 100 * (peak / a - 1), back, there[0] / 60 if len(there) else 99, abs(B[2400:3000, j]).mean()))
