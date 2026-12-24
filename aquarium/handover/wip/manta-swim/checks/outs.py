"""The hard turn out, from anything: twenty-four mantas fly random wishes, and at a moment each is told to turn hard one way while its other wishes
go on. How much further it goes the way it was heading (metres; what a wall ahead would need), how long 90 degrees take. Usage: outs.py [settings file]"""
import sys, numpy as np
from bench import fly
from aquarium.tools.bigtank_manta_swim import _GAINS
S = [dict(), dict(no_push=0.), dict(pull_least=.45), dict(pull_least=.45, both=1.2), dict(both=1.2), dict(twist_hold=.5), dict(twist_most=.8, twist_hold=.5, both=1.2), dict(turn_bank=1.1), dict(turn_bank=1.1, twist_hold=.5, both=1.2), dict(roll_rate=1.2, twist_hold=.5, both=1.2),
     dict(ease_off=.4), dict(yaw_gain=.8)]
if len(sys.argv) > 1: exec(open(sys.argv[1]).read())
m = 24; n = len(S) * m; T, dt = 66, 1 / 60; rng = np.random.default_rng(9); K = T * 60; turn, climb = np.zeros((K, m)), np.zeros((K, m)); at = (2400 + rng.uniform(0, 600, m)).astype(int); side = np.where(np.arange(m) % 2, 1, -1)
for j in range(m):
    for a, lo, hi, sd, most in ((turn, 3, 9, .14, .28), (climb, 4, 12, .15, .3)):
        i = 600
        while i < K: q = int(rng.uniform(lo, hi) * 60); a[i : i + q, j] = np.clip(rng.normal() * sd, -most, most); i += q
    turn[at[j]:, j] = side[j] * .28
def program(t, mo): i = min(int(t * 60 + .5), K - 1); mo.turn[:] = np.tile(turn[i], len(S)); mo.climb[:] = np.tile(climb[i], len(S))
names = sorted({k for s in S for k in s}); L = fly(n, T, program, {k: np.repeat([s.get(k, _GAINS[k]) for s in S], m) for k in names}); d = np.degrees
print("further ahead m: middle, 90th, worst | s for 90 deg: middle, worst | never 90 deg | height change, most | slip p95, most | least speed")
for i, s in enumerate(S):
    far, sec, dy, sl, u = [], [], [], [], []
    for j in range(m):
        J, i0 = i * m + j, at[j]; h = L["head"][i0, J]; v = (L["x"][i0:i0 + 960, J] - L["x"][i0, J]) * np.sin(h) - (L["z"][i0:i0 + 960, J] - L["z"][i0, J]) * np.cos(h); far.append(v.max())
        r = side[j] * (L["head"][i0:i0 + 960, J] - h) > np.pi / 2; sec.append(r.argmax() * dt if r.any() else 99); dy.append(abs(L["y"][i0:i0 + 960, J] - L["y"][i0, J]).max()); sl.append(np.abs(L["slip"][i0:i0 + 960, J])); u.append(L["u"][i0:i0 + 960, J].min())
    ok = [v for v in sec if v < 99]; print("%.2f %.2f %.2f | %4.1f %4.1f | %2d | %.2f | %.2f %.2f | %.2f  %s" % (np.median(far), np.percentile(far, 90), max(far), np.median(ok), max(ok), sec.count(99), max(dy), np.percentile(sl, 95), np.max(sl), min(u), s))
if len(S) == 1:                                                     # one setting: how the ones that did not come round went
    for j in [j for j in range(m) if sec[j] == 99][:5]:
        print("manta %d, told %+.0f deg/s" % (j, 16 * side[j]))
        for t in range(-2, 16, 2):
            i = at[j] + t * 60; g = lambda k: L[k][max(i - 30, 0):i + 30, j].mean()
            print("  %+3d s: turned %+4.0f bank %+4.0f nose %+3.0f (asked %+3.0f) speed %.2f slip %+.2f | lean %+.2f pull %+.2f twist %+.2f size %.2f rate %.2f" % (t, side[j] * d(g("head") - L["head"][at[j], j]), side[j] * d(g("roll")), d(g("pitch")), d(climb[min(i, K - 1), j]), g("u"), side[j] * g("slip"), side[j] * g("lean"), g("pull"), side[j] * g("twist"), g("amp"), g("hz")))
