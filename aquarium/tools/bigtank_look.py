"""How flat is a picture of the big tank? Numbers to set beside aquarium/handover/big-tank-rendering.md (its section 1), for a still or a live frame.

    python -m aquarium.tools.bigtank_look picture.png [cards] [name=x0,y0,x1,y1 ...]

The whole picture: the stops between its darkest and brightest hundredths (real tanks: 3.3 to 5.2), its darkest hundredth (real: under 0.04), the colour
at five heights, how much of it has any red, and its shafts: a shaft of light over the gap beside it, in the upper water and in the lower (real tanks:
1.09 to 1.47 above; measure it on a picture with no animal in those bands). Each named box (pixels): its mean light and middle colour, and its light against the first box's. For what
distance does to a dark thing, picture the pose back2+back6+back12 (three mantas alike, 2, 6 and 12 m in) and box each beside its water.
`cards`, for a still of the pose `cards` (black cards 2, 5, 10 and 15 m in: bigtank_still --steps materials --only card, then --pose cards): each
card's light as a share of the water beside it. The water's own light in front of a thing must never pass what the open water shows: a share under 1
that rises with distance (a photograph's black manta 10 m off is dark navy on lighter blue).
"""
from __future__ import annotations

import sys

import numpy as np
from PIL import Image

LUM = np.array([.2126, .7152, .0722])


def linear(c):
    c = c / 255.0
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def shafts(light, top, bottom):
    """A shaft over the gap beside it, in the rows from `top` to `bottom` (shares of the height): the columns' middle light, the slow change across the
    picture taken out, and the 90th over the 10th of what is left. Shafts lean, so the rows are first slid sideways to stand them up: the lean that
    gives the most is taken (up to 24 degrees either way). 1.00: no shafts."""
    h, w = light.shape
    rows = light[int(top * h):int(bottom * h)]
    box = lambda v, n: np.convolve(np.pad(v, n // 2, mode="edge"), np.ones(n) / n, "valid")[:len(v)]      # noqa: E731
    best = 1.0
    for lean in np.linspace(-.45, .45, 19):
        slid = np.stack([np.roll(r, int(round(lean * (i - len(rows) / 2)))) for i, r in enumerate(rows)])
        col = np.median(slid, 0)
        fine = (box(col, max(w // 200, 3) | 1) / np.maximum(box(col, (w // 5) | 1), 1e-6))[w // 8:-w // 8]
        best = max(best, float(np.percentile(fine, 90) / np.percentile(fine, 10)))
    return best


CARDS = ((2, .2), (5, .4), (10, .6), (15, .8))     # as aq_bigtank.py stands them for the pose `cards`: metres in, where across; all at .42 of the height


def cards(a) -> None:
    """Black cards in the water: each one's light as a share of the open water's on either side of it. It must stay under 1 and rise with distance."""
    h, w = a.shape[:2]
    lin = linear(a)
    box = lambda u: lin[int(.42 * h - .02 * w):int(.42 * h + .02 * w), int((u - .02) * w):int((u + .02) * w)].reshape(-1, 3).mean(0)      # noqa: E731
    for m, u in CARDS:
        c, b = box(u), (box(u - .1) + box(u + .1)) / 2
        print(f"  a black card {m:2d} m in: {c @ LUM / (b @ LUM):.2f} of the water beside it (green {c[1] / b[1]:.2f}, blue {c[2] / b[2]:.2f}); its light {c @ LUM:.4f}")


def main() -> None:
    a = np.asarray(Image.open(sys.argv[1]).convert("RGB"), float)
    h = a.shape[0]
    light = linear(a) @ LUM
    p = np.percentile(light, [1, 5, 50, 95, 99])
    print(f"darkest 1% {p[0]:.4f}, middle {p[2]:.4f}, brightest 1% {p[4]:.4f}: {np.log2(p[4] / max(p[0], 1e-5)):.2f} stops (5% to 95%: {np.log2(p[3] / max(p[1], 1e-5)):.2f})")
    for name, f in (("top", .06), ("upper", .28), ("middle", .50), ("lower", .72), ("bottom", .93)):
        band = a[int((f - .05) * h):int((f + .05) * h)].reshape(-1, 3)
        print(f"  {name:7s} {np.median(band, 0).astype(int)}  light {np.median(linear(band) @ LUM):.4f}")
    print(f"  a shaft over the gap beside it: upper water {shafts(light, .20, .48):.3f}, lower water {shafts(light, .52, .72):.3f}")
    print(f"  red over 10 of 255 in {100 * (a[..., 0] > 10).mean():.1f}% of the picture; its brightest 1%: {np.percentile(a[..., 0], 99):.0f}")
    first = None
    if "cards" in sys.argv[2:]:
        cards(a)
    for arg in (v for v in sys.argv[2:] if v != "cards"):
        name, box = arg.split("=")
        x0, y0, x1, y1 = (int(v) for v in box.split(","))
        b = a[y0:y1, x0:x1].reshape(-1, 3)
        own = float((linear(b) @ LUM).mean())
        first = own if first is None else first
        print(f"  {name:12s} light {own:.4f}  colour {np.median(b, 0).astype(int)}  against the first: {own / first:.2f}")


if __name__ == "__main__":
    main()
