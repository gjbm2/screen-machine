"""Does it ever end at a wall? Many mantas, each as if alone in the coming room, each made to dodge hard at random (as another animal in its way makes it): any
way, for 2 to 5 s, every 6 to 16 s. Faults as the coordinator's: slower than .25 m/s, or a part within 5 cm of a wall for more than 5 s; and how far past the glass anything
came. And the forecast's honesty: the water it said would be left when the wall rule first acted, against the water that was.
Usage: stress.py [seconds] [n] [seed]      CALM=1: no dodges; MANTA=file: another version of bigtank_manta_swim.py"""
import os, sys, numpy as np
if os.environ.get("MANTA"):
    import importlib.util, aquarium.tools as _t
    _s = importlib.util.spec_from_file_location("aquarium.tools.bigtank_manta_swim", os.environ["MANTA"]); _m = importlib.util.module_from_spec(_s); sys.modules[_s.name] = _m; _s.loader.exec_module(_m); _t.bigtank_manta_swim = _m
from aquarium.service.world.bigtank import _on_ring
from aquarium.tools import bigtank_manta_swim as MS, bigtank_open as O, bigtank_tank
np.seterr(all="raise", under="ignore"); T, n, seed = float(sys.argv[1]) if len(sys.argv) > 1 else 150, int(sys.argv[2]) if len(sys.argv) > 2 else 16, int(sys.argv[3]) if len(sys.argv) > 3 else 1
class Dodge:
    """In the look ahead's place: now and then somebody is in the way."""
    def __init__(self, s): self.r = np.random.default_rng([seed, s]); self.left, self.next, self.t, self.c = 0.0, self.r.uniform(4, 16), 0.0, 0.0
    def steer(self, a, turn, climb):
        self.next -= 1 / 60; self.left -= 1 / 60
        if self.next < 0: self.left, self.next = self.r.uniform(2, 5), self.r.uniform(6, 16); self.t, self.c = self.r.choice([-1, 1]) * self.r.uniform(.6, 1) * a.hardest, self.r.uniform(-1, 1) * a.steepest
        return (self.t, self.c) if self.left > 0 and not os.environ.get("CALM") else (turn, climb)
