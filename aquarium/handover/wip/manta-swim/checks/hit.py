"""Thrown at a wall: mantas half a metre from the glass, heading in at every angle, lying every way, at a cruise, with no steering at all. Does any part of the
drawn body pass the glass, and does the glass ever throw one (it may only stop it)?   Usage: hit.py [seconds]"""
import os, sys, numpy as np
from aquarium.tools import bigtank_behave as B, bigtank_manta_swim as MS, bigtank_tank
T = float(sys.argv[1]) if len(sys.argv) > 1 else 8
cases = [(inn, bank, pitch, span) for inn in (15, 45, 90) for bank in (-80, -40, 0, 40, 80, 150) for pitch, span in ((0, 3.0), (35, 2.4))]
tank = {"floor": bigtank_tank.panes()[1] - 4, "surface": 6.0, "glass": [-6, 6]}; ms = []
for inn, bank, pitch, span in cases:
    yaw = np.pi / 2 + np.radians(inn); m = MS.SwimManta([0, .5, -1.0], yaw, span, 1, .5, .78, "reef"); m.room = (-60, 60, -60)
    m.pitch, m.bank = np.radians(pitch), np.radians(bank); m.A = B.turn(yaw, m.pitch, m.bank); m.pos = np.array([0, .5, 0.0]); m.pos[2] = -.45 - m.hull()[:, 2].max(); ms.append(m)
if os.environ.get("OFF"): MS.Water._hard = lambda self, dt, push: None
if os.environ.get("SHOW"):
    hard = MS.Water._hard
    def shown(self, dt, push):
        b = push.copy(); hard(self, dt, push); j = int(os.environ["SHOW"]); a = slice(j * self.per, (j + 1) * self.per)
        if shown.n < 14: shown.n += 1; print("  step", shown.n, "body z %.3f v %s spin %s | skin z %.3f | the wall pushes %s N, all else %s N" % (self.swim.X[j, 2], np.round(self.swim.xi[j, :3], 2), np.round(self.swim.xi[j, 3:], 2), self.mantas[j].hull()[:, 2].max(), np.round((push - b)[a].sum(0), 1), np.round(b[a].sum(0), 1)))
    shown.n = 0; MS.Water._hard = shown
w = MS.Water(ms, tank, 1); n = len(ms); part = [None] * len(ms); past, fast, spin, out, dead = np.full(n, -9.0), np.zeros(n), np.zeros(n), np.zeros(n), {}
for i in range(int(T * 60)):
    for m in ms: m.want = (0.0, m.base, 0.0, 0.0, False, 1.0, 0.0, 0.0)
    try: w.step(1 / 60)
    except Exception as e: print("BLEW UP at %.2f s: %r" % (i / 60, e)); break
    xi = w.swim.xi; fast = np.maximum(fast, np.linalg.norm(xi[:, :3], axis=1)); spin = np.maximum(spin, np.linalg.norm(xi[:, 3:], axis=1)); out = np.maximum(out, -xi[:, 2])
    for j in range(n):
        if j not in dead and (not np.isfinite(xi[j]).all() or fast[j] > 4): dead[j] = i / 60
    for j, m in enumerate(ms):
        H = m.hull()[:, 2]; k = int(H.argmax())
        if H[k] > past[j]: past[j], part[j] = H[k], (B._coarse()[k].round(2).tolist(), round(i / 60, 2))
print("%d throws, %.0f s: furthest past the glass %+.3f m; past it at all: %d; fastest %.2f m/s, spun %.2f rad/s, thrown back at most %.2f m/s; gone wild: %s" % (n, T, np.nanmax(past), (past > 0).sum(), np.nanmax(fast), np.nanmax(spin), np.nanmax(out), {cases[j]: round(t, 2) for j, t in dead.items()}))
for j in np.argsort(-np.nan_to_num(past, nan=99))[:12]: print("   in %d bank %d pitch %d span %.1f: past %+.3f, fastest %.2f, spun %.2f, by its point %s" % (*cases[j], past[j], fast[j], spin[j], part[j]))
