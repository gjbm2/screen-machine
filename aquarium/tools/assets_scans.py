"""Turn the Smithsonian's coral scans (CC0, bleached museum skeletons) into living colonies for the reef.

For each pick: stand it upright, cut its museum plinth off, drop loose scraps, decimate with its UVs kept, scale it to a living
size, measure where it is growing (G) and how shut in it is (B), and replace the bone colour with living tissue times the
scan's own fine detail. Runs in the bpy venv:

    ~/.venvs/sm-aquarium-bpy/bin/python -m aquarium.tools.assets_scans [table_1 brain_2 ...]
"""
from __future__ import annotations

import argparse
import json
import math

import bpy                      # first: bmesh and mathutils come with it
import bmesh
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter
from scipy.sparse import coo_matrix, diags

from aquarium.tools import noise as N
from aquarium.tools.assets_gltf import image, linear_to_srgb, srgb_to_linear, write_glb
from aquarium.tools.assets_picks import KINDS, PICKS, Kind, Pick
from aquarium.tools.common import assets
from aquarium.tools.fetch_assets import sources

TEXTURE = 2048
SOURCE = "Smithsonian NMNH Invertebrate Zoology"

def scan_path(k: int):
    return assets() / "source" / "smithsonian" / f"{k:03d}.glb"


def load(path) -> tuple[bpy.types.Object, Image.Image, Image.Image | None]:
    """The scan as one Blender object in glTF's frame (y up), with its colour and normal textures."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    obs = [o for o in bpy.data.objects if o.type == "MESH"]
    mat = obs[0].material_slots[0].material
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")

    def texture(socket):
        todo = [l.from_node for l in bsdf.inputs[socket].links]
        while todo:
            n = todo.pop()
            if n.type == "TEX_IMAGE":
                w, h = n.image.size
                px = np.empty(w * h * 4, np.float32)
                n.image.pixels.foreach_get(px)
                return image(px.reshape(h, w, 4)[::-1, :, :3]).resize((TEXTURE, TEXTURE), Image.LANCZOS)
            todo += [l.from_node for i in n.inputs for l in i.links]
        return None

    colour, normal = texture("Base Color"), texture("Normal")
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    if len(obs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    m = ob.data
    ob.data.transform(ob.matrix_world)
    v = np.empty(len(m.vertices) * 3, np.float32)
    m.vertices.foreach_get("co", v)
    v = v.reshape(-1, 3)
    m.vertices.foreach_set("co", np.stack([v[:, 0], v[:, 2], -v[:, 1]], -1).ravel())           # Blender's z up to glTF's y up
    ob.matrix_world.identity()
    return ob, colour, normal


def tidy(ob, pick: Pick, faces: int) -> None:
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    from mathutils import Matrix
    for axis, deg in zip("XYZ", pick.turn):
        if deg:
            bm.transform(Matrix.Rotation(math.radians(deg), 4, axis))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)          # the scan's seams split vertices; UVs live on the corners
    if pick.cut:
        ys = [v.co.y for v in bm.verts]
        lo, hi = min(ys), max(ys)
        bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces], plane_co=(0, lo + pick.cut * (hi - lo), 0), plane_no=(0, -1, 0), clear_outer=True)
    # loose scraps: every island under 2% of the faces
    left, islands = set(bm.faces), []
    while left:
        stack, island = [left.pop()], []
        while stack:
            f = stack.pop()
            island.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g in left:
                        left.remove(g)
                        stack.append(g)
        islands.append(island)
    small = [f for i in islands if len(i) < 0.02 * len(bm.faces) for f in i]
    bmesh.ops.delete(bm, geom=small, context="FACES")
    bm.to_mesh(ob.data)
    bm.free()
    if len(ob.data.polygons) > faces:
        mod = ob.modifiers.new("d", "DECIMATE")
        mod.ratio = faces / len(ob.data.polygons)
        mod.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier="d")


def level(v: np.ndarray) -> np.ndarray:
    """Turn a table coral so that its plate lies flat: the plate's thin axis becomes up."""
    top = v[v[:, 1] > np.percentile(v[:, 1], 45)]
    axis = np.linalg.svd(top - top.mean(0), full_matrices=False)[2][2]
    axis = axis * np.sign(axis[1])
    x = np.cross([0, 0, 1.0], axis)
    x /= np.linalg.norm(x)
    return v @ np.stack([x, axis, np.cross(x, axis)], 1)


