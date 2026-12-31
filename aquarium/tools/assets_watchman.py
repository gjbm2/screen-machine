"""The watchman goby, its pistol shrimp and their burrow: meshes for service/world/watchman.py.

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.assets_watchman --out FOLDER [watchman_goby pistol_shrimp pistol_shrimp_v1]

- watchman_goby: Cryptocentrus cinctus, the yellow form, about 8 cm. The cast's mesh contract, worn with M_Fish; its fins are set as it sits.
- pistol_shrimp: Alpheus bellulus, about 4 cm. 1 m from the rostrum's tip (z = -0.5) to the tail fan (+0.5); claws and feelers reach out
  beyond. Vertex colour R says which part (PARTS, x 1/16), G how far along it from the body (0..1), B a number of that part's own.
  Shaders/pistol_move.hlsl moves them.
- pistol_shrimp_v1: the burrow, 1 m = BURROW_M in the world. Origin on the sand at the mouth, the way out along -Z. R: how far the pushed sand can
  lift it, G: how deep inside the hole, B: 0 sand, above it a stone's or shell's own number. Its colours are the reef sand's, by its material.

From photographs of both, living (iNaturalist, open licences; the note names them) and, for the proportions of the claws, Banner & Banner 1980.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from aquarium.tools import noise as N
from aquarium.tools.assets_fish_cast import fill, hx, iris, line, live, mix, step, tail
from aquarium.tools.assets_fish_shape import Body, Fin, Paired, Shape, parts
from aquarium.tools.assets_gltf import image, write_glb
from aquarium.tools.assets_surface import Part, Skin, bake, mesh, pack, unit


# ---------------------------------------------------------------------------------------------------- the goby
def dots(x, y, cell, size, seed, ragged=0.32):
    """1 inside small round spots on a loose lattice."""
    h = cell * 0.9
    j = np.floor(y / h)
    best = np.full(np.shape(x), 9.0)
    for dj in (-1, 0, 1):
        row = j + dj
        i = np.floor(x / cell - 0.5 * np.mod(row, 2))
        for di in (-1, 0, 1):
            c = i + di
            r = N._cellhash(np.stack([c, row, c * 0], -1).astype(np.int64), seed)
            cx = (c + 0.5 + 0.5 * np.mod(row, 2) + ragged * 2 * (r[..., 0] - 0.5)) * cell
            cy = (row + 0.5 + ragged * 2 * (r[..., 1] - 0.5)) * h
            best = np.minimum(best, np.hypot((x - cx) * 0.85, y - cy) / (size * (0.55 + 0.75 * r[..., 2])))
    return best


def goby():
    s = Shape(
        top=[(0, -.014), (.010, .022), (.030, .047), (.055, .068), (.080, .083), (.105, .086), (.130, .078), (.17, .076), (.23, .080), (.30, .081), (.40, .076), (.52, .067), (.64, .057), (.74, .051), (.80, .051)],
        bottom=[(0, -.020), (.010, -.047), (.030, -.062), (.07, -.074), (.12, -.082), (.18, -.088), (.25, -.090), (.32, -.087), (.42, -.079), (.54, -.067), (.65, -.055), (.74, -.049), (.80, -.049)],
        width=[(0, .003), (.012, .034), (.035, .054), (.07, .069), (.12, .078), (.18, .080), (.25, .074), (.34, .064), (.46, .052), (.58, .039), (.70, .025), (.80, .010)],
        eye=(.092, .056, .031),
        dorsal=[Fin([(.285, .315, .165), (.305, .345, .205), (.335, .390, .222), (.365, .430, .208), (.395, .462, .172), (.418, .472, .120)], spines=6, spiny=.86, soft=2, notch=.10),
                Fin([(.445, .465, .135), (.48, .52, .150), (.54, .59, .150), (.62, .68, .143), (.69, .765, .130), (.735, .81, .098)], soft=11)],
        anal=[Fin([(.485, .505, -.115), (.52, .56, -.132), (.58, .63, -.130), (.65, .715, -.122), (.71, .785, -.092)], soft=10)],
        tail=tail([(0, .885, .072), (0, .945, .064), (0, .985, .036), (0, 1.0, 0), (0, .985, -.036), (0, .945, -.064), (0, .885, -.072)], soft=15),
        pectoral=Paired(((.262, .008), (.272, -.062)), [(.365, .058), (.415, .030), (.432, -.015), (.415, -.062), (.355, -.098)], out=42, soft=17, curl=.30),
        # the two pelvics are one sucker-like cup: the post it props itself on
        pelvic=Paired(((.215, -.074), (.265, -.082)), [(.228, -.152), (.262, -.168), (.300, -.168), (.325, -.152), (.335, -.128)], out=10, soft=6),
        gill=(.240, -.015, .070, .030), mouth=(.080, -.046), scale=.0105, scaled_from=.27, ridge=(.86, .80), detail=.95)
    gold, belly, dusk = hx("#EEC70B"), hx("#F7DC4A"), hx("#A98508")
    pearl, ring = hx("#BFF3F2"), hx("#8A7208")

    def colour(part, f):
        x, y = f.x, f.y
        if part == "body":
            c = mix(fill(f, gold), belly, step(.52, .95, f.t + .06 * f.soft))
            c = mix(c, dusk, step(.34, .02, f.t + .05 * f.soft) * .42)                                  # the back is olive
            for at in (.325, .455, .585, .715):                                                         # four faint saddles
                d = np.abs(x - at - .10 * (f.t - .4) - .012 * f.soft)
                c = mix(c, dusk, line(d, .021, .022) * .30 * step(1.0, .55, f.t))
            c = mix(c, hx("#D9A60A"), (1 - step(.02, .16, x)) * .35)
            c = mix(c, dusk * .8, line(np.abs(np.hypot((x - .092) / 1.0, y - .056) - .040), .003, .005) * .5)
            on = step(.045, .075, x) * step(.56, .38, x + .12 * f.t) * step(.90, .78, f.t) * step(.06, .12, f.t) * step(.044, .054, np.hypot(x - .092, y - .056))
            d = dots(x + .15 * y, y, .0275, .0034, 11, .38)
            c = mix(c, ring, step(1.8, 1.2, d) * on * .45)
            c = mix(c, pearl, step(1.12, .85, d) * on)
            return Skin(live(c, f, .55), rough=.46, metal=0.0)
        c = fill(f, hx("#F2CF2A"))
        a, b = f.spot, f.t                                       # along the fin's base, out along its rays
        if part == "dorsal":
            c = mix(c, hx("#E9B80C"), step(.6, .1, b) * .6)
            d = dots(x * 1.0 + .3 * y, y, .0215, .0027, 23)
            c = mix(c, ring, step(1.8, 1.2, d) * .30)
            c = mix(c, pearl, step(1.12, .85, d) * step(.05, .15, b))
        elif part == "tail":
            c = mix(c, hx("#DDB012"), step(.3, .9, b) * .35)
            d = dots(x, y, .0230, .0024, 31)
            c = mix(c, pearl, step(1.12, .85, d) * step(.75, .55, b) * .75)
        elif part == "anal":
            c = mix(c, hx("#DDAE14"), step(.5, 1.0, b) * .6)
            d = np.abs(np.mod(y * 1.0 + .25 * x, .021) - .0105)
            c = mix(c, hx("#9AD8E0"), line(d, .0016, .0015) * step(.2, .4, b) * .6)
        elif part == "pectoral":
            c = mix(c, hx("#F6E27A"), .35)
            d = dots(x, y, .0190, .0025, 41)
            c = mix(c, pearl, step(1.12, .85, d) * step(.75, .55, b) * .9)
        else:
            c = mix(c, hx("#D8A812"), step(.3, 1.0, b) * .5)
        return Skin(live(c, f, .5), rough=.5)
    return s, colour, iris("#E9D24A", "#8E8420", "#5E5810", streaks=.25)


def goby_parts():
    s, colour, eye = goby()
    ps = parts(s, colour, eye, seed=65)
    for p in ps:
        if p.name in ("body", "eye"):
            p.surf = _frog_eyes(p.surf, Body(s), s.eye, p.name)
    return ps


def _frog_eyes(surf, body, eye, part):
    """A goby's eyes stand up out of the top of its head, close together, each in its own bulge of skin with a dip between them."""
    ex, ey, er = eye
    lift = np.array([-0.06, 0.50, 0.0]) * er

    def bulged(u, v):
        P = surf(u, v)
        x, y = P[..., 2] + .5, P[..., 1]
        if part == "eye":
            c = np.array([-body.side(ex, ey), ey, ex - .5])
            return c + (P - c) * .92 + lift + np.array([.10, 0, 0]) * er
        q = np.hypot(x - ex, (y - ey - .15 * er) * .85) / (1.55 * er)
        k = np.exp(-q ** 3) * step(.05 * er, .60 * er, -P[..., 0])                        # the bulge: up, and a little out
        socket = np.exp(-(np.hypot(x - ex, y - ey) / (.70 * er)) ** 4) * step(.2 * er, .7 * er, -P[..., 0])
        dip = np.exp(-((x - ex) / (1.3 * er)) ** 2) * step(.55 * er, 0.0, -P[..., 0]) * step(.03, .06, y)
        return P + k[..., None] * (lift + np.array([-.16, 0, 0]) * er) + socket[..., None] * np.array([.40, 0, 0]) * er - dip[..., None] * np.array([0, .16 * er, 0])
    return bulged


