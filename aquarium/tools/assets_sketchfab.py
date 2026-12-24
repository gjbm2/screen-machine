"""Real scanned fish, from Sketchfab (Kyushu University's ffish.asia specimens, CC0), turned into the cast's mesh contract.

Needs SKETCHFAB_API_TOKEN in the repo's .env (Sketchfab, Settings, Password & API). Each scan that
arrives replaces the modelled fish of the same name; `assets_fish <name>` puts the modelled one back. Runs in the bpy venv:

    ~/.venvs/sm-aquarium-bpy/bin/python -m aquarium.tools.assets_sketchfab [bannerfish snapper ...]

A scan arrives lying any way round, a little bent and in its own units. `stand` finds its axes, `straighten` takes the bend out,
`thin` finds the fins and `pectorals` those that stand off the flank, which `fold` swings back as a swimming fish holds them.
"""
from __future__ import annotations

import argparse
import json
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter, gaussian_filter1d
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

import smconfig
from aquarium.tools import noise as N
from aquarium.tools.common import assets
from aquarium.tools.fetch_assets import SOURCES, UA, get, sources

API = "https://api.sketchfab.com/v3/models/"
FREE = {"cc0", "by", "by-nc", "by-nc-sa"}      # licences the scene uses; every one but cc0 is credited in SOURCES.json
FACES, TEXTURE = 24000, 2048


@dataclass
class Pick:
    uid: str
    eye: tuple                                  # its middle and radius: x from the snout, y, r; measured on the finished mesh
    silver: float = 0.2                         # how metallic the flanks are
    flat: bool = False                          # a ray: as wide as the cast's 1 m, wings tagged instead of pectorals
    backwards: bool = False                     # where the guess at which end is the head is wrong
    upside: bool = False                        # the same for which side is the back
    grey: float = 0.0                           # how much hue to take out: the shark's fins were bruised red
    alive: float = 0.0                          # how far to bring back a living skin's blue and yellow and take out a dead one's red flush
    fold: bool = True                           # its pectorals were pinned out and swing back


# Not here, because the modelled ones look more alive: the groupers (both gape) and the eagle ray (curled wings, no spots).
PICKS = {
    "bannerfish": Pick("27f435f82a0443ef8980b42e4bd9105e", (.150, .044, .027), upside=True),
    "angelfish": Pick("a5c0bb6877184e698c1992e5ce1a69d0", (.112, .067, .024)),
    "snapper": Pick("fcd035d681c74e1ea597cefb5caec202", (.118, .070, .026), .35),
    "fusilier": Pick("e7a0627d230d48a587d45a359f61e96f", (.079, .005, .026), .35, alive=1.0),
    "trevally": Pick("cad0abfc668e4e3486e930491ac0d840", (.105, .054, .027), .8),
    "parrotfish": Pick("9026105871bd49069936b6ac569e5c85", (.136, .034, .014)),
    "wrasse": Pick("a1fa2be4f363454baadf35fafa403e6b", (.147, .052, .022)),
    "sweetlips": Pick("98f93c21cd194234bf95c82974f6dd77", (.092, .077, .019)),
    "shark": Pick("c8c0853a047e4fefa0ce98be353bcf6a", (.078, -.008, .009), 0.0, grey=.8, fold=False),
}


# ---------------------------------------------------------------------------------------------- getting them

def token() -> str:
    key = smconfig.env("SKETCHFAB_API_TOKEN")
    if not key:
        raise SystemExit("no Sketchfab token: SKETCHFAB_API_TOKEN is not in .env (python -m smconfig.secrets)")
    return key


