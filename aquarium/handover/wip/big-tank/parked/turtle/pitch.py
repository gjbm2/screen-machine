"""What pitches it: gets up to speed, then holds one thing for 6 s with the reflex off, and reads the pitch."""
import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS, bigtank_turtle as T
from aquarium.service.world import swim as W
dt = 1 / 60; who = np.array([0])
def run(name, beating, look_up, air, trim=None, lookx=0.0):
    keep = T.TRIM
    p, b, w, m = TS.alone()
    for i in range(int(22 / dt)):
        m.speed[:] = 5.0 if i * dt < 18 else 0.0; m.sense(w, who, dt); m.act(dt); w.step(dt)
    if trim is not None: T.TRIM = trim
    out = []
    for i in range(int(6 / dt)):
        if beating: b.phase += dt / T.BEAT
        b.held += ((0.0 if beating else 1.0) - b.held) * min(dt / .45, 1)
        b.look[:, 1] += (look_up - b.look[:, 1]) * min(dt / .5, 1); b.look[:, 0] += (lookx - b.look[:, 0]) * min(dt / .5, 1)
        b.effort[:] = 1; b.rudder[:] = 0
        w.sink[who] = air * TS.LUNGS * b.mass * W.G
        b.shape(w, who, dt); w.step(dt)
        R = w.R[0]; fwd = -R[:, 2]
        out.append((np.degrees(np.arcsin(fwd[1])), w.xi[0, :3] @ fwd, w.xi[0, 1], np.degrees(np.arcsin(R[1, 0])), np.degrees(np.arctan2(fwd[0], -fwd[2]))))
    o = np.array(out); T.TRIM = keep
    print("%-46s pitch at 1,2,4,6 s: %+5.1f %+5.1f %+5.1f %+5.1f | speed %.2f -> %.2f | rise at 6 s %+.3f | roll %+5.1f heading %+6.1f" % (name, o[59, 0], o[119, 0], o[239, 0], o[-1, 0], o[0, 1], o[-1, 1], o[-1, 2], o[-1, 3], o[-1, 4]))
run("glide, nothing", False, 0, 0)
run("glide, look up .4 (head, hind, trim)", False, .4, 0)
run("glide, look up .4, no trim", False, .4, 0, (0, 0))
run("glide, look down .4", False, -.4, 0)
run("glide, light lungs only", False, 0, -.5)
run("glide, heavy lungs only", False, 0, .5)
run("beating, nothing", True, 0, 0)
run("beating, look up .4", True, .4, 0)
run("beating, look up .4, no trim", True, .4, 0, (0, 0))
run("beating, look down .4", True, -.4, 0)
run("glide, look right .4", False, 0, 0, None, .4)
run("glide, look right .4, no trim", False, 0, 0, (0, 0), .4)
run("beating, look right .4", True, 0, 0, None, .4)
run("beating, look right .4, no trim", True, 0, 0, (0, 0), .4)
