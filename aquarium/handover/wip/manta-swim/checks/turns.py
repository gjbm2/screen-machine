"""Turning away from a wall, for several settings of the motor at once: how much further in its middle goes before it is going away, for a wall
met at 15 .. 90 degrees; the least kind of four places in the beat; from level flight, and from a hard turn the other way.
Usage: turns.py [scan | one]      (one: the motor as it is, and what a dive and a climb take to undo)"""
import sys, numpy as np
from bench import fly
SETS = [dict(), dict(roll_rate=.8), dict(roll_rate=1.), dict(turn_bank=.8), dict(turn_bank=.8, roll_rate=.8), dict(yaw_gain=1.3), dict(k_yaw=.8)]
if len(sys.argv) < 2 or sys.argv[1] == "one": SETS = [dict()]
names = sorted({k for s in SETS for k in s}); from aquarium.tools.bigtank_manta_swim import _GAINS
n = len(SETS) * 8; dt = 1 / 60; T0 = np.tile([24, 25.1, 26.2, 27.3], len(SETS) * 2); back = np.tile(np.repeat([0, 1], 4), len(SETS))
gains = {k: np.repeat([s.get(k, _GAINS[k]) for s in SETS], 8) for k in names}
def program(t, mo): mo.turn[:] = np.where(t >= T0, .28, np.where((back == 1) & (t >= T0 - 9), -.28, 0))
L = fly(n, 58, program, gains); ANG = np.radians([15, 30, 45, 60, 75, 90])
print("metres further in at 15 30 45 60 75 90 deg (worst of four beats) | seconds to turn 90 deg | height gained or lost, 12 s")
for s, S in enumerate(SETS):
    for b, what in ((0, "from level     "), (1, "from a turn away")):
        far, sec, dy = np.zeros(6), 0, []
        for j in range(s * 8 + b * 4, s * 8 + b * 4 + 4):
            i0 = int(T0[j] / dt); i1 = i0 + int(30 / dt); h0 = L["head"][i0, j]; d = np.stack([L["x"][i0:i1, j] - L["x"][i0, j], L["z"][i0:i1, j] - L["z"][i0, j]], 1)
            ahead, left = np.array([np.sin(h0), -np.cos(h0)]), np.array([-np.cos(h0), -np.sin(h0)])
            far = np.maximum(far, [(d @ (np.sin(a) * ahead + np.cos(a) * left)).max() if np.degrees(a) > 20 else (d @ (np.sin(a) * ahead + np.cos(a) * left))[: int(12 / dt)].max() for a in ANG])
            sec = max(sec, np.argmax(L["head"][i0:i1, j] - h0 > np.pi / 2) * dt or 99); dy.append(L["y"][i0 + 720, j] - L["y"][i0, j])
        print("%s %s | %.1f | %+.1f..%+.1f   %s" % (what, " ".join("%.2f" % v for v in far), sec, min(dy), max(dy), S))
if len(SETS) == 1:
    D = [-.2, -.35, -.5, .2, .35, .5]; m = 24
    def dive(t, mo): v = np.repeat(D, 4); t1 = np.tile([36, 37.1, 38.2, 39.3], 6); mo.climb[:] = np.where(t < 24, 0, np.where(t < t1, v, -.3 * np.sign(v)))
    L = fly(m, 60, dive); t1 = np.tile([36, 37.1, 38.2, 39.3], 6)
    for k, v in enumerate(D):
        far, was = 0, 0
        for j in range(4 * k, 4 * k + 4):
            i = int(t1[j] / dt); q = (L["y"][i : i + 900, j] - L["y"][i, j]) * np.sign(v); far, was = max(far, q.max()), was + np.degrees(L["pitch"][i - 240 : i, j].mean()) / 4
        print("asked %+.0f deg, going at %+.0f: undone it goes %.2f m further %s" % (np.degrees(v), was, far, "down" if v < 0 else "up"))
