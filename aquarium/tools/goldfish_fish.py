"""The short-tailed ryukin of the goldfish tanks as a shape and a skin, on the shared small-fish tools (aquarium/tools/scene_fish.py: called, not edited).

    CPU="aquarium/tools/builder_cpu.sh python -m aquarium.tools.goldfish_fish"
    $CPU sheet OUT.jpg [look]           # the fish from every side of the glass, the shaders' own text run here
    $CPU beside OUT.jpg [look]          # each side beside the film or the photograph of the same side
    $CPU looks OUT.jpg                  # the five paints
    $CPU check                          # the drawn fans against the fans that push; the mouth; how far a point moves
    $CPU export                         # meshes, maps and rows into <workspace>/assets/goldfish

A body length here is the snout to the tail's root (11.5 cm on the hero), as in the movement's model: the tail goes on to 1.5. The outline was measured on the
film at 5:08 on a grid of body lengths; the skin is painted after that film and the photographs of a red-and-white ryukin (yatomi_008, ryukin_010: photos in
<workspace>/assets/goldfish/references). What moves by itself, stalk, fans, mouth, top fin, is aquarium/unreal/Shaders/goldfish_move.hlsl, run here as text.
"""
from __future__ import annotations

import sys
from dataclasses import replace

import numpy as np
from scipy.interpolate import PchipInterpolator

from aquarium.tools import noise as N
from aquarium.tools import scene_fish as F
from aquarium.tools.assets_fish_cast import fill, hx, iris, line, live, mix, tail
from aquarium.tools.assets_fish_shape import Body, Fin, Paired, Shape, _fin_skin, _sheet, distance, eye_part, flank, median_fin, paired_fin
from aquarium.tools.assets_surface import Part, Skin

step = N.smoothstep
L = .115                                        # metres: the hero
MOUTH_Y = -.045                                 # the lips' middle
LIP = .07                                       # the share of the body's length on the map that is the inside of the mouth
STALK, TAIL_LEN, FAN, TAIL_UP = .88, .56, np.radians(64), np.radians(-8)            # goldfish_motion.py's
FULL = {"mouth": 1.0, "swing": 1.5, "trail": 1.0, "open": 1.0, "sail": .6}          # what 1 in the record is, for x[2] .. x[6]

# the fans' edge: how long the ray is that lies at q (1 the upper edge, -1 the lower), measured on the film at 5:08 and drawn a little rounder
EDGE = PchipInterpolator([-1.0, -.90, -.72, -.49, -.27, -.05, .10, .36, .64, .84, .94, 1.0], [.46, .555, .525, .455, .385, .325, .315, .345, .435, .535, .56, .50])


def shape() -> Shape:
    return Shape(
        top=[(0, -.005), (.012, .016), (.03, .038), (.06, .062), (.10, .090), (.15, .118), (.20, .140), (.25, .152), (.285, .156), (.31, .212), (.35, .280), (.40, .318), (.47, .350), (.55, .383), (.62, .390), (.70, .378),
             (.78, .345), (.85, .296), (.91, .225), (.96, .145), (1.0, .085), (1.05, .055)],
        bottom=[(0, -.085), (.012, -.104), (.03, -.130), (.06, -.175), (.10, -.245), (.15, -.330), (.20, -.408), (.25, -.468), (.31, -.515), (.38, -.550), (.47, -.573), (.56, -.580), (.65, -.572), (.73, -.543), (.80, -.490), (.85, -.415),
                (.885, -.315), (.92, -.200), (.96, -.130), (1.0, -.105), (1.05, -.088)],
        width=[(0, .062), (.012, .092), (.03, .118), (.06, .145), (.10, .170), (.15, .190), (.20, .204), (.25, .212), (.29, .213), (.33, .235), (.38, .268), (.46, .292), (.56, .302), (.66, .300), (.74, .285), (.81, .250), (.87, .195),
               (.92, .130), (.96, .080), (1.0, .046), (1.05, .024)],
        eye=(.215, -.055, .045),
        dorsal=[Fin([(.482, .690, .645), (.53, .745, .648), (.60, .815, .612), (.68, .885, .540), (.76, .945, .445), (.84, 1.00, .345), (.92, 1.030, .235), (.975, 1.035, .130)], soft=17)],
        anal=[], tail=tail([(0, 1.4, .3), (0, 1.3, 0), (0, 1.2, -.5)], soft=26),
        pectoral=Paired(((.395, -.335), (.402, -.425)), [(.590, -.325), (.655, -.375), (.675, -.435), (.655, -.505), (.600, -.555), (.525, -.565)], out=36, soft=15),
        pelvic=Paired(((.665, -.560), (.580, -.574)), [(.905, -.640), (.925, -.700), (.905, -.775), (.850, -.835), (.775, -.835), (.705, -.780)], out=24, soft=9),
        gill=(.470, -.175, .165, .075), mouth=(.028, -.05), scale=.036, scaled_from=.42, detail=1.55, stretch=1.0, ridge=(1.45, .84))


