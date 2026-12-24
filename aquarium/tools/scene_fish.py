"""Small fish for any scene: from a kind's outline and its paint to its mesh (three levels), its three maps, its material's numbers and its
import rows; and the shaders' own text run here, to check the movement in millimetres and to see the skin under a lamp. The page for the
scenes' builders is aquarium/handover/platform/fish-drawing.md.

    from aquarium.tools import scene_fish as F
    fish = F.build(lab, stroke={"swing": (.02, -.05, .12), "wave": 1.05, "pivot": .38, "bend_full": 1.3}, row={})
    rows = F.write("Cichlid", "Lab", fish, looks={1: F.build(pale_lab, ...)})     # .glb and .png into <workspace>/assets/cichlid
    P = fish.posed(.10, phase, amp, bend, pect, pamp, k, x)                           # in the body frame, metres, for a film; fish.skin() for scene_film.py

    CPU="aquarium/tools/builder_cpu.sh python -m aquarium.tools.scene_fish"
    $CPU check MODULE:RECIPE ...                  # fins_move.hlsl beside swim.Spine and fins.blade, in mm; the normals in degrees
    $CPU look OUT.jpg MODULE:RECIPE [...]         # each kind from five sides with fish_skin.hlsl itself under a tank's lamp

A recipe is the scene's own function -> (Shape, colour(part, flank) -> Skin, iris), in the words of the reef's generator (assets_fish_shape.py,
assets_surface.py: called, not edited; its sixteen fish are examples). MODULE:RECIPE names a `Kind` (below) or a recipe.

The mesh: one body length long, nose -Z, back +Y, the fish's right +X, the origin where it turns about (`pivot` of the length from the snout).
"""
from __future__ import annotations

import hashlib
import importlib
import re
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np

PARTS = ("body", "eye", "dorsal", "anal", "tail", "pectoral", "pelvic")
DETAIL = (1.0, .5, .22)                                     # mesh cells along each way, for the three levels
SHARE = (1.0, .22, .08)                                     # the share of the picture's height at which each level takes over
OPACITY = {"pectoral": .45}                                 # what the generator gives a fin's skin between its rays (.75 for the others)
BLADE = {"swing": .6, "back": .66, "droop": .5, "fold": 1.35, "apart": 0.0, "power": .42}        # fins.py's defaults
SOFT = {"late": .035, "foot": .35, "furl": .55, "plate": .6}  # the drawing's own: how late a fin's tip follows (turns), over how much of it its foot
                                                            # stays with the flank, how much it closes when folded, where along it the pushing plate sits
STROKE = {"swing": (.02, -.05, .12), "wave": 1.05, "pivot": .38, "bend_full": 1.3, "amp_full": 1.0, "lean": 0.0}


@dataclass
class Kind:
    """A kind as a scene keeps it: its recipe and the numbers that go with it. build(**vars) makes it."""
    recipe: object
    stroke: dict = field(default_factory=dict)
    row: dict | None = None                                 # fins.py's `side` of the kind (swing, back, ...), {} for the defaults; None: it does not row
    more: object = None                                     # (shape, colour) -> [Part]: parts of its own
    clear: dict = field(default_factory=dict)               # {part: how solid its skin is between the rays, 0 glass .. 1, or f(0 root .. 1 edge)}; any: its material must be a clear one
    sheen: tuple = (1.0, .22, .6, 1.0)                      # how silver, how rainbow, light through the fins, gain
    scales: float = 0.0                                     # the skin shader's own glittering lattice, so many to a body; 0: none. The painted scales are enough
                                                            # for a fish one looks at; a silver shoal far off, painted without scales, wants 40 or so
    length: float = .10                                     # metres, for the checks and the sheets
    size: int = 1024                                        # 5 texels to a pixel of the TVs for a 10 cm fish at the glass
    without: tuple = ()                                     # generator's parts to leave out (a goldfish's single tail)
    seed: int = 1


# ------------------------------------------------------------------------------------------------------------------ the mesh and the maps

