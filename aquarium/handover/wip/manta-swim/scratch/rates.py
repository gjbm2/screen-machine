"""A manta alone, holding itself level by reflex: what speed each beat rate gives, and what the body does within a beat."""
import sys, time
import numpy as np
from aquarium.tools import bigtank_manta_swim as MS, bigtank_manta as M
drag = float(sys.argv[1]) if len(sys.argv) > 1 else MS.DRAG
rates = [float(v) for v in sys.argv[2].split(",")] if len(sys.argv) > 2 else [.25, .30, .35, .45, .60]
n = len(rates)
p, wg, sw, mo = MS.alone(n=n, drag=drag)
L = wg.L[0]; who = np.arange(n); dt = 1 / 60
mo.fixed[:] = rates; mo.hz[:] = rates
T = 70; N = int(T / dt); log = np.zeros((N, n, 6))
c0 = time.process_time()
for i in range(N):
    mo.sense(sw, who, dt); mo.act(dt)
    push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    fwd = -sw.R[:, :, 2]
    log[i, :, 0] = np.einsum("fi,fi->f", sw.xi[:, :3], fwd); log[i, :, 1] = np.degrees(np.arcsin(np.clip(fwd[:, 1], -1, 1))); log[i, :, 2] = sw.X[:, 1]
    log[i, :, 3] = np.degrees(wg.pitch_trim); log[i, :, 4] = np.degrees(np.abs(wg.alpha).max(1)); log[i, :, 5] = np.degrees(mo.roll)
print("drag %.3f; %d mantas, processor %.2f ms a step; mass %.0f kg; weight in water %.1f N" % (drag, n, (time.process_time() - c0) / N * 1e3, wg.mass[0], sw.sink[0]))
print("  Hz   m/s  lengths/s  fit Hz  lengths/beat  Strouhal  speed +-%  pitch swing  heave(lengths)  y drift  trim  maxAoA  roll")
for j, hz in enumerate(rates):
    per = int(round(1 / hz / dt)); a = N - 6 * per; q = log[a:, j]
    U = q[:, 0].mean(); one = log[N - per:, j]
    y = one[:, 2] - np.polyval(np.polyfit(np.arange(per), one[:, 2], 1), np.arange(per))
    print("%.2f %5.2f %8.2f %8.3f %10.2f %10.2f %9.1f %10.1f %12.3f %10.2f %6.1f %6.1f %5.1f" % (hz, U, U / L, M.beat_hz(U / L), U / hz / L, hz * M.TRAVEL * L / U, 100 * np.ptp(one[:, 0]) / 2 / U, np.ptp(one[:, 1]),
          np.ptp(y) / L, q[-1, 2] - q[0, 2], q[:, 3].mean(), q[:, 4].max(), np.abs(q[:, 5]).max()))
