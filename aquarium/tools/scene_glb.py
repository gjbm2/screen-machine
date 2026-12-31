"""Write one mesh as a .glb for Unreal's importer, and read one back to check it. For any scene; no Unreal and no graphics card.

    from aquarium.tools import scene_glb as G
    out = G.folder("kelp")                                           # <workspace>/assets/kelp/, made if missing: never in git
    G.glb(out / "SM_KelpFrond.glb", "SM_KelpFrond", points, faces, G.smooth(points, faces), [uv0, uv1], colours)
    m = G.read(out / "SM_KelpFrond.glb")                             # {"POSITION", "NORMAL", "TEXCOORD_0", ..., "COLOR_0" (0..255), "faces"}

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.scene_glb                 # the round trip, as a self-test
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.scene_glb moment cichlid --at 40      # the scene's own animals at second 40, for a still

And the rows that aq_scene.py imports from: write_spec(view, meshes, maps, ...) checks everything a scene names and writes <workspace>/assets/<view>/<view>.json;
pose(...) is one animal for a still. Both, with an example: aquarium/handover/platform/scene-script.md.

points n x 3 and normals n x 3 (metres, the mesh's own axes: docs/AQUARIUM.md says which way an animal faces), faces m x 3, uvs: a list of
n x 2 sets (TEXCOORD_0, 1, ...), colours n x 4 in 0..1 (stored as bytes). The file is written beside itself and moved into place whole.

Not here: materials, textures, bones, several meshes in one file, any turning or scaling of the mesh. bigtank_export.py has its own copy of glb() and smooth() and is not changed.
"""
from __future__ import annotations

import json
import re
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


def shells(P, F) -> list[tuple[int, float]]:
    """The closed shells of a mesh, each (faces, signed volume in cubic metres): + wound outward, - inside out. Points at one place are one
    (a UV seam is no edge); faces with two corners at one place are left out. A shell is closed when every edge is met once each way: a
    shell with a hole, or an edge shared by more than two faces, says nothing and is not listed. A sheet given both sides has no volume."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    P, F = np.asarray(P, float), np.asarray(F, np.int64).reshape(-1, 3)
    if not len(F):
        return []
    at, same = np.unique(np.round(P, 6), axis=0, return_inverse=True)
    G = same.ravel()[F]
    G = G[(G[:, 0] != G[:, 1]) & (G[:, 1] != G[:, 2]) & (G[:, 0] != G[:, 2])]
    if not len(G):
        return []
    n = len(at)
    a, b = G.ravel(), np.roll(G, -1, 1).ravel()                       # each face's edges, as it is wound
    _, part = connected_components(coo_matrix((np.ones(len(a)), (a, b)), shape=(n, n)), directed=False)
    face = part[G[:, 0]]
    e, back = a * n + b, b * n + a
    order = np.sort(e)
    wrong = np.isin(e, order[1:][order[1:] == order[:-1]]) | ~np.isin(back, order)      # an edge met twice the same way, or never the other way
    shell, k = np.unique(face, return_inverse=True)
    open_ = np.bincount(np.repeat(k, 3), wrong, len(shell)) > 0
    count = np.bincount(k, minlength=len(shell))
    mid = np.stack([np.bincount(k, at[G].mean(1)[:, d], len(shell)) for d in range(3)], 1) / count[:, None]
    p0, p1, p2 = (at[G[:, c]] - mid[k] for c in range(3))
    vol = np.bincount(k, np.einsum("ij,ij->i", p0, np.cross(p1, p2)), len(shell)) / 6
    return [(int(c), float(v)) for c, v, o in zip(count, vol, open_) if not o]


def check(path) -> dict:
    """What a builder wants to know before an import: sizes, that every number is a number, normals of length 1, faces wound to agree with them,
    and no closed shell wound inside out (`inside_out`: faces of closed shells whose winding, normals or not, faces inward)."""
    m = read(path)
    P, N, F = m["POSITION"].astype(float), m["NORMAL"].astype(float), m["faces"]
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    real = np.linalg.norm(fn, axis=1) > 1e-14
    size = float(np.ptp(P, 0).max()) if len(P) else 0.0
    closed = [(k, v) for k, v in shells(P, F) if abs(v) > 1e-6 * size ** 3]          # a sheet given both sides, or a shell with no inside, says nothing
    return {"name": m["name"], "points": len(P), "faces": len(F), "min": P.min(0).round(4).tolist(), "max": P.max(0).round(4).tolist(),
            "finite": bool(all(np.isfinite(m[k]).all() for k in m if k not in ("name", "faces", "COLOR_0"))),
            "normal_length": [round(float(x), 4) for x in (np.linalg.norm(N, axis=1).min(), np.linalg.norm(N, axis=1).max())],
            "winding_agrees": round(float(((fn * N[F].mean(1)).sum(1) > 0)[real].mean()), 4) if real.any() else None, "flat_faces": int((~real).sum()),
            "closed_shells": len(closed), "inside_out": sum(k for k, v in closed if v < 0),
            "uv_sets": sum(k.startswith("TEXCOORD_") for k in m), "painted": bool("COLOR_0" in m and (np.asarray(m["COLOR_0"]) != 255).any())}


# ---------------------------------------------------------------- what a scene's import reads

KINDS = ("color", "linear", "mask", "normal", "hdr")                   # aq_import.import_texture's
FLOATS = ("phase", "amp", "bend", "pect", "pamp")                      # each twice in an instance's numbers: now and the frame before


class Faults(ValueError):
    """Everything that is wrong with what a scene names, one line each."""


def scene_file(view: str) -> dict:
    p = Path(__file__).resolve().parents[1] / "scene" / f"{view}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


def named(view: str) -> str:
    """home-reef -> HomeReef: the scene's folder in Unreal."""
    return "".join(w.capitalize() for w in view.split("-"))


