"""What each size and rate of stroke gives, level and straight: speed, nod, heave, the pull it takes. Usage: gaitmap.py [sizes] [rates]"""
import sys, numpy as np
from bench import fly
from aquarium.tools import bigtank_manta as M
amps = [float(v) for v in (sys.argv[1] if len(sys.argv) > 1 else ".5,.6,.7,.8,.9,1.0").split(",")]
rates = [float(v) for v in (sys.argv[2] if len(sys.argv) > 2 else ".18,.22,.26,.30,.36").split(",")]
amp, hz = np.repeat(amps, len(rates)), np.tile(rates, len(amps)); n = len(amp); LEN = 1.59
def program(t, mo): mo.fixed[:] = hz; mo.fixed_amp[:] = amp; mo.hz[:] = hz
L = fly(n, 80, program)
print("size  Hz  | m/s  line Hz | speed +-%  nod +-deg  heave +-lengths  mean pull deg  maxAoA")
for j in range(n):
    per = int(round(60 / hz[j])); q, one = slice(-5 * per, None), slice(-per, None); U = L["u"][q, j].mean()
    y = L["y"][one, j] - np.polyval(np.polyfit(np.arange(per), L["y"][one, j], 1), np.arange(per))
    print("%.2f %.2f | %.2f  %.3f | %6.1f %9.1f %12.3f %12.1f %9.1f" % (amp[j], hz[j], U, M.beat_hz(U / LEN), 100 * np.ptp(L["u"][one, j]) / 2 / max(U, .01), np.degrees(np.ptp(L["pitch"][one, j])) / 2,
          np.ptp(y) / 2 / LEN, np.degrees(L["pull"][q, j].mean()), np.degrees(L["alpha"][q, j].max())))
