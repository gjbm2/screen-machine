"""The core's turning couple on a flat plate held at an angle in a stream, against what a plate has there. For swim.py's owner.

A plate (chord 1 m, span 1 m) as the core has it: two pieces on the chord, each with half the plate's added mass across its face (`mn`) and
nothing else (no lift, no drag: `ln`, `kn` = 0). It moves at 1 m/s with its chord at an angle to its way and is not turning. One step from
that state: the turning rate it gains, times its inertia about the span, is the couple the core applied.

What the core applies is the ideal fluid's couple, P x v (Munk's): (pi/4) sin(2a) as a coefficient on (1/2 rho U^2 c^2 span) at EVERY angle.
An attached thin plate does have that (it is the lift at the quarter chord, taken about the middle). A stalled one does not: its force is
across its face, about 2 sin(a) (Hoerner), and sits a little ahead of the middle (0.5 - 0.25 (1 - a/90 deg) cos(a) is a fair fit to the
measured centre of pressure, 0.3 of the chord at 20 degrees to the middle at 90), so its couple about the middle is a fifth of the ideal one at
30 degrees and falls to nothing broadside. The ideal couple turns the plate broadside on to its way; left in beyond the stall (about 18
degrees) it held a manta's stalled wings, and the body with them, nose up under the surface for minutes whatever the wings did.

In bigtank_manta_swim.Wings.loads the couple is taken out again as the angle goes from 20 to 40 degrees (SEPARATES). The core's own fin lift
(`ln`, `lb`) rides on the same added mass, so a fin or a keel past its stall has the same extra couple. Usage: stall_couple.py"""
import numpy as np
from aquarium.service.world import swim as W
c, span, U, dt = 1.0, 1.0, 1.0, 1e-4
added = W.RHO * np.pi / 4 * c * c * span
print("angle  the core's couple  an attached plate's  a stalled plate's   (coefficients on 1/2 rho U^2 c^2 span, about the middle of the chord, turning it broadside)")
for deg in (5, 10, 15, 20, 30, 40, 50, 60, 75, 90):
    a = np.radians(deg)
    p = W.Pieces(np.zeros(2, int))
    p.r[:] = [[0, 0, -.177 * c], [0, 0, .177 * c]]                 # the chord along the body's z (nose -z), the face along y, the span along x
    p.t[:], p.n[:], p.b[:] = [0, 0, 1], [0, 1, 0], [1, 0, 0]
    p.mu[:], p.mn[:], p.iroll[:] = 1.0, added / 2, 1.0             # (iroll: two pieces on one line have no inertia about it of their own)
    sw = W.Swim(p, [[0, 0, 0]], [np.eye(3)])
    v = np.array([0.0, -U * np.sin(a), -U * np.cos(a)])            # going nose first and a little belly first: the water meets its face from below
    sw.start(v[None])
    sw.step(dt)
    inertia = (p.mu + p.mn).sum() * (.177 * c) ** 2                # about the span, through the middle
    couple = inertia * sw.xi[0, 3] / dt                            # about +x: positive lifts the nose (-z) ... towards broadside
    ideal = np.pi / 4 * np.sin(2 * a)
    cp = .5 - .25 * (1 - a / (np.pi / 2)) * np.cos(a)
    stalled = 2 * np.sin(a) * (.5 - cp)
    print("%4d %14.3f %18.3f %18.3f%s" % (deg, couple / (.5 * W.RHO * U * U * c * c * span), ideal if deg <= 18 else float("nan"), stalled if deg >= 18 else float("nan"),
                                          "" if deg < 18 else "   the core gives %.1f times a stalled plate's" % (abs(couple) / (.5 * W.RHO * U * U * c * c * span) / max(stalled, 1e-9))))