# ------------------------------------------------------------------------------------------------ the body: one skin from the back of the mouth to the tail

SAC = [(.40, -.03), (.47, .012), (.53, .018), (.60, .004), (.68, -.030), (.76, -.090), (.82, -.165), (.862, -.260), (.88, -.33)]      # the upper edge of the belly's bag, on the film


def sculpt(x, y):
    """How far the flank stands out from the plain egg, body lengths: the bag of the belly and the hollow over it, the hump that stands up behind the head,
    the gill cover, the cheek round the eye."""
    d = distance(x, y, SAC)
    under = np.where(y < np.interp(x, *np.array(SAC).T), 1.0, -1.0)
    on = step(.42, .56, x) * (1 - step(.76, .85, x))
    out = on * (.018 * np.exp(-((d - .055) / .050) ** 2) * (under > 0) - .014 * np.exp(-(d / .046) ** 2) - .012 * np.exp(-((d - .07) / .06) ** 2) * (under < 0))
    nape = x - (.300 + .10 * np.clip(.17 - y, 0, .3))                          # the fold between the head and the hump leans back as it comes down
    high = step(-.10, .06, y)
    out = out + high * (.020 * step(.0, .055, nape) * (1 - step(.10, .30, nape)) - .016 * np.exp(-(nape / .016) ** 2))
    ring = np.hypot(x - .215, (y + .055) * .95)                                # the eye stands out in a collar of skin
    out = out + .014 * np.exp(-((ring - .054) / .020) ** 2) - .006 * np.exp(-((ring - .092) / .020) ** 2)
    out = out + step(.30, .20, x) * step(-.02, -.10, y) * .005 * N.fbm(np.stack([x * 17, y * 17, 0 * x], -1), 3, 41)      # and the cheek is soft
    out = out + step(.32, .20, x) * step(-.02, .10, y) * .010 * N.fbm(np.stack([x * 26, y * 26, 0 * x], -1), 3, 77)       # the crown is lumpy
    g = x - gill_edge(y)                                                       # the gill cover: a plate that ends in an edge, and the fold behind it
    tall = step(.10, .02, y) * step(-.46, -.36, y)
    out = out + tall * (.014 * step(-.13, -.012, g) * step(.010, -.004, g) - .010 * np.exp(-((g - .014) / .014) ** 2))
    out = out + .012 * np.exp(-(((x - .20) / .07) ** 2 + ((y + .20) / .08) ** 2))                        # a full cheek under the eye
    out = out + .012 * np.exp(-(((x - .072) / .013) ** 2 + ((y - .052) / .012) ** 2))                    # a flap of skin by each nostril
    return out


def gill_edge(y):
    return .400 - 1.15 * (y + .16) ** 2


def muzzle(side, y):
    """How far the front of the head comes forward: a short thick muzzle round the mouth, with a round lip on its end."""
    q = np.hypot(side / .118, (y - MOUTH_Y) / .084)
    return .026 * np.exp(-q ** 4) + .010 * np.exp(-((q - .68) / .17) ** 2)


class Egg(Body):
    """The generator's body, whose map begins at the back of the mouth and comes out over the lips."""

    def surf(self, u, v):
        k = (np.asarray(u, float) - LIP) / (1 - LIP)
        P = super().surf(np.maximum(k, 0), v)
        x, y = P[..., 2] + .5, P[..., 1]
        side = np.sin(np.pi * v)
        P = P.copy()
        P[..., 0] -= sculpt(x, y) * side ** 1.2
        inn = k < 0
        if inn.any():                                                          # the inside: from its dark end to the lips
            t = np.clip(u / LIP, 0, 1)
            c, s = np.cos(np.pi * v), np.sin(np.pi * v)
            grow = .30 + .70 * np.sqrt(t)
            q = np.stack([-.062 * grow * s, MOUTH_Y + .041 * grow * c, .070 * (1 - t) - .5 + 0 * s], -1)
            P = np.where(inn[..., None], q, P)
        P[..., 2] -= muzzle(np.abs(P[..., 0]), P[..., 1]) * step(.20, .08, x)
        return P


