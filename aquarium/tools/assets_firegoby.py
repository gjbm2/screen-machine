"""The fire goby (Nemateleotris magnifica) and the hole a pair lives in: <out>/fire_goby.glb and <out>/fire_goby_v1.glb.

Both are drawn by M_Fish and are one species to the plug-in: variant 1 of it is the hole. Outlines measured in pixels on a side-on
photograph (Wikimedia Commons, page 193403646), colours from that one and thirty others there and on iNaturalist.
Vertex colour as the cast's; and in blue, 0.04 to 0.20 (an eye is 1), where along the first dorsal's base a ray stands: Shaders/fish_move.hlsl
folds the fin about that place. The hole: +Y out of the sand, 1 across, y = 0 the sand; all of it "membrane" (g = 1), so that the skin has no scales.

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.assets_firegoby --out <folder>
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator

from aquarium.tools import noise as N
from aquarium.tools.assets_fish_cast import fill, hx, iris, line, live, mix, step, tail
from aquarium.tools.assets_fish_shape import Body, Fin, Paired, Shape, _fin_skin, _sheet, body_part, eye_part, flank, median_fin, paired_fin
from aquarium.tools.assets_gltf import write_glb
from aquarium.tools.assets_surface import Part, Skin, bake, mesh, pack

ARCH = PchipInterpolator([0, .07, .13, .22, .3, .4, .5, .6, .7, .8, .87, .93, 1], [0, .011, .022, .032, .037, .045, .044, .043, .037, .028, .021, .010, 0])


def px(*pts):
    """The photograph's pixels as (x, y) in total lengths, the bend of the back mostly taken out."""
    x = (np.array([p[0] for p in pts], float) - 317) / 793
    y = (552 + 0.045 * (np.array([p[1] * 0 + p[0] for p in pts]) - 317) - np.array([p[1] for p in pts])) / 793
    return list(zip(x.round(4).tolist(), (y - 0.7 * ARCH(np.clip(x, 0, 1))).round(4).tolist()))


def rays(base, margin):
    """Fin rays from pixels along the base (x only) and points on the margin."""
    return [((b - 317) / 793, x, y) for b, (x, y) in zip(base, px(*margin))]


# the first dorsal: a sickle on the first two spines, then a low sail
LEAD = px((487, 474), (478, 430), (474, 380), (476, 320), (486, 250), (503, 190), (530, 140), (560, 107))
TRAIL = px((536, 474), (526, 436), (512, 400), (505, 355), (505, 310), (511, 250), (522, 195), (541, 143), (560, 107))
ROOTS = (487 - 317) / 793, (636 - 317) / 793


def tag(x):
    return 0.04 + 0.16 * np.clip((x - ROOTS[0]) / (ROOTS[1] - ROOTS[0]), 0, 1)


def shape() -> Shape:
    top = [(0, .0015), (.0015, .0130), (.006, .0245)] + px((330, 519), (350, 505), (375, 496), (420, 482), (490, 472), (560, 470), (630, 470), (700, 477), (780, 488), (860, 502), (930, 517), (985, 530), (1022, 536))
    bottom = [(0, .0005), (.0015, -.0100), (.006, -.0200)] + px((330, 577), (350, 588), (375, 593), (420, 597), (490, 598), (560, 597), (630, 595), (700, 594), (780, 596), (860, 599), (930, 603), (985, 607), (1022, 608))
    return Shape(
        top=top, bottom=bottom,
        width=[(0, .0006), (.0015, .0115), (.006, .0190), (.012, .0245), (.03, .034), (.06, .043), (.11, .049), (.18, .051), (.28, .050), (.4, .045), (.55, .036), (.7, .026), (.82, .016), (top[-1][0], .006)],
        eye=(.0635, .0090, .0268),
        dorsal=[Fin(rays((536, 560, 590, 622, 636), ((528, 440), (552, 447), (590, 449), (626, 451), (638, 466))), spines=4, spiny=.985, soft=1, notch=.05),
                Fin(rays((638, 665, 700, 750, 830, 900, 960, 1006), ((648, 456), (676, 441), (716, 435), (772, 440), (856, 463), (928, 487), (986, 508), (1030, 527))), soft=30)],
        anal=[Fin(rays((668, 690, 730, 790, 860, 930, 985), ((676, 603), (702, 617), (750, 629), (815, 634), (890, 633), (960, 627), (1010, 616))), soft=28)],
        tail=tail([(0, .945, .060), (0, .972, .044), (0, .990, .022), (0, .997, 0), (0, .992, -.024), (0, .974, -.047), (0, .944, -.062)], bow=.02, soft=15),
        pectoral=Paired(((.232, .006), (.236, -.022)), [(.345, .016), (.362, .004), (.362, -.010), (.345, -.024), (.315, -.034)], out=20, soft=14),
        pelvic=Paired(((.205, -.066), (.226, -.069)), [(.352, -.205), (.338, -.196), (.312, -.166), (.288, -.130)], out=13, soft=4, curl=.4),
        gill=(.186, -.012, .050, .024), mouth=(.030, -.010), scale=0, ridge=(.92, .88), detail=.95)