class Fish:
    """level[i]: points, faces, normals, uv0, uv1, uv2, colours. maps: base (h x w x 4 bytes, sRGB and how solid), normal, orm (3 bytes)."""

    def __init__(self, level, maps, kind: Kind, density):
        self.level, self.maps, self.kind, self.density = level, maps, kind, density
        self.stroke = {**STROKE, **kind.stroke}
        self.row = None if kind.row is None else {**BLADE, **SOFT, **{k: v for k, v in kind.row.items() if k in BLADE or k in SOFT}}
        self.rest = _rest(level[0]) if self.row is not None else None
        self.numbers = self._numbers()

    def _numbers(self) -> dict:
        """The material's vectors, by name (fins_move.hlsl says what each holds)."""
        s, r = self.stroke, self.row or {**BLADE, **SOFT}
        out = {"Stroke": (*s["swing"], s["wave"]), "Body": (s["pivot"], s["bend_full"], s["amp_full"], s["lean"]),
               "Blade": (r["swing"], r["back"], r["droop"], r["fold"]), "Beat": (r["apart"], r["power"], r["late"], r["foot"]),
               "Sheen": tuple(self.kind.sheen), "Scales": (self.kind.scales / 42.0 or 1e4, 0, 0, 0)}                         # so fine that the shader leaves it out
        q = self.rest or {"root": (.05, 0, .25), "arm": (1, 0, 0), "chord": (0, 1, 0)}
        return {k: tuple(round(float(x), 6) for x in v) for k, v in {**out, "Root": (*q["root"], r["plate"]), "Arm": (*q["arm"], q.get("long", .2)), "Chord": (*q["chord"], r["furl"])}.items()}

    def side(self) -> dict:
        """What the mesh's side fin measures, for the scene row's `side` (body lengths): where it is rooted, how long, how large."""
        m = self.level[0]
        f = (m["uv2"][:, 1] > 0)[m["faces"]].all(1)
        a, b, c = (m["points"][m["faces"][f, i]] for i in range(3))
        return {"at": round(self.rest["root"][2], 3), "up": round(self.rest["root"][1], 3), "out": round(self.rest["root"][0], 3), "long": round(self.rest["long"], 3),
                "area": round(float(np.linalg.norm(np.cross(b - a, c - a), axis=1).sum() / 4), 4)}      # both faces of the sheet are drawn

    def outline(self, stations=(0, .03, .08, .15, .22, .30, .40, .50, .60, .70, .78, .85, .92, 1.0)) -> list:
        """[[s, top, low, width, fins], ...] of the fish as drawn, for the scene row's `outline`: what pushes the water is then what is seen."""
        m, pivot = self.level[0], self.numbers["Body"][0]
        part, (x, y, z) = m["uv1"][:, 1], m["points"].T
        body, soft = np.isin(part, (0, 4)), np.isin(part, (0, 2, 3, 4))
        out = []
        for s in stations:
            near = np.abs(z + pivot - s) < .022
            tall = lambda q: (float(y[q].max(initial=0)), float(-y[q].min(initial=0))) if q.any() else (0.0, 0.0)      # noqa: E731, B023
            (top, low), (up, down) = tall(near & body), tall(near & soft)
            out.append([s, *(round(v, 4) for v in (top, low, 2 * float(x[near & body].max(initial=0)), up + down - top - low))])
        return out

    def posed(self, metres, phase=0.0, amp=0.0, bend=0.0, pect=0.0, pamp=0.0, k=(0, 0, 0), x=(0, 0), level=0):
        """The mesh's points now in the body frame (right, back, tail), metres. The arguments are the record's (docs/AQUARIUM_PLATFORM.md). The
        same rule as fins_move.hlsl, in numpy; `check` holds the two together."""
        m, n = self.level[level], self.numbers
        P, s, fin = m["points"], np.clip(m["points"][:, 2] + n["Body"][0], 0, 1), m["uv2"]
        line = _Line(phase, amp * n["Body"][2], bend * n["Body"][1], n["Stroke"], n["Body"][0])
        lean = n["Body"][3] * x[1] * np.cos(2 * np.pi * (phase - s / n["Stroke"][3])) * _ease((s - .78) / .12)
        q = np.stack([P[:, 0] * np.cos(lean) - P[:, 1] * np.sin(lean), P[:, 1] * np.cos(lean) + P[:, 0] * np.sin(lean), P[:, 2] + n["Body"][0] - s], 1)
        X, Z, a = line.at(s)
        out = _slice(q, a) + np.stack([X, 0 * X, Z], 1)
        for side in (-1.0, 1.0):
            v = fin[:, 1] * side > .5
            if self.row is None or not v.any():
                continue
            u, flip = fin[v, 0], np.array([side, 1, 1])
            root, e0, c0 = np.array(n["Root"][:3]) * flip, np.array(n["Arm"][:3]) * flip, np.array(n["Chord"][:3]) * flip
            r = self.row
            row, back = np.unique(u, return_inverse=True)                          # a fin has few rows of points; each row bends as one
            e, c, shut = blade(pect - r["late"] * (row - r["plate"]), int(side > 0), k[1] if side > 0 else k[0], k[2] - side * x[0], pamp,
                               0.0 if n["Body"][3] > 0 else np.clip(x[1], 0, 1), r)
            e, c = e[back], c[back]
            q = P[v] - root + [0, 0, n["Body"][0]]
            foot = _ease(u / r["foot"])[:, None]
            across = c0 + (c - c0) * foot
            arm = e * (q @ e0)[:, None] + across * ((q @ c0) * (1 - r["furl"] * shut * foot[:, 0]))[:, None] + np.cross(e, c) * (q @ np.cross(e0, c0))[:, None]
            X, Z, a = line.at(np.array([root[2]]))
            out[v] = _slice(arm + [root[0], 0, 0], a) + [X[0], root[1], Z[0]]
        return out * metres

    def reach(self) -> float:
        """The furthest any point moves from its place on the straight fish, body lengths, over the record's whole range."""
        far = 0.0
        for amp, bend in ((1, 0), (1, 1), (1, -1), (0, 1), (0, -1)):
            for t in np.linspace(0, 1, 8, False):
                for k, w in (((1, -1, 0), 1.0), ((0, 0, 1), 1.0), ((0, 0, -1), 1.0), ((0, 0, 0), 0.0)):
                    far = max(far, float(np.linalg.norm(self.posed(1.0, t, amp, bend, t, w, k, level=2) - self.level[2]["points"], axis=1).max()))
        return far

    def wpo_cm(self, metres) -> float:
        """For the scene file's row: the longest fish's length in, how far its body moves a point (the tank's squash is not in it)."""
        return float(np.ceil(self.reach() * metres * 110) / 1.0)

    def skin(self, level=0):
        """For scene_film.py."""
        from aquarium.tools.assets_gltf import srgb_to_linear
        m, base = self.level[level], srgb_to_linear(self.maps["base"][..., :3].astype(np.float64) / 255)

        class S:
            half, length, across, maps, relief = .5, 1.0, np.zeros(1, np.int64), base[None], np.zeros((1, *base.shape[:2]))
            mesh = {"points": m["points"].copy(), "faces": m["faces"].astype(np.int64), "flat": np.stack([m["uv0"][:, 0] - .5, m["uv0"][:, 1]], 1),
                    "skin": np.zeros(len(m["points"]), np.int64), "colours": np.full((len(m["points"]), 3), .3)}
        return S()


def _ease(q):
    q = np.clip(q, 0, 1)
    return q * q * (3 - 2 * q)


