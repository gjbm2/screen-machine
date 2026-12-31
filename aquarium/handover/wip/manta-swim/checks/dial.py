"""The bank belly to the glass, and a bank with a turn: several settings at once. Usage: dial.py"""
import numpy as np
from bench import fly
from aquarium.tools.bigtank_manta_swim import _GAINS
SETS = [dict(), dict(k_nose=.3), dict(k_nose=.6), dict(mix_twist=.45), dict(mix_twist=.45, k_nose=.4), dict(mix_twist=.6, k_nose=.4), dict(mix_pull=.15), dict(mix_pull=.25, k_nose=.3), dict(mix_pull=.35, k_nose=.6), dict(mix_twist=.45, mix_pull=.25, k_nose=.6)]
ASK = [(45, 0), (68, 0), (45, 10), (30, 14)]; m = len(ASK); n = len(SETS) * m
bank, turn = np.tile([np.radians(a[0]) for a in ASK], len(SETS)), np.tile([np.radians(a[1]) for a in ASK], len(SETS))
names = sorted({k for s in SETS for k in s})
def program(t, mo): mo.bank[:] = bank if t >= 24 else np.nan; mo.turn[:] = turn if t >= 24 else 0
L = fly(n, 48, program, {k: np.repeat([s.get(k, _GAINS[k]) for s in SETS], m) for k in names}); d = np.degrees
for j in range(n):
    q = slice(36 * 60, 48 * 60); r = np.abs(d(L["roll"][24 * 60 :, j]))
    print("bank %d turn %2d: bank %3.0f (%.0f..%.0f) to 30 in %.1f s, to 50 in %.1f s | nose %+4.0f (%.0f..%.0f) | turn %+5.1f/s | height %+.2f m/s | speed %.2f %s" % (*ASK[j % m], d(L["roll"][q, j].mean()), d(L["roll"][q, j].min()), d(L["roll"][q, j].max()),
        np.argmax(r > 30) / 60 or 99, np.argmax(r > 50) / 60 or 99, d(L["pitch"][q, j].mean()), d(L["pitch"][q, j].min()), d(L["pitch"][q, j].max()), d(L["head"][48 * 60 - 1, j] - L["head"][36 * 60, j]) / 12, (L["y"][48 * 60 - 1, j] - L["y"][36 * 60, j]) / 12,
        L["u"][q, j].mean(), SETS[j // m] if j % m == 0 else ""))
