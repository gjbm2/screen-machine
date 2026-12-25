"""Why a sweep does or does not come off. Many mantas, each as if alone, told again and again to sweep: for each start, where it began and what it picked;
for each end, whether it lay over (how far, how near) or let go, and why. Usage: sweeps.py [seconds] [n]   (coming room)"""
import sys, numpy as np
from aquarium.service.world.bigtank import _on_ring
from aquarium.tools import bigtank_manta_swim as MS, bigtank_tank
T, n = float(sys.argv[1]) if len(sys.argv) > 1 else 150, int(sys.argv[2]) if len(sys.argv) > 2 else 12
tank = {"floor": bigtank_tank.panes()[1], "surface": 3.35, "glass": [-6, 6]}; rng = np.random.default_rng(7); ms = []
for j in range(n):
    sense, span = (1, -1)[j % 2], (3.0, 2.4)[j // 2 % 2]; pos, yaw = _on_ring(MS.LAPS, 1.0, 2 * np.pi * (j * .618 % 1), sense, float(rng.uniform(0, 1)))
    m = MS.SwimManta(pos, yaw, span, sense, pos[1], .78 if span == 3 else .70, "reef"); m.room = (-11.75, 11.75, -22.5); ms.append(m)
w = MS.Water(ms, tank, 5); was = [None] * n; lines = []; front = 0; wait = 0; urges = 0; rolled = 0; lean = []; pressed = 0; rest = 0; walled = 0
at = {}
for i in range(int(T * 60)):
    for j, m in enumerate(ms):
        if not m.plan and m.do == "lap" and i % 60 == j: m.tell("sweep", 1); urges += 1
        m.step(1 / 60)
        front += m.pos[2] > -4.8; wait += m.do == "lap"
        a = was[j]
        if m.do == "sweep" and a is None: was[j] = a = dict(t=i / 60, x=m.pos[0], z=m.pos[2], s=m.arg, inn=np.degrees(MS._inward(m.yaw)), wall=0.0, dodge=0.0, bank=0.0, belly=9.0, leg=2, skin=9.0, sb=0.0, sx=0.0)
        if a is not None and m.do == "sweep":
            a["wall"] = max(a["wall"], m.walled); pass
            if i % 6 == 0:
                h = -float(m.hull()[:, 2].max())
                if h < a["skin"]: a["skin"], a["sb"], a["sx"] = h, np.degrees(m.bank), m.pos[0]
            if abs(np.degrees(m.bank)) > a["bank"]: a["bank"], a["belly"], a["at"] = abs(np.degrees(m.bank)), -(m.pos[2] - m.A[2, 1] * .08 * m.bl), m.pos[0]
        elif a is not None:
            r = a["leg"] == 2; rolled += r
            lines.append("%2d %.1fm from %3.0f s: x %+.1f z %.1f in %+3.0f | %4.1f s | %s | nearest skin %.2f m (bank %+.0f, x %+.1f) | wall %.1f" % (j, m.span, a["t"], a["x"], a["z"], a["inn"], i / 60 - a["t"],
                "LAY OVER %.0f deg, belly %.2f m off, at x %+.1f" % (a["bank"], a["belly"], a["at"]) if r else "let go at x %+.1f z %.2f in %+.0f u %.2f" % (m.pos[0], m.pos[2], np.degrees(MS._inward(m.yaw)), m.speed), a["skin"], a["sb"], a["sx"], a["wall"])); was[j] = None
    w.step(1 / 60); pressed += (w.press > 1).sum()
    for j in np.nonzero(w.press > 1)[0]:
        if i - at.get(j, -999) > 60: print('  pressed: %2d at %3.0f s, %s near %d x %+.1f z %.1f in %+4.0f bank %+3.0f walled %.1f u %.2f' % (j, i / 60, ms[j].do, ms[j].nearing, ms[j].pos[0], ms[j].pos[2], np.degrees(MS._inward(ms[j].yaw)), np.degrees(ms[j].bank), ms[j].walled, ms[j].speed))
        at[j] = i
    lean.append([abs(m.bank) for m in ms]); rest += sum(m.held > .5 for m in ms); walled += sum(m.walled > .02 for m in ms)
print("\n".join(lines)); print("%d urges, %d starts, %d lay over; in the front 4.8 m %.0f%% of the time; a manta lies over %.1f times in ten minutes if it always wants to" % (urges, len(lines), rolled, 100 * front / n / (T * 60), rolled / n / T * 600))
print("all of it: lean over 25 deg %.0f%%, resting %.0f%%, wall rule %.1f%%, pressed %.2f%%" % (100 * (np.array(lean) > np.radians(25)).mean(), 100 * rest / n / (T * 60), 100 * walled / n / (T * 60), 100 * pressed / n / (T * 60)))