def _slice(v, a):
    sn, cs = np.sin(a), np.cos(a)
    return np.stack([cs * v[:, 0] + sn * v[:, 2], v[:, 1], cs * v[:, 2] - sn * v[:, 0]], 1)


class _Line:
    """The middle line: swim.Spine's, on a fine grid."""
    def __init__(self, phase, amp, bend, stroke, pivot):
        a0, a1, a2, wave = stroke
        S = self.S = np.linspace(0, 1, 257)
        A, th = a0 + a1 * S + a2 * S * S, 2 * np.pi * (phase - S / wave)
        self.a = np.arctan(amp * ((a1 + 2 * a2 * S) * np.sin(th) - A * 2 * np.pi / wave * np.cos(th))) + bend * (S - pivot)
        run = lambda q: np.concatenate([[0], np.cumsum((q[1:] + q[:-1]) / 2)]) * S[1]      # noqa: E731
        self.x, self.z = run(np.sin(self.a)), run(np.cos(self.a))
        self.x += amp * np.interp(pivot, S, A * np.sin(th)) - np.interp(pivot, S, self.x)
        self.z -= np.interp(pivot, S, self.z)

    def at(self, s):
        return tuple(np.interp(s, self.S, q) for q in (self.x, self.z, self.a))


def blade(p, side, forward, up, work, brake, B):
    """fins.py's own law of a side fin, for many strokes p at once: the way along it, the way across it, how far it is shut."""
    from aquarium.service.world import fins as FN
    e, n = np.empty((len(p), 3)), np.empty((len(p), 3))
    for i, q in enumerate(p):
        a = FN.blade_axes(side, *FN.blade(float(q), side, float(forward), float(up), float(work), float(brake), *(float(B[k]) for k in BLADE)))
        e[i], n[i] = a[:3], a[3:]
    return e, np.cross(n, e) * (1 if side else -1), 1 - _ease(work / .25)


def _rest(m) -> dict:
    """The right side fin as the mesh has it: its root (out, up, along the body from the snout), the way it points and the way across it."""
    from aquarium.tools.assets_surface import unit
    right = m["uv2"][:, 1] > .5
    P, u, v = m["points"][right], m["uv2"][right, 0], m["fan"][right]
    ring = lambda a, b: P[(np.abs(u - a) < .06) & (np.abs(v - b) < .12)].mean(0)      # noqa: E731
    top, low = ring(0, 0), ring(0, 1)
    root, tip = (top + low) / 2, P[(u > .93)].mean(0)
    arm = unit(tip - root)
    chord = ring(.7, .1) - ring(.7, .9)
    chord = unit(chord - arm * (chord @ arm))
    s0 = m["uv1"][right, 0]
    along = float(np.interp(root[2], np.sort(P[:, 2]), np.sort(s0)))
    return {"root": (float(root[0]), float(root[1]), along), "arm": tuple(arm), "chord": tuple(chord), "long": float(((P - root) @ arm).max())}


def pair(part, hinge, degrees):
    """A middle fin made into two, a mirrored pair opening from the line `hinge` ((x, y), (x, y) in the photograph's plane): a goldfish's tail."""
    (ax, ay), (bx, by) = hinge
    d = np.array([by - ay, bx - ax]) / np.hypot(bx - ax, by - ay)            # along the hinge as (up, tailward)
    sn, cs, surf = np.sin(np.radians(degrees)), np.cos(np.radians(degrees)), part.surf

    def opened(u, v):
        P = surf(u, v)
        y, z = P[..., 1] - ay, P[..., 2] + .5 - ax
        along, away = y * d[0] + z * d[1], z * d[0] - y * d[1]               # away: below the hinge
        root = _ease(np.clip(z / .05, 0, 1)) if part.name == "tail" else 1.0
        x = P[..., 0] - np.maximum(away, 0) * sn * root
        away = away * (1 - (1 - cs) * root)
        return np.stack([x, ay + along * d[0] - away * d[1], ax - .5 + along * d[1] + away * d[0]], -1)
    return replace(part, surf=opened, mirror=True)


def from_row(body: dict) -> dict:
    """stroke= and row= from a scene row's `body` (fins.md's numbers): the drawn fish then swims by the very ones that push it."""
    from aquarium.service.world import fins as FN
    does = {**FN.NUMBERS, **body.get("does", {})}
    return {"stroke": {"swing": tuple(body["swing"]), "wave": body["wave"], "pivot": body["pivot"], "bend_full": does["bend_most"], "amp_full": does["amp_most"]}, "row": dict(body["side"])}


def build(recipe, stroke=None, row=None, size=1024, detail=DETAIL, more=None, seed=1, clear=None, without=(), **rest) -> Fish:
    """A kind's mesh at three levels and its maps. `recipe`: the scene's function, or a Kind. Kept in ~/.cache until the recipe's file changes."""
    kind = recipe if isinstance(recipe, Kind) else Kind(recipe, stroke or {}, row, more, clear or {}, seed=seed, size=size, without=tuple(without), **rest)
    from aquarium.tools import assets_fish_cast, assets_fish_shape, assets_surface, scene_film
    here = Path(sys.modules[kind.recipe.__module__].__file__)
    tag = hashlib.sha1(repr((kind.size, detail, sorted((q, getattr(v, '__qualname__', v)) for q, v in kind.clear.items()), kind.without, kind.seed, sorted((kind.stroke or {}).items()))).encode()).hexdigest()[:10]
    d = scene_film.kept(f"scene_fish_{here.stem}_{kind.recipe.__name__}_{tag}", lambda: _make(kind, detail), str(here), __file__, assets_fish_cast.__file__,
                        assets_fish_shape.__file__, assets_surface.__file__)
    level = [{k.split(":")[1]: d[k] for k in d if k.startswith(f"{i}:")} for i in range(len(detail))]
    return Fish(level, {k: d[k] for k in ("base", "normal", "orm")}, kind, float(d["density"]))


