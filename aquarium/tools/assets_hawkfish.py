"""The freckled hawkfish, Paracirrhites forsteri: mesh and maps, in the cast's contract (assets_fish.py).

The dark form with the pale back ("morph 1" of Coker et al. 2017, half of all they met). Outline measured on a side-on photograph from
the Maldives, colours from five more (Madagascar, Zanzibar, the Red Sea; Wikimedia Commons, listed in handover/small-animals.md).

It is built as it sits: the seven lower rays of each pectoral are thick, free for half their length and splayed out and down, their
tips a little below the belly. They carry the red of a pectoral like the upper fan, so the swim's shader folds them back (service/world/
hawkfish.py sends pect = 0.25 and pamp = how far).

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.assets_hawkfish --out FOLDER [--size 1024]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator

from aquarium.tools import noise as N
from aquarium.tools.assets_fish_cast import fill, hx, iris, line, live, mix, step, tail
from aquarium.tools.assets_fish_shape import Body, Fin, Flank, Paired, Shape, distance, parts
from aquarium.tools.assets_gltf import write_glb
from aquarium.tools.assets_surface import Part, Skin, bake, mesh, pack

SHAPE = Shape(
    top=[(0, -.002), (.004, .015), (.012, .034), (.03, .059), (.05, .080), (.084, .108), (.12, .133), (.15, .151), (.20, .173), (.26, .187), (.336, .191),
         (.42, .182), (.504, .163), (.59, .136), (.67, .106), (.74, .079), (.80, .061), (.84, .055)],
    bottom=[(0, -.005), (.004, -.019), (.012, -.031), (.03, -.042), (.06, -.056), (.10, -.068), (.168, -.083), (.25, -.092), (.336, -.095), (.42, -.092),
            (.504, -.083), (.59, -.067), (.67, -.051), (.74, -.040), (.80, -.035), (.84, -.036)],
    width=[(0, .001), (.004, .019), (.02, .037), (.05, .049), (.10, .064), (.17, .076), (.26, .080), (.36, .075), (.50, .058), (.62, .040), (.74, .023), (.84, .009)],
    eye=(.090, .080, .0200),
    dorsal=[Fin([(.255, .262, .205), (.285, .305, .238), (.345, .375, .247), (.43, .468, .233), (.505, .548, .205), (.545, .598, .206), (.60, .682, .186),
                 (.66, .756, .152), (.715, .806, .114), (.745, .804, .084)], spines=10, spiny=.58, soft=11, notch=.34)],
    anal=[Fin([(.565, .578, -.080), (.585, .650, -.106), (.62, .722, -.098), (.675, .782, -.076), (.715, .790, -.052)], spines=3, spiny=.26, soft=6, notch=.2)],
    tail=tail([(0, .982, .112), (0, .996, .085), (0, .992, .046), (0, .986, .010), (0, .992, -.026), (0, .996, -.064), (0, .982, -.092)], bow=.03, soft=14),
    pectoral=Paired(((.254, .008), (.262, -.032)), [(.345, .046), (.392, .032), (.418, .000), (.422, -.034)], out=36, soft=7),
    pelvic=Paired(((.285, -.082), (.310, -.086)), [(.435, -.100), (.420, -.108), (.385, -.109), (.350, -.103)], out=34, soft=5),
    gill=(.252, .010, .098, .034), mouth=(.082, -.034), scale=.0135, scaled_from=.25, ridge=(1.0, .80), detail=.9)

RAYS = 7                                # the thick ones
# for the first (uppermost) to the last of them: where it leaves the flank (x, y) and where its tip rests (x, y, out from the middle)
ROOT = PchipInterpolator([0, 1], [(.262, -.030), (.268, -.066)])
TIP = PchipInterpolator([0, .33, .67, 1], [(.418, -.087, .148), (.405, -.099, .160), (.360, -.103, .156), (.302, -.104, .128)])


BODY = Body(SHAPE)
_X = np.linspace(0.001, .83, 200)
_ROUND = np.pi * np.sqrt((((BODY.top(_X) - BODY.bottom(_X)) / 2) ** 2 + BODY.half(_X) ** 2) / 2)


def girth(x):
    """Half way round the body at x, from the back to the belly."""
    return np.interp(x, _X, _ROUND)


def freckles(seed=4):
    """Middles and sizes of the dots: small and close on the snout, larger and further apart on the gill cover."""
    rng, kept = np.random.default_rng(seed), []
    for x, t in zip(rng.uniform(.010, .275, 5000), rng.uniform(0, 1.0, 5000)):
        gap, around = .0095 + .058 * x if x > .03 else .010, girth(x)
        y = BODY.top(x) - (BODY.top(x) - BODY.bottom(x)) * (1 - np.cos(np.pi * t)) / 2 if x < .15 else 9
        if x > .235 + .05 * (1 - t) or np.hypot(x - .090, y - .080) < .027 or t < .05:
            continue
        if all(np.hypot(x - a, (t - b) * around) > .5 * (gap + g) for a, b, g, _ in kept):
            kept.append((x, t, gap, (.0019 + .0125 * x) * rng.uniform(.7, 1.2)))
    return np.array(kept)


DOTS = freckles()


def dots(x, t):
    d, around = np.full(x.shape, 9.0), girth(np.minimum(x, .4))
    for a, b, _, r in DOTS:
        d = np.minimum(d, np.hypot(x - a, (t - b) * around) / r)
    return 1 - step(.80, 1.20, d)


def colour(part, f: Flank):
    x, y = f.x, f.y
    plum, brick, ink = hx("#A2646A"), hx("#A83A2C"), hx("#150D10")
    cream, amber, yellow = hx("#EFE48C"), hx("#F07E1C"), hx("#F4CF4A")
    if part == "body":
        body = BODY
        up = np.clip((y - body.bottom(x)) / (body.top(x) - body.bottom(x)), 0, 1) + .012 * f.soft
        c = mix(fill(f, plum), brick, step(.20, .36, x + .05 * f.soft))
        c = mix(c, hx("#7A3A34"), step(.55, .95, up) * step(.18, .34, x) * .75)             # the shoulder is brown
        under = step(.50, .36, up) * step(.24, .40, x)
        c = mix(c, amber, under * .92)
        c = mix(c, yellow, step(.50, .74, x + .10 * (up - .3)) * step(.52, .42, up))
        # hair lines along the scale rows
        lines = np.exp(-(((np.abs((up * 19) % 1 - .5)) / .17) ** 2)) * step(.24, .30, x) * step(.84, .60, x)
        c = mix(c, hx("#4A1C1C"), lines * (.50 - .22 * under) * step(.05, .2, up))
        # the pale edge of the black band below, the band, the pale back above it
        low = np.interp(x, [.40, .50, .60, .70, .80, .86], [.60, .53, .47, .40, .29, .24])
        high = np.interp(x, [.40, .50, .60, .70, .80, .86], [.74, .78, .79, .77, .74, .74])
        c = mix(c, cream, np.exp(-(((up - low + .085) / .075) ** 2)) * step(.42, .62, x) * .85)
        band = step(low - .022, low + .022, up) * step(high + .022, high - .022, up) * step(.30, .54, x + .06 * f.soft)
        c = mix(c, ink, band * .97)
        edge = np.interp(x, [.26, .34, .42, .50, .60, .70, .80, .86], [1.04, .975, .915, .880, .850, .825, .79, .78])
        c = mix(c, cream, step(edge - .022, edge + .022, up) * step(.29, .42, x) * .92)
        # the face: greyer below, brown on top, lips and throat pale; and its freckles
        head = step(.27, .21, x)
        c = mix(c, hx("#C08C8C"), head * step(.42, .12, up) * .6)
        c = mix(c, hx("#74464A"), head * step(.62, .95, up) * .65)
        c = mix(c, hx("#C89A98"), line(distance(x, y, [(0, -.004), (.04, -.010), (.078, -.029)]), .0075, .005) * .35)
        d = dots(x, f.t)
        c = mix(c, hx("#2A080C"), d * .95)
        return Skin(live(c, f, 1.15), rough=.52 - .06 * f.spot, metal=.05 * step(.3, .6, x))
    if part == "tail":
        c = mix(fill(f, hx("#D8B45A")), hx("#B98A72"), step(.3, .9, f.t))
        mid = np.interp(x, [.80, .90], [.026, .020])
        c = mix(c, ink, line(np.abs(y - mid), np.interp(x, [.82, .87, .93], [.022, .015, .0]), .006) * step(.93, .88, x))
        c = mix(c, hx("#E9D27A"), step(.05, .085, np.abs(y - .010)) * .6)
        return Skin(live(c, f, .5), rough=.5)
    if part == "dorsal":
        c = mix(fill(f, hx("#C99A7C")), hx("#8E4A40"), step(.15, .8, f.t))
        c = mix(c, hx("#5A2A2C"), f.rim * .45)
        return Skin(live(c, f, .5), rough=.5)
    if part == "anal":
        return Skin(live(mix(fill(f, hx("#E8A83C")), hx("#C27A4A"), step(.3, .95, f.t)), f, .5), rough=.5)
    c = mix(fill(f, hx("#CC7C68")), hx("#EDBBA2"), step(.2, 1, f.t))
    if part == "props":
        c = mix(c, hx("#8A4A46"), f.rim * .30 * step(1, .5, f.t))
    return Skin(live(c, f, .5), rough=.52)


def props() -> Part:
    """The thick lower rays of the pectoral, as one sheet: swollen along the rays, and cut deep between them."""
    body = BODY
    r0 = ROOT(0.5)
    reach = float(np.linalg.norm(TIP(.4)[:2] - r0) + .03)

    def between(a):
        k = a * (RAYS - 1)
        return np.abs(k - np.round(k)) * 2                  # 0 on a ray, 1 half way to the next

    def surf(u, v):
        a, b = v, u
        bx, by = np.moveaxis(ROOT(a), -1, 0)
        tx, ty, tw = np.moveaxis(TIP(a), -1, 0)
        rays = np.round(a * (RAYS - 1))
        far = 1 - .42 * step(.35, .85, between(a)) - .05 * (rays % 2)
        c = b * far
        w0 = body.side(bx, by) * .93
        # out first, then over and down on to its tip
        w = w0 + (tw - w0) * (1.42 * c - .42 * c * c)
        y = by + (ty - by) * (.35 * c + .65 * c * c)
        x = bx + (tx - bx) * (.80 * c + .20 * c * c)
        return np.stack([-w, y, x - .5], -1)

    def paint(u, v, P):
        d = between(v)
        ray = np.exp(-((d / .42) ** 2))
        x, y = P[..., 2] + .5, P[..., 1]
        p3 = np.stack([x, y, 0 * x], -1)
        f = Flank(x, y, u, ray, v, np.full(u.shape, .5), d, N.fbm(p3 * 9, 3, 11), N.fbm(p3 * 60, 2, 12))
        s = colour("props", f)
        s.albedo = s.albedo * (.74 + .30 * ray)[..., None]
        s.height = .0012 * ray
        return s

    thick = lambda u, v: .0008 + (.0072 - .0038 * u) * np.exp(-((between(v) / .55) ** 2)) * np.clip((1.03 - u) / .10, .25, 1)     # noqa: E731
    return Part("props", surf, paint, (9, 6 * (RAYS - 1)), (reach, .10), mask=lambda u, v: (.85 * u, .35 * step(.1, .4, u) * step(.3, .8, between(v)), 0.0),
                mirror=True, detail=1.2, thick=thick)


def build(out: Path, size: int = 1024) -> Path:
    ps = parts(SHAPE, colour, iris("#F6D2CE", "#A03844", "#4A1A22"), seed=23) + [props()]
    density = pack(ps, size, size)
    base, normal, orm = bake(ps, size, size)
    m = mesh(ps, size, size)
    path = Path(out) / "hawkfish.glb"
    path.parent.mkdir(parents=True, exist_ok=True)
    n = write_glb(path, "hawkfish", m["verts"], m["faces"], m["normals"], m["uv"], m["colours"], base=base, normal=normal, orm=orm)
    print(f"{path}: {len(m['faces'])} faces, {len(m['verts'])} vertices, {size} px, {density:.0f} texels/m, {n / 1e6:.1f} MB")
    return path


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--size", type=int, default=1024)
    a = ap.parse_args()
    build(Path(a.out), a.size)
