"""The caustic pattern in numpy, without the engine: contrast, peak and flicker at three depths for candidate numbers, and a picture.

    ~/.venvs/sm-aquarium/bin/python aquarium/handover/wip/look/caustic_stats.py [caustics.png]

The same sum as aq.caustic in Shaders/aq.hlsl (one colour). Each candidate is (shortest m, longest m, slope, blur at the surface m, blur per
metre, floor). The first row is what the materials used on 23 Dec 2026. Once the FFT sea draws the caustics this file has no use.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "unreal" / "Python"))
import aq_waves  # noqa: E402

CANDIDATES = ((.18, 2.6, .10, .012, .004, .30), (.18, 2.6, .14, .012, .004, .30), (.18, 2.6, .08, .012, .004, .26))
DEPTHS = (2.2, 3.0, 4.2)


def caustic(x, z, t, depth, waves, blur, floor):
    bend = .25 * depth

    def soft(k2):
        return np.exp(-.5 * blur * blur * k2)
    gx = gy = 0
    for kx, ky, a, w, p in waves:
        c = a * soft(kx * kx + ky * ky) * np.cos(kx * x + ky * z - w * t + p)
        gx, gy = gx + kx * c, gy + ky * c
    sx, sy, h = x - bend * gx, z - bend * gy, [0, 0, 0]
    for kx, ky, a, w, p in waves:
        s = -a * soft(kx * kx + ky * ky) * np.sin(kx * sx + ky * sy - w * t + p)
        h = [h[0] + kx * kx * s, h[1] + kx * ky * s, h[2] + ky * ky * s]
    d = (1 + bend * h[0]) * (1 + bend * h[2]) - bend * bend * h[1] ** 2
    return 1 / np.sqrt(d * d + floor * floor)


g = np.arange(360) / 360 * 4
x, z = np.meshgrid(g, g)
rows = []
for short, long, slope, b0, b1, floor in CANDIDATES:
    waves, row = aq_waves.waves(shortest=short, longest=long, slope=slope), []
    for depth in DEPTHS:
        c = caustic(x, z, 3., depth, waves, b0 + b1 * depth, floor)
        ts = np.arange(0, 20, 1 / 15)
        s = np.stack([caustic(x[::40, ::40], z[::40, ::40], t, depth, waves, b0 + b1 * depth, floor) for t in ts])
        power = (abs(np.fft.rfft(s - s.mean(0), axis=0)) ** 2).mean((1, 2))
        print(f"slope {slope} depth {depth} m: std/mean {c.std() / c.mean():.2f}, mean {c.mean():.2f}, p99.5 {np.percentile(c, 99.5):.2f}, "
              f"flicker peak {np.fft.rfftfreq(len(ts), 1 / 15)[power.argmax()]:.2f} Hz")
        row.append(np.clip(c / 3, 0, 1) ** .45)
    rows.append(np.hstack(row))
if len(sys.argv) > 1:
    Image.fromarray((np.vstack(rows) * 255).astype("u1")).save(sys.argv[1])
