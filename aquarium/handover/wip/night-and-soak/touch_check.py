"""Who touches rock in the fast day of test_night.py's test_a_whole_day_at_speed, and what it was doing. touch_check.py [seed] [folder of another reef.json and reef_sdf.npz]"""
import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[4]))
import numpy as np
import smconfig
from aquarium.service import config, protocol as P
from aquarium.service.daylight import Day
from aquarium.service.world.sim import World
seed, seconds = int(sys.argv[1]) if len(sys.argv) > 1 else 11, 170
day = Day(smconfig.read_data(config.SCENE_DIR / "day.yaml"))
w = World(sys.argv[2] if len(sys.argv) > 2 else config.built_scene(), seed)
a, B, hits = w.animals, np.array([0.47, 0.25, 0.0, -0.25, -0.45]), {}
events = ["shark", "fusiliers", "trevally", "shark", "startle", "surgeonfish"]
for n in range(seconds * 60):
    if events and n % (25 * 60) == 60:
        w.event(events.pop(0))
    w.set_night(float(day._at("night", (12 + 24 * w.t / seconds) % 24)))
    w.step()
    on = np.flatnonzero(a.active)
    q = w.terrain.sample(a.pos[on, None] + B[:, None] * (a.L[on, None] * P.heading(a.yaw[on], a.pitch[on]))[:, None])[0]
    for r in np.flatnonzero(q.min(1) < 0):
        i = int(on[r])
        h = hits.setdefault(i, dict(kind=w.cast.species[w.cast.sp[i]]["name"], ticks=0, first=round(w.t, 1), worst=0.0, asleep=0, modes=set()))
        h["ticks"] += 1
        h["asleep"] += int(a.asleep[i])
        h["worst"] = min(h["worst"], round(float(q[r].min()), 4))
        h["modes"].add(int(w.brain.mode[i]))
print("seed", seed, "animals that touched", len(hits))
for i, h in sorted(hits.items(), key=lambda t: -t[1]["ticks"]):
    print(i, h)
