"""The goldfish tanks' fish, v2 (27 Dec): the goldfish everybody knows, single-tailed, on the platform's one fish (aquarium/tools/scene_fish.py, fins_move.hlsl).
Two shapes and three paints each:

    common   Carassius auratus as pet shops and ponds have it: body depth .38 of the standard length and deep to .75 of it, head .26, eye .062 across (.047 of the whole length), dorsal .16 tall from .49 to .86,
             forked tail .33 of the standard length (measured on references/v2/v2_04.jpg, the front fish, on a grid; FishBase's ranges agree: depth 2.3 to 2.9 in SL).
             Paints: v0 metallic red-orange, v1 yellow-gold (wakin), v2 red and white.
    comet    the same fish slimmer (depth .30 SL), with a tail as long as half its body, deeply forked, and taller fins (references/v2/v2_07.jpg, v2_12.jpg).
             Paints: v0 sarasa (white with red saddles, v2_05, v2_07), v1 calico shubunkin (nacreous blue-grey, orange, black flecks, v2_08), v2 pale orange.

The fins are opaque in the drawing (the plain Fish material): a dithered clear fin frays as it moves at this size (the cichlid's round 6), which reads as a shimmer.
Their edges are paler and their light comes through (the skin's own `Sheen` z).

    CPU="aquarium/tools/builder_cpu.sh python -m aquarium.tools.goldfish_v2_fish"
    $CPU outlines                  # the drawn outlines, side fins and wpo_cm into aquarium/scene/goldfish.json of the tree it runs in (the gf copy, never the live one)
    $CPU beside OUT.jpg            # each shape on its photograph's scale, side on, and every paint from the side and three-quarter front
    $CPU export                    # meshes, maps and numbers for scene_glb.write_spec (goldfish_props.py export calls it)
"""
from __future__ import annotations

import json
import re
import sys

import numpy as np

from aquarium.service.world import base
from aquarium.tools import noise as N
from aquarium.tools.assets_fish_cast import fill, hx, iris, line, live, mix, tail
from aquarium.tools.assets_fish_shape import Fin, Paired, Shape
from aquarium.tools.assets_surface import Skin
from aquarium.tools.common import workspace

step = N.smoothstep
SL = .752                                       # the common's standard length, of its total length (TL = 1.33 SL, v2_04)
REF = workspace() / "assets" / "goldfish" / "references" / "v2"


# ---------------------------------------------------------------------------------------------------------------- the shapes

def _common_shape() -> Shape:
    """Body lengths, snout 0 to tail tip 1, y up from the line snout to the middle of the tail's root."""
    return Shape(
        top=[(0, .004), (.01, .019), (.03, .039), (.06, .061), (.10, .084), (.15, .105), (.20, .121), (.26, .133), (.32, .141), (.38, .144), (.45, .140), (.52, .128),
             (.58, .112), (.63, .095), (.68, .078), (.72, .066), (.752, .062)],
        bottom=[(0, -.004), (.01, -.018), (.03, -.036), (.06, -.056), (.10, -.078), (.15, -.098), (.20, -.114), (.26, -.126), (.32, -.134), (.38, -.137), (.45, -.134),
                (.52, -.122), (.58, -.104), (.63, -.086), (.68, -.068), (.72, -.058), (.752, -.056)],
        width=[(0, .003), (.01, .015), (.03, .030), (.07, .047), (.12, .059), (.20, .066), (.30, .068), (.40, .064), (.50, .056), (.60, .043), (.68, .030), (.752, .016)],
        eye=(.060, .023, .0235),
        dorsal=[Fin([(.37, .42, .265), (.41, .47, .255), (.45, .52, .232), (.49, .565, .205), (.53, .605, .178), (.57, .64, .150), (.61, .675, .122), (.65, .70, .094)],
                    spines=1, spiny=.06, soft=17, notch=.08)],
        anal=[Fin([(.56, .60, -.175), (.59, .65, -.180), (.62, .68, -.160), (.65, .70, -.112)], spines=1, spiny=.12, soft=6)],
        tail=tail([(0, .80, .085), (0, .90, .122), (0, .99, .132), (0, .975, .095), (0, .93, .052), (0, .89, .014), (0, .878, -.004), (0, .89, -.028), (0, .935, -.068),
                   (0, .98, -.112), (0, .995, -.134), (0, .90, -.126), (0, .80, -.086)], soft=19, bow=.02),
        pectoral=Paired(((.205, -.072), (.218, -.104)), [(.298, -.088), (.325, -.112), (.322, -.138), (.294, -.148)], out=34, soft=16),
        pelvic=Paired(((.385, -.130), (.41, -.132)), [(.445, -.158), (.470, -.176), (.462, -.189), (.430, -.181)], out=22, soft=8),
        gill=(.195, -.010, .105, .040), mouth=(.026, -.010), scale=.026, scaled_from=.19, ridge=(1.08, .95), detail=1.3)


