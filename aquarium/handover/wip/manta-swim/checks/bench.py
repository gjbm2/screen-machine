"""Many mantas at once in open water, for the checks: fly(n, seconds, program, gains, at_rest) -> a log a column a manta.
`program(t, motor)` sets the wants each step; `gains` {name: value or one a manta}."""
import numpy as np
from aquarium.tools import bigtank_manta_swim as MS
KEEP = ("x", "y", "z", "head", "pitch", "roll", "u", "lean", "pull", "twist", "hand", "hz", "amp", "alpha", "slip")
def fly(n, seconds, program, gains=None, hands=None, at_rest=False, dt=1 / 60, cruise=.78):
    p, wg, sw, mo = MS.alone(n=n, cruise=cruise); who = np.arange(n)
    for k, v in (gains or {}).items(): getattr(mo, k)[:] = v
    if at_rest: mo.uq[:] = 0; mo.speed[:] = cruise
    mo.hands = hands; N = int(seconds / dt); X0 = sw.X.copy(); log = np.zeros((len(KEEP), N, n)); head = np.zeros(n); was = np.zeros(n)
    for i in range(N):
        program(i * dt, mo)
        mo.sense(sw, who, dt); mo.act(dt)
        push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
        h = np.arctan2(mo.f0, -mo.f2); head += (h - was + np.pi) % (2 * np.pi) - np.pi; was = h.copy()
        log[:, i] = (*(sw.X - X0).T, head, np.arcsin(np.clip(-sw.R[:, 1, 2], -1, 1)), mo.roll, -np.einsum("fi,fi->f", sw.xi[:, :3], sw.R[:, :, 2]), mo.lean, wg.pitch_trim, wg.roll_trim,
                     mo.hand, mo.hz * mo.run, mo.amp, np.abs(wg.alpha).max(1), np.einsum("fi,fi->f", sw.xi[:, :3], sw.R[:, :, 0]))
    return {k: log[i] for i, k in enumerate(KEEP)}