def skin_of(s: Shape, colour, seed) -> Part:
    body = Egg(s)

    def paint(u, v, P):
        k = np.maximum((u - LIP) / (1 - LIP), 0)
        f, relief = flank(Body(s), k, v, seed)
        f.side = np.abs(P[..., 0])
        got = colour("body", f)
        shade = np.asarray(relief["shade"])
        inn = u < LIP
        lips = np.exp(-(((f.x - .010) / .012) ** 2))                           # the lips are thick and round
        got.albedo = got.albedo * shade[..., None]
        got.albedo = np.where(inn[..., None], hx("#7E1E1C") * (.04 + .55 * np.clip(u / LIP, 0, 1)[..., None] ** 3), got.albedo)
        got.height = np.where(inn, 0, relief["height"] + got.height + .005 * lips)
        got.occlusion = np.where(inn, .3, np.clip(.35 + .65 * shade, 0, 1) * got.occlusion)
        got.rough = np.clip(got.rough + .14 * (f.each - .5) + .05 * f.soft, .2, 1)
        got.metal = np.where(inn, 0, np.clip(got.metal * (.60 + .8 * f.each), 0, 1))
        return got

    def normal(u, v, n):
        edge = np.minimum(v, 1 - v)
        return n * np.stack([step(0, .02, edge), np.ones_like(u), np.ones_like(u)], -1) + 1e-6

    d = s.detail
    return Part("body", body.surf, paint, (int(96 * d), int(34 * d)), (1.12, 1.35), normal=normal, mirror=True, displace=.8, mask=lambda u, v: ((np.asarray(u) < LIP) * 1.0, 0.0, 0.0))


# ------------------------------------------------------------------------------------------------ the fans

def fan_part(s: Shape, colour, seed) -> Part:
    """One of the two, fully open, as the shader takes it up: r out along a ray, the ray by its angle."""
    soft = s.tail.soft

    def surf(u, v):
        xr = 1 - 2 * np.asarray(v, float)
        far = EDGE(xr) * (1 + .020 * N.fbm(np.stack([np.asarray(v, float) * 9, 0 * xr, 0 * xr], -1), 3, 31))
        r = .035 + (far - .035) * u
        th, low = xr * FAN, (1 - xr) / 2
        zr, yr = STALK * 0 + .12 + r * np.cos(th), r * np.sin(th)
        x = r * (.06 + .88 * np.maximum(low, 0) ** 1.2)
        y = zr * np.sin(TAIL_UP) + yr * np.cos(TAIL_UP)
        z = STALK + zr * np.cos(TAIL_UP) - yr * np.sin(TAIL_UP)
        return np.stack([-x, y, z - .5], -1)

    paint = lambda u, v, P: _fin_skin("tail", colour, v, u, P, s.tail, .56, seed, opacity=.75)      # noqa: E731
    d = s.detail
    return Part("tail", surf, paint, (int(15 * d), int(34 * d)), (.56, .95), mask=lambda u, v: (0.0, step(.04, .22, u), 0.0), thick=lambda u, v: _sheet(u, .0065, .0008), mirror=True, detail=1.0)


def bulging(s: Shape, iris_) -> Part:
    """The generator's eye, standing out of its collar as a goldfish's does."""
    eye = eye_part(s, iris_, s.detail)

    def surf(u, v):
        r = np.hypot(2 * np.asarray(u, float) - 1, 2 * np.asarray(v, float) - 1) / 1.42
        return eye.surf(u, v) + np.stack([-.016 - .012 * np.sqrt(np.maximum(1 - r * r, 0)), 0 * r, 0 * r], -1)
    return replace(eye, surf=surf)


def own_parts(s: Shape, colour, iris_=None) -> list[Part]:
    small = median_fin("anal", s, Fin([(.905, .885, -.345), (.930, .925, -.395), (.950, .975, -.412), (.968, 1.025, -.385), (.980, 1.045, -.320)], soft=8), -1, colour, 4)
    return [skin_of(s, colour, 1), fan_part(s, colour, 6), bulging(s, iris_), F.pair(small, ((.905, -.215), (.980, -.125)), 14)]


# ------------------------------------------------------------------------------------------------ the paints