# ---------------------------------------------------------------------------------------------------- the shrimp
# its own axes here: f forward (+0.5 the rostrum's tip, -0.5 the fan), r right, h up; the ground it walks on is at h = -GROUND
GROUND = 0.165
PARTS = {"body": 0, "paddle": 1, "big claw": 2, "small claw": 3, "feeler": 4, "feelerlet": 5, "leg0": 6, "leg1": 7, "leg2": 8, "leg3": 9, "mouthpart": 10}
SIDE = 1                                  # the big claw is the right one (either may be; it is chance in the wild)
SHOULDER = {"big claw": (.36, .060, -.035), "small claw": (.36, -.060, -.045)}      # Shaders/pistol_move.hlsl turns them about these
FEELER_ROOT, FEELER_LONG = (.445, .034, .000), 1.45
RUST, DEEP, CREAM = hx("#8E431C"), hx("#4E2212"), hx("#E9D3A8")
PLUM, LEMON, CORAL = hx("#3B2138"), hx("#E6D98E"), hx("#D8431C")


def gl(f, r, h):
    return np.stack(np.broadcast_arrays(np.asarray(r, float), np.asarray(h, float), -np.asarray(f, float)), -1)


def tube(name, code, path, wide, tall, paint, cells, extra=0.0, mirror=False, along=(0.0, 1.0), detail=1.0, close=True, up=(0, 0, 1)):
    """A limb: an elliptic tube down a path of (f, r, h), half width and half height at points of its way (t, value)."""
    from scipy.interpolate import PchipInterpolator
    P = np.asarray(path, float)
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    long_, t = t[-1], t / t[-1]
    at = PchipInterpolator(t, P)
    w, k = PchipInterpolator(*np.array(wide, float).T), PchipInterpolator(*np.array(tall, float).T)
    up = np.asarray(up, float)

    def surf(u, v):
        d = 1e-3
        c = at(u)
        ahead = unit(at(np.minimum(u + d, 1)) - at(np.maximum(u - d, 0)))
        side = unit(np.cross(np.broadcast_to(up, ahead.shape), ahead))
        top = np.cross(ahead, side)
        a = 2 * np.pi * v
        end = np.sqrt(np.clip(1 - np.clip((u - .94) / .06, 0, 1) ** 2, 0, 1)) * np.sqrt(np.clip(1 - np.clip((.03 - u) / .03, 0, 1) ** 2, 0, 1)) if close else 1.0
        q = c + (side * (np.cos(a) * w(u) * end)[..., None]) + (top * (np.sin(a) * k(u) * end)[..., None])
        return gl(q[..., 0], q[..., 1], q[..., 2])

    r = float(np.mean(w(np.linspace(0, 1, 9))) + np.mean(k(np.linspace(0, 1, 9)))) / 2
    return Part(name, surf, paint, cells, (long_, 2 * np.pi * r), mirror=mirror, detail=detail,
                mask=lambda u, v: (code / 16, along[0] + (along[1] - along[0]) * u, extra))