def _species(scene: dict) -> list:
    s = scene.get("species", [])
    return list(s.values()) if isinstance(s, dict) else s


def renamed(src, dst, name: str) -> None:
    """The same .glb with another name inside: the importer names a mesh by that."""
    b = Path(src).read_bytes()
    k = struct.unpack_from("<I", b, 12)[0]
    doc, rest = json.loads(b[20:20 + k]), b[20 + k:]
    doc["nodes"][0]["name"] = doc["meshes"][0]["name"] = name
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    new = struct.pack("<4sII", b"glTF", 2, 20 + len(js) + len(rest)) + struct.pack("<I4s", len(js), b"JSON") + js + rest
    if not Path(dst).is_file() or Path(dst).read_bytes() != new:       # the same bytes keep their stamp: nothing is imported again
        Path(dst).write_bytes(new)


def mesh_faults(name: str, path, uv_sets: int | None = None) -> tuple[list, dict]:
    """(what is wrong with a mesh file, what check() says of it)."""
    path = Path(path)
    if not path.is_file():
        return [f"{name}: no file {path}"], {}
    try:
        c = check(path)
    except (ValueError, KeyError, struct.error) as e:
        return [f"{name}: {path.name} cannot be read: {e}"], {}
    bad = []
    if c["name"] != name:
        bad.append(f"{name}: {path.name} calls itself {c['name']!r}, and the importer goes by that")
    if not c["finite"]:
        bad.append(f"{name}: a number in it is no number")
    if not c["faces"]:
        bad.append(f"{name}: it has no faces")
    if c["finite"] and not .98 < c["normal_length"][0] <= c["normal_length"][1] < 1.02:
        bad.append(f"{name}: its normals are {c['normal_length'][0]} to {c['normal_length'][1]} long, not 1")
    if c["winding_agrees"] is not None and c["winding_agrees"] < .95:
        bad.append(f"{name}: {100 * (1 - c['winding_agrees']):.0f} % of its faces are wound against its normals")
    if c.get("inside_out"):
        bad.append(f"{name}: {c['inside_out']} of its faces are closed shells wound inside out (against their outward side; its normals may agree with them)")
    if c["flat_faces"] > .2 * c["faces"]:                            # a few are a ball's two ends: the importer drops them
        bad.append(f"{name}: {c['flat_faces']} of its {c['faces']} faces have no size")
    if uv_sets is not None and c["uv_sets"] < uv_sets:
        bad.append(f"{name}: {c['uv_sets']} coordinate sets, its material reads {uv_sets}")
    return bad, c