def _comet_shape() -> Shape:
    """The common's body made shorter in the whole (its tail takes more of the length) and slimmer; a long, deeply forked tail; taller fins."""
    c, kx, ky, kf = _common_shape(), .851, .70, .85
    body = lambda pts: [(x * kx, y * ky) for x, y in pts]                       # noqa: E731
    fin = lambda f: Fin([(a * kx, b * kx, y * kf if y > 0 else y * kf) for a, b, y in f.rays], spines=f.spines, spiny=f.spiny, soft=f.soft, notch=f.notch)  # noqa: E731
    dorsal = Fin([(a * kx, b * kx + .02, (y - .14) * 1.25 * ky / .70 * .70 + .14 * ky) for a, b, y in c.dorsal[0].rays], spines=1, spiny=.06, soft=17, notch=.08)
    return Shape(
        top=body(c.top), bottom=body(c.bottom), width=[(x * kx, w * ky) for x, w in c.width],
        eye=(.060 * kx, .023 * ky, .0235 * kx),
        dorsal=[dorsal], anal=[fin(c.anal[0])],
        tail=tail([(0, .70, .060), (0, .85, .115), (0, 1.0, .150), (0, .955, .105), (0, .86, .052), (0, .775, .012), (0, .762, -.004), (0, .78, -.026), (0, .87, -.072),
                   (0, .97, -.128), (0, .995, -.150), (0, .85, -.118), (0, .70, -.064)], soft=19, bow=.03),
        pectoral=Paired(((.205 * kx, -.072 * ky), (.218 * kx, -.104 * ky)), [(.298 * kx + .012, -.066), (.325 * kx + .014, -.088), (.322 * kx + .012, -.112), (.294 * kx + .006, -.122)], out=34, soft=16),
        pelvic=Paired(((.385 * kx, -.130 * ky), (.41 * kx, -.132 * ky)), [(.445 * kx + .015, -.118), (.470 * kx + .015, -.134), (.462 * kx + .012, -.145), (.430 * kx + .008, -.138)], out=22, soft=8),
        gill=(.195 * kx, -.010 * ky, .105 * ky, .040 * kx), mouth=(.026 * kx, -.010 * ky), scale=.026 * kx, scaled_from=.19 * kx, ridge=(1.08, .95), detail=1.3)


# ---------------------------------------------------------------------------------------------------------------- the paints

GOLD_IRIS = iris("#F4E3B0", "#C8962E", "#5A3A10", streaks=.25)


def _metal(f, back, flank, belly, amount=.30):
    """A metallic goldfish's body: dark along the back, the flank, a pale belly; every scale's rim a little darker, its middle a little brighter."""
    c = mix(fill(f, back), flank, step(.0, .40, f.t + .06 * f.soft))
    c = mix(c, belly, step(.55, .95, f.t + .08 * f.soft))
    c = mix(c, back * .78, .16 * f.rim)
    return mix(c, flank * 1.18, .12 * f.spot), amount


def _fins(f, base, edge, part):
    """Fins: their own colour at the root, paler and thinner to the edge (light comes through there), faint rays."""
    out = np.clip(f.t if part in ("pectoral", "pelvic") else f.t, 0, 1)
    c = mix(fill(f, base), edge, step(.35, 1.0, out + .08 * f.soft))
    return mix(c, base * .8, line(np.abs(np.sin(f.x * 520)), .18, .2) * .10)


def _patches(f, seed, size, cover):
    """Soft-edged patches over a share `cover` of the body, `size` body lengths across: a red-and-white goldfish's red."""
    p = np.stack([f.x / size, f.y / size * 1.3, 0 * f.x + seed], -1)
    n = N.fbm(p, 3, seed)
    edge = np.quantile(n, 1 - cover)
    return step(edge - .05, edge + .05, n)