tank = {"floor": bigtank_tank.panes()[1], "surface": 3.35, "glass": [-6, 6]}; rng = np.random.default_rng([seed, 7]); ms = []
for j in range(n):
    sense, span = (1, -1)[j % 2], (3.0, 2.4)[j // 2 % 2]; pos, yaw = _on_ring(MS.LAPS, 1.0, 2 * np.pi * (j * .618 % 1), sense, float(rng.uniform(0, 1)))
    m = MS.SwimManta(pos, yaw, span, sense, pos[1], .78 if span == 3 else .70, "reef"); m.room = (-11.75, 11.75, -22.5); m.ahead = Dodge(j); ms.append(m)
w = MS.Water(ms, tank, seed); x0, x1, back = ms[0].room
slow, near, past = np.zeros(n), np.zeros(n), np.full(n, -9.0); worst_slow, worst_near = np.zeros(n), np.zeros(n); log = [[] for _ in ms]; acts = [None] * n; honest = []; f_ = [(9, 9)] * n; walled = lean = pressed = off = 0; said = {}
last = O.last
def spy(*a):
    r = last(*a)
    if len(a) < 13: said["now"] = r
    return r
O.last = spy
full, full_, hard = np.zeros(n), np.zeros(n), []
for i in range(int(T * 60)):
    for j, m in enumerate(ms):
        said.clear(); m.step(1 / 60); f = f_[j] = said.get("now", (9, 9)); walled += m.walled > .02; off += m.off > 0
        if m.walled > .02 and acts[j] is None: acts[j] = [i / 60, max(f), 9.0, np.degrees(m.bank), m.speed, np.degrees(m.pitch)]
        elif acts[j] is not None and m.walled <= 0 and i / 60 - acts[j][0] > 6: honest.append(acts[j]); acts[j] = None
    for j, m in enumerate(ms):
        full[j] = full[j] + 1 / 60 if abs(m.want[0]) > .27 and m.want[0] * full_[j] >= 0 else 0.0; full_[j] = m.want[0]
        if full[j] > 0: S = w.motor.S; hard.append((full[j], m.w * np.sign(m.want[0]), abs(m.bank), S["uq"][j], abs(S["bend"][j]), m.span, m.pitch, abs(S["slip"][j]), abs(S["due"][j]) if "due" in S.dtype.names else 0, abs(w.wings.roll_trim[j]), abs(w.wings.pitch_trim[j]), .5 * (w.wings.left[j] + w.wings.right[j]), S["hz"][j], m.want[2] - m.pitch))
    w.step(1 / 60); lean += sum(abs(m.bank) > np.radians(25) for m in ms); pressed += (w.press > 1).sum()
    if i % 6 == 0:
        for j, m in enumerate(ms):
            H = m.hull()[:, :3]; past[j] = max(past[j], H[:, 2].max()); gap = min(-H[:, 2].max(), H[:, 2].min() - back, H[:, 0].min() - x0, x1 - H[:, 0].max())
            if acts[j] is not None: acts[j][2] = min(acts[j][2], gap)
            near[j] = near[j] + .1 if gap < .05 else 0.0; slow[j] = slow[j] + .1 if m.speed < .25 else 0.0
            worst_near[j], worst_slow[j] = max(worst_near[j], near[j]), max(worst_slow[j], slow[j])
            if i % 60 == 0: log[j].append("%3d s at %+5.1f %.1f %5.1f head %+4.0f u %.2f pitch %+3.0f bank %+3.0f gap %+.2f asks %+.2f %+.2f walled %.1f off %.0f way %+.0f left %+.1f right %+.1f" % (i / 60, *m.pos, np.degrees(np.arctan2(np.sin(m.yaw), np.cos(m.yaw))), m.speed, np.degrees(m.pitch), np.degrees(m.bank), gap, m.want[0], m.want[2], m.walled, m.off, m.way_out, *f_[j]))
bad = [j for j in range(n) if worst_near[j] > 5 or worst_slow[j] > 0]
print("%d mantas, %.0f s, seed %d: FAULTS %d (at a wall over 5 s: %d; ever slower than .25 m/s: %d); furthest past the glass %+.3f m, nearest median %.2f" % (n, T, seed, len(bad), (worst_near > 5).sum(), (worst_slow > 0).sum(), past.max(), -np.median(past)))
h = np.array(honest)
if len(h): print("forecast when the rule began to act, against the least water there was: %d times; it came nearer than said by: median %+.2f m, 90%% %+.2f, worst %+.2f; skin within .1 m of a wall %d times" % (len(h), *np.percentile(h[:, 1] - h[:, 2], [50, 90, 100]), (h[:, 2] < .1).sum()))
print("wall rule %.1f%%, pressed %.2f%%, getting off a wall %.2f%%, lean over 25: %.0f%%" % tuple(100 * v / n / (T * 60) for v in (walled, pressed, off, lean)))
for j in bad[:4]:
    print("manta %d (%.1f m): at a wall %.1f s, slow %.1f s" % (j, ms[j].span, worst_near[j], worst_slow[j]))
    a = next((q for q, s in enumerate(log[j]) if float(s.split("gap ")[1].split()[0]) < .05), 10); print("   " + "\n   ".join(log[j][max(a - 12, 0) : a + 5]))

G = np.array(hard); print("its hardest turn, by seconds since it asked it: rate | bank uq bend pitch slip due twist pull size hz climb-pitch | times")
for lo, hi in ((0, 1), (1, 2), (2, 3), (3, 5), (5, 8), (8, 12), (12, 30)):
    g = G[(G[:, 0] >= lo) & (G[:, 0] < hi)]
    if len(g): print("  %2d-%2d s: %.3f (10%% %.3f) | %3.0f %.2f %.3f %+3.0f %.2f %.3f %.2f %.2f %.2f %.2f %+.2f | %d" % (lo, hi, g[:, 1].mean(), np.percentile(g[:, 1], 10), np.degrees(g[:, 2].mean()), g[:, 3].mean(), g[:, 4].mean(), np.degrees(g[:, 6].mean()), g[:, 7].mean(), g[:, 8].mean(), g[:, 9].mean(), g[:, 10].mean(), g[:, 11].mean(), g[:, 12].mean(), g[:, 13].mean(), len(g) // 60))
