"""The sea surface: one set of travelling waves that the surface's normals, the caustics and the sun rays all read.

Every frequency is a whole number of turns in LOOP_S, so the water clock can wrap without a jump.
"""
import math
import random

LOOP_S = 600.0


def waves(n=20, seed=11, shortest=0.18, longest=2.6, slope=0.10, wind=0.5, spread=1.25):
    """(kx, ky, amplitude m, angular frequency, phase) in Unreal's ground axes; the total rms slope is ``slope``."""
    r = random.Random(seed)
    out = []
    for i in range(n):
        length = shortest * (longest / shortest) ** ((i + r.random()) / n)
        k = 2 * math.pi / length
        a = wind + spread * (2 * ((i * 0.61803) % 1.0) - 1) + r.uniform(-0.2, 0.2)
        w = turns(math.sqrt(9.81 * k))
        out.append((k * math.cos(a), k * math.sin(a), slope * math.sqrt(2.0 / n) / k, w, r.uniform(0, 2 * math.pi)))
    return out


def turns(w):
    """The nearest frequency that is a whole number of turns in LOOP_S."""
    return round(w * LOOP_S / (2 * math.pi)) * 2 * math.pi / LOOP_S


# (kx, ky, slope): too short to focus light at the reef, but they break up the surface's mirror
RIPPLES = ((23.1, 9.2, 0.090), (-11.8, 29.5, 0.085), (38.2, -18.5, 0.080), (17.3, 47.7, 0.072), (61.0, 20.7, 0.066), (-45.1, 58.8, 0.060))


def ripples():
    return "\n".join("RIPPLE(%.4f, %.4f, %.4f, %.7f)" % (x, y, s, turns(math.sqrt(9.81 * math.hypot(x, y)))) for x, y, s in RIPPLES)


def hlsl():
    """The set as one WAVE(kx, ky, amplitude, frequency, phase) line each: constant arrays came out as zeros in a Custom node."""
    return "\n".join("\t\tWAVE(%.5f, %.5f, %.7f, %.7f, %.4f)" % w for w in waves())
