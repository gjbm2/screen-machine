"""The drawn stroke's own pitching and chordwise lag at three places on the span, against Fish 2016's measured pitching; then what more twist
and a shallower stroke do to the speed, the nod and the heave. Usage: lag.py [twist degrees, comma separated]"""
import sys
import numpy as np
from aquarium.tools import bigtank_manta_swim as MS, bigtank_manta as M
twists = [float(v) for v in sys.argv[1].split(",")] if len(sys.argv) > 1 else [30, 40, 50]
p, wg, sw, mo = MS.alone()
e = MS.edges(); mid = (e[1:] + e[:-1]) / 2 / M.HALF
ph = np.linspace(0, 1, 240, endpoint=False); rows = []
for t in ph:
    wg.phase[:] = t; Q = wg.drawn()[0]                      # (2 ns, 4, 3): lead, trail, inner, outer
    rows.append(Q[wg.ns:, :2])
Q = np.array(rows)                                          # (phase, strip, lead/trail, 3)
first = lambda y: np.angle(np.fft.rfft(y - y.mean())[1])
print("the drawn stroke (twist %.0f deg at 3/4 span): where on the half span, pitch of the chord (deg, +-), trailing edge behind leading edge (deg of the beat), heave of the chord's middle (lengths, +-)" % np.degrees(M.TWIST))
for want in (.3, .6, .85):
    s = int(np.argmin(np.abs(mid - want)))
    c = Q[:, s, 1] - Q[:, s, 0]
    pitch = np.degrees(np.arctan2(c[:, 1], c[:, 2]))
    lag = np.degrees((first(Q[:, s, 0, 1]) - first(Q[:, s, 1, 1]) + np.pi) % (2 * np.pi) - np.pi)
    print("  %.2f: pitch +-%.1f | lag %.0f | heave +-%.3f   (Fish 2016, peak to peak: 0.30 about 28, 0.60 over 40, 0.85 up to 70)" % (mid[s], np.ptp(pitch) / 2, lag, np.ptp(Q[:, s, :, 1].mean(1)) / 2))
print("twist amp   Hz   m/s  lengths/beat  Strouhal  speed +-%  nod +-deg  heave +-lengths  pull deg  maxAoA")
for tw in twists:
    M.TWIST = np.radians(tw)
    rates = [.26, .30, .36]; amps = [1.0, .75]
    n = len(rates) * len(amps)
    p, wg, sw, mo = MS.alone(n=n)
    hz = np.tile(rates, len(amps)); amp = np.repeat(amps, len(rates))
    mo.fixed[:] = hz; mo.hz[:] = hz
    def hands(m, amp=amp):
        m.s.left, m.s.right = amp + m.lean, amp - m.lean
    mo.hands = hands
    L = wg.L[0]; who = np.arange(n); dt = 1 / 60; N = int(70 / dt); log = np.zeros((N, n, 5))
    for i in range(N):
        mo.sense(sw, who, dt); mo.act(dt)
        push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
        fwd = -sw.R[:, :, 2]
        log[i, :, 0] = np.einsum("fi,fi->f", sw.xi[:, :3], fwd); log[i, :, 1] = np.degrees(np.arcsin(np.clip(fwd[:, 1], -1, 1))); log[i, :, 2] = sw.X[:, 1]
        log[i, :, 3] = np.degrees(wg.pitch_trim); log[i, :, 4] = np.degrees(np.abs(wg.alpha).max(1))
    for j in range(n):
        per = int(round(1 / hz[j] / dt)); q = log[N - 6 * per:, j]; one = log[N - per:, j]; U = q[:, 0].mean()
        y = one[:, 2] - np.polyval(np.polyfit(np.arange(per), one[:, 2], 1), np.arange(per))
        print("%4.0f %5.2f %5.2f %5.2f %10.2f %10.2f %9.1f %9.1f %12.3f %10.1f %7.1f" % (tw, amp[j], hz[j], U, U / hz[j] / L, hz[j] * M.TRAVEL * amp[j] * L / U, 100 * np.ptp(one[:, 0]) / 2 / U,
              np.ptp(one[:, 1]) / 2, np.ptp(y) / 2 / L, q[:, 3].mean(), q[:, 4].max()))
