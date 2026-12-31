"""What rolls it: from a level cruise a control is set and held; the bank after 1, 2, 3, 4 s, how far its heading and speed went meanwhile.
Four places in the beat, averaged. Usage: roll.py"""
import numpy as np
from bench import fly
rows = [(t, 0, 0) for t in (.1, .2, .35, .5, .8)] + [(0, l, 0) for l in (.15, .3, .5)] + [(0, -l, 0) for l in (.3,)] + [(.35, .3, 0), (.35, -.3, 0), (.5, .3, 0), (.5, -.3, 0)] + [(t, 0, 1) for t in (.2, .35, .5)]
n = len(rows) * 4; T = np.tile([20, 20.8, 21.6, 22.4], len(rows)); tw, le, gl = (np.repeat([r[k] for r in rows], 4) for k in range(3)); now = [0.0]; dt = 1 / 60
def program(t, mo): now[0] = t; mo.glide[:] = gl * (t > T - 3)
def hands(m):
    on = now[0] >= T; k = np.clip((now[0] - T) / .4, 0, 1)
    m.s.roll_trim[on] = (tw * k)[on]; amp = (m.s.left + m.s.right) / 2; m.s.left[on], m.s.right[on] = (amp + le * k)[on], (amp - le * k)[on]; m.s.pitch_trim[on] = -.05
L = fly(n, 28, program, hands=hands); d = np.degrees; print("twist  sweep  gliding | bank after 1 2 3 4 s | heading after 4 s | speed | slip | nose")
for i, r in enumerate(rows):
    at = lambda k, s: np.mean([L[k][int((T[j] + s) / dt), j] - (L[k][int(T[j] / dt), j] if k in ("head", "roll") else 0) for j in range(4 * i, 4 * i + 4)])
    print("%+.2f  %+.2f  %d | %s | %+4.0f | %.2f | %+.2f | %+3.0f" % (*r, " ".join("%+4.0f" % d(at("roll", s)) for s in (1, 2, 3, 4)), d(at("head", 4)), at("u", 4), at("slip", 4), d(at("pitch", 4))))