def write_spec(view: str, meshes: dict | None = None, maps: dict | None = None, numbers: dict | None = None, poses: dict | None = None, *, name: str | None = None,
               waiting=(), add=(), scene: dict | None = None, at=None, strict: bool = True) -> Path | None:
    """Check what a scene names and write <workspace>/assets/<view>/<view>.json for aq_scene.py; or raise Faults with all that is wrong, and write nothing.

    meshes   {"SM_<Name>_X": dict(file="x.glb", material="Rock", nanite=False, uv_sets=2, looks={1: "Rock_Dark"}, lods=[("x1.glb", .3), ...])}: all may be left
             out. `looks`: the same shape in other skins, made here as SM_<Name>_X_v1 (what the plug-in looks for). `lods`: shares of the picture's height
    maps     {"T_<Name>_X": ("x.png", "color")}; the kinds are KINDS; a third word "clamp" for a map that must not repeat
    numbers  anything the materials want to read from here
    poses    {"first": [pose(...), ...]}
    waiting  species of the scene file, by name, whose mesh is not made yet
    add      rows ready made by another tool: dicts with "meshes" and "textures" (scene_fish.write's), and whatever else they carry
    at       the folder of the files; left out, folder(view)
    strict   False: print the faults, write nothing, return None"""
    from aquarium.tools.common import win
    from aquarium.tools.unreal_run import stamp
    name, at = name or named(view), Path(at) if at else folder(view)
    scene = scene_file(view) if scene is None else scene
    bad, notes, rows, tex = [], [], {}, {}

    def row(mesh, path, uv_sets=None, **more):
        wrong, c = mesh_faults(mesh, path, uv_sets)
        bad.extend(wrong)
        if not wrong:
            if c["winding_agrees"] is not None and c["winding_agrees"] < .99 or c["flat_faces"]:
                notes.append(f"{mesh}: {c['winding_agrees']} of its faces agree with their normals, {c['flat_faces']} have no size")
            rows[mesh] = {"folder": name, "file": win(path), "from": Path(path).name, "stamp": stamp(Path(path)), "uv_sets": uv_sets or c["uv_sets"], "painted": c["painted"], "triangles": c["faces"], **more}
        return not wrong

    for mesh, m in (meshes or {}).items():
        m = dict(m)
        file, looks, lods = at / m.pop("file", f"{mesh}.glb"), m.pop("looks", {}), m.pop("lods", [])
        if odd := set(m) - {"material", "nanite", "uv_sets", "wpo_cm"}:
            bad.append(f"{mesh}: write_spec does not know {sorted(odd)}")
        if not re.fullmatch(rf"SM_{name}\w+", mesh):
            bad.append(f"{mesh}: a mesh of this scene begins with SM_{name}")
        nanite, uv = bool(m.get("nanite", False)), m.get("uv_sets")
        if lods and nanite:
            bad.append(f"{mesh}: Nanite makes its own levels of detail; give one or the other")
        if not row(mesh, file, uv, nanite=nanite, material=m.get("material")):
            continue
        made = at / "made"
        levels = []
        for i, (f, share) in enumerate(lods, 1):
            if not (at / f).is_file():
                bad.append(f"{mesh}: no file {at / f}")
                continue
            made.mkdir(exist_ok=True)
            renamed(at / f, made / f"{mesh}_L{i}.glb", f"{mesh}_L{i}")
            if row(f"{mesh}_L{i}", made / f"{mesh}_L{i}.glb", uv, nanite=False, material=m.get("material")):
                levels.append({"mesh": f"{mesh}_L{i}", "screen": float(share)})
        rows[mesh]["lods"] = levels
        for v, material in looks.items():
            if int(v) not in range(1, 8):
                bad.append(f"{mesh}: a look is 1 to 7, not {v}")
                continue
            made.mkdir(exist_ok=True)
            renamed(file, made / f"{mesh}_v{v}.glb", f"{mesh}_v{v}")
            row(f"{mesh}_v{v}", made / f"{mesh}_v{v}.glb", uv, nanite=nanite, material=material, lods=levels)
    for t, (file, kind, *edge) in (maps or {}).items():
        if not re.fullmatch(rf"T_{name}\w+", t):
            bad.append(f"{t}: a map of this scene begins with T_{name}")
        if kind not in KINDS or edge not in ([], ["clamp"], ["wrap"]):
            bad.append(f"{t}: a map is one of {', '.join(KINDS)}, then nothing or \"clamp\"; not {(kind, *edge)}")
        elif not (at / file).is_file():
            bad.append(f"{t}: no file {at / file}")
        else:
            tex[t] = {"file": win(at / file), "from": file, "kind": kind, "stamp": stamp(at / file), "address": (edge or ["wrap"])[0]}
    more = {}
    for a in add:
        for m, r in a.get("meshes", {}).items():
            if r.get("folder") != name:
                bad.append(f"{m}: it goes to the folder {r.get('folder')!r}, not {name}")
            wrong, c = mesh_faults(m, _here(r["file"]), r.get("uv_sets"))
            bad += wrong
            rows[m] = {"uv_sets": c.get("uv_sets", 0), "painted": c.get("painted", False), "material": None, "lods": [], **r}
        for t, r in a.get("textures", {}).items():
            tex[t] = r
        more.update({k: v for k, v in a.items() if k not in ("meshes", "textures")})
    # the scene file's species, as the plug-in will load them
    for r in _species(scene):
        who, mesh, way = r.get("name", "?"), str(r.get("mesh", "")), f"/Game/Aquarium/{name}/"
        if not isinstance(r.get("wpo_cm"), (int, float)):
            bad.append(f"species {who}: no wpo_cm (how far its own movement takes a point, cm)")
        if not mesh.startswith(way):
            bad.append(f"species {who}: its mesh is {mesh!r}; the plug-in loads exactly that text, so it must be the full path, {way}SM_{name}_...")
        if who in waiting:
            notes.append(f"species {who} waits for its mesh {mesh.rsplit('/', 1)[-1]}")
        elif mesh.rsplit("/", 1)[-1] not in rows:
            near = [m for m in rows if m.startswith(mesh.rsplit("/", 1)[-1])]
            bad.append(f"species {who}: there is no mesh {mesh.rsplit('/', 1)[-1]}" + (f" (there are {', '.join(near)})" if near else ""))
        many = r.get("variants")
        many = len(many) if isinstance(many, list) else many
        if isinstance(many, int) and many > 1 and who not in waiting:
            mesh = mesh.rsplit("/", 1)[-1]
            if missing := [f"_v{v}" for v in range(1, many) if mesh in rows and f"{mesh}_v{v}" not in rows]:
                notes.append(f"species {who} has {many} variants; its mesh has no {', '.join(missing)}, so those are drawn as the first")
    for w in waiting:
        if w not in [r.get("name") for r in _species(scene)]:
            bad.append(f"waiting for {w!r}, which is no species of the scene file")
    for pose_, animals in (poses or {}).items():
        for a in animals:
            if not a["mesh"].startswith("/") and a["mesh"] not in rows:
                bad.append(f"pose {pose_}: no mesh {a['mesh']}")
    for n in notes:
        print("  note:", n)
    if bad:
        if strict:
            raise Faults(f"{view}: {len(bad)} wrong, nothing written\n  " + "\n  ".join(bad))
        print(*(f"  WRONG {b}" for b in bad), sep="\n")
        return None
    out = at / f"{view}.json"
    part = out.with_suffix(".part")
    part.write_text(json.dumps({"view": view, "name": name, "numbers": numbers or {}, "meshes": rows, "textures": tex, "poses": poses or {}, "waiting": list(waiting), **more}, indent=1, default=float))
    part.replace(out)
    print(f"{out}: {len(rows)} meshes, {len(tex)} maps, poses {', '.join(poses or {}) or 'none'}")
    return out