def ask(path: str, key: str) -> dict:
    req = urllib.request.Request(API + path, headers={**UA, "Authorization": f"Token {key}"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Sketchfab answered {e.code} for {path}") from None        # no traceback: it would show the headers


def credit(info: dict) -> dict:
    """The credit line for a model, or an error where its licence does not let us use it."""
    licence = info.get("license") or {}
    if licence.get("slug") not in FREE:
        raise ValueError(f"{info.get('name')}: licence {licence.get('label') or 'unknown'} is not one the scene may use")
    return {"title": info["name"], "author": info["user"]["displayName"], "licence": licence["label"], "source": info["viewerUrl"], "url": API + info["uid"]}


def unpack(archive: Path, dest: Path) -> None:
    """Only plain files that stay inside `dest`."""
    with zipfile.ZipFile(archive) as z:
        for item in z.infolist():
            if item.is_dir():
                continue
            path = (dest / item.filename).resolve()
            if not path.is_relative_to(dest.resolve()):
                raise ValueError(f"{archive.name}: {item.filename} leaves its folder")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(z.read(item))


def fetch(name: str) -> Path:
    """The scan as glTF in its own folder: the archive with the full textures (the ready-made GLB has them at 1K). The download
    link is signed, so the token never goes with it."""
    pick, folder = PICKS[name], assets() / "source" / "sketchfab" / name
    scene = folder / "scene.gltf"
    if not scene.exists():
        key = token()
        line = credit(ask(pick.uid, key))
        link = ask(f"{pick.uid}/download", key).get("gltf")
        if not link:
            raise ValueError(f"{name}: Sketchfab offers no glTF of it")
        archive = folder / f"{name}.zip"
        get(link["url"], archive)
        unpack(archive, folder)
        archive.unlink()
        everything = sources()
        everything["sketchfab"][name] = line
        SOURCES.write_text(json.dumps(everything, indent=1, ensure_ascii=False) + "\n")
    return scene


# ---------------------------------------------------------------------------------------------- standing them up

def normals_of(v, f):
    c = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    n = np.zeros_like(v)
    for k in range(3):
        np.add.at(n, f[:, k], c)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def areas(v, f):
    """A third of the area of the faces round each vertex, so that uneven tessellation does not steer the axes."""
    a = np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1) / 6
    return np.bincount(f.ravel(), np.repeat(a, 3), len(v))


def thickness(z, x, w, bins=24):
    """The body's half thickness along its length, robust to fins."""
    k = np.clip((z - z.min()) / np.ptp(z) * bins, 0, bins - 1).astype(int)
    return np.array([np.percentile(np.abs(x[k == i] - np.median(x[k == i])), 80) if (k == i).sum() > 3 else 0 for i in range(bins)])


def stand(v, f, light, pick: Pick):
    """Turn to nose -Z, back +Y, right side +X, by shape and shade: long axis, thin axis, the thick end is the head, the dark side the back."""
    w = areas(v, f)
    c = v - np.average(v, axis=0, weights=w)
    axes = np.linalg.eigh((c * w[:, None]).T @ c)[1].T                          # thinnest first
    thin, mid, long = axes
    if pick.flat:                                                              # a ray is thin from back to belly and symmetric across
        def skew(a):
            p = c @ a
            return abs(np.average(p ** 3, weights=w)) / np.average(p ** 2, weights=w) ** 1.5
        across, along = sorted((mid, long), key=skew)
        up = thin
    else:
        across, along, up = thin, long, mid
    z = c @ along
    t = thickness(z, c @ (up if pick.flat else across), w)
    along = along * (1 if (t[:10].sum() > t[-10:].sum()) != pick.backwards else -1)      # thick at the low end: the head is already at -z
    y = c @ up
    dark = np.average(light[y > np.percentile(y, 65)]) - np.average(light[y < np.percentile(y, 35)])
    up = up * (1 if (dark < 0) != pick.upside else -1)
    right = np.cross(up, along)                                                # x = y cross z
    return c @ np.stack([right, up, along], 1)


def straighten(v, sheet, bins=40, passes=3):
    """Take the sideways bend out: the middle of the body at each distance along it moves to x = 0, each slice turning with it.
    Fins (sheet) only count where there is nothing else."""
    if passes > 1:                                                             # a slice across a bend is oblique: go round again
        v = straighten(v, sheet, bins, passes - 1)
    z = v[:, 2]
    edge = np.linspace(z.min(), z.max(), bins + 1)
    mid = (edge[1:] + edge[:-1]) / 2
    k = np.clip(np.digitize(z, edge) - 1, 0, bins - 1)
    x = np.full(bins, np.nan)
    for i in range(bins):
        m = k == i
        m = m & ~sheet if (m & ~sheet).sum() > 7 else m
        if m.sum() > 3:
            x[i] = np.percentile(v[m, 0], [12, 88]).mean()
    good = np.isfinite(x)
    x = gaussian_filter1d(np.interp(mid, mid[good], x[good]), 1.6, mode="nearest")
    slope = np.gradient(x, mid)
    s = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(mid)))]) + mid[0]
    a = np.arctan(np.interp(z, mid, slope))
    off = v[:, 0] - np.interp(z, mid, x)
    out = v.copy()
    out[:, 0] = off * np.cos(a)
    beyond = np.where(z < mid[0], z - mid[0], np.where(z > mid[-1], z - mid[-1], 0))
    out[:, 2] = np.interp(z, mid, s) + beyond / np.cos(a) + off * np.sin(a)
    return out