def film_red(part, f):
    """The film's fish: a cool crimson back with a soft bloom on it, a warm orange-red bag of a belly with a glint on each scale, a white cheek, a red nose, and fins whose
    orange runs out along the rays into a clear edge."""
    x, y = f.x, f.y
    crimson, red, orange, amber, white = hx("#C4222E"), hx("#D02E2C"), hx("#D03A1E"), hx("#DC5A20"), hx("#E6DCD2")
    if part == "body":
        w = .06 * f.soft
        bag = step(-.10, .12, np.interp(x, *np.array(SAC).T) - y + .4 * w) * step(.40, .56, x)
        c = mix(fill(f, crimson), red, step(.25, .75, f.t + w))
        c = mix(c, orange, bag * step(-.02, -.40, y + w) * .85)
        c = mix(c, amber, bag * step(-.20, -.55, y + 1.5 * w) * .35)
        c = mix(c, hx("#E88A34"), bag * f.spot * (.10 + .60 * f.each ** 2) * .32)
        c = mix(c, hx("#7E0E16"), .42 * f.rim * step(.42, .5, x) * (.45 + .55 * bag))
        c = mix(c, hx("#D8707C"), np.clip(.15 + .16 * f.soft + .14 * f.fine, 0, 1) * np.maximum(step(-.05, .20, y), .8 * step(.54, .40, x)) * step(.98, .8, x))      # a bloom, pale and mottled, over the back
        c = mix(c, hx("#CF3448"), .55 * step(.34, .10, x) * step(-.04, .08, y))                                         # the crown is pinker still
        c = mix(c, hx("#F2A0A0"), .5 * np.clip(f.fine - .25, 0, 1) * step(.32, .22, x) * step(0, .1, y))
        # the white cheek: from under the eye to the throat, bounded behind by the gill cover, in front by the red nose and lips
        back = gill_edge(y) - .085 + .035 * f.soft
        nose = np.hypot(f.side / .128, (y + .040) / .122) + .16 * f.soft                                                 # red round the mouth and up between the eyes
        under = -.030 + .16 * np.maximum(x - .20, 0) * -1.6 + .55 * (f.side - .12) * step(.14, .06, x)                    # white up to the eye, and beside it on the front
        cheek = step(.020, -.020, x - back) * step(.018, -.030, y - under + .030 * f.soft) * step(.92, 1.16, nose)
        throat = step(-.30, -.47, y + .03 * f.soft) * step(.36, .26, x)
        c = mix(c, hx("#DC6A48"), throat * .75)
        cheek = cheek * (1 - .85 * throat)
        c = mix(c, hx("#CC3038"), step(.24, .10, x) * (1 - cheek) * .5)
        c = mix(c, mix(np.broadcast_to(white, c.shape), hx("#E0A090"), np.clip(.16 + .6 * f.soft + .25 * f.fine + .5 * step(.35, .15, f.side) * step(-.24, -.34, y), 0, .55)), cheek * .95)
        fold = x - (.300 + .10 * np.clip(.17 - y, 0, .3))
        c = c * (1 - .45 * np.exp(-(fold / .013) ** 2) * step(-.10, .05, y))[..., None]                                  # and in the fold behind the head
        lip = np.hypot(f.side / .118, (y - MOUTH_Y) / .084)                                                              # the groove round the lips
        c = c * (1 - .30 * np.exp(-((lip - 1.02) / .12) ** 2) * step(.12, .05, x))[..., None]
        g = x - gill_edge(y)
        c = c * (1 - .42 * np.exp(-((g - .010) / .009) ** 2) * step(.10, .02, y) * step(-.46, -.36, y))[..., None]       # the shadow under the gill cover's edge
        c = mix(c, hx("#FFB23C"), .70 * np.exp(-(((x - .99) / .022) ** 2 + ((y - .012) / .020) ** 2)) * (.5 + .5 * f.each))    # a glint of gold at the tail's root
        glint = (.04 + .16 * bag * f.spot * (.2 + .8 * f.each)) * (1 - cheek) * step(.36, .46, x) + .06 * cheek
        return Skin(live(c, f, .55), rough=np.clip(.44 + .12 * f.rim + .06 * f.soft - .06 * cheek, .25, 1), metal=np.clip(glint, 0, 1))
    ray = f.rim
    c = mix(fill(f, hx("#DC3A1E")), hx("#F0642C"), .5 * ray)
    clear = hx("#E6C4B4")
    if part == "tail":
        c = mix(fill(f, hx("#CE2E26")), c, step(.05, .35, f.t))
        out = step(.50, .95, f.t + .14 * f.soft - .09 * ray)
        c = mix(c, mix(np.broadcast_to(hx("#F08A5A"), c.shape), clear, step(.62, .95, f.t)), out * .9)
    elif part == "dorsal":
        c = mix(fill(f, hx("#D83428")), hx("#EE5A30"), .45 * ray)
        out = step(.50, .86, f.t + .10 * f.soft - .11 * ray)
        c = mix(c, mix(np.broadcast_to(hx("#EE9A78"), c.shape), hx("#D8C8C4"), step(.6, .85, f.t)), out * .9)
        front = step(.040, .012, x - .50 - .70 * f.t * .29)
        c = mix(c, hx("#0E0C10"), front * step(.55, .70, f.t) * .9)
        c = mix(c, hx("#1A1214"), .8 * step(.960, .988, f.t) * step(.78, .60, x))
    elif part == "pectoral":
        c = mix(fill(f, hx("#E2503C")), hx("#F08058"), .5 * ray)
        c = mix(c, clear, step(.50, .98, f.t + .1 * f.soft - .15 * ray) * .75)
    else:
        c = mix(c, hx("#EE8450"), step(.35, .8, f.t) * .7)
        c = mix(c, clear, step(.62, .98, f.t + .08 * f.soft - .15 * ray) * .75)
    return Skin(live(c, f, .5), rough=.42)