def crest(s: Shape, colour, seed: int) -> Part:
    """The sickle: its two edges are curves, so it is no fan of straight rays like the other fins."""
    def edge(points):
        p = np.array(points)
        k = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
        return PchipInterpolator(k / k[-1], p)
    lead, trail = edge(LEAD), edge(TRAIL)
    fin = Fin([], spines=2, spiny=.985, soft=1)

    def surf(u, v):
        b, a = 1 - v, u[..., None]
        p = lead(b) * (1 - a) + trail(b) * a
        return np.stack([np.zeros_like(u), p[..., 1] - 0.010 * (1 - b) ** 8, p[..., 0] - 0.5], -1)

    def paint(u, v, P):
        return _fin_skin("crest", colour, u, 1 - v, P, fin, 0.10, seed)

    roots = lambda u, v: tag(LEAD[0][0] + u * v ** 2 * (TRAIL[0][0] - LEAD[0][0]))          # towards the tip it all hangs on the first spine
    return Part("crest", surf, paint, (7, 34), (0.075, 0.48), detail=1.0, thick=lambda u, v: _sheet(1 - v, 0.0042, 0.0011),
                mask=lambda u, v: (0.0, N.smoothstep(0.01, 0.08, 1 - v), roots(u, v)))


def paint_fish(part, f):
    x, y = f.x, f.y
    yellow, white, orange, red, plum = hx("#CFD250"), hx("#DDD7E0"), hx("#F07A34"), hx("#DC3A18"), hx("#5A1634")
    skin = mix(fill(f, white), hx("#D9C6E2"), .5 * step(.0, -.05, y) * step(.09, .15, x) * step(.38, .24, x))
    wave = x + .012 * f.soft + .10 * y                                            # the belly turns red a little behind the back
    skin = mix(skin, hx("#F6B9A0"), step(.42, .53, wave))
    skin = mix(skin, orange, step(.48, .62, wave))
    skin = mix(skin, red, step(.58, .76, wave))
    core = np.exp(-((y - .006) / .040) ** 2)
    skin = mix(skin, plum, step(.68, .82, wave) * (.35 + .65 * core))
    skin = mix(skin, hx("#4A1012"), step(.86, .94, x) * .8)
    if part == "body":
        head = np.maximum(step(.115, .035, x - .5 * np.maximum(y, 0)), step(.17, .07, x) * step(.018, .040, y))
        skin = mix(skin, yellow, .85 * head * step(-.062, -.030, y))
        nape = step(.020, .055, x) * step(.235, .19, x)                             # blue and violet from between the eyes to the fin
        skin = mix(skin, hx("#9C86E0"), .85 * nape * step(.050, .024, f.t + .012 * f.fine))
        skin = mix(skin, hx("#A9C4F0"), .5 * nape * line(np.abs(f.t - .075), .018, .012))
        cell = np.stack([x * 78, y * 78, 0 * x], -1)                                # pale blue points over the nape and behind the eye
        i = np.floor(cell)
        h = N._cellhash(i.astype(np.int64), 5)
        d = np.hypot(cell[..., 0] - i[..., 0] - .5 - .8 * (h[..., 0] - .5), cell[..., 1] - i[..., 1] - .5 - .8 * (h[..., 1] - .5))
        dots = (1 - step(.12, .30, d * (.8 + .8 * h[..., 0]))) * (h[..., 2] > .35) * step(.09, .12, x) * step(.40, .27, x) * step(.012, .040, y)
        skin = mix(skin, hx("#9CE0EC"), .75 * dots)
        for cx, cy, r in ((.103, .004, .0065), (.118, .014, .0048), (.113, -.010, .0040)):
            skin = mix(skin, hx("#C9BEF0"), .9 * (1 - step(r * .7, r * 1.25, np.hypot(x - cx, y - cy))))
        lips = step(.030, .004, x) * step(.030, .005, np.abs(y + .004))
        skin = mix(skin, hx("#C6BE62"), .5 * lips)
        return Skin(live(skin, f, .45), rough=.46, metal=.10 * step(.55, .35, x) * step(.09, .16, x))
    if part == "crest":
        a, b = f.each * 0 + f.spot, f.t                                             # across from the leading spine; root to tip
        c = mix(fill(f, hx("#E9ECC0")), hx("#D9DE86"), step(.25, .9, b))
        c = mix(c, hx("#F4F2E4"), step(.25, .0, b))
        c = mix(c, hx("#7FB4E6"), .7 * line(np.abs(a - .27), .06, .05) * step(.75, .5, b))
        c = mix(c, hx("#C6401C"), .92 * step(.18, .10, a) * step(.80, .55, b))
        return Skin(live(c, f, .3), rough=.5)
    if part == "dorsal" and x.max() < .45:
        c = mix(fill(f, hx("#E6EAD6")), hx("#8FD4D0"), .7 * line(np.abs(np.modf(x * 85 + 20 * y)[0] - .5), .20, .1) * line(np.abs(f.t - .45), .25, .1))
        return Skin(live(c, f, .3), rough=.5)
    if part in ("dorsal", "anal"):
        c = mix(fill(f, hx("#F0D88C")), hx("#F49A34"), step(.42, .56, x))
        c = mix(c, hx("#E8501C"), step(.52, .74, x) * (.9 if part == "dorsal" else .65))
        c = mix(c, hx("#7A1A18"), step(.74, .90, x) * .8)
        if part == "dorsal":
            c = mix(c, hx("#3C2A20"), .85 * line(np.abs(f.t - .74), .045, .04) * step(.55, .66, x))         # the dark line along the fin
            c = mix(c, hx("#C93A1C"), .7 * step(.80, .88, f.t) * step(.44, .56, x))
            c = mix(c, hx("#1C0E12"), .9 * step(.955, .985, f.t))
        else:
            c = mix(c, hx("#46402A"), .8 * line(np.abs(f.t - (.72 - .9 * (x - .68))), .05, .04) * step(.64, .72, x))
            c = mix(c, hx("#E8C23A"), .4 * step(.85, .95, f.t) * step(.75, .55, x))
        return Skin(live(c, f, .4), rough=.5)
    if part == "tail":
        c = mix(fill(f, hx("#6E1614")), hx("#A32A18"), .6 * f.rim)
        up = np.abs(y - .004)
        c = mix(c, hx("#180C10"), .85 * line(np.abs(up - (.030 + .10 * (x - .90))), .0042, .003))
        c = mix(c, hx("#1C0C0E"), .7 * step(.90, .97, f.t))
        return Skin(live(c, f, .4), rough=.5)
    if part == "pectoral":                                                         # all but clear in life: here the flank's own colour
        return Skin(live(mix(fill(f, hx("#E8DEE4")), hx("#F2EEF0"), f.rim), f, .2), rough=.45)
    return Skin(live(fill(f, hx("#EFEEE6")), f, .25), rough=.5)