def _here(path: str) -> Path:
    """A path as Windows spells it, back in WSL's spelling."""
    if m := re.match(r"([A-Za-z]):[\\/](.*)", path):
        return Path("/mnt") / m[1].lower() / m[2].replace("\\", "/")
    return Path(path)


def pose(mesh: str, at, length: float, yaw=0.0, pitch=0.0, roll=0.0, phase=0.0, amp=0.0, bend=0.0, pect=0.0, pamp=0.0, k=(0.0, 0.0, 0.0), x=(), seed=.5, variant=0) -> dict:
    """One animal as the plug-in would place it (SMSchool.h's floats), standing still. `at`: world metres; angles in degrees, protocol.py's; length: the instance's scale."""
    now = {"phase": phase, "amp": amp, "bend": bend, "pect": pect, "pamp": pamp}
    floats = [float(now[n]) for n in FLOATS for _ in (0, 1)] + [float(seed), float(variant)] + [float(v) for v in k for _ in (0, 1)] + [float(v) for v in x for _ in (0, 1)]
    X, Y, Z = (float(v) * 100 for v in (-at[2], at[0], at[1]))
    return {"mesh": mesh, "row": [round(X, 3), round(Y, 3), round(Z, 3), float(pitch), float(yaw), float(roll), float(length), *(round(v, 5) for v in floats)]}


