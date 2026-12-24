"""How far the flippers can pitch it: up to speed, then the head held up or down for 10 s (reflex off), for a few sizes of the trim."""
import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS, bigtank_turtle as T
from aquarium.service.world import swim as W
dt = 1 / 60; who = np.array([0])
def run(name, beating, look_up, trim, meta):
    keep = T.TRIM, TS.METACENTRE
    TS.METACENTRE = meta
    p, b, w, m = TS.alone()
    for i in range(int(20 / dt)):
        m.speed[:] = 5.0 if i * dt < 18 else 0.0; m.sense(w, who, dt); m.act(dt); w.step(dt, push=m.push())
    T.TRIM = trim
    out = []
    for i in range(int(12 / dt)):
        if beating: b.phase += dt / T.BEAT
        b.held += ((0.0 if beating else 1.0) - b.held) * min(dt / .45, 1)
        b.look[:, 1] += (look_up - b.look[:, 1]) * min(dt / .5, 1); b.look[:, 0] *= .9
        b.effort[:] = 1; b.rudder[:] = 0; w.sink[who] = 0
        b.shape(w, who, dt); w.step(dt)
        fwd = -w.R[0][:, 2]
        out.append((np.degrees(np.arcsin(fwd[1])), w.xi[0, :3] @ fwd, w.xi[0, 1]))
    o = np.array(out); T.TRIM, TS.METACENTRE = keep
    print("%-9s look %+.1f trim %.1f metacentre %.3f: pitch at 2,4,6 s %+5.1f %+5.1f %+5.1f, mean 6-12 s %+5.1f (from %+5.1f to %+5.1f) | speed %.2f | rise %+.3f" %
          (name, look_up, trim[1], meta, o[119, 0], o[239, 0], o[359, 0], o[360:, 0].mean(), o[360:, 0].min(), o[360:, 0].max(), o[360:, 1].mean(), o[360:, 2].mean()))
for meta in (.007,):
    for trim in (.7,):
        for beating in (True, False):
            for look in (.5, -.5):
                run("beating" if beating else "gliding", beating, look, (.45, trim), meta)