def goby() -> list[Part]:
    s = shape()
    parts = [body_part(s, paint_fish, 41), eye_part(s, iris("#DCD8C2", "#B4C6D0", "#6A4AA0", .25), s.detail)]
    parts[1].detail = 1.7
    whole, body, first = parts[0].paint, Body(s), float(s.top[0][1] + s.bottom[0][1]) / 2

    def snout(u, v, P):                                     # the mouth's dark line runs into the pole of the mesh, and would blot the whole tip
        skin, f = whole(u, v, P), flank(body, u, v, 41)[0]
        k = 1 - step(.004, .011, f.x)
        gape = np.exp(-(((f.y - first) / .0016) ** 2))
        skin.albedo = mix(skin.albedo, paint_fish("body", f).albedo * (1 - .55 * gape)[..., None], k)
        skin.height, skin.occlusion = skin.height * (1 - k), 1 - (1 - skin.occlusion) * (1 - k)
        return skin
    parts[0].paint = snout
    low = median_fin("dorsal", s, s.dorsal[0], 1, paint_fish, 42)
    member, (r0, r1) = low.mask, (s.dorsal[0].rays[0][0], s.dorsal[0].rays[-1][0])
    low.mask = lambda u, v: (0.0, member(u, v)[1], tag(r0 + u * (r1 - r0)))
    parts += [low, crest(s, paint_fish, 43), median_fin("dorsal", s, s.dorsal[1], 1, paint_fish, 44), median_fin("anal", s, s.anal[0], -1, paint_fish, 45),
              median_fin("tail", s, s.tail, 0, paint_fish, 46), paired_fin("pectoral", s, s.pectoral, paint_fish, 47), paired_fin("pelvic", s, s.pelvic, paint_fish, 48)]
    return parts