def eye(scene: dict) -> dict:
    """The scene file's eye as panes.panes() takes it: `eye_back`, `eye_drop`, `eye_strength` at the top or in `eye`, there also as `back` and `drop`."""
    own = scene.get("eye") if isinstance(scene.get("eye"), dict) else {}
    get = lambda *names: next((d[n] for n in names for d in (own, scene) if isinstance(d.get(n), (int, float))), None)      # noqa: E731
    return {"scale": get("scale") or 1.0, "eye_back": get("eye_back", "back"), "eye_drop": get("eye_drop", "drop"), "strength": get("eye_strength", "strength")}


def view_doc(view: str) -> dict:
    """What aq_scene.py reads of the repo: the scene file as it is now, and each TV's camera from its eye."""
    from aquarium.service import panes
    from aquarium.tools.unreal_run import camera
    scene = scene_file(view)
    p = panes.panes(**eye(scene))
    return {"scene": scene, "cameras": {s: camera(v) for s, v in zip(p, panes.as_views(p))}}


def refresh(view: str) -> list[str]:
    """Before a job: view.json from the scene file as it is now, and the stamps of any mesh or map that was made again since write_spec. What changed."""
    from aquarium.tools.unreal_run import stamp
    said, at = [], folder(view)
    new = json.dumps(view_doc(view))
    if not (at / "view.json").is_file() or (at / "view.json").read_text() != new:
        (at / "view.json").write_text(new)
        said.append("view.json")
    spec = at / f"{view}.json"
    if spec.is_file():
        d, old = json.loads(spec.read_text()), []
        if not {"view", "meshes", "textures"} <= set(d):            # a script with a record of its own there (the tank shell's): not ours to read
            return said
        for n, r in {**d["meshes"], **d["textures"]}.items():
            f = _here(r["file"])
            if f.is_file() and stamp(f) != r["stamp"]:
                if n in d["meshes"] and (wrong := mesh_faults(n, f, r.get("uv_sets"))[0]):
                    raise Faults("\n".join(wrong))
                r["stamp"] = stamp(f)
                old.append(n)
        if old:
            spec.write_text(json.dumps(d, indent=1))
            said += [f"{n} (made again)" for n in old]
    return said


