"""One manta of the whole tank on its own wings, every `every` seconds: what it is doing, where it is, what it asks and what its wings are set to.
Usage: world_trace.py manta from to [every] [propel] [event@second,...]
(an event is a World.event name, manta_sweep manta_bank manta_climb: the first free manta takes it)"""
import sys
import numpy as np
from aquarium.service.world import bigtank
j, t0, t1 = int(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3])
every, propel = (float(sys.argv[4]) if len(sys.argv) > 4 else 2.0), (sys.argv[5] if len(sys.argv) > 5 else "manta")
w = bigtank.World(None, 3, propel=propel)
ma = [a for a, s in zip(w.animals, w.kind) if s["make"] == "manta"]
water = next(x for x in w.waters if hasattr(x, "wings")); mo, wg = water.motor, water.wings; m = ma[j]; worst = 0.0
events = sorted((float(e.split("@")[1]), e.split("@")[0]) for e in (sys.argv[6].split(",") if len(sys.argv) > 6 else []))
for i in range(int(t1 * 60)):
    while events and i / 60 >= events[0][0]:
        print("   event", events[0][1], "taken" if w.event(events[0][1]) else "not taken (asked once)"); events.pop(0)
    w.step(); worst = max(worst, water.pressed)
    if i / 60 >= t0 and i % int(every * 60) == 0:
        print("%5.1f %-6s%d at %+5.1f %+5.2f %+5.1f | head %+4.0f speed %.2f pitch %+4.0f bank %+4.0f | asks turn %+5.1f climb %+4.0f bank %+4.0f %s | give %.2f sweep %+.2f twist %+.2f pull %+.2f beat %.2f Hz | wall %5.0f N" % (
            i / 60, m.do, m.stage, *m.pos, np.degrees(m.yaw), m.speed, np.degrees(m.pitch), np.degrees(m.bank), np.degrees(m.want[0]), np.degrees(m.want[2]), np.degrees(m.want[3]),
            "glide" if m.want[4] else "     ", mo.give[j], mo.lean[j], wg.roll_trim[j], wg.pitch_trim[j], mo.hz[j], worst))
        worst = 0.0