def marbled(P, seed, fine=1.0):
    """The shrimp's marbling: cream patches in a net of rust, 0..1."""
    q = P * np.array([13.0, 13.0, 21.0]) * fine
    q = q + .55 * N.fbm3(P * 11 * fine, 2, seed)
    f1, f2 = N.worley(q, seed)
    return step(.16, .32, f2 - f1) * step(.90, .62, f1)


# the back's outline and the belly's, half width: carapace to the sixth ring of the tail
BACK = [(-.375, .006), (-.33, .026), (-.24, .054), (-.12, .076), (.0, .086), (.10, .088), (.20, .092), (.30, .086), (.38, .068), (.43, .048), (.47, .024), (.50, .012)]
BELLY = [(-.375, -.050), (-.33, -.062), (-.24, -.070), (-.12, -.076), (.0, -.080), (.10, -.086), (.20, -.092), (.30, -.088), (.38, -.070), (.43, -.046), (.47, -.012), (.50, .006)]
WIDE = [(-.375, .030), (-.33, .041), (-.24, .056), (-.12, .070), (.0, .077), (.10, .079), (.20, .086), (.30, .082), (.38, .066), (.43, .046), (.47, .014), (.50, .002)]
RINGS = np.array([.115, .035, -.045, -.125, -.200, -.270, -.375])