def _parts(kind: Kind):
    from aquarium.tools.assets_fish_shape import parts
    shape, colour, iris = kind.recipe()
    ps = [p for p in parts(shape, colour, iris, seed=kind.seed) if p.name not in kind.without] + (kind.more(shape, colour) if kind.more else [])
    for p in ps:
        if kind.clear and p.name not in ("body", "eye"):                       # a fin that is not named is solid
            p.paint = _clearer(p, OPACITY.get(p.name, .75), kind.clear.get(p.name, 1.0))
    return ps


def _clearer(part, was, want):
    paint, along = part.paint, {"dorsal": lambda u, v: 1 - v, "anal": lambda u, v: v}.get(part.name, lambda u, v: u)

    def painted(u, v, P):
        s = paint(u, v, P)
        ray = np.clip((np.asarray(s.alpha) - was) / (1 - was), 0, 1)
        solid = want(along(u, v)) if callable(want) else want
        s.alpha = solid + (1 - solid) * ray ** 1.3
        return s
    return painted


def _make(kind: Kind, detail) -> dict:
    from aquarium.tools.assets_surface import bake, frame, pack
    ps, px, pivot = _parts(kind), kind.size, {**STROKE, **kind.stroke}["pivot"]
    out = {"density": np.array(pack(ps, px, px))}
    base, normal, orm = bake(ps, px, px, alpha=True)
    out.update(base=np.asarray(base), normal=np.asarray(normal.convert("RGB")), orm=np.asarray(orm.convert("RGB")))
    for i, share in enumerate(detail):
        m, count = {k: [] for k in ("points", "normals", "uv0", "uv1", "uv2", "colours", "fan", "faces")}, 0
        for p in ps:
            nu, nv = (max(int(round(c * share)), least) for c, least in zip(p.cells, (4, 4) if p.name in ("body", "eye", "tail") else (3, 3)))
            U, V = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1))
            P, _, _, N = frame(p, U, V)
            lift = np.broadcast_to(np.asarray(p.paint(U, V, P).height, float), U.shape)[..., None] * p.displace
            x, y, pw, ph = p.rect
            uv = np.stack([(x + U * pw) / px, (y + V * ph) / px], -1)
            mask = np.stack([np.broadcast_to(np.asarray(q, float), U.shape) for q in (*p.mask(U, V), 1.0)], -1)
            fin = p.name == "pectoral"
            sheets = [(P + N * lift, N, False)] if p.thick is None else [(P + N * p.thick(U, V)[..., None], N, False), (P - N * p.thick(U, V)[..., None], -N, True)]
            j = np.arange((nv + 1) * (nu + 1)).reshape(nv + 1, nu + 1)
            a, b, c, d = j[:-1, :-1].ravel(), j[:-1, 1:].ravel(), j[1:, 1:].ravel(), j[1:, :-1].ravel()
            f0 = np.concatenate([np.stack([a, d, c], -1), np.stack([a, c, b], -1)])
            for Q, M, flip in sheets:
                for side in ((-1.0, 1.0) if p.mirror else (0.0,)):                     # built on the fish's left, mirrored to its right
                    r = np.array([-1.0 if side > 0 else 1.0, 1.0, 1.0])
                    q = (np.where((np.abs(P[..., :1]) < 1e-9) & [p.mirror, False, False], 0.0, Q) * r).reshape(-1, 3)      # the two halves meet on the middle line
                    f = f0[:, ::-1] if (flip != (side > 0)) else f0
                    f = f[np.linalg.norm(np.cross(q[f[:, 1]] - q[f[:, 0]], q[f[:, 2]] - q[f[:, 0]]), axis=1) > 1e-10]
                    n = (M * r).reshape(-1, 3)
                    m["faces"].append(f + count)
                    m["points"].append(q + [0, 0, .5 - pivot]), m["normals"].append(n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)), m["uv0"].append(uv.reshape(-1, 2))
                    m["uv1"].append(np.stack([np.clip(q[:, 2] + .5, 0, 1), np.full(len(q), float(PARTS.index(p.name)))], 1))
                    m["uv2"].append(np.stack([U.ravel() * fin, np.full(len(q), side * fin)], 1))
                    m["colours"].append(mask.reshape(-1, 4)), m["fan"].append(V.ravel())
                    count += len(q)
        out.update({f"{i}:{k}": np.concatenate(v) for k, v in m.items()})
    return out


# ------------------------------------------------------------------------------------------------------------------ into Unreal

