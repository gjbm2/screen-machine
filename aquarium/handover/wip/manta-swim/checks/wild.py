"""Random wishes, as a mind gives them: a new turn every 3 to 9 s, a new climb every 4 to 12, a rest now and then, for two minutes; twelve mantas a
setting, the same wishes for every setting. What share of the time each was slow (the trap: a manta that has lost its way through the water and does
not get it back), slid, turned against its wish; how well it followed. Usage: wild.py [set of settings]"""
import sys, numpy as np
from bench import fly
from aquarium.tools.bigtank_manta_swim import _GAINS
SETS = {"trap": [dict(), dict(slow=.7), dict(slow=.9), dict(pull_least=.25), dict(both=.6), dict(slow=.8, pull_least=.25), dict(slow=.8, pull_least=.25, both=.6), dict(slow=.8, pull_least=.25, both=.5), dict(slow=.8, pull_least=.15, both=.6),
                 dict(slow=.8, pull_least=.25, both=.6, twist_most=.4)], "one": [dict()], "slide": [dict(), dict(k_slip=1.), dict(k_slip=3.5), dict(slip_bank=0.), dict(slip_bank=1.), dict(roll_rate=1.1), dict(roll_rate=1.1, k_p=.7), dict(k_yaw=1.), dict(yaw_gain=.9), dict(turn_bank=1.05), dict(turn_bank=1.05, roll_rate=1.1),
                 dict(k_lean=0.), dict(ease_off=.5), dict(k_roll=1.3)]}
exec(open(sys.argv[2]).read()) if len(sys.argv) > 2 else None
S = SETS[sys.argv[1] if len(sys.argv) > 1 else "trap"]; m = 12; n = len(S) * m; T, dt = 120, 1 / 60; rng = np.random.default_rng(4); K = int(T * 60)
turn, climb, glide = np.zeros((K, m)), np.zeros((K, m)), np.zeros((K, m))
for j in range(m):
    for a, lo, hi, f in ((turn, 3, 9, lambda: np.clip(rng.normal() * .16, -.28, .28)), (climb, 4, 12, lambda: np.clip(rng.normal() * .15, -.3, .3)), (glide, 2, 14, lambda: rng.random() < .2)):
        i = 600
        while i < K: q = int(rng.uniform(lo, hi) * 60); a[i : i + q, j] = f(); i += q
def program(t, mo): i = min(int(t * 60 + .5), K - 1); mo.turn[:] = np.tile(turn[i], len(S)); mo.climb[:] = np.tile(climb[i], len(S)); mo.glide[:] = np.tile(glide[i] * (np.abs(turn[i]) < .1), len(S))
names = sorted({k for s in S for k in s}); L = fly(n, T, program, {k: np.repeat([s.get(k, _GAINS[k]) for s in S], m) for k in names})
q = slice(900, K); w = np.gradient(L["head"], axis=0) / dt; box = np.ones(60) / 60; w = np.apply_along_axis(lambda v: np.convolve(v, box, "same"), 0, w); d = np.degrees
late = np.roll(turn, 150, 0); print("slow <.35 % (mantas stuck at the end) | slip >.10 %, 99th | turning against a wish over 5 deg/s % | turn got/asked | nose error deg | nod | speed")
for i, s in enumerate(S):
    J = slice(i * m, i * m + m); u, big = L["u"][q, J], np.abs(late[q]) > .087
    us = np.apply_along_axis(lambda v: np.convolve(v, np.ones(120) / 120, "same"), 0, L["u"][:, J])[q]; W = w[q, J]; ps = np.apply_along_axis(lambda v: np.convolve(v, np.ones(180) / 180, "same"), 0, L["pitch"][:, J])
    print("%5.1f (%2d) | %3.0f %.2f | %4.1f | %.2f | %4.1f | %3.1f | %.2f   %s" % (100 * (us < .35).mean(), (us[-300:].mean(0) < .35).sum(), 100 * (np.abs(L["slip"][q, J]) > .1).mean(), np.percentile(np.abs(L["slip"][q, J]), 99),
          100 * ((W * np.sign(late[q]) < -.035) & big).sum() / big.sum(), (W * late[q]).sum() / (late[q] ** 2).sum(), d(np.abs(ps - np.roll(climb, 90, 0))[q].mean()), d((L["pitch"][:, J] - ps)[q].std()) * 1.41, us.mean(), s), flush=True)
