"""A manta put nose on to the glass, stopped, low over the sand (where it should never be): whether and how fast it gets itself off.
Usage: stuck.py [degrees in from along the glass] [height]"""
import sys, numpy as np
from aquarium.tools import bigtank_manta_swim as MS, bigtank_tank
ang, y0 = (float(sys.argv[1]) if len(sys.argv) > 1 else 60.0), (float(sys.argv[2]) if len(sys.argv) > 2 else -.9)
tank = {"floor": bigtank_tank.panes()[1], "surface": 3.35}
yaw = np.radians(90 + ang)                                           # going +x and in at the glass
for ang in (20, 40, 60, 80, 90):
    yaw = np.radians(90 + ang); sense = 1
    m = MS.SwimManta((0.0, y0, -1.15), yaw, 3.0, sense, .35, .78, "reef"); m.speed = .08
    w = MS.Water([m], tank); dt = 1 / 60; clear = None; hard = 0.0; press = 0; rows = []
    for i in range(int(60 / dt)):
        m.step(dt); w.step(dt); hard = max(hard, w.pressed); press += w.pressed > 1
        if i % 300 == 0: rows.append("%2.0fs at %+.1f %+.2f %+.2f head %+4.0f pitch %+3.0f bank %+3.0f speed %.2f" % (i * dt, *m.pos, np.degrees(m.yaw), np.degrees(m.pitch), np.degrees(m.bank), m.speed))
        if clear is None and m.pos[2] < -3.0 and m.speed > .5 and i > 120: clear = i * dt
    print("%d deg in: %s; walls pressed for %.1f s, hardest %.0f N" % (ang, ("clear of the glass (3 m off, swimming) after %.1f s" % clear) if clear else "NOT clear in 60 s", press * dt, hard))
    for r in rows[:7]: print("      " + r)