def write(view: str, kind: str, fish: Fish, looks: dict | None = None, nanite=True, material=None) -> dict:
    """The kind's files into <workspace>/assets/<view>/ and what scene_glb.write_spec takes: {"meshes": {...}, "maps": {...}, "numbers": {"fish":
    {...}}}. looks: {1: Fish, ...}: the same shape in other paint. A mesh is checked as it is written."""
    from PIL import Image
    from aquarium.tools import scene_glb as G
    folder = re.sub(r"(?<!^)(?=[A-Z])", "-", view).lower()
    out, name = G.folder(folder), f"SM_{view}_{kind}"
    material = material or "Fish"
    rows = {"meshes": {}, "maps": {}, "numbers": {"fish": {}}}
    lods = []
    for i, m in enumerate(fish.level):
        file = f"{name}{'' if i == 0 else f'_L{i}'}"
        G.glb(out / f"{file}.glb", file, m["points"], m["faces"], m["normals"], [m["uv0"], m["uv1"], m["uv2"]], m["colours"])
        c = G.check(out / f"{file}.glb")
        if not (c["finite"] and c["flat_faces"] == 0 and c["winding_agrees"] > .985):
            raise ValueError(f"{file}: {c}")
        if i:
            lods.append((f"{file}.glb", SHARE[i]))
    for v, f in {0: fish, **{int(str(k).lstrip("v")): q for k, q in (looks or {}).items()}}.items():
        tag = f"T_{view}_{kind}" + (f"_v{v}" if v else "")
        maps = {}
        for k, a, sort, pin in (("BC", f.maps["base"], "color", "BaseTex"), ("N", f.maps["normal"], "normal", "NormalTex"), ("ORM", f.maps["orm"], "linear", "OrmTex")):
            if v and k == "N" and np.array_equal(a, fish.maps["normal"]):
                maps[pin] = f"T_{view}_{kind}_N"                             # another look of one shape has the same relief
                continue
            Image.fromarray(a if k != "BC" or f.kind.clear else a[..., :3]).save(out / f"{tag}_{k}.png")
            rows["maps"][f"{tag}_{k}"], maps[pin] = (f"{tag}_{k}.png", sort), f"{tag}_{k}"
        rows["numbers"]["fish"][f"{kind}" + (f"_v{v}" if v else "")] = {"mesh": name + (f"_v{v}" if v else ""), "material": material, "textures": maps, "vectors": f.numbers}
    rows["meshes"][name] = {"material": f"{material}_{kind}", "nanite": nanite, "uv_sets": 3, "lods": [] if nanite else lods,
                            "looks": {int(str(v).lstrip("v")): f"{material}_{kind}_v{str(v).lstrip('v')}" for v in (looks or {})}}
    return rows


# ------------------------------------------------------------------------------------------------------------------ the shaders' own text, here

MOVE_IN = {"LP": 3, "Nl": 3, "Part": 2, "Fin": 2, "Ex": 3, "Ey": 3, "Ez": 3, "Phase": 1, "Amp": 1, "Bend": 1, "Pect": 1, "Pamp": 1, "K": 3, "X": 2,
           "Stroke": 4, "Body": 4, "Blade": 4, "Beat": 4, "Root": 4, "Arm": 4, "Chord": 4}
SKIN_IN = {"WP": 3, "Cam": 3, "Fwd": 3, "Near": 1, "UV": 2, "VC": 3, "UpTurn": 4, "LP": 3, "Seed": 1, "Sheen": 4,
           "LampA": 4, "LampB": 4, "Room": 4, "Warm": 4, "TBN": 9, "Wide": 1}
SKIN_OUT = {"Nrm": 3, "Rough": 1, "Metal": 1, "Spec": 1, "Sss": 3, "Glow": 3}
_UE = np.array([[0., 0, -1], [1, 0, 0], [0, 1, 0]])                          # the body frame (right, back, tail) to Unreal's (nose, right, back)


def mover():
    """fins_move.hlsl's own text, run here."""
    from aquarium.tools.shader_run import compiled, text
    return compiled(text("fins_move", OWN=""), MOVE_IN, {"Turned": 4})


def skinner(water="fins_tank_water"):
    """fish_skin.hlsl's own text on a water of a tank's. What only the card knows (how large a pixel is, the surface's own axes) comes in by hand."""
    from aquarium.tools.shader_run import compiled, text
    code = text(water, "fish_skin")
    for a, b in (("max(fwidth(LP.x), fwidth(LP.z))", "Wide"), ("Parameters.TangentToWorld", "TBN"), ("Parameters.TwoSidedSign", "1.0")):
        assert a in code, a
        code = code.replace(a, b)
    return compiled(code, SKIN_IN, SKIN_OUT, ["BaseTex", "NormalTex", "OrmTex"])


def _moved(run, m, numbers, turn, metres, state):
    """The shader's answer for a level's points: where they are (body frame, lengths) and their normals (body frame)."""
    axes = turn @ np.diag([metres] * 3)                                       # Unreal's own axes of the instance, in the world, as long as its scale
    nor = (m["normals"] @ _UE.T) @ turn.T
    phase, amp, bend, pect, pamp, k, x = state
    got = run(LP=m["points"] @ _UE.T * 100, Nl=nor, Part=m["uv1"], Fin=m["uv2"], Ex=axes[:, 0], Ey=axes[:, 1], Ez=axes[:, 2], Phase=phase, Amp=amp, Bend=bend, Pect=pect, Pamp=pamp,
              K=k, X=x, **{n: numbers[n] for n in ("Stroke", "Body", "Blade", "Beat", "Root", "Arm", "Chord")})
    where = m["points"] + (got["return"] @ turn / metres / 100) @ _UE
    a, w = got["Turned"][:, :3], got["Turned"][:, 3:]
    a = a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-9)
    n = nor * np.cos(w) + np.cross(a, nor) * np.sin(w) + a * (a * nor).sum(1, keepdims=True) * (1 - np.cos(w))      # as fish_skin.hlsl turns it
    return where, (n @ turn) @ _UE, got


def _surface(P, F):
    """Normals of a mesh as it lies, points at one place kept apart (a sheet has two faces)."""
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    n = np.zeros_like(P)
    for i in range(3):
        np.add.at(n, F[:, i], fn)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-15)


def find(name: str) -> Kind:
    mod, _, k = name.partition(":")
    if "/" in mod:                                                             # a file outside a package
        import importlib.util
        spec = importlib.util.spec_from_file_location(Path(mod).stem, mod)
        m = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = m
        spec.loader.exec_module(m)
    else:
        m = importlib.import_module(mod)
    got = getattr(m, k)
    return got if isinstance(got, Kind) else Kind(got)