def painter(kind: str, look: int):
    """(colour(part, flank) -> Skin), from a kind's look."""
    def colour(part, f):
        body = part == "body"
        if look == 0 and kind == "common":                                    # red-orange, metallic
            if body:
                c, a = _metal(f, hx("#D9400C"), hx("#F2600E"), hx("#F6A04A"))
                c = mix(c, hx("#E2380A"), (1 - step(.03, .16, f.x)) * .35)       # a redder head
                return Skin(live(c, f, a), rough=.36 + .05 * f.rim)
            return Skin(live(_fins(f, hx("#F0681A"), hx("#F8C08A"), part), f, .25), rough=.45)
        if look == 1 and kind == "common":                                    # yellow-gold, metallic
            if body:
                c, a = _metal(f, hx("#C47A0E"), hx("#E6A21C"), hx("#F2D27A"))
                return Skin(live(c, f, a), rough=.36 + .05 * f.rim)
            return Skin(live(_fins(f, hx("#E8A428"), hx("#F6DEA0"), part), f, .25), rough=.45)
        if look == 2 and kind == "common":                                    # red and white
            white, red = hx("#EEE8DC"), hx("#DE3412")
            if body:
                c, _ = _metal(f, white * .9, white, white * 1.02, .2)
                k = np.maximum(_patches(f, 7, .16, .48), (1 - step(.02, .2, f.x)) * step(-.03, .03, f.y))      # and the red cap on the head
                c = mix(c, red * (1 + .15 * f.soft)[..., None], k)
                return Skin(live(c, f, .22), rough=.38 + .05 * f.rim)
            c = _fins(f, white, white * 1.05, part)
            c = mix(c, red, (1 - step(.05, .45, f.t)) * .7)
            return Skin(live(c, f, .2), rough=.45)
        if look == 0 and kind == "comet":                                     # sarasa: white, red saddles, red at the fins' roots
            white, red = hx("#F0ECE4"), hx("#D8301A")
            if body:
                c, _ = _metal(f, white * .92, white, white * 1.02, .2)
                saddle = step(.06, 0.0, np.abs(f.x - .30) - .10) * step(.25, .05, f.t)                                 # over the back, behind the head
                k = np.maximum(_patches(f, 3, .14, .30), np.maximum(saddle, (1 - step(.0, .14, f.x)) * .9))
                c = mix(c, red * (1 + .15 * f.soft)[..., None], np.clip(k, 0, 1))
                return Skin(live(c, f, .22), rough=.38 + .05 * f.rim)
            c = _fins(f, white, white * 1.04, part)
            c = mix(c, red, (1 - step(.0, .35, f.t)) * (.85 if part in ("dorsal", "tail") else .5))
            return Skin(live(c, f, .2), rough=.45)
        if look == 1 and kind == "comet":                                     # calico shubunkin: nacreous, matt; blue-grey, orange, red, black flecks
            base, orange, red, black = hx("#A9B6C2"), hx("#E8762A"), hx("#C83A1C"), hx("#141416")
            if body:
                c = mix(fill(f, base * .85), base * 1.15, step(.4, .95, f.t))
                c = mix(c, orange, _patches(f, 11, .12, .35) * .9)
                c = mix(c, red, _patches(f, 12, .08, .18) * .8)
                fleck = 1 - step(.0, .04, N.cells(f.x / .028, f.y / .028, 13, .9)[0] - .15 + .15 * f.soft)         # few, in clusters
                c = mix(c, black, np.clip(fleck, 0, 1) * _patches(f, 15, .09, .45) * .85)
                return Skin(live(c, f, .18), rough=.55)
            c = _fins(f, base * 1.05, base * 1.2, part)
            c = mix(c, orange, _patches(f, 14, .06, .25) * .6)
            streak = line(np.abs(np.sin(f.x * 140 + 3 * f.soft)), .12, .1) * step(.2, .6, f.t)
            return Skin(live(mix(c, black, streak * .6), f, .2), rough=.5)
        # comet, look 2: pale orange
        if body:
            c, a = _metal(f, hx("#E0620E"), hx("#F48A28"), hx("#F8C27A"))
            return Skin(live(c, f, a), rough=.36 + .05 * f.rim)
        return Skin(live(_fins(f, hx("#F48A30"), hx("#FAD9B0"), part), f, .25), rough=.45)
    return colour


def _recipe(kind, look):
    shape = {"common": _common_shape, "comet": _comet_shape}[kind]

    def recipe():
        return shape(), painter(kind, look), GOLD_IRIS
    recipe.__name__ = f"{kind}_v{look}"
    recipe.__qualname__ = recipe.__name__
    return recipe


for _k in ("common", "comet"):
    for _v in range(3):
        globals()[f"{_k}_v{_v}"] = _recipe(_k, _v)

MESH = {"common": "Common", "comet": "Comet"}
LOOKS = {"common": 3, "comet": 3}
SHEEN = {("common", 0): (1.0, .10, .75, 1.0), ("common", 1): (1.0, .10, .75, 1.0), ("common", 2): (.7, .08, .8, 1.0),
         ("comet", 0): (.7, .08, .85, 1.0), ("comet", 1): (.25, .05, .85, 1.0), ("comet", 2): (.9, .10, .8, 1.0)}
RELIEF = .45
WORKING = 2.0       # the pectorals' working area in the world, of the drawn fin's: with the drawn area alone a fish in a slow tight turn rolled 70-80 degrees (28 Dec, 10 minutes on two seeds: .96 of the way over, .69-.74 with this)


