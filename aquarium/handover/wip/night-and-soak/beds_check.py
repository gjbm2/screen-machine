"""Which sleepers can a window see, and why? Real reef, the live windows. beds_check.py [seed] [folder of another reef.json and reef_sdf.npz]"""
import collections, sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[4]))
import numpy as np
from aquarium.service import config, views
from aquarium.service.world import EVENTS
from aquarium.service.world.sim import World
seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
w = World(sys.argv[2] if len(sys.argv) > 2 else config.built_scene(), seed, list(views.windows(strength=0.5).values()))
w.programme.next = dict.fromkeys(EVENTS, np.inf)
N, a = w.night, w.animals
names = np.array([s["name"] for s in w.cast.species])[w.cast.sp]
s = N.sleeps
C = lambda m: dict(collections.Counter(names[m].tolist()))
bed = w.windows.shows(N.own[0], w.terrain) & s
print("chosen beds in sight", bed.sum(), "of", s.sum(), C(bed), flush=True)
for _ in range(300): w.step()
w.set_night(1.0)
for _ in range(90 * 60): w.step()
seen = w.windows.shows(a.pos, w.terrain) & a.asleep
moved = np.linalg.norm(N.bed - N.own[0], axis=1) > 0.01
print("asleep", a.asleep.sum(), "in sight", seen.sum(), C(seen))
print("  bed was chosen in sight", (seen & bed).sum(), C(seen & bed))
print("  gave up the way and lay down elsewhere", (seen & moved).sum(), C(seen & moved), "| of all sleepers", moved[s].sum())
print("  in its own hidden bed but the body shows", (seen & ~bed & ~moved).sum(), C(seen & ~bed & ~moved))
print("awake abed", C(N.abed & ~a.asleep))