def check(names) -> bool:
    """fins_move.hlsl itself beside the physics it draws: swim.Spine's own line and pieces, fins.py's own blade; and beside posed()."""
    from aquarium.service.world import swim as W
    rng, good = np.random.default_rng(1), True
    turn, _ = np.linalg.qr(rng.normal(size=(3, 3)))
    turn = turn * np.sign(np.linalg.det(turn))
    states = [(1, 0, 0, (0, 0, 0), (0, 0)), (.5, 1, .3, (0, 0, 0), (0, 0)), (0, -1, 1, (1, -1, 0), (0, 0)), (.3, 0, .8, (.5, .5, .6), (.2, 0)), (0, .4, 1, (-1, -.6, -.4), (-.3, 0)),
              (.2, -.3, .5, (.1, 0, 0), (0, 1)), (0, 0, .15, (0, 0, .1), (0, .4)), (.8, .6, .0, (0, 0, 0), (0, 0))]
    run = mover()
    for name in names:
        fish = build(replace(find(name), size=256))                  # the movement asks nothing of the maps
        m, n, L = fish.level[0], fish.numbers, fish.kind.length
        P, body = m["points"], m["uv2"][:, 1] == 0
        sta = np.linspace(0, 1, 65)
        sp = W.Spine(W.Pieces(np.zeros(65, int)), slice(0, 65), 1, 1.0, n["Stroke"][:3], n["Body"][0], n["Stroke"][3], sta, np.full(65, .2), np.full(65, .1), np.full(65, .2))
        line, twin, plate, tilt = [], [], [], []
        for t in np.linspace(0, 1, 9, False) + .017:
            for amp, bend, pamp, k, x in states:
                pect = (t * 1.7 + .3) % 1
                x = (x[0], 0.0) if n["Body"][3] > 0 else x
                got, nor, _ = _moved(run, m, n, turn, L, (t, amp, bend, pect, pamp, k, x))
                twin.append(np.linalg.norm(got - fish.posed(1.0, t, amp, bend, pect, pamp, k, x), axis=1).max())
                # the body against swim.Spine itself: each point is its slice's place, plus what it is off the line, turned with the slice
                sp.phase[:], sp.amp[:], sp.bend[:] = t, amp * n["Body"][2], bend * n["Body"][1]
                X, _, Z, a, _ = (np.interp(np.clip(P[:, 2] + n["Body"][0], 0, 1), sp.GRID, q[0]) for q in sp.line())
                past = P[:, 2] + n["Body"][0] - np.clip(P[:, 2] + n["Body"][0], 0, 1)
                true = np.stack([X + np.cos(a) * P[:, 0] + np.sin(a) * past, P[:, 1], Z - np.sin(a) * P[:, 0] + np.cos(a) * past], 1)
                line.append(np.linalg.norm(got - true, axis=1)[body].max())
                if fish.row is not None:
                    plate.append(_plate(sp, fish, run, turn, L, (t, amp, bend, pect, pamp, k, x)))
                want = _surface(got, m["faces"])
                was = _surface(P, m["faces"])
                sound = ((was * m["normals"]).sum(1) > .995) & (np.linalg.norm(want, axis=1) > .5)       # where the mesh is fine enough to have a normal of its own
                c = np.clip((nor * want).sum(1), -1, 1)[sound]
                tilt.append((np.degrees(np.arccos(c)), body[sound]))
        sound = (_surface(P, m["faces"]) * m["normals"]).sum(1)[body]
        rest = np.degrees(np.arccos(np.clip(sound[sound > .995], -1, 1)))       # what the mesh's own coarseness makes of it before anything moves
        deg, on = np.concatenate([q[0] for q in tilt]), np.concatenate([q[1] for q in tilt])
        mm = lambda q: max(q) * L * 1000 if len(q) else float("nan")      # noqa: E731
        ok = mm(line) < .3 and mm(twin) < .3 and (not plate or mm(plate) < 1.0) and np.percentile(deg[on], 99) < np.percentile(rest, 99) + 1
        good &= ok
        print(f"{name}: {L * 100:.1f} cm long, {len(twin)} poses x {len(P)} points. Worst: body from swim.Spine {mm(line):.3f} mm; fin's plate from fins.py "
              + (f"{mm(plate):.3f} mm" if plate else "not run") + f"; from posed() {mm(twin):.3f} mm. Normals, 99 % within: body {np.percentile(deg[on], 99):.1f} deg ({np.percentile(rest, 99):.1f} lying straight)"
              + (f", side fins {np.percentile(deg[~on], 99):.1f} deg (half within {np.median(deg[~on]):.1f}, 9 in 10 within {np.percentile(deg[~on], 90):.1f})" if (~on).any() else "") + f". Furthest a point moves: {fish.reach() * L * 100:.1f} cm -> {'ok' if ok else 'NOT ok'}")
        if fish.row is not None:
            has, wants = fish.side(), {q: v for q, v in fish.kind.row.items() if q in ("at", "up", "long", "area")}
            seen = np.array(fish.outline())
            half = float(np.interp(has["at"], seen[:, 0], seen[:, 3] / 2))
            print(f"    its side fin as drawn: {has}; the one that pushes hangs {(half - has['out']) * L * 1000:.1f} mm further out (fins.py hangs it at the body's half width)"
                  + (f"; the scene's row says {wants}: take the drawn ones, or draw it so" if any(abs(has[q] - v) > (.004 if q == "area" else .02) for q, v in wants.items()) else ""))
    return good


