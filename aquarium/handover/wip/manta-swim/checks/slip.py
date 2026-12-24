"""How a turn is flown: bank against yaw. For each setting, a gentle turn and a hard one held for 20 s: the turn it makes, its slip sideways (share
of the time over 0.10 m/s, most), speed, nose, height. Usage: slip.py"""
import itertools, numpy as np
from bench import fly
from aquarium.tools.bigtank_manta_swim import _GAINS
BASE = {k: _GAINS[k] for k in ('k_slip', 'slip_bank', 'turn_bank', 'round', 'k_climb')}
sets = [dict(BASE, turn_bank=b, round=r, slip_bank=q, k_climb=c) for b, r, q, c in itertools.product((.68, .85, 1.05), (1., 1.8), (.3, .6), (.91, 1.6))]; asks = (.10, .20, .28); m = len(asks); n = len(sets) * m; T0 = 24.0; dt = 1 / 60
def program(t, mo): mo.turn[:] = np.tile(asks, len(sets)) if t > T0 else 0
L = fly(n, 48, program, {k: np.repeat([s[k] for s in sets], m) for k in sets[0]})
a, q = int((T0 + 1) / dt), slice(int(32 / dt), int(48 / dt)); d = np.degrees
print("setting | for turns asked of %s deg/s: got, bank, slip over .10 %% (most), speed, nose, height gained in 20 s" % (np.round(d(np.array(asks))),))
for i, s in enumerate(sets):
    print("%-62s| " % " ".join("%s %.2g" % kv for kv in s.items()) + " | ".join("%4.1f b%3.0f s%3.0f%% (%.2f) u%.2f n%+3.0f h%+.1f" % (d(L["head"][-1, j] - L["head"][q.start, j]) / 16, d(L["roll"][q, j]).mean(),
          100 * (np.abs(L["slip"][a:, j]) > .1).mean(), np.abs(L["slip"][a:, j]).max(), L["u"][q, j].mean(), d(L["pitch"][q, j]).mean(), L["y"][-1, j] - L["y"][a, j]) for j in range(i * m, i * m + m)))
