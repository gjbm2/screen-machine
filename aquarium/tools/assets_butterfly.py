"""The blacktail (exquisite) butterflyfish, Chaetodon austriacus: <out>/butterflyfish/butterflyfish.glb, in the cast's mesh contract.

    python -m aquarium.tools.assets_butterfly --out FOLDER [--size 1024]

Outline and markings were measured on side-on photographs of living fish in the northern Red Sea (iNaturalist observations 353566401, 200083088
and 326809219; looked at, not copied). Coordinates are assets_fish_shape's: total lengths from the snout. Colours are the living fish in white light.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial import cKDTree

from aquarium.tools import noise as N
from aquarium.tools.assets_fish_cast import fill, hx, line, live, mix, step, tail
from aquarium.tools.assets_fish_shape import Fin, Paired, Shape, curve, inside, parts, rounded
from aquarium.tools.assets_gltf import write_glb
from aquarium.tools.assets_surface import Skin, bake, mesh, pack

NAME = "butterflyfish"
YELLOW, GOLD, ORANGE, LEMON = hx("#F2B50C"), hx("#EC9A0A"), hx("#EE8420"), hx("#F0D82E")
BLACK, INK, SLATE = hx("#0B0B10"), hx("#15172C"), hx("#6A70A0")
WHITE, BLUE = hx("#EDEFEA"), hx("#6F8ED0")

# the flank's lines, from the back down: points, half width in front and behind, how dark, and 1 for blue-black, 0 for brown
LINES = [
    ([(.30, .262), (.38, .281), (.50, .290), (.60, .281), (.66, .258)], .0030, .0030, .40, 1),
    ([(.26, .240), (.32, .258), (.40, .272), (.50, .279), (.60, .271), (.68, .236)], .0032, .0036, .55, 1),
    ([(.24, .205), (.30, .234), (.40, .259), (.50, .266), (.60, .258), (.70, .210)], .0032, .0040, .62, 1),
    ([(.228, .170), (.30, .212), (.40, .241), (.50, .250), (.60, .244), (.70, .195), (.76, .142)], .0032, .0046, .72, 1),
    ([(.222, .128), (.30, .180), (.40, .214), (.50, .229), (.60, .226), (.70, .185), (.775, .126)], .0032, .0052, .80, 1),
    ([(.222, .088), (.28, .123), (.35, .153), (.42, .174), (.50, .187), (.57, .188), (.65, .177), (.72, .154), (.79, .108)], .0034, .0062, .97, 1),
    ([(.225, .054), (.28, .083), (.36, .110), (.45, .125), (.55, .130), (.65, .125), (.73, .112), (.805, .083)], .0032, .0068, .97, 1),
    ([(.235, .029), (.30, .054), (.38, .070), (.50, .079), (.60, .081), (.70, .076), (.815, .066)], .0030, .0064, .95, 1),
    ([(.250, .010), (.32, .023), (.42, .032), (.55, .038), (.65, .038), (.75, .036), (.822, .047)], .0026, .0054, .88, 1),
    ([(.262, -.010), (.36, -.009), (.48, -.009), (.60, -.004), (.70, .001), (.79, .016)], .0022, .0034, .55, .6),
    ([(.285, -.031), (.40, -.044), (.50, -.049), (.60, -.045), (.70, -.034)], .0022, .0024, .46, 0),
    ([(.300, -.050), (.40, -.075), (.50, -.085), (.60, -.082), (.68, -.068)], .0022, .0022, .42, 0),
    ([(.315, -.073), (.42, -.106), (.52, -.119), (.62, -.113)], .0022, .0020, .34, 0),
    ([(.330, -.100), (.42, -.132), (.50, -.147), (.57, -.145)], .0020, .0020, .22, 0),
]
BLOTCH = rounded([(.435, .178), (.50, .199), (.555, .209), (.605, .207), (.645, .193), (.70, .163), (.66, .165), (.60, .167), (.53, .169), (.48, .172)], 2)
EYE_BAR = rounded([(.172, .205), (.146, .178), (.118, .130), (.098, .084), (.083, .036), (.077, -.020), (.082, -.075), (.092, -.125), (.124, -.140),
                   (.113, -.090), (.107, -.030), (.112, .030), (.126, .088), (.146, .140), (.168, .185)], 2)
SECOND = [(.248, .247), (.222, .213), (.196, .165), (.174, .110), (.158, .050), (.149, -.010), (.143, -.065), (.138, -.103)]
SNOUT = rounded([(-.03, .028), (.020, .031), (.040, .022), (.046, .000), (.052, -.030), (.074, -.066), (.086, -.092), (.060, -.12), (-.03, -.05)], 2)
# where the soft dorsal's black begins, with its yellow line, and the like on the anal
DORSAL_LINE = [(.690, .306), (.745, .278), (.800, .234), (.846, .182), (.874, .132), (.872, .088), (.850, .060)]
DORSAL_BLACK = [(.690, .306), (.745, .278), (.800, .234), (.846, .182), (.874, .132), (.872, .088), (.850, .060), (1.1, .02), (1.1, .5), (.72, .42)]


def blacktail():
    s = Shape(
        top=[(0, .009), (.010, .022), (.028, .036), (.055, .062), (.085, .099), (.12, .143), (.16, .188), (.20, .222), (.25, .252), (.31, .273), (.39, .286),
             (.48, .284), (.57, .264), (.65, .228), (.71, .187), (.76, .142), (.805, .094), (.835, .068), (.865, .060)],
        bottom=[(0, -.007), (.010, -.020), (.028, -.033), (.055, -.054), (.085, -.080), (.12, -.108), (.16, -.134), (.20, -.154), (.28, -.178), (.36, -.190),
                (.46, -.195), (.55, -.191), (.62, -.176), (.69, -.144), (.75, -.098), (.80, -.042), (.835, -.010), (.865, -.002)],
        width=[(0, .005), (.012, .013), (.03, .019), (.06, .030), (.10, .043), (.16, .055), (.24, .062), (.34, .064), (.46, .058), (.58, .046), (.70, .030), (.79, .018), (.865, .008)],
        eye=(.1100, .0330, .0300),
        dorsal=[Fin([(.235, .236, .244), (.268, .280, .279), (.32, .338, .311), (.40, .425, .331), (.48, .520, .337), (.56, .610, .328), (.64, .715, .304), (.70, .800, .268),
                     (.75, .875, .226), (.79, .926, .180), (.82, .936, .140), (.845, .905, .092)], spines=13, spiny=.56, soft=20, notch=.07)],
        anal=[Fin([(.540, .545, -.198), (.575, .620, -.211), (.63, .700, -.211), (.69, .790, -.190), (.75, .872, -.162), (.79, .922, -.128), (.82, .934, -.086), (.845, .905, -.032)],
                  spines=3, spiny=.20, soft=19, notch=.05)],
        tail=tail([(0, .952, .132), (0, .980, .110), (0, .994, .068), (0, .998, .026), (0, .994, -.018), (0, .981, -.066), (0, .954, -.098)], bow=.02, soft=15),
        pectoral=Paired(((.248, -.012), (.256, -.052)), [(.385, .052), (.408, .022), (.408, -.022), (.385, -.062), (.340, -.086)], out=17, soft=14),
        pelvic=Paired(((.255, -.166), (.288, -.176)), [(.440, -.238), (.415, -.246), (.36, -.234), (.32, -.206)], out=8, soft=5),
        gill=(.226, .000, .120, .046), mouth=(.024, -.006), scale=.0165, scaled_from=.12, ridge=(1.62, 1.18), stretch=1.2, detail=1.05)
    crown = [curve(p) for p in (s.top, s.bottom)]

    def lines(x, y):
        """(how much of a line is here, how blue it is)."""
        on, blue = np.zeros(x.shape), np.zeros(x.shape)
        for p, front, back, dark, b in LINES:
            half = front + (back - front) * step(.30, .62, x)
            ends = step(p[0][0] - .015, p[0][0] + .06, x) * (1 - step(p[-1][0] - .05, p[-1][0] + .02, x) * (.35 if b == 1 and back > .005 else 1))
            k = line(near(x, y, p), half, .0016) * dark * (.35 + .65 * ends)
            blue = np.where(k > on, b, blue)
            on = np.maximum(on, k)
        return on, blue

    def flank(x, y, f):
        up = np.clip((crown[0](np.clip(x, 0, .865)) - y), 0, 1)                     # metres below the back
        c = mix(fill(f, YELLOW), GOLD, step(.02, -.14, y) * .75)
        c = mix(c, LEMON, (1 - step(.10, .27, x)) * .75)
        c = mix(c, hx("#D9CDA6"), step(.105, .035, up) * step(.20, .32, x) * .80)   # the back pales to pearl between its lines, then white
        c = mix(c, WHITE, step(.040, .000, up) * step(.24, .34, x) * .95)
        rear = near(x, y, [(.70, .200), (.75, .152), (.80, .102), (.84, .066)])
        c = mix(c, ORANGE, line(rear, .010, .012) * .75)                            # the seam under the soft dorsal
        k, blue = lines(x + .0012 * f.fine, y + .0012 * f.fine)
        dark = mix(fill(f, hx("#8A5A12")), INK, blue)
        dark = mix(dark, SLATE, step(.125, .050, up) * .72)                         # those near the back are slate, not black
        c = mix(c, dark, k)
        c = mix(c, BLACK, inside(x + .003 * f.fine, y + .003 * f.fine, BLOTCH, .004))
        # blue along the root of the anal, then a white seam that turns yellow towards the belly
        seam = [(.55, -.193), (.62, -.178), (.69, -.146), (.75, -.100), (.80, -.044), (.835, -.008)]
        off = near(x, y, seam)
        c = mix(c, BLUE, line(off, .024, .020) * step(.64, .74, x) * .85)
        c = mix(c, mix(fill(f, LEMON), WHITE, step(.68, .78, x)), line(off, .0055, .003))
        return c

    def head(c, x, y, f):
        wob = .0022 * f.fine
        c = mix(c, mix(fill(f, hx("#F2E45C")), hx("#F1EFC8"), step(.03, .16, y)), line(near(x, y, [(.232, .235), (.205, .200), (.178, .150), (.156, .098), (.140, .040), (.131, -.020), (.127, -.080)]), .0085, .006) * .70)
        c = mix(c, ORANGE, line(near(x, y, [(.205, .055), (.222, .020), (.226, -.010), (.212, -.045), (.185, -.080)]), .0035, .004) * .55)
        c = mix(c, ORANGE, line(np.hypot((x - .262), (y + .034) * .8), .020, .022) * .75)               # where the pectoral springs from
        bar = line(near(x + wob, y + wob, SECOND), .0092, .0025)
        c = mix(c, mix(fill(f, BLACK), SLATE, step(.17, .25, y) * .8), bar)
        c = mix(c, BLACK, inside(x + wob, y + wob, EYE_BAR, .0025))
        # the brow is netted black on yellow, the snout dark
        net = N.fbm(np.stack([x * 58, y * 58, 0 * x], -1), 2, 9)
        c = mix(c, hx("#1C1A10"), step(-.02, .16, net) * inside(x, y, [(.018, .02), (.050, .046), (.088, .072), (.142, .162), (.115, .20), (.0, .09)], .006) * .85)
        c = mix(c, hx("#17181E"), inside(x + wob, y + wob, SNOUT, .004))
        c = mix(c, hx("#5C626C"), line(np.hypot(x - .006, y - .002), .013, .008) * .55)                  # pale lips
        return c

    def colour(part, f):
        x, y = f.x, f.y
        if part == "body":
            c = head(flank(x, y, f), x, y, f)
            stalk = step(.825, .845, x)
            c = mix(c, BLACK, stalk)
            c = c * (1 - .10 * f.rim)[..., None]
            return Skin(live(c, f, .55), rough=.42 - .04 * f.spot, metal=.05)
        if part == "dorsal":
            c = mix(fill(f, WHITE), hx("#D3D7E0"), .25 * f.rim)
            c = mix(c, hx("#A9AFCB"), step(.40, .05, f.t) * step(.70, .45, x) * .45)
            c = mix(c, hx("#E8DE8A"), (1 - step(.25, .36, x)) * .7)
            c = mix(c, BLACK, inside(x, y, DORSAL_BLACK, .0030))
            c = mix(c, LEMON * .85, line(near(x, y, DORSAL_LINE), .0042, .0022) * step(.70, .76, x))
            c = mix(c, hx("#D8C62A"), step(.925, .955, f.t) * step(.70, .77, x))
            # scales cover this fin nearly to its edge: its rays hardly show (assets_fish_shape darkens the skin between them)
            c = c * (1 + ((1 / (.80 + .28 * f.rim) - 1) * .85 * (1 - step(.75, .98, f.t))))[..., None]
        elif part == "anal":
            c = mix(fill(f, BLACK), hx("#E58A1E"), step(.935, .962, f.t))
            c = mix(c, hx("#E8E27A"), (1 - step(.02, .06, f.t)) * .9)
            c = mix(c, YELLOW, (1 - step(.545, .600, x + .5 * (.195 + y))) * .9)
        elif part == "tail":
            c = mix(fill(f, BLACK), hx("#E4DC3C"), step(.905, .925, f.t))
            c = mix(c, hx("#AEBBC0"), step(.950, .968, f.t))
        elif part == "pectoral":
            c = mix(fill(f, hx("#EE9412")), hx("#EAA814"), step(.05, .45, f.t)) * (.96 / (.80 + .28 * f.rim) * (.93 + .07 * f.rim))[..., None]
        else:
            c = mix(fill(f, GOLD), LEMON, step(.3, .9, f.t))
        return Skin(live(c, f, .45), rough=.48)

    def eye(r, a, s):
        """The bar runs on over the eye: black above and below the pupil, yellow behind it, paler in front."""
        across = r * np.cos(a)
        c = mix(np.broadcast_to(hx("#E8D22C"), r.shape + (3,)).copy(), hx("#B9B06A"), step(.1, -.5, across))
        c = mix(c, BLACK, line(np.abs(across), .40, .06) * step(.50, .56, r))
        c = mix(c, hx("#A8922A"), line(np.abs(r - .565), .016, .02))
        c = mix(c, hx("#23200F"), step(.80, .95, r))
        return c * (1 + .22 * s)[..., None]
    return s, colour, eye


def _smooth(points, n: int = 500) -> np.ndarray:
    """A curve through the points, as many points close together."""
    p = np.asarray(points, float)
    t = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    q = np.linspace(0, t[-1], n)
    return np.stack([PchipInterpolator(t, p[:, 0])(q), PchipInterpolator(t, p[:, 1])(q)], -1)


def near(x, y, points) -> np.ndarray:
    """Distance to the smooth curve through a few points."""
    return cKDTree(_smooth(points)).query(np.stack([x, y], -1), distance_upper_bound=.08)[0].clip(0, 9)


def build(out: Path, size: int = 1024) -> Path:
    shape, colour, eye = blacktail()
    ps = parts(shape, colour, eye, seed=61)
    density = pack(ps, size, size)
    base, normal, orm = bake(ps, size, size)
    m = mesh(ps, size, size)
    path = Path(out) / NAME / f"{NAME}.glb"
    path.parent.mkdir(parents=True, exist_ok=True)
    n = write_glb(path, NAME, m["verts"], m["faces"], m["normals"], m["uv"], m["colours"], base=base, normal=normal, orm=orm)
    print(f"{path}  {len(m['faces'])} faces  {len(m['verts'])} vertices  {size}x{size}  {density:.0f} texels a body length  {n / 1e6:.1f} MB")
    return path


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, required=True, help="a folder of your own; never the live workspace")
    ap.add_argument("--size", type=int, default=1024)
    a = ap.parse_args()
    build(a.out, a.size)


if __name__ == "__main__":
    main()