def trunk():
    from scipy.interpolate import PchipInterpolator
    back, belly, wide = (PchipInterpolator(*np.array(k, float).T) for k in (BACK, BELLY, WIDE))

    def surf(u, v):
        f = .50 - .875 * u ** 1.25
        a = 2 * np.pi * v                                       # 0 the right side, a quarter turn on the back
        mid = .5 * (back(f) + belly(f))
        c, s = np.cos(a), np.sin(a)
        hood = .012 * np.exp(-((f - .425) / .022) ** 2) * np.exp(-((np.abs(c) - .55) / .22) ** 2) * (s > 0)      # over each eye
        h = mid + s * (.5 * (back(f) - belly(f)) + hood)
        r = wide(f) * np.sign(c) * np.abs(c) ** np.where(s < 0, .8, 1.0)
        return gl(f, r, h)

    def paint(u, v, P):
        f, h, r = -P[..., 2], P[..., 1], P[..., 0]
        s = np.sin(2 * np.pi * v)
        fine = N.fbm(P * 60, 2, 3)
        k = np.clip(np.searchsorted(-RINGS, -f, side="right") - 1, 0, 5)
        tail_ = f < RINGS[0]
        t = np.clip((RINGS[k] - f) / (RINGS[k] - RINGS[k + 1]), 0, 1)        # along a ring of the tail, front to back
        cream = marbled(P, 5)
        # on the tail the patches run together into broken bars across each ring, wavy, none like the next
        wave = t + .16 * N.fbm(P * np.array([15, 15, 4]) + 3.0, 2, 9) + .05 * np.sin(5 * 2 * np.pi * v + 2.1 * k)
        bars = step(.22, .32, wave) * step(.74, .62, wave) * step(-.34, -.18, N.fbm(P * np.array([27, 27, 12]), 2, 12) - .10 * np.abs(np.sin(2.5 * k + 6 * v)))
        cream = np.where(tail_, bars, cream * step(-.45, -.15, N.fbm(P * 12, 2, 31)))
        c = mix(fill_like(P, RUST), DEEP, step(.0, .5, N.fbm(P * 17, 3, 8)) * .75)
        c = mix(c, CREAM * (.86 + .22 * N.fbm(P * 45, 2, 17))[..., None], cream * .92)
        c = mix(c, hx("#C98A50"), step(-.25, -.75, s) * .55)                                       # paler below
        c = mix(c, hx("#C77A3E"), step(.44, .49, f) * .8)
        joint = tail_ * np.exp(-((t - 1.0) / .045) ** 2) + tail_ * np.exp(-(t / .035) ** 2)
        neck = np.exp(-((f - RINGS[0]) / .006) ** 2)
        shade = 1 - .55 * np.clip(joint + neck, 0, 1)
        # each ring laps over the next; the carapace has a cheek
        lap = .0085 * tail_ * t ** 2.2 * step(1.0, .97, t) * step(-.9, -.2, s)
        cheek = .004 * np.exp(-((f - .30 - .10 * s) / .012) ** 2) * (~tail_)
        return Skin(c * shade[..., None] * (1 + .10 * fine)[..., None], rough=.34 + .10 * fine, height=lap - cheek + .0006 * fine, occlusion=.5 + .5 * shade)

    return Part("trunk", surf, paint, (110, 26), (.875, .50), mask=lambda u, v: (0.0, 0.0, 0.0), displace=1.0)


def fill_like(P, c):
    return np.broadcast_to(np.asarray(c, float), P.shape).copy()


def claw(name, path, wide, tall, fingers, seed, upper=False):
    """The hand: a palm that narrows into its lower finger, or (``upper``) the finger that closes on it."""
    def paint(u, v, P):
        blotch = N.fbm(P * np.array([16, 16, 11]), 3, seed)
        c = mix(fill_like(P, PLUM), RUST * .8, step(.10, .5, N.fbm(P * 9, 2, seed + 1)) * .7)
        c = mix(c, CREAM, step(.13, .25, blotch) * .85)                                                  # pale islands in the dark palm
        edge = u + .06 * blotch
        if not upper:
            c = mix(c, CREAM, line(np.abs(u - .10 - .02 * blotch), .030, .02) * .8)
        c = mix(c, hx("#E6D3B2"), step(fingers, fingers + .06, edge))                                    # pale fingers,
        c = mix(c, DEEP, line(np.abs(edge - fingers - .19), .030, .02) * .45)                            # a brown band on them
        c = mix(c, hx("#D98A5C"), step(.88, 1.0, u) * .5)                                                # their ends warm
        s = np.sin(2 * np.pi * v) * (-1 if upper else 1)
        shade = 1 - .55 * step(.35, .9, s) * step(fingers, fingers + .08, u)                             # where the two meet
        if upper:
            shade = shade * (1 - .5 * step(.10, .0, u))
        fine = N.fbm(P * 70, 2, seed + 2)
        return Skin(c * shade[..., None] * (1 + .10 * fine)[..., None], rough=.30, height=.0012 * fine, occlusion=.4 + .6 * shade)
    return tube(name, PARTS[name], path, wide, tall, paint, (34, 16), detail=1.15, along=(1, 1))


def banded(colours, bands, seed, rough=.42):
    a, b = colours

    def paint(u, v, P):
        c = mix(fill_like(P, a), b, step(-.15, .20, np.sin(2 * np.pi * bands * u + .5) + .25 * N.fbm(P * 40, 2, seed)))
        joint = sum(np.exp(-((u - k) / .012) ** 2) for k in (.30, .62))
        return Skin(c * (1 - .35 * joint)[..., None], rough=rough)
    return paint