def _patched(base, over, where, fins_over, silver=.18):
    """Two colours in patches that keep to the scales: `where(x, y, f)` 0..1 of the second."""
    def colour(part, f):
        x, y = f.x, f.y
        if part == "body":
            k = np.clip(where(x, y, f), 0, 1)
            k = step(.42, .58, k + .22 * (f.each - .5))
            c = mix(fill(f, base), over, k)
            c = mix(c, c * .72 + .02, .30 * f.rim * step(.42, .5, x))
            c = mix(c, np.minimum(c * 1.35 + .05, 1), .35 * f.spot)
            white = 1 - k
            c = mix(c, hx("#E8A294"), white * np.clip(.10 + .26 * f.soft + .22 * step(.05, -.45, y) + .30 * np.exp(-((x - gill_edge(y)) / .05) ** 2) * step(.05, -.05, y), 0, .5))      # white skin is pink where it is thin
            c = mix(c, hx("#C9B7A8"), white * .30 * f.rim * step(.42, .5, x))                  # each scale's edge
            c = mix(c, hx("#BFC4C4"), white * .22 * step(.0, .30, y))                          # and a cool back
            return Skin(live(c, f, .45), rough=.36 + .14 * f.rim, metal=(silver * (1 - .35 * k) * (.35 + .65 * f.spot)) * step(.38, .5, x) + .08)
        k = np.clip(fins_over(part, f), 0, 1)
        c = mix(fill(f, hx("#EDE8E4")), over, k)
        c = mix(c, hx("#F4F1EE"), step(.62, .95, f.t + .08 * f.soft) * .7)
        return Skin(live(c, f, .35), rough=.42)
    return colour


def _spots(x, y, seed, size):
    return N.fbm(np.stack([x * size, y * size, 0 * x], -1), 2, seed) * .5 + .5


def red_white(part, f):
    """Red saddle, white belly and fins (yatomi_008, ryukin_019)."""
    where = lambda x, y, f: step(-.16, .02, y + .10 * f.soft + .06 * np.sin(x * 9)) * step(1.02, .94, x) + .8 * step(.12, .06, x)      # noqa: E731
    fins = lambda part, f: {"dorsal": .95 - .9 * step(.55, .8, f.t), "tail": .75 * step(.5, .15, f.t + .15 * f.soft)}.get(part, .15)      # noqa: E731
    return _patched(hx("#F2EDE8"), hx("#E03010"), where, fins)(part, f)


def calico(part, f):
    """Orange patches on white with a few black flecks (ryukin_010)."""
    where = lambda x, y, f: np.maximum(step(.47, .55, _spots(x, y, 5, 5.2)), step(.09, .045, np.hypot(x - .16, (y - .10) * 1.2))) * step(.10, .16, x)      # noqa: E731
    fins = lambda part, f: step(.56, .62, _spots(f.x, f.y, 9, 9.0)) * .9 * step(.95, .75, f.t)      # noqa: E731
    s = _patched(hx("#F1EEEA"), hx("#F0681A"), where, fins)(part, f)
    k = step(.76, .80, _spots(f.x, f.y, 21, 11 if part == "body" else 16) + (0 if part == "body" else .05)) * (1.0 if part != "body" else step(.3, .4, f.x))
    s.albedo = mix(s.albedo, hx("#15100E"), k * .9)
    return s


def red_cap(part, f):
    """White, with a red cap (a tancho)."""
    where = lambda x, y, f: step(.16, .10, np.hypot((x - .19), (y - .15) * 1.1) + .02 * f.soft)      # noqa: E731
    return _patched(hx("#F3EFEC"), hx("#D8161A"), where, lambda part, f: .0 * f.t, silver=.26)(part, f)


def gold(part, f):
    """Plain deep orange-gold, the commonest of all."""
    if part == "body":
        x, y = f.x, f.y
        c = mix(fill(f, hx("#EC500C")), hx("#F4701A"), step(.10, .55, f.t + .06 * f.soft))
        c = mix(c, hx("#FFB066"), step(.55, .98, f.t + .08 * f.soft) * .65)
        c = mix(c, hx("#FFD890"), .36 * f.spot)
        c = mix(c, hx("#A83C06"), .30 * f.rim)
        return Skin(live(c, f, .5), rough=.32 + .13 * f.rim, metal=(.16 + .26 * step(.3, .8, f.t)) * step(.38, .5, x) * (.4 + .6 * f.spot))
    c = mix(fill(f, hx("#F26A1C")), hx("#FFA45C"), .45 * f.rim)
    c = mix(c, hx("#FFE6CC"), step(.5, .97, f.t + .1 * f.soft) * .75)
    return Skin(live(c, f, .4), rough=.42)