def arrays(ob):
    """(verts, faces, corner UVs) with v down as in glTF."""
    m = ob.data
    m.calc_loop_triangles()
    n = len(m.loop_triangles)
    f, loops = np.empty(n * 3, np.int32), np.empty(n * 3, np.int32)
    m.loop_triangles.foreach_get("vertices", f)
    m.loop_triangles.foreach_get("loops", loops)
    v, uv = np.empty(len(m.vertices) * 3, np.float32), np.empty(len(m.loops) * 2, np.float32)
    m.vertices.foreach_get("co", v)
    m.uv_layers.active.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)[loops].reshape(-1, 3, 2)
    return v.reshape(-1, 3), f.reshape(-1, 3), np.stack([uv[..., 0], 1 - uv[..., 1]], -1)


def vertex_normals(v, f):
    c = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    n = np.zeros_like(v)
    for k in range(3):
        np.add.at(n, f[:, k], c)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def openness(v, f, reach: float, rays: int = 40) -> np.ndarray:
    """How much of the hemisphere above each vertex is open within `reach` metres, 0..1, cosine weighted."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    tree = BVHTree.FromPolygons(v.tolist(), f.tolist(), all_triangles=True)
    n = vertex_normals(v, f)
    k = np.arange(rays) + 0.5
    r, a = np.sqrt(k / rays), k * 2.39996
    local = np.stack([r * np.cos(a), r * np.sin(a), np.sqrt(1 - r * r)], -1)
    side = np.cross(n, np.where(np.abs(n[:, :1]) < 0.9, [[1.0, 0, 0]], [[0, 1.0, 0]]))
    side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-9)
    up = np.cross(n, side)
    out = np.empty(len(v), np.float32)
    start = v + n * reach * 0.01
    for i in range(len(v)):
        o, hit = Vector(start[i]), 0.0
        for d in local @ np.stack([side[i], up[i], n[i]]):
            dist = tree.ray_cast(o, Vector(d), reach)[3]
            if dist is not None:
                hit += 1 - 0.5 * dist / reach
        out[i] = 1 - hit / rays
    return out


def smooth_operator(f, n):
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    a = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)).tocsr()
    a = ((a + a.T) > 0).astype(float)
    return diags(1 / np.maximum(np.asarray(a.sum(1)).ravel(), 1)) @ a


def growing(v, f, reach: float) -> np.ndarray:
    """0..1 where the surface stands proud of itself smoothed over `reach` metres: branch tips and plate rims."""
    A = smooth_operator(f, len(v))
    edge = np.median(np.linalg.norm(v[f[:, 0]] - v[f[:, 1]], axis=1))
    steps = int(np.clip((reach / edge) ** 2, 4, 400))
    s = v.astype(float)
    for _ in range(steps):
        s = A @ s
    proud = np.sum((v - s) * vertex_normals(v, f), axis=1)
    shift = np.linalg.norm(v - s, axis=1)
    top = np.percentile(shift, 97)
    g = np.clip(proud / max(top, 1e-9), 0, 1) ** 2
    for _ in range(2):
        g = A @ g
    return np.clip(g * 1.3, 0, 1)


def to_texture(uv, f, values, size: int) -> np.ndarray:
    """A value a vertex drawn into the atlas: flat per triangle, then softened."""
    img = Image.new("F", (size, size), float(np.mean(values)))
    d = ImageDraw.Draw(img)
    level = values[f].mean(1)
    for t, x in zip(uv * size, level):
        c = t.mean(0)
        d.polygon([tuple(p) for p in c + (t - c) * 1.25], fill=float(x))
    return gaussian_filter(np.asarray(img), 1.5)


def living(colour: Image.Image, normal: Image.Image | None, kind: Kind, tissue, tip, grow, cavity, seed: int):
    """Tissue times the scan's own detail (its brightness against its surroundings), pale where it grows, darker in the pits."""
    lin = srgb_to_linear(np.asarray(colour, np.float32) / 255)
    y = lin @ np.array([.2126, .7152, .0722])
    near = gaussian_filter(y, 24)
    detail = np.clip(y / np.maximum(near, .02), .25, 2.2)
    detail = detail / detail.mean()
    broad = np.clip(near / max(near.mean(), 1e-3), .7, 1.3)
    px = np.linspace(0, 6, y.shape[0])
    u, v = np.meshgrid(px, px)
    patch = N.fbm(np.stack([u, v, 0 * u], -1), 3, seed)
    tissue = np.asarray(tissue, np.float32)
    k = np.clip(grow * kind.grow, 0, 1)[..., None]
    pits = np.clip(1.25 - detail, 0, 1)[..., None]
    base = tissue * (1 - .35 * pits * np.array([.6, .9, 1.2]))                      # the pits run to a deeper, redder brown
    base = base * (1 - k) + np.asarray(tip) * k
    base = base * (detail ** 1.15 * broad ** .5 * (1 + .16 * patch) * (.62 + .38 * cavity))[..., None]
    # relief: the scan's normals, and what its brightness says about pits too fine for the mesh
    gy, gx = np.gradient(gaussian_filter(detail, .7))
    n = np.zeros(y.shape + (3,), np.float32) + np.array([0, 0, 1], np.float32)
    if normal is not None:
        n = np.asarray(normal, np.float32) / 127.5 - 1
        n[..., 2] = np.maximum(n[..., 2], .2)
    slope = n[..., :2] / n[..., 2:]
    slope = np.clip(slope + np.stack([-gx, gy], -1) * 2.2, -2.5, 2.5)
    n = np.concatenate([slope, np.ones(y.shape + (1,))], -1)
    n = n / np.linalg.norm(n, axis=-1, keepdims=True)
    orm = np.stack([np.clip(cavity * (.55 + .45 * np.clip(detail, 0, 1.2)), 0, 1), np.clip(.80 - .12 * (detail - 1) - .1 * k[..., 0], .5, .95), 0 * y], -1)
    return image(linear_to_srgb(base)), image(n * .5 + .5), image(orm)