def plain(c, rough=.45, tip=None):
    return lambda u, v, P: Skin(mix(fill_like(P, c), c if tip is None else tip, step(.5, 1, u)), rough=rough)


def leaf(name, code, root, way, long_, wide, colour, edge, along=(0, 1), cells=(8, 5), mirror=True, tilt=0.0, droop=0.0):
    """A thin blade from a root along a way (f, r, h): a tail fan's plate, a swimming leg, a feeler's scale."""
    root, way = np.asarray(root, float), unit(np.asarray(way, float))
    side = unit(np.cross(np.array([0, 0, 1.0]) if abs(way[2]) < .8 else np.array([0, 1.0, 0]), way))
    top = np.cross(way, side)
    side, top = side * np.cos(tilt) + top * np.sin(tilt), top * np.cos(tilt) - side * np.sin(tilt)

    def surf(u, v):
        b = wide * np.sin(np.pi * np.clip(.10 + .80 * u, 0, 1)) ** .7 * np.where(u > .8, np.sqrt(np.clip(1 - ((u - .8) / .2) ** 2, 0, 1)) * .75 + .25, 1)
        q = root + way * (long_ * u)[..., None] + side * (b * (2 * v - 1))[..., None] + top * (-droop * long_ * u * u - .25 * wide * (2 * v - 1) ** 2)[..., None]
        return gl(q[..., 0], q[..., 1], q[..., 2])

    def paint(u, v, P):
        rays = .5 + .5 * np.cos(2 * np.pi * 9 * v)
        c = mix(fill_like(P, colour), edge, step(.72, .92, np.maximum(u, np.abs(2 * v - 1) * .93)))
        return Skin(c * (.85 + .25 * rays)[..., None], rough=.42, height=.0008 * rays)
    return Part(name, surf, paint, cells, (long_, 2 * wide), mirror=mirror, thick=lambda u, v: np.full(np.shape(u), .0035),
                mask=lambda u, v: (code / 16, along[0] + (along[1] - along[0]) * u, 1.0))


HIPS = [(.315, .050, -.062), (.245, .056, -.070), (.170, .056, -.070), (.100, .052, -.066)]
KNEES = [(.405, .135, -.015), (.295, .175, .000), (.150, .185, .000), (.025, .165, -.005)]
SHINS = [(.470, .175, -.085), (.325, .235, -.070), (.140, .245, -.070), (-.035, .220, -.075)]
FEET = [(.500, .175, -.150), (.340, .255, -GROUND), (.130, .265, -GROUND), (-.065, .240, -GROUND)]