PAINTS = {0: film_red, 1: red_white, 2: calico, 3: red_cap, 4: gold}
NAMES = {0: "the film's red", 1: "red and white", 2: "calico", 3: "red cap", 4: "gold"}
EYES = {0: ("#C08A38", "#7E4A22", "#34140E"), 1: ("#E6B870", "#8A5A2C", "#40240C"), 2: ("#E8ECEE", "#B9C2C6", "#59656A"), 3: ("#E8ECEE", "#C0B0A8", "#6A5048"), 4: ("#E8B050", "#8A5A1C", "#4A2A0C")}


def _recipe(k):
    def recipe():
        return shape(), PAINTS[k], iris(*EYES[k], streaks=.15)
    recipe.__name__ = recipe.__qualname__ = f"ryukin{k}"                       # the generator's cache goes by this name
    recipe.__module__ = __name__
    return recipe


SIDE = {"swing": .7, "back": .2, "droop": .52, "apart": .5, "power": .40}


def kind(look=0, size=2048) -> F.Kind:
    return F.Kind(_recipe(look), {"swing": (0.0, 0.0, 0.0), "wave": 1.0, "pivot": .5, "bend_full": 0.0}, dict(SIDE), more=lambda s, colour: own_parts(s, colour, iris(*EYES[look], streaks=.15)), without=("body", "tail", "eye"), length=L,
                  sheen=(1.0, .10, .75, 1.0), clear={"pectoral": lambda t: .74 - .34 * step(.4, .95, t), "tail": lambda t: .94 - .66 * step(.52, .97, t), "dorsal": lambda t: .95 - .66 * step(.55, .94, t), "pelvic": lambda t: .82 - .36 * step(.5, .95, t),
                                                     "anal": .7}, size=size)


def fish(look=0, size=2048) -> F.Fish:
    """The kind, and in its extra UV what the shader asks: on the top, belly and under-tail fins, how far out from the foot."""
    f = F.build(kind(look, size))
    s = shape()
    body = Body(s)
    for m in f.level:
        P, part = m["points"], m["uv1"][:, 1]
        uv = m["uv1"].copy()
        z = P[:, 2] + .5
        top_ = part == 2
        a = np.clip((z - .48) / .5, 0, 1)
        uv[top_, 0] = np.clip((P[top_, 1] - body.top(np.clip(z[top_], 0, 1.04))) / (.27 * (1 - .45 * a[top_] ** 2)), 0, 1)
        belly, small = part == 6, part == 3
        uv[belly, 0] = np.clip(np.hypot(z[belly] - .62, P[belly, 1] + .567) / .32, 0, 1)
        uv[small, 0] = np.clip(np.hypot(z[small] - .94, P[small, 1] + .17) / .24, 0, 1)
        m["uv1"] = uv
    return f


# ------------------------------------------------------------------------------------------------ the movement: the shader's own text

SOFT = ("SoftA", "SoftB", "SoftC", "SoftD", "SoftE")
OWN_IN = {"Own": 4, "Sail": 1, "Wave": 1, "Tail": 4, "Hang": 2, "VC": 3, **{k: 4 for k in SOFT}, "Top": 3}
OWN_NUMBERS = {"Tail": (STALK, 1.0 - STALK, TAIL_LEN, float(FAN)), "Hang": (0.0, float(TAIL_UP))}
REST = {"mouth": .1, "swing": 0.0, "trail": 0.0, "open": .84, "sail": .1, "wave": 0.0, "pect": .25, "pamp": .3, "k": (.0, .0, 0.0), "x": (0.0, 0.0), "cloth": (0.0,) * 23}


class Mover:
    """fins_move.hlsl with goldfish_move.hlsl in it: a pose in, the mesh's points and normals out."""

    def __init__(self):
        from aquarium.tools.shader_run import compiled, text
        self.run = compiled(text("fins_move", OWN=text("goldfish_move")), {**F.MOVE_IN, **OWN_IN}, {"Turned": 4})

    def own(self, m, pose):
        q = {**REST, **pose}
        return {"Own": (float(q["mouth"]), float(q["swing"]), float(q["trail"]), float(q["open"])), "Sail": float(q["sail"]), "Wave": float(q["wave"]), "VC": m["colours"][:, :3], **OWN_NUMBERS,
                **{k: tuple(float(v) for v in q["cloth"][4 * j:4 * j + 4]) for j, k in enumerate(SOFT)}, "Top": tuple(float(v) for v in q["cloth"][20:23])}

    def record(self, pose):
        q = {**REST, **pose}
        return (float(q["wave"]), 0.0, 0.0, float(q["pect"]), float(q["pamp"]), tuple(map(float, q["k"])), tuple(map(float, q["x"])))

    def points(self, fish, metres, pose, level=0):
        """In the body's frame (right, back, tail), metres; the normals beside."""
        m = fish.level[level]
        bound = lambda **k: self.run(**k, **self.own(m, pose))      # noqa: E731
        P, n, _ = F._moved(bound, m, fish.numbers, np.eye(3), metres, self.record(pose))
        return P * metres, n