def split_corners(v, f, uv, *per_vertex):
    """glTF wants one UV a vertex: split a vertex wherever its corners disagree."""
    key = np.concatenate([f.reshape(-1, 1).astype(np.int64), np.rint(uv.reshape(-1, 2) * 65536).astype(np.int64)], 1)
    _, first, inverse = np.unique(key, axis=0, return_index=True, return_inverse=True)
    at = f.reshape(-1)[first]
    return v[at], inverse.reshape(-1, 3), uv.reshape(-1, 2)[first], [a[at] for a in per_vertex]


def convert(name: str) -> dict:
    pick, kind_name = PICKS[name], name.rsplit("_", 1)[0]
    kind = KINDS[kind_name]
    item = sources()["smithsonian"][str(pick.scan)]
    ob, colour, normal = load(scan_path(pick.scan))
    tidy(ob, pick, kind.faces)
    v, f, uv = arrays(ob)
    if kind_name == "table":
        v = level(v)
    lo, hi = v.min(0), v.max(0)
    v = v - np.array([(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2])
    radius = np.percentile(np.hypot(v[:, 0], v[:, 2]), 98)
    scale = (pick.radius or kind.radius) / radius
    v = v * scale
    size = pick.radius or kind.radius
    cavity = np.clip((openness(v, f, size * .55) - .12) / .62, 0, 1)
    grow = growing(v, f, size * kind.reach) if kind.grow else np.zeros(len(v))
    if kind_name in ("table", "staghorn", "bushy", "pocillopora", "finger", "fire"):       # old wood near the base does not grow
        grow = grow * N.smoothstep(.12, .45, v[:, 1] / v[:, 1].max()) * (.35 + .65 * cavity)
    seed = 11 + sorted(PICKS).index(name)
    maps = living(colour, normal, kind, pick.tissue or kind.tissue, pick.tip or kind.tip, to_texture(uv, f, grow, TEXTURE), to_texture(uv, f, cavity, TEXTURE), seed)
    less = {"rubble": 4, "mushroom": 2, "star": 2}.get(kind_name)       # small things need less
    if less:
        maps = [m.resize((TEXTURE // less, TEXTURE // less), Image.LANCZOS) for m in maps]
    normals = vertex_normals(v, f)
    V, F, UV, (NV, G, B) = split_corners(v, f, uv, normals, grow, cavity)
    path = assets() / "corals" / f"{name}.glb"
    write_glb(path, name, V, F, NV, UV, np.stack([0 * G, G, B, 0 * G + 1], -1), base=maps[0], normal=maps[1], orm=maps[2], quality=90)
    info = {"file": f"corals/{name}.glb", "kind": kind_name, "radius_m": round(float(np.hypot(v[:, 0], v[:, 2]).max()), 4), "height_m": round(float(v[:, 1].max()), 4),
            "faces": int(len(F)), "source": f"{SOURCE}: {item['title']}", "licence": "CC0", "soft": False, "texture": maps[0].size[0]}
    print(f"{name:15s} {len(F):6d} faces {len(V):6d} verts  r {info['radius_m']:.2f} h {info['height_m']:.2f}  {path.stat().st_size / 1e6:.1f} MB  {item['title']}", flush=True)
    return info


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    a = ap.parse_args()
    part = assets() / "corals" / "parts"
    part.mkdir(parents=True, exist_ok=True)
    for name in a.names or PICKS:
        (part / f"{name}.json").write_text(json.dumps(convert(name)))


if __name__ == "__main__":
    main()