def shrimp_parts():
    ps = [trunk()]
    # the arms go with their hands: how far along (G) is how much of the hand's turn they take
    for name, sg, e, thick in (("big claw", SIDE, .118, .030), ("small claw", -SIDE, .098, .021)):
        f0, r0, h0 = SHOULDER[name]
        ps.append(tube(name + " arm", PARTS[name], [(f0 - .05, r0 * .8, h0 - .01), (f0 + .04, r0 + sg * .045, h0 - .015), (f0 + .115, sg * e, h0 - .030)],
                       [(0, thick), (.6, thick), (1, thick * 1.15)], [(0, thick * 1.1), (.6, thick * 1.15), (1, thick * 1.2)], banded((CREAM, RUST), 1.6, 7), (12, 10), along=(0, 1)))
    ps.append(claw("big claw", [(.455, .112, -.062), (.58, .122, -.070), (.72, .102, -.092), (.83, .062, -.108), (.915, .024, -.108)],
                   [(0, .030), (.08, .046), (.32, .060), (.55, .054), (.72, .038), (1, .024)], [(0, .036), (.07, .064), (.28, .090), (.48, .082), (.62, .050), (.80, .036), (1, .021)], .64, 21))
    ps.append(claw("big claw", [(.685, .108, -.030), (.755, .092, -.020), (.840, .056, -.042), (.905, .026, -.078)],
                   [(0, .036), (.3, .036), (.7, .027), (1, .015)], [(0, .040), (.25, .040), (.65, .030), (1, .015)], .22, 23, upper=True))
    ps.append(claw("small claw", [(.440, -.096, -.070), (.54, -.106, -.082), (.65, -.090, -.104), (.80, -.034, -.122)],
                   [(0, .020), (.12, .031), (.35, .035), (.6, .021), (1, .008)], [(0, .023), (.12, .042), (.35, .045), (.55, .024), (.85, .015), (1, .007)], .52, 33))
    ps.append(claw("small claw", [(.590, -.102, -.066), (.665, -.088, -.070), (.745, -.060, -.092), (.795, -.036, -.108)],
                   [(0, .021), (.3, .019), (.7, .013), (1, .007)], [(0, .022), (.3, .020), (.7, .014), (1, .007)], .20, 35, upper=True))
    for k in range(4):
        name = f"leg{k}"
        colours = (LEMON, PLUM) if k else (CREAM, hx("#6A4A66"))
        w = .0155 if k else .0115
        ps.append(tube(name, PARTS[name], [HIPS[k], KNEES[k], SHINS[k], FEET[k]], [(0, w * 1.25), (.33, w), (.7, w * .72), (1, w * .35)],
                       [(0, w * 1.4), (.33, w * 1.1), (.7, w * .75), (1, w * .35)], banded(colours, 3.4, 40 + k), (18, 6), mirror=True, detail=.8))
    ps.append(tube("mouthpart", PARTS["mouthpart"], [(.37, .026, -.062), (.44, .040, -.100), (.505, .024, -.118)], [(0, .015), (.5, .013), (1, .007)], [(0, .015), (.5, .014), (1, .008)],
                   banded((CREAM, hx("#9A6A4A")), 1.5, 50), (8, 6), mirror=True, detail=.8))
    f, r, h = FEELER_ROOT
    ps.append(tube("feeler", PARTS["feeler"], [(f, r, h), (f + FEELER_LONG, r, h)], [(0, .0130), (.06, .0090), (.5, .0072), (1, .0048)], [(0, .0130), (.06, .0090), (.5, .0072), (1, .0048)],
                   plain(CORAL * .8, tip=CORAL), (40, 5), mirror=True, detail=.35))
    for d, up_ in ((.05, .16), (.10, .07)):
        ps.append(tube("feelerlet", PARTS["feelerlet"], [(.455, .016, .008), (.54, .022 + .3 * d, .020 + .2 * up_), (.72, .030 + d, .030 + up_)], [(0, .0085), (.4, .0062), (1, .0035)],
                       [(0, .0085), (.4, .0062), (1, .0035)], plain(CORAL * .7, tip=hx("#E6804A")), (12, 5), mirror=True, detail=.5))
    ps.append(leaf("scale", PARTS["body"], (.425, .040, -.012), (1, .16, .02), .115, .021, hx("#C98A5A"), CREAM, cells=(6, 4)))
    ps.append(tube("eye", 0, [(.396, .028, .030), (.436, .034, .037)], [(0, .011), (.6, .0150), (1, .013)], [(0, .011), (.6, .0150), (1, .013)],
                   lambda u, v, P: Skin(mix(fill_like(P, hx("#D8B890")), hx("#17110E"), step(.60, .72, u)), rough=.12), (6, 8), mirror=True, detail=1.3))
    # the fan: the middle plate and two on either side, held a little open
    ps.append(leaf("telson", 0, (-.345, 0, -.005), (-1, 0, -.22), .150, .030, RUST, CREAM, mirror=False, cells=(8, 6)))
    for ang, lo, wi, c in ((.30, .150, .034, RUST), (.62, .140, .036, DEEP)):
        ps.append(leaf("fan", 0, (-.340, .018, -.020), (-np.cos(ang), np.sin(ang), -.26), lo, wi, c, CREAM, cells=(8, 5), tilt=-.25))
    for k, f in enumerate((.07, -.01, -.09, -.165, -.235)):
        ps.append(leaf(f"paddle{k}", PARTS["paddle"], (f, .036, -.066 + .012 * (k == 4)), (-.42, .22, -1), .082 - .006 * k, .023, hx("#D9A878"), CREAM, cells=(5, 4)))
    for p in ps:
        if p.name.startswith("paddle"):
            k = int(p.name[6:])
            p.mask = (lambda k: lambda u, v: (PARTS["paddle"] / 16, u, k / 8))(k)
    return [outward(p) for p in ps]


def outward(p: Part) -> Part:
    """Turn a closed part's v round if its normals look inwards."""
    from aquarium.tools.assets_surface import frame
    if p.thick is not None:
        return p
    U, V = np.meshgrid(np.linspace(.2, .8, 9), (np.arange(16) + .5) / 16)
    P, _, _, n = frame(p, U, V)
    if (n * (P - P.mean(0, keepdims=True))).sum(-1).mean() < 0:
        s, q, m = p.surf, p.paint, p.mask
        p.surf, p.paint, p.mask = (lambda u, v: s(u, 1 - v)), (lambda u, v, P: q(u, 1 - v, P)), (lambda u, v: m(u, 1 - v))
    return p


# ---------------------------------------------------------------------------------------------------- the burrow
# its own axes, metres: x out of the hole, y right, z up from the open sand; the hole's mouth is at the origin
BURROW_M = 0.26
CELL = 0.0016
HOLE = dict(half=.0210, tall=.0125, mid=.0125, deep=.125)


def mix_(a, b, t):
    return a + (b - a) * t