def hinge() -> tuple[float, float, float]:
    """What the material must know of the fin's base, in the mesh's centimetres: x of the first ray and of the last, and the back's height there."""
    b = Body(shape())
    x = np.linspace(*ROOTS, 9)
    return 50 - 100 * ROOTS[0], 50 - 100 * ROOTS[1], float(100 * b.top(x).mean() - 0.6)


# ---------------------------------------------------------------------------------------------------- the hole

# half the mouth's width; how high its floor and its rim stand over the sand: at 17 cm across 1.8, 0.9 and 2.0 cm, the rim 1.0 before and 3.0 behind. The windows look
# down on the sand at only eight degrees: what shows is the dark back of the mouth over the low front
MOUTH, FLOOR, RIM = 0.105, 0.052, 0.118


def ground(x, z):
    """The mound's height: a low heap round a mouth, lower towards +z where the pair goes in and out."""
    r, a = np.hypot(x, z), np.arctan2(x, z)
    p = np.stack([x * 3.1, z * 3.1, 0 * x + 1.7], -1)
    lump = N.fbm(p, 3, 71)
    wob = 1 + .16 * np.sin(a + .6) + .10 * np.sin(2 * a + 2.1) + .07 * np.sin(3 * a)
    m = MOUTH * wob
    rim = RIM * (1 - .52 * np.cos(a)) * (1 + .4 * lump)
    out = np.clip((r - 1.18 * m) / (.50 - 1.18 * m), 0, 1)
    heap = rim * (1 - out) ** 1.9 * (1 + 1.1 * out) - .16 * out ** 3 + .045 * lump * np.clip(3 * out, 0, 1) * (1 - out)
    throat = N.smoothstep(.62, 1.18, r / m)
    return np.where(r < 1.18 * m, FLOOR + (rim - FLOOR) * throat, heap)


def mound() -> Part:
    def surf(u, v):
        a, r = 2 * np.pi * u, .5 * (.002 + .998 * v)
        x, z = r * np.sin(a), r * np.cos(a)
        return np.stack([x, ground(x, z), z], -1)

    def paint(u, v, P):
        x, y, z = P[..., 0], P[..., 1], P[..., 2]
        r = np.hypot(x, z)
        p3 = np.stack([x, 0 * x, z], -1)
        soft, grit, grain = N.fbm(p3 * 7, 3, 3), N.fbm(p3 * 42, 2, 4), N.fbm(p3 * 120, 2, 5)
        c = np.broadcast_to(hx("#CDBD9F"), P.shape) * (1 + .16 * soft + .22 * grain + .16 * grit)[..., None]
        c = mix(c, hx("#8D7C62"), .75 * step(.18, .42, grit))
        c = mix(c, hx("#EFE6D2"), .8 * step(.30, .46, -grit))
        a = np.arctan2(x, z)
        m = MOUTH * (1 + .16 * np.sin(a + .6) + .10 * np.sin(2 * a + 2.1) + .07 * np.sin(3 * a))
        deep = 1 - step(.70, 1.22, r / m + .05 * grit)                              # no light comes up a hole
        shade = np.clip(1 - 1.03 * deep, .0, 1) ** 1.6
        c = c * (.012 + .988 * shade)[..., None]
        return Skin(c, rough=.92, height=.004 * grit + .003 * grain, occlusion=.05 + .95 * shade)

    return Part("mound", surf, paint, (72, 40), (1.9, .62), mask=lambda u, v: (0.0, 1.0, 0.0), displace=.8)