def picture(fish, mover, pose, skinner=[], up=None, bounce=(.80, .73, .62), **k):
    """up: which way is up in the fish's own frame (nose, right, back), where it hangs in a tank over pale gravel: the lamp is then there, and the
    light the gravel throws back reaches the sides and the belly (scene_fish.picture's own soft light has none)."""
    if not skinner:
        skinner.append(F.skinner())
    m = fish.level[k.get("level", 0)]
    bound = lambda **q: mover.run(**q, **mover.own(m, pose))      # noqa: E731
    skin = skinner[0]
    if up is not None:
        up = np.asarray(up, float)

        def skin(**q):
            s = dict(skinner[0](**q))
            s["Glow"] = s["Glow"] + s["return"] * (.5 - .5 * (s["Nrm"] @ up))[:, None] * np.asarray(bounce)
            return s
        k["lamp"] = (*(up * 60), 45)
    return F.picture(fish, state=mover.record(pose), runs={"move": bound, "skin": skin}, **k)


# ------------------------------------------------------------------------------------------------ looking

VIEWS = [("side", (90, 0), {}), ("nose down, browsing", (90, 0), {"swing": .15, "mouth": .7, "k": (-.3, -.2, .1), "pect": .15}), ("face on, mouth shut", (3, 2), {"mouth": .05}), ("face on, mouth open", (3, 2), {"mouth": 1.0}),
         ("front, three-quarter", (38, 8), {}), ("from behind", (176, 8), {"swing": .1}), ("behind, turning: the fan swung", (150, 12), {"swing": 1.1, "trail": -.2, "open": 1.0}), ("behind and to the side", (130, 5), {"swing": -.3}),
         ("from above", (90, 68), {}), ("from below", (90, -60), {})]


def sheet(out, look=0, cell=(620, 500)):
    from PIL import Image, ImageDraw
    from aquarium.tools.goldfish_sketch import _font
    f, mv, pics = fish(look), Mover(), []
    for name, view, pose in VIEWS:
        p = Image.fromarray(picture(f, mv, pose, size=cell, view=view, water=(.05, .055, .06), fill=(26.0,), ss=3))
        ImageDraw.Draw(p).text((6, 4), name, fill=(255, 226, 150), font=_font(15))
        pics.append(np.asarray(p))
    rows = [np.concatenate(pics[i:i + 5], 1) for i in range(0, len(pics), 5)]
    Image.fromarray(np.concatenate(rows)).save(out, quality=92)
    print("wrote", out)


def looks(out, cell=(620, 500)):
    from PIL import Image
    mv = Mover()
    rows = []
    for k in PAINTS:
        f = fish(k)
        rows.append(np.concatenate([picture(f, mv, {"swing": .15}, size=cell, view=v, water=(.05, .055, .06), fill=(26.0,), ss=2) for v in ((90, 0), (35, 6), (150, 10))], 1))
    Image.fromarray(np.concatenate(rows)).save(out, quality=90)
    print("wrote", out)


# (seconds into the film or a photograph's name; the picture's part: left, top, right, bottom, in shares; our view; roll, tips the nose down; pose)
BESIDE = [(308.0, (.24, .0, .62, .62), (-90, 0), -26, {"swing": .10, "mouth": .15, "k": (-.3, -.3, .1), "pect": .2}),
          (309.0, (.24, .0, .66, .64), (-90, 0), -24, {"swing": -.05, "mouth": .8, "k": (.2, .2, 0), "pect": .6}),
          (348.0, (.58, .10, .80, .62), (3, 24), 0, {"mouth": .95, "swing": .1, "pect": .3, "k": (.3, .3, .2), "pamp": .7}),
          (350.4, (.55, .10, .77, .62), (-16, 22), 0, {"mouth": .2, "swing": -.2, "pect": .6, "k": (.3, .3, .2), "pamp": .7}),
          (301.6, (.42, .0, .72, .60), (200, -12), 0, {"swing": -.35, "open": .95}),
          (313.6, (.48, .0, .78, .60), (168, -10), 0, {"swing": .55, "open": 1.0})]


