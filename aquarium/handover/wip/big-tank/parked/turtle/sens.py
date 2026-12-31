"""What the stride hangs on: beating without a pause at the measured rate, one number changed at a time."""
import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS, bigtank_turtle as T
dt = 1 / 60; who = np.array([0]); base = {k: getattr(TS, k) for k in ("BODY_DRAG", "STALL", "SLOPE", "PLATE", "CROSS")}
def run(**kw):
    for k, v in base.items(): setattr(TS, k, v)
    for k, v in kw.items(): setattr(TS, k, v)
    p, b, w, m = TS.alone(); m.slow = m.quick = 1.0
    n = int(42 / dt); u = np.zeros(n)
    for i in range(n):
        m.speed[:] = 5.0; m.sense(w, who, dt); m.act(dt); w.step(dt, push=m.push()); u[i] = w.xi[0, :3] @ -w.R[0][:, 2]
    s = u[-int(2 * T.BEAT / dt):]
    print("%-28s %.3f m/s = %.2f shell lengths a beat; within a beat %.3f to %.3f" % (kw or "as it stands", s.mean(), s.mean() * T.BEAT, s.min(), s.max()), flush=True)
run(); run(BODY_DRAG=.12); run(STALL=1.5); run(SLOPE=6.0); run(SLOPE=6.0, STALL=1.5, BODY_DRAG=.12)