def stone(k: int, at, size, turn: float, tilt: float, colour: str) -> Part:
    """A bit of dead coral or rock: a lump, half sunk."""
    R = _turned(turn, tilt)
    at, size = np.array(at, float), np.array(size, float)

    def surf(u, v):
        a, b = 2 * np.pi * u, np.pi * (.002 + .996 * v)
        d = np.stack([np.sin(b) * np.cos(a), np.cos(b), np.sin(b) * np.sin(a)], -1)
        d = np.sign(d) * np.abs(d) ** .82                                           # a little square
        lump = 1 + .30 * N.fbm(d * 1.3 + 7.7 * k, 3, 20 + k) + .07 * N.fbm(d * 5 + k, 2, 60 + k)
        return (d * size * lump[..., None]) @ R.T + at

    def paint(u, v, P):
        p3 = P * 11 + 3.1 * k
        soft, fine = N.fbm(p3, 3, 80 + k), N.fbm(P * 85, 2, 90 + k)
        pit = N.fbm(P * 45, 2, 99 + k)
        c = np.broadcast_to(hx(colour), P.shape) * (1 + .28 * soft + .20 * fine)[..., None]
        c = mix(c, hx("#B57C8A"), .8 * step(.12, .34, soft + .3 * fine))             # coralline crust
        c = mix(c, hx("#7C7B4A"), .55 * step(.10, .36, -soft))                       # and turf
        c = c * (1 - .55 * step(.15, .45, pit))[..., None]
        low = step(.10, -.03, P[..., 1] - ground(P[..., 0], P[..., 2]))             # sand on what lies in it
        c = mix(c, hx("#BBA987"), .6 * low)
        r = np.hypot(P[..., 0], P[..., 2])
        dark = 1 - .9 * step(1.05 * MOUTH, .75 * MOUTH, r) * step(RIM * 1.1, RIM * .5, P[..., 1])
        return Skin(c * dark[..., None], rough=.88, height=-.006 * np.clip(pit, 0, 1) + .003 * fine, occlusion=(1 - .5 * low) * dark)

    big = float(size.max())
    return Part(f"stone{k}", surf, paint, (22, 14), (4.4 * big, 2.3 * big), mask=lambda u, v: (0.0, 1.0, 0.0))


def _turned(turn, tilt):
    c, s, C, S = math.cos(turn), math.sin(turn), math.cos(tilt), math.sin(tilt)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]) @ np.array([[C, -S, 0], [S, C, 0], [0, 0, 1]])


def hole() -> list[Part]:
    rng = np.random.default_rng(12)
    tones = ["#A8997E", "#8F8470", "#B8AC96", "#9A8A78", "#C6BBA4", "#857866"]
    # a slab over the back of the mouth, two that hem it in, then small stuff; none before it (+z)
    want = []
    for x, z, size, sunk, turn, tilt in ((-.015, -.150, (.155, .040, .085), .45, .18, .07), (-.195, -.050, (.070, .055, .095), .2, .5, -.2), (.190, -.070, (.065, .055, .085), .2, -.4, .25)):
        want.append(((x, float(ground(np.array(x), np.array(z))) + sunk * size[1], z), size, turn, tilt))
    for a, r, s in ((2.4, .28, .062), (-2.2, .30, .055), (1.35, .29, .038), (-1.25, .31, .045), (3.05, .33, .070), (1.05, .27, .030), (-1.0, .26, .032), (.55, .37, .020),
                    (1.9, .37, .036), (-1.75, .38, .032), (-.55, .39, .024), (1.0, .39, .036), (2.75, .42, .050), (-2.6, .43, .042), (1.6, .44, .030), (-1.0, .43, .028)):
        x, z = r * math.sin(a), r * math.cos(a)
        long = rng.uniform(1.0, 3.0)                                                # bits of branch among the lumps
        want.append(((x, float(ground(np.array(x), np.array(z))) + .25 * s, z), (s * long, s * rng.uniform(.6, .9), s * (.75 if long > 2 else 1)), rng.uniform(0, 6.3), rng.normal(0, .25)))
    return [mound()] + [stone(k, *w, tones[k % len(tones)]) for k, w in enumerate(want)]


def write(out: Path, name: str, parts: list[Part], w: int, h: int, ground_colour) -> None:
    density = pack(parts, w, h, 5)
    base, normal, orm = bake(parts, w, h, ground=ground_colour)
    m = mesh(parts, w, h)
    size = write_glb(out / f"{name}.glb", name, m["verts"], m["faces"], m["normals"], m["uv"], m["colours"], base=base, normal=normal, orm=orm)
    print(f"  {name:14s} {len(m['faces']):6d} faces  {w}x{h}  {density:5.0f} texels a length  {size / 1e6:.1f} MB", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    if a.only != "hole":
        write(a.out, "fire_goby", goby(), 1024, 512, (.6, .4, .35))
    if a.only != "goby":
        write(a.out, "fire_goby_v1", hole(), 1024, 1024, (.3, .25, .2))
    print("  Crest", *(round(v, 2) for v in hinge()))


if __name__ == "__main__":
    main()
