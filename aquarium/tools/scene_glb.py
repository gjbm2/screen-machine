"""Write one mesh as a .glb for Unreal's importer, and read one back to check it. For any scene; no Unreal and no graphics card.

    from aquarium.tools import scene_glb as G
    out = G.folder("kelp")                                           # <workspace>/assets/kelp/, made if missing: never in git
    G.glb(out / "SM_KelpFrond.glb", "SM_KelpFrond", points, faces, G.smooth(points, faces), [uv0, uv1], colours)
    m = G.read(out / "SM_KelpFrond.glb")                             # {"POSITION", "NORMAL", "TEXCOORD_0", ..., "COLOR_0" (0..255), "faces"}

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.scene_glb                 # the round trip, as a self-test

points n x 3 and normals n x 3 (metres, the mesh's own axes: docs/AQUARIUM.md says which way an animal faces), faces m x 3, uvs: a list of
n x 2 sets (TEXCOORD_0, 1, ...), colours n x 4 in 0..1 (stored as bytes). The file is written beside itself and moved into place whole.

Not here: materials, textures, bones, several meshes in one file, any turning or scaling of the mesh; the scene file that tells the
importer what to bring (the scene's own exporter writes that). bigtank_export.py has its own copy of glb() and smooth() and is not changed.
"""
from __future__ import annotations

import json
import struct
from pathlib import Path

import numpy as np

_TYPES = {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}
_WIDE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def folder(scene: str) -> Path:
    """Where a scene's exported meshes and textures go: the workspace, beside every other scene's."""
    from aquarium.tools.common import assets
    p = assets() / scene
    p.mkdir(parents=True, exist_ok=True)
    return p


def glb(path, name, points, faces, normals, uvs, colours, quiet=False):
    """One mesh, no material: positions, normals, any number of UV sets, 8-bit vertex colours."""
    path = Path(path)
    blob, views, acc = bytearray(), [], []

    def add(a, ctype, kind, target, **extra):
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": a.nbytes, "target": target})
        blob.extend(a.tobytes())
        acc.append({"bufferView": len(views) - 1, "componentType": ctype, "count": len(a), "type": kind, **extra})
        return len(acc) - 1

    p = np.asarray(points, "<f4")
    if not (len(p) == len(normals) == len(colours) and all(len(uv) == len(p) for uv in uvs)):
        raise ValueError(f"{name}: {len(p)} points but {len(normals)} normals, {len(colours)} colours, UV sets of {[len(uv) for uv in uvs]}")
    if not np.isfinite(p).all() or (len(faces) and int(np.max(faces)) >= len(p)):
        raise ValueError(f"{name}: a point is not a number, or a face names a point that is not there")
    at = {"POSITION": add(p, 5126, "VEC3", 34962, min=p.min(0).tolist(), max=p.max(0).tolist()), "NORMAL": add(np.asarray(normals, "<f4"), 5126, "VEC3", 34962)}
    for i, uv in enumerate(uvs):
        at[f"TEXCOORD_{i}"] = add(np.asarray(uv, "<f4"), 5126, "VEC2", 34962)
    at["COLOR_0"] = add(np.rint(np.clip(colours, 0, 1) * 255).astype("u1"), 5121, "VEC4", 34962, normalized=True)
    index = add(np.asarray(faces, "<u4").reshape(-1), 5125, "SCALAR", 34963)
    doc = {"asset": {"version": "2.0", "generator": "screen-machine aquarium"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": name}],
           "meshes": [{"name": name, "primitives": [{"attributes": at, "indices": index}]}], "accessors": acc, "bufferViews": views,
           "buffers": [{"byteLength": len(blob)}]}
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    part = path.with_suffix(".part")
    part.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(js) + len(blob)) + struct.pack("<I4s", len(js), b"JSON") + js
                     + struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))
    part.replace(path)
    if not quiet:
        print(f"{path.name}: {len(p)} points, {len(faces)} faces, {path.stat().st_size / 1e6:.1f} MB", flush=True)