def measure(v, pick: Pick):
    """1 m from snout (z = -0.5) to tail, or 1 m across for a ray, with the snout's height at y = 0."""
    v = v / (np.ptp(v[:, 0]) if pick.flat else np.ptp(v[:, 2]))
    nose = v[:, 2] < v[:, 2].min() + 0.02
    side = (v[:, 0].min() + v[:, 0].max()) / 2 if pick.flat else 0
    return v - [side, np.median(v[nose, 1]), v[:, 2].min() + 0.5]


# ---------------------------------------------------------------------------------------------- naming the parts

def thin(v, n, limit=0.013):
    """Vertices of a sheet: another vertex facing the other way lies within `limit`."""
    d, j = cKDTree(v).query(v, k=min(40, len(v)), distance_upper_bound=limit * 1.6)
    ok = np.isfinite(d)
    j = np.where(ok, j, 0)
    facing = np.einsum("ij,ikj->ik", n, n[j]) < -0.6
    gap = np.abs(np.einsum("ikj,ij->ik", v[j] - v[:, None], n))
    return (ok & facing & (gap < limit)).any(1)


def pectorals(v, f, sheet):
    """0 at the root to 1 at the tip on the fin that stands off each flank behind the gills; 0 elsewhere."""
    x, off = v[:, 2] + 0.5, np.abs(v[:, 0])
    flank = np.zeros(50)
    k = np.clip((x * 50).astype(int), 0, 49)
    for i in range(50):
        body = (k == i) & ~sheet
        flank[i] = np.percentile(off[body], 90) if body.sum() > 3 else 0
    flank = np.interp(x, (np.arange(50) + .5) / 50, gaussian_filter1d(flank, 1.5))
    near = (x > 0.12) & (x < 0.62)
    want = near & ((sheet & (off > np.maximum(0.6 * flank, 0.012))) | (off > 1.15 * flank + 0.012))
    out, reach = np.zeros(len(v)), off - flank
    keep = want[f].all(1)
    e = np.concatenate([f[keep][:, [0, 1]], f[keep][:, [1, 2]]])
    group = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(v),) * 2), directed=False)[1]
    border = np.unique(f[~keep & want[f].any(1)])                              # where a sheet meets the body
    for side in (-1, 1):
        mine = want & (v[:, 0] * side > 0)
        tips = np.flatnonzero(mine & (reach > 0.02))
        if len(tips) < 12:
            continue
        # the fin is the piece that stands out furthest, with any scraps the decimation cut off it
        far = {g: reach[(group == g) & mine].max() for g in np.unique(group[tips]) if ((group == g) & mine).sum() >= 12}
        if not far:
            continue
        m = np.flatnonzero(mine & (group == max(far, key=far.get)))
        root = np.intersect1d(m, border)
        front = m[np.argsort(off[m])[:max(3, len(m) // 12)]]                    # or, on a loose sheet, its innermost points
        at = v[root[off[root] < np.percentile(off[m], 40)] if (off[root] < np.percentile(off[m], 40)).sum() > 2 else front].mean(0)
        d = np.linalg.norm(v - at, axis=1)
        size = d[m].max()
        scraps = mine & (d < size * 1.02) & (reach > 0.01)
        m = np.union1d(m, np.flatnonzero(scraps))
        out[m] = N.smoothstep(0.08, 1.0, d[m] / size)
    return out


def even(f, a, times=6):
    """A value a vertex, averaged with its neighbours, so that a fin bends as one piece."""
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    w = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(a),) * 2).tocsr()
    w = w + w.T
    n = np.maximum(np.asarray(w.sum(1)).ravel(), 1)
    for _ in range(times):
        a = 0.5 * a + 0.5 * (w @ a) / n
    return a


def fold(v, f, red, angle=35.0):
    """Swing pectorals that were pinned out for the camera back to `angle` degrees off the flank, bending near the root."""
    out = v.copy()
    for side in (-1, 1):
        mine = np.where(v[:, 0] * side > 0, red, 0)
        m = np.flatnonzero(mine > 0)
        if len(m) < 12:
            continue
        root = v[m[np.argsort(red[m])[:max(3, len(m) // 12)]]].mean(0)
        tip = v[m[red[m] > 0.6]].mean(0) - root
        by = max(np.arctan2(tip[0] * side, tip[2]) - np.radians(angle), 0)
        turn = by * even(f, N.smoothstep(0.0, 0.3, mine))
        x, z = (v[:, 0] - root[0]) * side, v[:, 2] - root[2]
        moved = turn > 1e-3
        out[moved, 0] = (root[0] + side * (x * np.cos(turn) - z * np.sin(turn)))[moved]
        out[moved, 2] = (root[2] + z * np.cos(turn) + x * np.sin(turn))[moved]
    return out


def eyes(v, eye):
    """1 on each eye."""
    x, y, r = eye
    return (np.hypot(v[:, 2] + 0.5 - x, v[:, 1] - y) < r).astype(float)


def eye_texels(v, f, uv, eye, size: int) -> np.ndarray:
    """For every texel, how far it lies from its eye's middle in eye radii (9 away from the eyes)."""
    x, y, r = eye
    out = np.full((size, size), 9.0, np.float32)
    d = np.stack([(v[:, 2] + 0.5 - x) / r, (v[:, 1] - y) / r], -1)
    near = np.hypot(d[f][..., 0], d[f][..., 1]).min(1) < 2.5
    for t, p in zip(uv[near] * size, d[f[near]]):
        lo, hi = np.floor(t.min(0)).astype(int) - 1, np.ceil(t.max(0)).astype(int) + 2
        X, Y = np.meshgrid(np.arange(lo[0], hi[0]) + .5, np.arange(lo[1], hi[1]) + .5)
        e = np.array([t[1] - t[0], t[2] - t[0]]).T
        if abs(np.linalg.det(e)) < 1e-9 or lo.min() < 0 or hi.max() > size:
            continue
        a, b = np.tensordot(np.linalg.inv(e), np.stack([X - t[0, 0], Y - t[0, 1]]), 1)
        inside = (a > -.15) & (b > -.15) & (a + b < 1.15)
        at = p[0] + a[..., None] * (p[1] - p[0]) + b[..., None] * (p[2] - p[0])
        out[lo[1]:hi[1], lo[0]:hi[0]][inside] = np.hypot(at[..., 0], at[..., 1])[inside]
    return out


def living(lin, how: float, eye=None):
    """A preserved skin's colours as they are in life: its blue and yellow clear again, the red flush gone from the pale parts."""
    y = lin @ np.array([.2126, .7152, .0722])
    red, green, blue = (np.maximum(gaussian_filter(lin[..., k], 9), 1e-3) for k in range(3))     # by the patch: scale by scale it is blotchy
    cold = N.smoothstep(.86, 1.12, blue / red)
    gold = N.smoothstep(1.5, 2.6, green / blue) * N.smoothstep(.75, .95, green / red)
    flush = N.smoothstep(1.02, 1.25, red / green) * N.smoothstep(.08, .25, y)
    how = how if eye is None else how * N.smoothstep(1.0, 1.15, eye)                 # the eye keeps its own
    for share, tint in ((.8 * cold * N.smoothstep(.62, .40, y), (.5, 1.3, 2.7)), (.7 * gold, (1.7, 1.35, .08)), (.8 * flush, (.93, 1.0, 1.10))):
        lin = lin + (y[..., None] * tint - lin) * (share * how)[..., None]
    return np.clip(lin, 0, .9)


def clean(colour, silver: float, eye=None, grey_out: float = 0.0, alive: float = 0.0):
    """Even exposure, no backdrop bleeding into the seams; relief and guanine read from the skin itself; clear eyes again."""
    from aquarium.tools.assets_gltf import image, linear_to_srgb, srgb_to_linear
    lin = srgb_to_linear(np.asarray(colour.convert("RGB"), np.float32) / 255)
    y = lin @ np.array([.2126, .7152, .0722])
    void = y < 0.0006                                                            # unpainted atlas
    solid = (~void).astype(np.float32)
    soft = gaussian_filter(solid, 6)
    fill = np.stack([gaussian_filter(lin[..., k] * solid, 6) for k in range(3)], -1) / np.maximum(soft, 1e-3)[..., None]
    lin = np.where(void[..., None], fill, lin)
    y = lin @ np.array([.2126, .7152, .0722])
    lin = np.clip(lin * 0.72 / max(np.percentile(y[~void], 98.5) if (~void).any() else 1, 1e-3), 0, 0.9)
    y = lin @ np.array([.2126, .7152, .0722])
    lin = lin + (y[..., None] * [1.0, 0.97, 0.93] - lin) * grey_out
    if alive:
        lin = living(lin, alive, eye)
        y = lin @ np.array([.2126, .7152, .0722])
    detail = np.clip(y / np.maximum(gaussian_filter(y, 10), .01), .4, 1.8)
    gy, gx = np.gradient(gaussian_filter(detail, .8))
    wet = np.zeros_like(y) if eye is None else N.smoothstep(1.02, .92, eye)             # the cornea: smooth and glossy
    n = np.stack([-gx * .7 * (1 - wet), gy * .7 * (1 - wet), np.ones_like(y)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    grey = 1 - np.ptp(lin, axis=-1) / np.maximum(lin.max(-1), 1e-3)                  # guanine is bright and has no hue of its own
    metal = silver * N.smoothstep(.45, .85, grey) * N.smoothstep(.10, .35, y)
    metal = metal * (1 - wet)
    if eye is not None:
        lin = lin * (1 - .93 * N.smoothstep(.58, .46, eye))[..., None]                  # a dead eye clouds over
    return image(linear_to_srgb(lin)), image(n * .5 + .5), image(np.stack([0 * y + 1, (.46 - .12 * metal) * (1 - wet) + .08 * wet, metal], -1))


def load(path: Path):
    """The animal alone (these scans come on a stand) as one Blender object in glTF's frame, and its textures in one square atlas."""
    import bpy
    from PIL import Image
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    obs = [o for o in bpy.data.objects if o.type == "MESH"]
    size = {}
    for o in obs:
        size[o.active_material.name] = size.get(o.active_material.name, 0) + len(o.data.polygons)
    skins = [m for m in size if size[m] > 0.02 * max(size.values())]
    obs = [o for o in obs if o.active_material.name in skins]
    side = 1 if len(skins) == 1 else 2
    atlas = Image.new("RGB", (TEXTURE * 2,) * 2)
    cell = TEXTURE * 2 // side
    for k, m in enumerate(skins):
        im = next(n.image for n in bpy.data.materials[m].node_tree.nodes if n.type == "TEX_IMAGE")
        px = np.empty(im.size[0] * im.size[1] * 4, np.float32)
        im.pixels.foreach_get(px)
        px = Image.fromarray((px.reshape(im.size[1], im.size[0], 4)[::-1, :, :3] * 255 + .5).astype(np.uint8))
        atlas.paste(px.resize((cell, cell), Image.LANCZOS), (k % side * cell, k // side * cell))
    for o in obs:
        k, data = skins.index(o.active_material.name), o.data.uv_layers.active.data
        uv = np.empty(len(data) * 2, np.float32)
        data.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2)
        uv = (uv - np.floor(uv.min(0) + 1e-3) + [k % side, side - 1 - k // side]) / side
        data.foreach_set("uv", uv.astype(np.float32).ravel())
        o.data.transform(o.matrix_world)
        o.data.materials.clear()
    for o in bpy.data.objects:
        o.select_set(o in obs)
        o.matrix_world.identity()
    bpy.context.view_layer.objects.active = obs[0]
    if len(obs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    v = np.empty(len(ob.data.vertices) * 3, np.float32)
    ob.data.vertices.foreach_get("co", v)
    v = v.reshape(-1, 3)
    ob.data.vertices.foreach_set("co", np.stack([v[:, 0], v[:, 2], -v[:, 1]], -1).ravel())
    return ob, atlas


def convert(name: str, to: Path | None = None) -> dict:
    from aquarium.tools.assets_gltf import srgb_to_linear, write_glb
    from aquarium.tools.assets_picks import Pick as Cut
    from aquarium.tools.assets_scans import arrays, split_corners, tidy
    pick, path = PICKS[name], fetch(name)
    ob, colour = load(path)
    tidy(ob, Cut(0), FACES)
    v, f, uv = arrays(ob)
    v = v.astype(float)
    px = srgb_to_linear(np.asarray(colour.convert("RGB"), np.float32) / 255) @ np.array([.2126, .7152, .0722])
    at = np.clip((uv.reshape(-1, 2) % 1 * px.shape[0]).astype(int), 0, px.shape[0] - 1)
    light = np.bincount(f.ravel(), px[at[:, 1], at[:, 0]], len(v)) / np.maximum(np.bincount(f.ravel(), minlength=len(v)), 1)
    v = measure(stand(v, f, light, pick), pick)
    sheet = thin(v, normals_of(v, f))
    if not pick.flat:
        v = measure(straighten(v, sheet), pick)
    wing = N.smoothstep(.10, .50, np.abs(v[:, 0])) if pick.flat else pectorals(v, f, sheet)
    if not pick.flat and pick.fold:
        v = fold(v, f, wing)
    n = normals_of(v, f)
    look = eyes(v, pick.eye)
    masks = np.stack([wing, (sheet & (look == 0) & (not pick.flat)).astype(float), look, np.ones(len(v))], -1)
    V, F, UV, (NV, C) = split_corners(v, f, uv, n, masks)
    base, normal, orm = (m.resize((TEXTURE, TEXTURE), 1) for m in clean(colour, pick.silver, eye_texels(v, f, uv, pick.eye, colour.size[0]), pick.grey, pick.alive))
    out = to / f"{name}.glb" if to else assets() / "fish" / name / f"{name}.glb"
    size = write_glb(out, name, V, F, NV, UV, C, base=base, normal=normal, orm=orm)
    line = sources()["sketchfab"][name]
    print(f"{name:12s} {len(F)} faces  {size / 1e6:.1f} MB  fins {sheet.mean():.0%}  pectorals {(wing > 0).sum()}  eyes {int(look.sum())} vertices", flush=True)
    return {"file": f"fish/{name}/{name}.glb", "faces": int(len(F)), "vertices": int(len(V)), "texture": [TEXTURE, TEXTURE], "source": line["source"], "licence": line["licence"]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*", help=" ".join(PICKS))
    ap.add_argument("--to", type=Path, help="write the meshes to this folder instead, to look at first")
    a = ap.parse_args()
    index = assets() / "fish" / "index.json"
    for name in a.names or PICKS:
        info = convert(name, a.to)
        if a.to:
            continue
        known = json.loads(index.read_text()) if index.exists() else {}
        index.write_text(json.dumps(dict(sorted({**known, name: info}.items())), indent=1))


if __name__ == "__main__":
    main()