def ground_at(x, y):
    """The sand's own shape: a low mound over the hole, and before it the spoil that has been pushed out, with the way worn into it."""
    p = np.stack([x, y, 0 * x], -1)
    lump = N.fbm(p * 34, 3, 4)
    # blunt in front, where the hole goes in, long and low behind; its foot runs out into the open sand
    a = np.where(x < -.040, .118, .046)
    r2 = ((x + .040) / a) ** 2 + ((y + .004) / .098) ** 2
    edge = 1 + .55 * N.fbm(p * 21, 2, 9) + .22 * N.fbm(p * 60, 2, 10)       # its outline, in tongues and bays
    r2 = r2 * mix_(1, edge, step(.35, .85, r2) * step(.004, -.02, x))
    front = step(-.045, -.005, x)
    mound = .0410 * np.clip(1 - r2, 0, 1) ** (2.0 - 1.15 * front) * (1 + .20 * lump)
    q2 = ((x - .040) / np.where(x > .040, .088, .070)) ** 2 + ((y - .004) / .074) ** 2
    q2 = q2 * mix_(1, edge, step(.35, .85, q2))
    fan = .0072 * np.clip(1 - q2, 0, 1) ** 1.4 * (1 + .5 * lump)
    way = np.exp(-((y - .003) / .023) ** 4) * step(-.03, .0, x) * step(.105, .055, x)
    rim = np.sqrt(np.minimum(r2, q2))
    low = -.0055 * step(.62, 1.02, rim) - .020 * step(.98, 1.42, rim)              # and it runs out thin
    a, b, k = mound, fan * (1 - .72 * way), .006                       # one runs into the other
    h = np.clip(.5 + .5 * (a - b) / k, 0, 1)
    return b + (a - b) * h + k * h * (1 - h) + low + .0022 * lump * step(1.3, .6, np.minimum(r2, q2)) * (1 - .8 * way) + .0004 * N.fbm(p * 160, 2, 6)


def hole_at(x, y, z):
    """Below 0 inside the tunnel: as broad as goby and shrimp side by side, a flat floor, going down as it goes in."""
    mid = HOLE["mid"] - .20 * np.maximum(-x - .030, 0)
    u, w = (y - .0) / HOLE["half"], (z - mid) / np.where(z > mid, HOLE["tall"], HOLE["tall"] * .95)
    r = (np.abs(u) ** 2.6 + np.abs(w) ** 2.6) ** (1 / 2.6)
    ragged = .0016 * N.fbm(np.stack([x, y, z], -1) * 90, 2, 8)
    return np.maximum(np.maximum((r - 1) * HOLE["tall"], x - .030), -(x + HOLE["deep"])) + ragged


def stones(rng):
    """(middle, half sizes, turn, its number): rubble and shell the shrimp has set round the mouth, and bits left on the fan."""
    out = []
    flat = lambda: rng.uniform((.8, .7, .22), (1.6, 1.2, .5)) if rng.random() < .45 else rng.uniform((.8, .7, .6), (1.3, 1.1, 1.0))      # noqa: E731
    n = 17
    for k in range(n):                                          # the arch
        a = np.pi * (k + .5) / n + rng.uniform(-.09, .09)
        big = rng.uniform(.0032, .0062) * (1.35 if .3 < a / np.pi < .7 else 1.0)
        out.append(((rng.uniform(-.012, -.003), (HOLE["half"] + .35 * big) * np.cos(a), HOLE["mid"] * .8 + (HOLE["tall"] + .50 * big) * np.sin(a)), big * flat(), rng.uniform(0, 2 * np.pi, 3), rng.uniform(.08, 1)))
    for k in range(46):                                         # behind and beside them
        a, q = rng.uniform(.02, .98) * np.pi, rng.uniform(1.15, 2.5)
        x, y = rng.uniform(-.060, -.002) * rng.uniform(.4, 1), HOLE["half"] * q * np.cos(a)
        out.append(((x, y, float(ground_at(np.array(x), np.array(y))) + .0006), rng.uniform(.0016, .0052) * flat(), rng.uniform(0, 2 * np.pi, 3), rng.uniform(.08, 1)))
    for k in range(120):                                        # coarse grit on the fan: what the water did not carry off
        x, y = .045 + .055 * rng.normal(), .004 + .034 * rng.normal()
        if np.hypot((x - .04) / .085, y / .07) > 1 or x < .004:
            continue
        worn = abs(y - .008) < .017 and x < .085
        s = rng.uniform(.0009, .0017) if worn else rng.uniform(.0012, .0042)
        out.append(((x, y, float(ground_at(np.array(x), np.array(y))) + .15 * s), s * rng.uniform((.8, .7, .35), (1.5, 1.2, .8)), (0, 0, rng.uniform(0, 6.3)), rng.uniform(.08, 1)))
    return out


