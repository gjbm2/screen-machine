"""How flat is a picture of the big tank? Numbers to set beside aquarium/handover/big-tank-rendering.md (its section 1), for a still or a live frame.

    python -m aquarium.tools.bigtank_look picture.png [cards] [name=x0,y0,x1,y1 ...]

The whole picture: the stops between its darkest and brightest hundredths (real tanks: 3.3 to 5.2), its darkest hundredth (real: under 0.04), the colour
at five heights, how much of it has any red, and its shafts: a shaft of light over the gap beside it, in the upper water and in the lower (real tanks:
1.09 to 1.47 above; measure it on a picture with no animal in those bands). Each named box (pixels): its mean light and middle colour, and its light against the first box's. For what
distance does to a dark thing, picture the pose back2+back6+back12 (three mantas alike, 2, 6 and 12 m in) and box each beside its water.
`cards`, for a still of the pose `cards` (black cards 2 to 30 m in: bigtank_still --steps materials --only card, then --pose cards): each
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


CARDS = ((2, .125), (5, .25), (10, .375), (15, .5), (20, .625), (25, .75), (30, .875))     # as aq_bigtank.py stands them for the pose `cards`: metres in, where across; all at .48 of the height


def cards(a) -> None:
    """Black cards in the water: each one's light as a share of the open water's on either side of it. It must stay under 1 and rise with distance."""
    h, w = a.shape[:2]
    lin = linear(a)
    box = lambda u: lin[int(.48 * h - .015 * w):int(.48 * h + .015 * w), int((u - .015) * w):int((u + .015) * w)].reshape(-1, 3).mean(0)      # noqa: E731
    for m, u in CARDS:
        c, b = box(u), (box(u - .0625) + box(u + .0625)) / 2
        print(f"  a black card {m:2d} m in: {c @ LUM / (b @ LUM):.2f} of the water beside it (green {c[1] / b[1]:.2f}, blue {c[2] / b[2]:.2f}); its light {c @ LUM:.4f}")


PLATES = ((0.5, 9.0, .25), (2.0, 6.0, .5), (4.0, 4.0, .75))      # as aq_bigtank.py stands them for the pose `plates`: m under the surface, m in, where across
EYE = (-6.5, 150.0, 46.4, 92.8, 335.0)                            # the eye before the south TV (bigtank_tank.standing): its height, its distance from the glass, the pane's top and height, the surface (cm)


def plates(a) -> None:
    """Grey plates under the lamps at three depths, and the sand: how much the net of light puts on each (its brightest twentieth over its darkest,
    and the spread as a share of the mean). A real back near the surface carries a strong, sharp net; by 4 m it is soft and faint."""
    h, w = a.shape[:2]
    light = linear(a) @ LUM
    def say(name, b):                                             # noqa: E306
        lo, mid, hi = np.percentile(b, [5, 50, 95])
        print(f"  the net of light on {name}: brightest over darkest {hi / max(lo, 1e-5):.2f}, spread {(hi - lo) / max(mid, 1e-5):.2f} of the middle ({mid:.3f})")
    ez, near, top, tall, deep = EYE
    for under, m, u in PLATES:
        v = (top - (ez + (deep - under * 100 - ez) * near / (m * 100 + near))) / tall
        say(f"a plate {under:g} m down", light[int(v * h - .012 * w):int(v * h + .012 * w), int((u - .025) * w):int((u + .025) * w)])
    say("the sand", light[int(.90 * h):int(.97 * h), int(.05 * w):int(.30 * w)])


BALLS = ((1.0, 7.0, .12), (3.0, 6.0, .42), (4.4, 9.0, .72))       # as aq_bigtank.py stands them for the pose `balls`: m under the surface, m in, where across
BALL = (80.0, .17, 165.0)                                         # a ball's width (cm), how far right its black twin stands, the pane's width (cm)


def balls(a) -> None:
    """Grey balls in mid water with a black twin each: the light on the upper edge, the side facing the room and the lower edge, less the water's
    own light in front (the twin). On a ball seen level the edge at 0.8 of its radius faces 53 degrees up or down. Real water: bright above, the
    side in between and bluer, the underside a fifth to a tenth of the top away from the sand."""
    h, w = a.shape[:2]
    lin = linear(a)
    ez, near, top, tall, deep = EYE
    for under, m, u in BALLS:
        v = (top - (ez + (deep - under * 100 - ez) * near / (m * 100 + near))) / tall
        r = BALL[0] / 2 * near / (m * 100 + near) / BALL[2] * w
        got = {}
        box = lambda uu, dv: lin[int(v * h + dv * r - .13 * r):int(v * h + dv * r + .13 * r) + 1, int(uu * w - .2 * r):int(uu * w + .2 * r) + 1].reshape(-1, 3).mean(0)  # noqa: E731
        # the top: wherever up the ball's middle line is brightest (lamps that lean away from the room light it nearer the edge than lamps that lean in)
        best = max((-.9, -.8, -.7, -.6, -.5), key=lambda dv: float(box(u, dv) @ LUM))
        for name, dv in (("top", best), ("side", 0.0), ("under", .8)):
            got[name] = (box(u, dv), box(u + BALL[1], dv))
        net = {k: np.maximum(g - b, 0) for k, (g, b) in got.items()}
        seen = {k: float(g @ LUM) for k, (g, b) in got.items()}
        own = {k: float(n @ LUM) for k, n in net.items()}
        blue = {k: n[2] / max(n[1], 1e-5) for k, n in net.items()}
        print(f"  a grey ball {under:g} m down, {m:g} m in: as seen top {seen['top']:.3f} side {seen['side']:.3f} under {seen['under']:.3f}"
              f" (top over under {seen['top'] / max(seen['under'], 1e-5):.1f}); its own light top {own['top']:.3f} side {own['side']:.3f} under {own['under']:.3f}:"
              f" top over under {own['top'] / max(own['under'], 1e-5):.1f}, top over side {own['top'] / max(own['side'], 1e-5):.1f};"
              f" blue over green top {blue['top']:.2f} side {blue['side']:.2f} under {blue['under']:.2f}")


def main() -> None:
    a = np.asarray(Image.open(sys.argv[1]).convert("RGB"), float)
    h = a.shape[0]
    light = linear(a) @ LUM
    p = np.percentile(light, [1, 5, 50, 95, 99])
    print(f"darkest 1% {p[0]:.4f}, middle {p[2]:.4f}, brightest 1% {p[4]:.4f}: {np.log2(p[4] / max(p[0], 1e-5)):.2f} stops (5% to 95%: {np.log2(p[3] / max(p[1], 1e-5)):.2f})")
    for name, f in (("top", .06), ("upper", .36), ("middle", .50), ("lower", .64), ("bottom", .93)):
        band = a[int((f - .05) * h):int((f + .05) * h)].reshape(-1, 3)
        print(f"  {name:7s} {np.median(band, 0).astype(int)}  light {np.median(linear(band) @ LUM):.4f}")
    print(f"  a shaft over the gap beside it: upper water {shafts(light, .33, .50):.3f}, lower water {shafts(light, .52, .66):.3f}")
    print(f"  red over 10 of 255 in {100 * (a[..., 0] > 10).mean():.1f}% of the picture; its brightest 1%: {np.percentile(a[..., 0], 99):.0f}")
    # the bands are the water's from the standing eye: the surface ends .31 of the way down the picture, the floor begins at .69
    first = None
    if "cards" in sys.argv[2:]:
        cards(a)
    if "plates" in sys.argv[2:]:
        plates(a)
    if "balls" in sys.argv[2:]:
        balls(a)
    for arg in (v for v in sys.argv[2:] if v not in ("cards", "plates", "balls")):
        name, box = arg.split("=")
        x0, y0, x1, y1 = (int(v) for v in box.split(","))
        b = a[y0:y1, x0:x1].reshape(-1, 3)
        own = float((linear(b) @ LUM).mean())
        first = own if first is None else first
        print(f"  {name:12s} light {own:.4f}  colour {np.median(b, 0).astype(int)}  against the first: {own / first:.2f}")


if __name__ == "__main__":
    main()
