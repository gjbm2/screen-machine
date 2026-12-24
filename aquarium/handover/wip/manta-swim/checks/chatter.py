"""Does any control or the body's own turning chatter? Three mantas (a straight cruise, a turn of 12 deg/s, a bank of 60 deg), settled, then 20 s:
the share of steps on which the step-to-step change of each control and of the body's turning rates (xi 3..5) reverses its sign. Smooth motion
reverses on a few per cent of steps (twice a beat or so); 10 to 20 per cent and over is chatter."""
import numpy as np
from aquarium.tools import bigtank_manta_swim as MS
names = ("cruise", "turn 12", "bank 60")
p, wg, sw, mo = MS.alone(n=3); who = np.arange(3); dt = 1 / 60; log = []
for i in range(int(50 / dt)):
    if i * dt > 8:
        mo.turn[1], mo.bank[2] = np.radians(12), np.radians(60)
    mo.sense(sw, who, dt); mo.act(dt)
    push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    if i * dt >= 30:
        log.append(np.concatenate([wg.pitch_trim[:, None], wg.roll_trim[:, None], (wg.left - wg.right)[:, None], wg.held[:, None], mo.hz[:, None], sw.xi[:, 3:].copy()], 1))
log = np.array(log); d = np.diff(log, axis=0)
cols = ("pull", "roll twist", "sweep", "glide", "beat", "turning x", "turning y", "turning z")
for j, n in enumerate(names):
    out = []
    for c, name in enumerate(cols):
        x = d[:, j, c]; live = np.abs(x) > 1e-12
        flips = (np.sign(x[1:]) * np.sign(x[:-1]) < 0) & live[1:] & live[:-1]
        out.append("%s %.1f%%" % (name, 100 * flips.mean()))
    print("%-8s reversals: %s" % (n, ", ".join(out)))
