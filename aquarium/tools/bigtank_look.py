"""How flat is a picture of the big tank? Numbers to set beside aquarium/handover/big-tank-rendering.md (its section 1), for a still or a live frame.

    python -m aquarium.tools.bigtank_look picture.png [name=x0,y0,x1,y1 ...]

The whole picture: the stops between its darkest and brightest hundredths (real tanks: 3.3 to 5.2), its darkest hundredth (real: under 0.04), the colour
at five heights, how much of it has any red. Each named box (pixels): its mean light and middle colour, and its light against the first box's. For what
distance does to a dark thing, picture the pose back2+back6+back12 (three mantas alike, 2, 6 and 12 m in) and box each beside its water.
"""
from __future__ import annotations

import sys

import numpy as np
from PIL import Image

LUM = np.array([.2126, .7152, .0722])


def linear(c):
    c = c / 255.0
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def main() -> None:
    a = np.asarray(Image.open(sys.argv[1]).convert("RGB"), float)
    h = a.shape[0]
    light = linear(a) @ LUM
    p = np.percentile(light, [1, 5, 50, 95, 99])
    print(f"darkest 1% {p[0]:.4f}, middle {p[2]:.4f}, brightest 1% {p[4]:.4f}: {np.log2(p[4] / max(p[0], 1e-5)):.2f} stops (5% to 95%: {np.log2(p[3] / max(p[1], 1e-5)):.2f})")
    for name, f in (("top", .06), ("upper", .28), ("middle", .50), ("lower", .72), ("bottom", .93)):
        band = a[int((f - .05) * h):int((f + .05) * h)].reshape(-1, 3)
        print(f"  {name:7s} {np.median(band, 0).astype(int)}  light {np.median(linear(band) @ LUM):.4f}")
    print(f"  red over 10 of 255 in {100 * (a[..., 0] > 10).mean():.1f}% of the picture; its brightest 1%: {np.percentile(a[..., 0], 99):.0f}")
    first = None
    for arg in sys.argv[2:]:
        name, box = arg.split("=")
        x0, y0, x1, y1 = (int(v) for v in box.split(","))
        b = a[y0:y1, x0:x1].reshape(-1, 3)
        own = float((linear(b) @ LUM).mean())
        first = own if first is None else first
        print(f"  {name:12s} light {own:.4f}  colour {np.median(b, 0).astype(int)}  against {sys.argv[2].split('=')[0]}: {own / first:.2f}")


if __name__ == "__main__":
    main()
