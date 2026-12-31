"""The world with the turtle on its own flippers: 60 s of cruise, then each of its behaviours asked for, with what happened."""
import sys, time
import numpy as np
from aquarium.service.world import bigtank
w = bigtank.World(None, 3, propel="turtle")
t = [a for a in w.animals if getattr(a, "kind", "") == "turtle"][0]
print("turtle:", type(t).__name__, "waters", len(w.waters), "floor %.2f surface %.2f" % (w.tank["floor"], w.tank["surface"]), flush=True)
old = bigtank.World(None, 3); print("default world waters:", len(old.waters), type([a for a in old.animals if getattr(a, "kind", "") == "turtle"][0]).__name__, flush=True)
water = [x for x in w.waters if hasattr(x, "turtles")][0]
c = time.process_time(); seen = set(); last = None; hi = -9; lo = 9; near = -9; pressed = 0
asks = {5: sys.argv[1] if len(sys.argv) > 1 else "turtle_breathe"}
T_end = float(sys.argv[2]) if len(sys.argv) > 2 else 200
for i in range(int(T_end * 60)):
    sec = i / 60
    if sec in asks: print("  asked", asks[sec], "->", w.event(asks[sec]), flush=True)
    w.step()
    state = (t.do, t.stage)
    hi, lo, near, pressed = max(hi, t.pos[1]), min(lo, t.pos[1]), max(near, t.pos[2]), max(pressed, water.pressed)
    if state != last:
        print("  %6.1f s  %s %d   at (%.2f, %.2f, %.2f) speed %.2f pitch %+.0f" % (sec, *state, *t.pos, t.speed, np.degrees(t.pitch)), flush=True); last = state
    if i % 600 == 0:
        print("  %6.1f s  %s %d   at (%.2f, %.2f, %.2f) speed %.2f pitch %+.0f yaw %+.0f beating %s air %+.2f down %s" % (sec, *state, *t.pos, t.speed, np.degrees(t.pitch), np.degrees(t.yaw), not t.gliding, water.reflex.air[0], t.down), flush=True)
    assert np.isfinite(t.pos).all()
print("highest %.2f (surface %.2f), lowest %.2f (floor %.2f), nearest the glass z %.2f, hardest wall push %.0f N; processor %.1f ms a world step" % (hi, w.tank["surface"], lo, w.tank["floor"], near, pressed, (time.process_time() - c) / (T_end * 60) * 1e3))