def burrow():
    """(verts in glTF's axes, 1 = BURROW_M; faces; normals; uv; colours)"""
    from aquarium.tools.reef_mesh import compact, gradient_normals, surface_nets
    lo, hi = np.array([-.176, -.114, -.0200]), np.array([.150, .114, .0560])
    n = np.ceil((hi - lo) / CELL).astype(int) + 1
    ax = [lo[i] + CELL * np.arange(n[i]) for i in range(3)]
    x2, y2 = np.meshgrid(ax[0], ax[1], indexing="ij")
    H = ground_at(x2, y2)
    gx, gy = np.gradient(H, CELL)
    X, Y, Z = np.meshgrid(*ax, indexing="ij")
    sand = (Z - H[..., None]) / np.sqrt(1 + np.minimum(gx ** 2 + gy ** 2, 4))[..., None]
    hole = hole_at(X, Y, Z)
    d = np.maximum(sand, -hole).astype(np.float32)
    whose = np.zeros(d.shape, np.float32)
    for (c, h, turn, own) in stones(np.random.default_rng(12)):
        c, h = np.array(c), np.array(h)
        reach = h.max() * 1.5 + 3 * CELL
        i0, i1 = np.clip(((c - reach - lo) / CELL).astype(int), 0, n), np.clip(((c + reach - lo) / CELL).astype(int) + 2, 0, n)
        if (i1 - i0).min() < 2:
            continue
        w = tuple(slice(a, b) for a, b in zip(i0, i1))
        p = np.stack([X[w], Y[w], Z[w]], -1) - c
        ca, sa = np.cos(turn), np.sin(turn)
        R = np.array([[ca[2], -sa[2], 0], [sa[2], ca[2], 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, ca[0], -sa[0]], [0, sa[0], ca[0]]])
        q = p @ R / h
        r = np.linalg.norm(q, axis=-1)
        cut = np.random.default_rng(int(own * 1e6))              # broken faces: coral and shell, not pebbles
        for _ in range(9):
            face = unit(cut.normal(size=3))
            r = np.maximum(r, (q @ face) / cut.uniform(.52, .88))
        r = r * (1 + .16 * N.fbm(p * 2.2 / h.max() + own * 9, 3, 14))
        e = (r - 1) * h.min()
        # none of them stops the way in
        e = np.maximum(e, -(hole[w] + .0022)) if h.max() > .0028 else e
        k = e < d[w]
        d[w] = np.where(k, e, d[w])
        whose[w] = np.where(k & (e < CELL * 1.5), own, whose[w])
    v, f = surface_nets(d, lo, CELL)
    nrm = gradient_normals(d, lo, CELL, v)
    i = np.clip(np.rint((v - lo) / CELL).astype(int), 0, n - 1)
    own = whose[i[:, 0], i[:, 1], i[:, 2]]
    x, y, z = v.T
    inside = np.abs(hole_at(x, y, z)) < .0030
    deep = np.where(inside, step(.006, -.048, x), 0) + np.where(inside & (nrm[:, 2] < 0), .22, 0)
    way = step(.050, .030, np.abs(y - .004)) * step(-.062, -.045, x) * step(.128, .100, x) * step(.25, .55, nrm[:, 2])
    lift = way * np.where(x < .002, inside * step(.026, .020, np.abs(y)) * step(.016, .010, z), 1.0) * np.where((own > 0) & (z > .012), 0, 1)
    out = np.stack([y, z, -x], -1) / BURROW_M
    return out, f[:, ::-1].copy(), np.stack([nrm[:, 1], nrm[:, 2], -nrm[:, 0]], -1), np.stack([x, y], -1) / BURROW_M + .5, np.stack([lift, np.clip(deep, 0, 1), own, np.ones(len(v))], -1)


def write(name: str, ps, w: int, h: int, out: Path) -> dict:
    density = pack(ps, w, h)
    base, normal, orm = bake(ps, w, h)
    m = mesh(ps, w, h)
    size = write_glb(out / name / f"{name}.glb", name, m["verts"], m["faces"], m["normals"], m["uv"], m["colours"], base=base, normal=normal, orm=orm)
    print(f"  {name:18s} {len(m['faces']):6d} faces {len(m['verts']):6d} vertices  {w}x{h}  {density:5.0f} texels/m  {size / 1e6:.2f} MB", flush=True)
    return m


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*", default=[])
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    names = a.names or ["watchman_goby", "pistol_shrimp", "pistol_shrimp_v1"]
    if "watchman_goby" in names:
        write("watchman_goby", goby_parts(), 1024, 1024, a.out)
    if "pistol_shrimp" in names:
        write("pistol_shrimp", shrimp_parts(), 1024, 1024, a.out)
    if "pistol_shrimp_v1" in names:                             # its colours are its material's; the pictures a glTF wants are blank
        v, f, n, uv, c = burrow()
        dot = image(np.full((8, 8, 3), .7))
        write_glb(a.out / "pistol_shrimp" / "pistol_shrimp_v1.glb", "pistol_shrimp_v1", v, f, n, uv, c, base=dot, normal=image(np.full((8, 8, 3), (.5, .5, 1.0))), orm=dot)
        print(f"  pistol_shrimp_v1   {len(f):6d} faces {len(v):6d} vertices", flush=True)


if __name__ == "__main__":
    main()