def beside(out, look=0, high=470):
    """The film's or the photograph's same side above ours."""
    import subprocess
    from PIL import Image
    from aquarium.tools.common import workspace
    d = workspace() / "assets" / "goldfish"
    f, mv, tops, lows = fish(look), Mover(), [], []
    film = d / "references" / "film" / "ryukin_on_gravel_9TdfY9ys5a0.mp4"
    for t, (x0, y0, x1, y1), view, roll, pose in BESIDE:
        keep = d / "motion" / "film" / f"full_{t:06.1f}.jpg"
        if not keep.exists():
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-threads", "1", "-ss", f"{t:.2f}", "-i", str(film), "-frames:v", "1", "-q:v", "2", str(keep)], check=True)
        im = Image.open(keep)
        im = im.crop((int(x0 * im.width), int(y0 * im.height), int(x1 * im.width), int(y1 * im.height)))
        w = int(im.width * high / im.height)
        tops.append(np.asarray(im.resize((w, high), Image.LANCZOS)))
        got = picture(f, mv, pose, size=(w, high), view=view, water=(.055, .055, .055), lamp=(20, 0, 45, 45), fill=.86, ss=3)
        if roll:
            got = np.asarray(Image.fromarray(got).rotate(roll, Image.BICUBIC, fillcolor=(60, 60, 60)))
        lows.append(got)
    Image.fromarray(np.concatenate([np.concatenate(tops, 1), np.concatenate(lows, 1)])).save(out, quality=92)
    print("wrote", out)


# ------------------------------------------------------------------------------------------------ the checks and the files

def check() -> bool:
    """The drawn fans beside the ones that push (goldfish_motion.Ryukin.fan), in millimetres; the furthest a point moves."""
    from aquarium.tools import goldfish_motion as M
    from aquarium.service.world import swim as W
    f, mv = fish(0, 256), Mover()
    m = f.level[0]
    b = M.Ryukin(W.Pieces(np.zeros(M.PER, int)), slice(0, M.PER), 1, 1.0)
    on = m["uv1"][:, 1] == 4
    P0 = m["points"][on]
    dy, dz = P0[:, 1], P0[:, 2] + .5 - STALK
    zr, yr = dy * np.sin(TAIL_UP) + dz * np.cos(TAIL_UP) - .12, dy * np.cos(TAIL_UP) - dz * np.sin(TAIL_UP)
    r, x, sg = np.hypot(zr, yr), np.clip(np.arctan2(yr, zr) / FAN, -1, 1), np.sign(P0[:, 0])
    worst, far = 0.0, 0.0
    for sw, tr, op, wv in ((0, 0, 1, 0), (.8, -.4, .9, .3), (-1.3, .6, .6, .7), (.3, .9, .84, .1), (1.4, 0, 1, .5)):
        got, _ = mv.points(f, 1.0, {"swing": sw, "trail": tr, "open": op, "wave": wv, "sail": .5, "mouth": .0})
        far = max(far, float(np.linalg.norm(got - m["points"], axis=1).max()))
        b.swing[:], b.trail[:], b.open[:] = sw, tr, op
        for side in (-1.0, 1.0):                                               # the ripple, the cup and the folds are drawn, not felt by the water
            q = sg == side
            out_ = r[q] / TAIL_LEN
            ripple = .020 * out_ ** 2 * np.abs(np.sin(2 * np.pi * wv - 3.2 * x[q] + side)) + out_ * np.abs(.040 * (1 - 2.4 * x[q] ** 2) + .013 * np.sin(8.0 * x[q] + 1.3 * side))
            want = b.fan(r[q], x[q], side)[0]
            worst = max(worst, float((np.linalg.norm(got[on][q] - want, axis=1) - ripple).max()))
    ok = worst * L * 1000 < 1.2
    print(f"the drawn fans lie within {worst * L * 1000:.2f} mm of the ones that push, beside the ripple and the sheet's thickness; furthest a point moves {far * L * 100:.1f} cm; {len(m['points'])} points, {[len(q['faces']) for q in f.level]} triangles -> {'ok' if ok else 'NOT ok'}")
    print("side fin as drawn:", f.side())
    return ok


def export():
    from aquarium.tools import scene_glb as G
    rows = F.write("Goldfish", "Ryukin", fish(0), looks={k: fish(k) for k in PAINTS if k}, material="FishClear")
    for r in rows["numbers"]["fish"].values():
        r["vectors"].update({k: [round(float(x), 6) for x in v] for k, v in OWN_NUMBERS.items()})
    return rows, G


def main(a):
    if a[:1] == ["sheet"]:
        sheet(a[1], int(a[2]) if len(a) > 2 else 0)
    elif a[:1] == ["beside"]:
        beside(a[1], int(a[2]) if len(a) > 2 else 0)
    elif a[:1] == ["looks"]:
        looks(a[1])
    elif a[:1] == ["check"]:
        sys.exit(0 if check() else 1)
    elif a[:1] == ["export"]:
        import json
        print(json.dumps(export()[0]["meshes"]))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    from aquarium.tools import goldfish_fish
    goldfish_fish.main(sys.argv[1:])