def _plate(sp, fish, run, turn, L, state):
    """How far the drawn fin is from the plate that pushes, at the plate's middle (body lengths): a point put there in the straight fin."""
    t, amp, bend, pect, pamp, k, x = state
    n, far = fish.numbers, 0.0
    for i, side in enumerate((-1.0, 1.0)):
        flip = np.array([side, 1, 1])
        root, arm = np.array(n["Root"][:3]) * flip - [0, 0, n["Body"][0]], np.array(n["Arm"][:3]) * flip
        out = fish.row["plate"] * fish.rest["long"]
        m = {"points": (root + arm * out)[None], "normals": np.array([[0, 1.0, 0]]), "uv1": np.array([[.3, 5]]), "uv2": np.array([[fish.row["plate"], side]])}
        got, _, _ = _moved(run, m, n, turn, L, state)
        e = blade(np.array([pect]), i, k[i], k[2] - side * x[0], pamp, x[1], fish.row)[0][0]
        X, _, Z, ang, _ = (np.interp(n["Root"][2], sp.GRID, q[0]) for q in sp.line())
        true = _slice((e * out + [root[0], 0, 0])[None], np.array([ang]))[0] + [X, root[1], Z]
        far = max(far, float(np.linalg.norm(got[0] - true)))
    return far


# ------------------------------------------------------------------------------------------------------------------ a look at it

VIEWS = {"side": (90, 0), "front, three-quarter": (35, 6), "head on": (4, 3), "above": (90, 65), "below, behind": (140, -25)}      # degrees round from the nose, and up


def picture(fish: Fish, size=(640, 400), state=(.1, .35, 0, .25, .3, (.2, .2, 0), (0, 0)), view=(90, 0), fill=.86, ss=2, water=(.010, .030, .045), lamp=(0, 0, 55, 45), level=0,
            room=(1.6, .25, .30, 5.0), warm=(1.0, .97, .90), light=3.6, roll=0.0, centre=None, runs={}):
    """The fish drawn here with fins_move.hlsl and fish_skin.hlsl themselves, lit by one bar lamp above and soft light from the tank: a stand-in for
    the engine's own lighting, to judge shape, paint, silver and fins by, not the scene. lamp: x y z cm from the fish, half its length. Straight-alpha
    maps: a clear fin is drawn as the engine dithers it, point by point."""
    if "move" not in runs:
        runs["move"], runs["skin"] = mover(), skinner()
    m, L = fish.level[level], fish.kind.length
    az, el, ro = np.radians(view[0]), np.radians(view[1]), np.radians(roll)
    turn = np.array([[1, 0, 0], [0, np.cos(ro), -np.sin(ro)], [0, np.sin(ro), np.cos(ro)]])      # the fish lies along the world's axes; the eye goes round it
    P, _, got = _moved(runs["move"], m, fish.numbers, turn, L, state)
    W_ = (P @ _UE.T) @ turn.T * L * 100
    eye = np.array([np.cos(az) * np.cos(el), -np.sin(az) * np.cos(el), np.sin(el)]) * 150.0
    fwd = -eye / np.linalg.norm(eye)
    right = np.cross(np.array([0, 0, 1.0]), fwd)
    right /= np.linalg.norm(right)                                             # Unreal's axes are left-handed: up x forward is right
    up = np.cross(fwd, right)
    w, h = size[0] * ss, size[1] * ss
    mid = (W_.min(0) + W_.max(0)) / 2 if centre is None else np.asarray(centre)
    q = W_ - mid
    sx, sy = q @ right, q @ up
    if centre is None:
        q = q - right * (sx.min() + sx.max()) / 2 - up * (sy.min() + sy.max()) / 2
        mid, sx, sy = mid + right * (sx.min() + sx.max()) / 2 + up * (sy.min() + sy.max()) / 2, q @ right, q @ up
    k = fill * min(w / max(np.ptp(sx), 1e-6), h / max(np.ptp(sy), 1e-6)) if not isinstance(fill, tuple) else w / fill[0]
    scr = np.stack([w / 2 + sx * k, h / 2 - sy * k], 1)
    solid = fish.maps["base"][..., 3].astype(np.float32) / 255 if fish.kind.clear else np.ones((2, 2), np.float32)
    ids, bary = _raster(scr, q @ fwd, m["faces"].astype(np.int64), m["uv0"], solid, w, h)
    back = np.broadcast_to(np.asarray(water) * (1.35 - .7 * np.linspace(0, 1, h)[:, None, None]), (h, w, 3)).copy()
    y, x = np.nonzero(ids >= 0)
    F, b = m["faces"][ids[y, x]], np.concatenate([bary[y, x], 1 - bary[y, x].sum(1, keepdims=True)], 1)
    at = lambda a: (a[F] * b[..., None]).sum(1)      # noqa: E731
    nor, tan, bit = (v @ _UE.T @ turn.T for v in _tangents(m))
    un = lambda v: v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)      # noqa: E731
    WP, LP = at(W_), at(m["points"] @ _UE.T * 100)
    scale = fish.numbers["Scales"][0]
    maps = {k_: np.concatenate([a.astype(np.float32) / 255, np.ones((*a.shape[:2], 4 - a.shape[2]), np.float32)], 2) for k_, a in fish.maps.items()}
    from aquarium.tools.assets_gltf import srgb_to_linear
    maps["base"][..., :3] = srgb_to_linear(maps["base"][..., :3])
    maps["normal"][..., 1] = 1 - maps["normal"][..., 1]                       # the importer turns the green round
    lamps = (*lamp,)
    s = runs["skin"](TBN=np.stack([un(at(tan)), un(at(bit)), un(at(nor))], 1).reshape(-1, 9), Wide=scale * 100 / (k * L * 100), WP=WP, Cam=mid + eye, Fwd=fwd, Near=0.0, UV=at(m["uv0"]),
                     VC=at(m["colours"][:, :3]), BaseTex=maps["base"], NormalTex=maps["normal"], OrmTex=maps["orm"], UpTurn=at(got["Turned"]), LP=LP * scale, Seed=.37,
                     Sheen=fish.numbers["Sheen"], LampA=lamps, LampB=lamps, Room=room, Warm=(*warm, 1.0))
    # the engine's part: a bar lamp, the tank's soft light, light through the fins
    n, v = s["Nrm"], un(mid + eye - WP)
    n = np.where((n * v).sum(1, keepdims=True) < -.05, -n, n)
    to = np.array(lamp[:3]) - WP
    to[:, 1] = np.clip(0, lamp[1] - lamp[3] - WP[:, 1], lamp[1] + lamp[3] - WP[:, 1])
    l, half = un(to), None
    half = un(l + v)
    nl, nv, nh = np.clip((n * l).sum(1), 0, 1), np.clip((n * v).sum(1), .02, 1), np.clip((n * half).sum(1), 0, 1)
    a2 = np.clip(s["Rough"][:, 0], .05, 1) ** 4
    gloss = a2 / (np.pi * (nh * nh * (a2 - 1) + 1) ** 2) * (.08 * s["Spec"][:, 0]) / (4 * np.maximum(nl * .5 + .5, .1) * np.maximum(nv, .1)) * nl
    soft = .24 + .60 * (n[:, 2] * .5 + .5) ** 1.5 + .16 * (.5 - .5 * n[:, 2])
    c = s["return"] * ((light * nl / np.pi)[:, None] * np.asarray(warm) + soft[:, None] * np.array([.95, 1, 1.02])) + (light * gloss)[:, None] * np.asarray(warm) + s["Glow"]
    c += s["Sss"] * (light * np.clip(-(n * l).sum(1), 0, 1) / np.pi)[:, None]
    back[y, x] = c
    pic = back.reshape(h // ss, ss, w // ss, ss, 3).mean((1, 3))
    pic = pic * (1 + pic / 9) / (1 + pic)                                      # a soft shoulder, as the engine's
    return (np.clip(np.where(pic <= .0031308, pic * 12.92, 1.055 * np.maximum(pic, 1e-9) ** (1 / 2.4) - .055), 0, 1) * 255).astype(np.uint8)


def _tangents(m):
    """The straight mesh's normals and the ways its map runs (u right, v down) at each point, in the body frame."""
    P, F, uv = m["points"], m["faces"], m["uv0"]
    a, b = P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]
    s, t = uv[F[:, 1]] - uv[F[:, 0]], uv[F[:, 2]] - uv[F[:, 0]]
    r = s[:, 0] * t[:, 1] - s[:, 1] * t[:, 0]
    r = np.where(np.abs(r) < 1e-14, 1e-14, r)[:, None]
    T, B = np.zeros_like(P), np.zeros_like(P)
    for i in range(3):
        np.add.at(T, F[:, i], (a * t[:, 1:] - b * s[:, 1:]) / r)
        np.add.at(B, F[:, i], (b * s[:, :1] - a * t[:, :1]) / r)
    N = m["normals"]
    T = T - N * (T * N).sum(1, keepdims=True)
    B = B - N * (B * N).sum(1, keepdims=True)
    return N, T / np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9), B / np.maximum(np.linalg.norm(B, axis=1, keepdims=True), 1e-9)