def smooth(P, F):
    """Normals shared by points at one place (a seam in the UVs does not show as a crease)."""
    P, F = np.asarray(P, float), np.asarray(F)
    _, same = np.unique(np.round(P, 6), axis=0, return_inverse=True)
    same = same.ravel()
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    n = np.zeros((same.max() + 1, 3))
    for i in range(3):
        np.add.at(n, same[F[:, i]], fn)
    n[np.linalg.norm(n, axis=1) < 1e-14] = (0, 1, 0)                   # a point with no face of any size round it: any direction but none
    n = n[same]
    return n / np.linalg.norm(n, axis=1, keepdims=True)


def read(path) -> dict:
    """A .glb's first mesh as arrays, by attribute name; "faces" m x 3; "name". Reads what glb() writes (one buffer, plain accessors)."""
    b = Path(path).read_bytes()
    magic, version, size = struct.unpack_from("<4sII", b, 0)
    k = struct.unpack_from("<I", b, 12)[0]
    if magic != b"glTF" or version != 2 or size != len(b) or b[16:20] != b"JSON":
        raise ValueError(f"{path}: not a whole .glb")
    doc, data = json.loads(b[20:20 + k]), b[28 + k:]
    mesh = doc["meshes"][0]
    prim, out = mesh["primitives"][0], {"name": mesh.get("name")}
    for name, i in {**prim["attributes"], "faces": prim["indices"]}.items():
        a = doc["accessors"][i]
        v, wide = doc["bufferViews"][a["bufferView"]], _WIDE[a["type"]]
        out[name] = np.frombuffer(data, _TYPES[a["componentType"]], a["count"] * wide, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, wide)
    out["faces"] = out["faces"].reshape(-1, 3)
    return out


def check(path) -> dict:
    """What a builder wants to know before an import: sizes, that every number is a number, normals of length 1, faces wound to agree with them."""
    m = read(path)
    P, N, F = m["POSITION"].astype(float), m["NORMAL"].astype(float), m["faces"]
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    real = np.linalg.norm(fn, axis=1) > 1e-14
    return {"name": m["name"], "points": len(P), "faces": len(F), "min": P.min(0).round(4).tolist(), "max": P.max(0).round(4).tolist(),
            "finite": bool(all(np.isfinite(m[k]).all() for k in m if k not in ("name", "faces", "COLOR_0"))),
            "normal_length": [round(float(x), 4) for x in (np.linalg.norm(N, axis=1).min(), np.linalg.norm(N, axis=1).max())],
            "winding_agrees": round(float(((fn * N[F].mean(1)).sum(1) > 0)[real].mean()), 4) if real.any() else None, "flat_faces": int((~real).sum()),
            "uv_sets": sum(k.startswith("TEXCOORD_") for k in m)}


def _self_test() -> None:
    import tempfile
    rng = np.random.default_rng(1)
    v, u = np.meshgrid(np.linspace(.05, np.pi - .05, 9), np.linspace(0, 2 * np.pi, 16, endpoint=False), indexing="ij")
    P = np.stack([np.cos(u) * np.sin(v), np.cos(v), np.sin(u) * np.sin(v)], -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(8), np.arange(16), indexing="ij")
    a, b, c, d = i * 16 + j, i * 16 + (j + 1) % 16, (i + 1) * 16 + j, (i + 1) * 16 + (j + 1) % 16
    F = np.concatenate([np.stack([a, b, d], -1), np.stack([a, d, c], -1)]).reshape(-1, 3)
    uv0, uv1, col = rng.uniform(0, 1, (len(P), 2)), rng.uniform(-3, 3, (len(P), 2)), rng.uniform(0, 1, (len(P), 4))
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "SM_Test.glb"
        glb(path, "SM_Test", P, F, smooth(P, F), [uv0, uv1], col)
        m, c = read(path), check(path)
    assert m["name"] == "SM_Test" and np.array_equal(m["faces"], F)
    assert np.allclose(m["POSITION"], P, atol=1e-6) and np.allclose(m["NORMAL"], smooth(P, F), atol=1e-6)
    assert np.allclose(m["TEXCOORD_0"], uv0, atol=1e-6) and np.allclose(m["TEXCOORD_1"], uv1, atol=1e-6)
    assert np.array_equal(m["COLOR_0"], np.rint(col * 255).astype("u1"))
    assert c["finite"] and c["uv_sets"] == 2 and abs(c["winding_agrees"] - 1) < 1e-9 and c["flat_faces"] == 0, c
    print("round trip ok:", c)


if __name__ == "__main__":
    _self_test()
