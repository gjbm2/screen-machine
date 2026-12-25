"""One moment of a scene's animals, for private_engine --play: two plug-ins are then given the very same picture to draw.

    aquarium/tools/builder_cpu.sh python aquarium/handover/wip/hdr/record.py SCENE OUT.pkl [--secs 20] [--boat]

Without --boat the world is stepped --secs and its last state kept. --boat (the reef): the last 5 s of the boat's start, from its engine's first turn on.
"""
import argparse
import pickle
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
import numpy as np  # noqa: E402
from aquarium.service import config, protocol as P, views  # noqa: E402
from aquarium.service.world import runner, saved  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("scene")
ap.add_argument("out")
ap.add_argument("--secs", type=float, default=20.0)
ap.add_argument("--boat", action="store_true")
a = ap.parse_args()
e = config.EXHIBITS[a.scene]
win = views.windows(strength=0.5 if e.eye_strength is None else e.eye_strength, scale=e.scale, eye_back=e.eye_back, eye_drop=e.eye_drop, around=e.around)
seen = [win[k] for k in ("devtest-l", "devtest-r")]
r = runner.WorldRunner(config.built_scene(), 1, seen, world=e.world, cast=e.cast, events=e.events)
w = saved.world(e.world, runner.load(e.world), config.built_scene(), 1, seen, 0.0)
for _ in range(round(a.secs * 60)):
    w.step()
msgs, note = [], ""
if a.boat:
    b = w.boat
    w.event("boat")
    assert b.state, "it may not come now"
    while b.state != 2:                     # LYING
        w.step()
    b.until = w.t + 0.5                     # not for minutes
    while b.state == 2:
        w.step()
    while b.state == 3 and b.on < 5.0:
        w.step()
        msgs.append(w.message(seq=0, time=0.0, epoch=1))
    note = f"the boat at {b.pos.round(2).tolist()}, its stop {b.stop:.2f}, propeller {b.rps:.1f} a second"
else:
    msgs = [w.message(seq=0, time=0.0, epoch=1)]
epoch, rows = r.roster()
Path(a.out).write_bytes(pickle.dumps(dict(scene=a.scene, species=r.species(), roster=P.pack_roster(np.asarray(rows), epoch=1), msgs=msgs)))
print(a.scene, len(msgs), "states of", len(msgs[0]), "bytes,", len(rows), "animals", note)