def moment(view: str, seconds: float, seed: int = 1, night: float = 0.0, tick: float = 1 / 60) -> Path:
    """The scene's own animals at that second of its world (exhibits/<view>.yaml names it), as the plug-in would place them: moment.json, for level(..., "moment")."""
    from aquarium.service import config, panes
    from aquarium.service import protocol as P
    import importlib
    e = config.EXHIBITS.get(view)
    if e is None:
        raise SystemExit(f"no exhibit {view!r}: aquarium/exhibits/{view}.yaml names a scene's world; there are {sorted(config.EXHIBITS)}")
    load = lambda way: getattr(importlib.import_module(way.partition(":")[0]), way.partition(":")[2]) if isinstance(way, str) else way      # noqa: E731
    world = load(e.world)(folder(view), seed, panes.as_views(panes.panes(view)), night=night)
    for _ in range(round(seconds / tick)):
        world.step()
    raw = world.message(1, seconds, 1)
    raw = raw if isinstance(raw, (bytes, bytearray)) else b"".join(raw)
    h = P.unpack_header(bytes(raw[:P.HEADER_BYTES]))
    _, groups = P.unpack_state(h, bytes(raw[P.HEADER_BYTES:P.HEADER_BYTES + h.size]))
    cast = getattr(world, "cast", None) or load(e.cast)(seed)
    rows, who = {r["id"]: r for r in cast.control_list()}, {int(r["slot"]): r for r in cast.roster()}
    out = []
    for species, first, rec in groups:
        for i, r in enumerate(rec):
            slot = who.get(first + i)
            if slot is None or r["flags"] & P.HIDDEN:
                continue
            out.append(_drawn(rows[species]["mesh"], r, float(slot["scale"]), int(slot["seed"]) / 2 ** 32, int(slot["variant"])))
    path = folder(view) / "moment.json"
    path.write_text(json.dumps({"view": view, "second": seconds, "seed": seed, "animals": out}))
    print(f"{path}: {len(out)} animals at {seconds:g} s")
    return path


def _drawn(mesh: str, r, scale: float, seed: float, variant: int) -> dict:
    """A record of protocol.REC as an instance's row: SMSchool.cpp's own rules."""
    from aquarium.tools.unreal_run import rotator
    x, y, z, w = np.array(r["q"], float) / np.linalg.norm(np.array(r["q"], float))
    R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                  [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])
    now = [r["phase"] / 65536, r["amp"] / 255, r["bend"] / 127, r["pect"] / 65536, r["pamp"] / 255]
    own = list(np.array(r["x"], float) / 127) if "x" in r.dtype.names else []
    floats = [v for n in now for v in (n, n)] + [seed, variant] + [v for n in [*(np.array(r["k"], float) / 127), *own] for v in (n, n)]
    look = f"{mesh}_v{variant}" if variant else mesh                   # the plug-in falls back to the plain mesh when a look is not there; the level does too
    return {"mesh": look, "row": [*(round(float(v), 3) for v in r["p"]), *rotator(R), round(scale, 5), *(round(float(v), 5) for v in floats)]}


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
    assert c["closed_shells"] == 0 and c["inside_out"] == 0, c                  # open at both ends: it says nothing of in and out
    box = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 1)], float)
    cube = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])
    with tempfile.TemporaryDirectory() as tmp:
        for F2, inside in ((cube, 0), (cube[:, ::-1], 12)):                          # inside out, normals turned with it: they agree, and it is still caught
            path = Path(tmp) / "SM_Box.glb"
            glb(path, "SM_Box", box, F2, smooth(box, F2), [], np.ones((8, 4)), quiet=True)
            k = check(path)
            assert k["winding_agrees"] == 1 and k["closed_shells"] == 1 and k["inside_out"] == inside, k
            assert bool(mesh_faults("SM_Box", path)[0]) == bool(inside)
    print("round trip ok:", c)


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("do", nargs="?", default="test", choices=("test", "moment"))
    ap.add_argument("view", nargs="?")
    ap.add_argument("--at", type=float, default=30.0, help="the world's second")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--night", type=float, default=0.0)
    a = ap.parse_args()
    if a.do == "test":
        return _self_test()
    moment(a.view, a.at, a.seed, a.night)


if __name__ == "__main__":
    main()