def _raster(scr, dep, faces, uv, solid, w, h):
    return _cover(np.ascontiguousarray(scr, float), np.ascontiguousarray(dep, float), faces, np.ascontiguousarray(uv, float), solid, w, h)


from numba import njit      # noqa: E402


@njit(cache=True, fastmath=True)
def _cover(scr, dep, faces, uv, solid, w, h):
    zb, ids, bary = np.full((h, w), 1e9), np.full((h, w), -1, np.int64), np.zeros((h, w, 2))
    mh, mw = solid.shape
    for n in range(len(faces)):
        a, b, c = faces[n]
        ax, ay, bx, by, cx, cy = scr[a, 0], scr[a, 1], scr[b, 0], scr[b, 1], scr[c, 0], scr[c, 1]
        area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        if abs(area) < 1e-9:
            continue
        for y in range(max(int(min(ay, by, cy)), 0), min(int(max(ay, by, cy)) + 1, h - 1) + 1):
            for x in range(max(int(min(ax, bx, cx)), 0), min(int(max(ax, bx, cx)) + 1, w - 1) + 1):
                px, py = x + .5, y + .5
                u = ((bx - px) * (cy - py) - (by - py) * (cx - px)) / area
                v = ((cx - px) * (ay - py) - (cy - py) * (ax - px)) / area
                if u < 0 or v < 0 or u + v > 1:
                    continue
                z = dep[a] * u + dep[b] * v + dep[c] * (1 - u - v)
                if z >= zb[y, x]:
                    continue
                if mh > 2:
                    s, t = uv[a, 0] * u + uv[b, 0] * v + uv[c, 0] * (1 - u - v), uv[a, 1] * u + uv[b, 1] * v + uv[c, 1] * (1 - u - v)
                    q = np.sin(x * 12.9898 + y * 78.233 + n % 7) * 43758.5453
                    if solid[min(max(int(t * mh), 0), mh - 1), min(max(int(s * mw), 0), mw - 1)] < q - np.floor(q):
                        continue
                zb[y, x], ids[y, x] = z, n
                bary[y, x, 0], bary[y, x, 1] = u, v
    return ids, bary


def look(out, names, cell=(640, 400)) -> None:
    from PIL import Image
    rows = [np.concatenate([picture(f, cell, view=v) for v in VIEWS.values()], 1) for f in (build(find(n)) for n in names)]
    Image.fromarray(np.concatenate(rows)).save(out, quality=90)
    print("wrote", out)


def main() -> None:
    a = sys.argv[1:]
    if a[:1] == ["check"] and a[1:]:
        sys.exit(0 if check(a[1:]) else 1)
    if a[:1] == ["look"] and a[2:]:
        return look(a[1], a[2:])
    raise SystemExit(__doc__)


if __name__ == "__main__":
    from aquarium.tools import scene_fish                                      # by its own name, so that a recipe's Kind is this file's Kind
    scene_fish.main()