def build(kind: str, look: int = 0, size: int = 1024):
    """A kind's mesh and maps in one paint, moving by the scene row's own numbers (its tree's goldfish.json)."""
    from aquarium.tools import scene_fish as F
    row = next(s for s in base.read("goldfish")["species"] if s["name"] == kind)
    by = F.from_row(row["body"])
    fish = F.build(globals()[f"{kind}_v{look}"], stroke=by["stroke"], row=by["row"], sheen=SHEEN[(kind, look)], size=size, length=float(np.mean(row["length"])))
    n = fish.maps["normal"].astype(np.float32) / 127.5 - 1                     # a wet fish's scales lie flat
    n[..., :2] *= RELIEF
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    fish.maps = {**fish.maps, "normal": np.rint((n + 1) * 127.5).clip(0, 255).astype(np.uint8)}
    return fish


def outlines() -> None:
    """The drawn outlines, side fins and wpo_cm into this tree's goldfish.json, each kind's row only."""
    p = base.SCENES / "goldfish.json"
    d = json.loads(p.read_text())
    for s in d["species"]:
        fish = build(s["name"], 0, 256)
        s["body"]["outline"] = [[round(float(v), 4) for v in q] for q in fish.outline()]
        s["body"]["outline_src"] = "the drawn fish itself (goldfish_v2_fish.py; measured on references/v2): [share of the length, back, belly, width, soft fins], body lengths"
        side = {k: float(v) for k, v in fish.side().items() if k in ("at", "up", "long", "area")}
        side["area"] *= WORKING                                                 # what the pectorals hold it upright with: see WORKING
        s["body"]["side"] = {**s["body"]["side"], **{k: round(v, 4) for k, v in side.items()}}
        s["wpo_cm"] = round(float(fish.wpo_cm(max(s["length"]))) + .5, 1)
        print(s["name"], "side", s["body"]["side"], "wpo_cm", s["wpo_cm"], flush=True)
    p.write_text(json.dumps(d, indent=1))


def photo(name, width):
    from PIL import Image
    im = Image.open(REF / name).convert("RGB")
    return np.asarray(im.resize((width, int(im.height * width / im.width))))


# the photographs laid at our scale: file, snout (x, y) and tail-tip x in its pixels (the fish faces left in both), the kind
PHOTOS = {"common": ("v2_04.jpg", (340, 860), 1880), "comet": ("v2_07.jpg", None, None)}


def beside(out) -> None:
    """Each kind, side on, at the photograph's scale under it; then every paint from the side and from three-quarters in front, a little below."""
    from PIL import Image
    from aquarium.tools import scene_fish as F
    rows = []
    for kind in ("common", "comet"):
        fish = build(kind, 0)
        W, H = 1100, 380
        ours = F.picture(fish, (W, H), state=(.1, .15, 0, .25, .25, (0, 0, 0), (0, 0)), view=(-90, 0), fill=.92, water=(.02, .06, .07))
        rows.append(np.pad(ours, ((0, 4), (0, 0), (0, 0))))
    for kind in ("common", "comet"):
        cells = []
        for look in range(LOOKS[kind]):
            fish = build(kind, look)
            cells += [F.picture(fish, (420, 260), state=(.1, .2, .1, .25, .3, (.1, .1, 0), (0, 0)), view=(-90, 0), fill=.9, water=(.02, .06, .07)),
                      F.picture(fish, (300, 260), state=(.1, .3, .15, .3, .3, (.2, .2, 0), (0, 0)), view=(-38, -8), fill=.85, water=(.02, .06, .07))]
        rows.append(np.pad(np.concatenate(cells, 1)[:, :1100], ((0, 4), (0, 0), (0, 0))))
    w = max(r.shape[1] for r in rows)
    Image.fromarray(np.concatenate([np.pad(r, ((0, 0), (0, w - r.shape[1]), (0, 0))) for r in rows]).astype(np.uint8)).save(out, quality=90)
    print("wrote", out)


def export() -> dict:
    """Both kinds and their looks, as scene_fish.write gives them, joined."""
    from aquarium.tools import scene_fish as F
    out = {"meshes": {}, "maps": {}, "numbers": {"fish": {}}}
    for kind in ("common", "comet"):
        r = F.write("Goldfish", MESH[kind], build(kind, 0), looks={v: build(kind, v) for v in range(1, LOOKS[kind])}, material="Fish")
        out["meshes"] |= r["meshes"]
        out["maps"] |= r["maps"]
        out["numbers"]["fish"] |= r["numbers"]["fish"]
    return out


if __name__ == "__main__":
    from aquarium.tools import goldfish_v2_fish as me
    a = sys.argv[1:]
    if a == ["outlines"]:
        me.outlines()
    elif a[:1] == ["beside"] and len(a) == 2:
        me.beside(a[1])
    elif a == ["export"]:
        print(json.dumps(me.export()["meshes"]))
    else:
        raise SystemExit(__doc__)
