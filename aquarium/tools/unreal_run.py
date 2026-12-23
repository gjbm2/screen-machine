"""The Unreal project's working copy and the numbers its scene is built from.

  sync_project   copies aquarium/unreal (Config, Python, Shaders, Source, Plugins) into the Windows workspace
  prepare        writes <workspace>/unreal/scene.json: which meshes and textures to import, every instance in Unreal's
                 frame, the view, the render's name and size. aquarium/unreal/Python/aq_*.py read only that file.

The engine itself is driven by aquarium/tools/unreal_server.py (one running session) and aquarium/tools/bench.py.
"""
from __future__ import annotations

import contextlib
import fcntl
import io
import json
import math
import os
import shutil
import struct
import subprocess
import time
from pathlib import Path

import numpy as np
from PIL import Image

from aquarium.tools.common import AQ, assets, host_tool, renders, win, workspace

C = np.array([[0, 0, -1], [1, 0, 0], [0, 1, 0]], dtype=np.float64)     # world frame -> Unreal frame (docs/AQUARIUM.md)
GPU_LOCK = "/tmp/aquarium-gpu.lock"


def proj_dir() -> Path:
    return workspace() / "unreal" / "Aquarium"


def sync_project() -> Path:
    dst, src = proj_dir(), AQ / "unreal"
    for p in src.rglob("*"):
        if p.is_file() and "__pycache__" not in p.parts:
            q = dst / p.relative_to(src)
            if not q.exists() or q.read_bytes() != p.read_bytes():
                q.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(p, q)
    return dst


def engine(cmd_line: bool) -> Path:
    root = host_tool("unreal_engine")
    return root / "Engine" / "Binaries" / "Win64" / ("UnrealEditor-Cmd.exe" if cmd_line else "UnrealEditor.exe")


@contextlib.contextmanager
def gpu_lock():
    """The one-GPU-job-at-a-time lock every aquarium tool shares (the same file as `flock /tmp/aquarium-gpu.lock`)."""
    with open(GPU_LOCK, "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


# ---------------------------------------------------------------- a glTF's textures, by what they are for

def glb_parts(path: Path) -> tuple[dict, bytes]:
    b = path.read_bytes()
    n = struct.unpack_from("<I", b, 12)[0]
    return json.loads(b[20:20 + n]), b[20 + n + 8:]


def glb_textures(path: Path, out: Path) -> dict:
    """Write the first material's textures as <name>_base|normal|orm.png; returns {role: file name} and the base's mean."""
    js, data = glb_parts(path)
    mats = js.get("materials") or [{}]
    m = mats[0]
    pbr = m.get("pbrMetallicRoughness", {})
    refs = {"base": pbr.get("baseColorTexture"), "normal": m.get("normalTexture"), "orm": pbr.get("metallicRoughnessTexture")}
    found: dict = {}
    for role, ref in refs.items():
        if ref is None:
            continue
        img = js["images"][js["textures"][ref["index"]]["source"]]
        if "bufferView" in img:
            v = js["bufferViews"][img["bufferView"]]
            raw = data[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]]
        else:
            raw = (path.parent / img["uri"]).read_bytes()
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        f = out / f"{path.stem}_{role}.png"
        im.save(f)
        found[role] = f.name
        if role == "base":
            a = np.asarray(im.resize((64, 64)), np.float32) / 255
            found["mean"] = round(float((np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)).mean()), 4)
    return found


# ---------------------------------------------------------------- textures and meshes made here

def make_common(out: Path) -> None:
    """The tileable detail textures every reef material shares, the ambient light, and the marine snow's quads."""
    from scipy.ndimage import gaussian_filter
    from scipy.spatial import cKDTree
    rng = np.random.default_rng(5)
    n = 1024
    yy, xx = np.meshgrid((np.arange(n) + 0.5) / n, (np.arange(n) + 0.5) / n, indexing="ij")
    if not (out / "T_Polyps.png").exists():
        # corallites: a jittered hexagonal grid of small cups, 24 a side, each a raised ring round a dark pit
        g = 24
        ii, jj = np.meshgrid(np.arange(g), np.arange(g), indexing="ij")
        c = np.stack([(ii + 0.5) / g, (jj + 0.5 * (ii % 2) + 0.25) / g], -1).reshape(-1, 2) + rng.normal(0, 0.0075, (g * g, 2))
        size = np.tile(rng.uniform(0.75, 1.15, g * g), 9)
        tiles = np.concatenate([c + (dy, dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1)])
        d, i = cKDTree(tiles).query(np.stack([yy, xx], -1).reshape(-1, 2), k=1)
        r = (d * g / size[i]).reshape(n, n)
        ang = np.arctan2(yy - tiles[i, 0].reshape(n, n), xx - tiles[i, 1].reshape(n, n))
        septa = 0.5 + 0.5 * np.cos(ang * 12)
        ring = np.exp(-((r - 0.30) / 0.10) ** 2)
        pit = np.exp(-(r / 0.17) ** 2)
        h = 0.45 + 0.5 * ring * (0.75 + 0.25 * septa) - 0.45 * pit + 0.05 * gaussian_filter(rng.normal(size=(n, n)), 3, mode="wrap") * 6
        h = gaussian_filter(h, 1.2, mode="wrap")
        sy, sx = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * n / g / 2, (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * n / g / 2
        k = 0.5 / np.percentile(np.abs(sx), 99.5)
        rgba = np.stack([0.5 + np.clip(sx * k, -0.5, 0.5), 0.5 + np.clip(sy * k, -0.5, 0.5), np.clip(h, 0, 1), np.clip(pit, 0, 1)], -1)
        Image.fromarray((rgba * 255).round().astype("u1"), "RGBA").save(out / "T_Polyps.png")
    if not (out / "T_Rough.png").exists():
        # old reef rock: ridged fractal relief, bored full of holes; rg slope, b height, a hole
        f = np.fft.fftfreq(n) * n
        k = np.hypot(f[:, None], f[None, :])
        def band(lo, hi, power):
            z = np.fft.ifft2(np.fft.fft2(rng.normal(size=(n, n))) * np.where((k >= lo) & (k <= hi), np.maximum(k, 1) ** -power, 0)).real
            return z / z.std()
        h = 0.62 * band(3, 200, 1.7) - 0.55 * np.abs(band(5, 260, 1.5)) + 0.10 * band(60, 400, 0.6)
        at = rng.uniform(0, 1, (420, 2))
        tiles = np.concatenate([at + (dy, dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1)])
        d, i = cKDTree(tiles).query(np.stack([yy, xx], -1).reshape(-1, 2), k=1)
        hole = np.exp(-(d / np.tile(rng.uniform(0.003, 0.013, 420), 9)[i]) ** 4).reshape(n, n)
        h = gaussian_filter((h - h.min()) / np.ptp(h) - 0.35 * hole, 0.8, mode="wrap")
        lo, hi = np.percentile(h, (2, 99))
        sy, sx = np.roll(h, -1, 0) - np.roll(h, 1, 0), np.roll(h, -1, 1) - np.roll(h, 1, 1)
        s = 0.5 / np.percentile(np.abs(sx), 99.5)
        rgba = np.stack([0.5 + np.clip(sx * s, -0.5, 0.5), 0.5 + np.clip(sy * s, -0.5, 0.5), np.clip((h - lo) / (hi - lo), 0, 1), hole], -1)
        Image.fromarray((rgba * 255).round().astype("u1"), "RGBA").save(out / "T_Rough.png")
    if not (out / "T_Noise.png").exists():
        def fbm(lo, hi, seed, power=1.0, aspect=1.0):
            f = np.fft.fftfreq(n) * n
            k = np.hypot(f[:, None] * aspect, f[None, :])
            amp = np.where((k >= lo) & (k <= hi), np.maximum(k, 1) ** -power, 0)
            z = np.fft.ifft2(np.fft.fft2(np.random.default_rng(seed).normal(size=(n, n))) * amp).real
            rank = np.argsort(np.argsort(z.ravel())).reshape(n, n) / (n * n - 1)       # flat histogram: thresholds are shares
            return rank
        rgba = np.stack([fbm(3, 60, 1, 1.6), fbm(60, 400, 2, 0.4), fbm(2, 40, 3, 1.9), fbm(24, 300, 4, 0.9, 0.35)], -1)
        Image.fromarray((rgba * 255).round().astype("u1"), "RGBA").save(out / "T_Noise.png")
    Image.new("RGB", (8, 8), (255, 255, 255)).save(out / "T_White.png")
    Image.new("RGB", (8, 8), (128, 128, 255)).save(out / "T_Flat.png")
    if not (out / "SM_Snow.glb").exists():
        import trimesh
        m = 5000
        p = rng.uniform(-0.5, 0.5, (m, 3)) * (4.0, 5.0, 4.0)                          # glTF metres; x across, y up, z depth
        v = np.repeat(p, 4, 0)
        uv = np.tile([[0, 0], [1, 0], [1, 1], [0, 1]], (m, 1)).astype(float)
        q = np.arange(m)[:, None] * 4
        f = np.concatenate([q + (0, 1, 2), q + (0, 2, 3)])
        col = np.repeat(rng.integers(0, 256, (m, 4)), 4, 0).astype("u1")
        v = v + (uv[:, [0, 1, 1]] - 0.5) * (1e-4, 1e-4, 0)                            # not degenerate, or the importer drops them
        t = trimesh.Trimesh(v, f, process=False, visual=trimesh.visual.TextureVisuals(uv=uv))
        t.visual.vertex_attributes["color"] = col
        t.export(out / "SM_Snow.glb")
    if not (out / "SM_Sea.glb").exists():
        # the calm sea as a fan of quads, all about as long as wide (2.2 % of their distance), out to 80 m; the waves are the material's
        import trimesh
        r, a = 0.6 * 1.022 ** np.arange(226), np.linspace(-1.62, 1.62, 150)
        p = np.stack([np.outer(r, np.sin(a)), np.zeros((len(r), len(a))), -np.outer(r, np.cos(a))], -1).reshape(-1, 3)
        q = (np.arange(len(r) - 1)[:, None] * len(a) + np.arange(len(a) - 1)).reshape(-1, 1)
        f = np.concatenate([q + (0, 1, len(a)), q + (1, len(a) + 1, len(a))])
        t = trimesh.Trimesh(p, f, process=False, visual=trimesh.visual.TextureVisuals(uv=p[:, [0, 2]] / 160 + 0.5))
        t.export(out / "SM_Sea.glb")


def write_hdr(path: Path, img: np.ndarray) -> None:
    """Radiance RGBE, uncompressed."""
    m = img.max(-1)
    e = np.where(m > 1e-32, np.floor(np.log2(np.maximum(m, 1e-32))) + 1, 0)
    s = np.where(m > 1e-32, 256.0 / 2.0 ** e, 0)
    b = np.concatenate([np.clip(img * s[..., None], 0, 255), (e + 128)[..., None] * (m > 1e-32)[..., None]], -1).astype("u1")
    path.write_bytes(f"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y {img.shape[0]} +X {img.shape[1]}\n".encode() + b.tobytes())


def make_sky(path: Path, top, side, low) -> None:
    """The light arriving from all round under water: Snell's window overhead, blue at the sides, dim below."""
    h, w = 64, 128
    el = np.sin(np.pi * (0.5 - (np.arange(h) + 0.5) / h))[:, None, None]
    up = np.clip((el - 0.25) / 0.5, 0, 1) ** 1.2
    dn = np.clip(-el / 0.7, 0, 1)
    img = np.array(side) * (1 - up) * (1 - dn) + np.array(top) * up + np.array(low) * dn
    write_hdr(path, np.repeat(img, w, 1).astype(np.float32))


# ---------------------------------------------------------------- placements

def rotator(R: np.ndarray) -> list[float]:
    """Pitch, yaw, roll (degrees) of a rotation in Unreal's frame whose columns are its X, Y, Z axes."""
    fx, fz = R[:, 0], R[:, 2]
    pitch = math.degrees(math.atan2(fx[2], math.hypot(fx[0], fx[1])))
    yaw = math.degrees(math.atan2(fx[1], fx[0]))
    cy, sy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    cp, sp = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
    roll = math.degrees(math.atan2(float(np.dot(fz, [-sy, cy, 0.0])), float(np.dot(fz, [-sp * cy, -sp * sy, cp]))))
    return [round(pitch, 4), round(yaw, 4), round(roll, 4)]


def placed(M: np.ndarray, t) -> list[float]:
    """A world-frame linear part (rotation x uniform scale) and origin in metres -> [x y z cm, pitch yaw roll, scale]."""
    A = C @ np.asarray(M, float) @ C.T
    s = float(np.cbrt(abs(np.linalg.det(A))))
    return [round(float(v), 2) for v in C @ np.asarray(t, float) * 100.0] + rotator(A / s) + [round(s, 5)]


# ---------------------------------------------------------------- the scene file

# Which master material a kind of coral wears, and its numbers. Tissue multiplies the asset's own colour; Polyp is
# (corallites 1/m, relief, how dark the pits are, 0); Look is (share of the texture, light through the flesh, dead share, glow);
# Bend is (tip angle at full surge rad, lag rad, own ripple).
CORAL = {
    "table": ("M_Coral", (9.24, 0.55, 0.40, 0), (1, 0.10, 0.03, 0.010), None),
    "staghorn": ("M_Coral", (9.24, 0.60, 0.40, 0), (1, 0.12, 0.10, 0.012), None),
    "bushy": ("M_Coral", (9.24, 0.60, 0.40, 0), (1, 0.12, 0.06, 0.014), None),
    "pocillopora": ("M_Coral", (10.9, 0.45, 0.35, 0), (1, 0.16, 0.05, 0.012), None),
    "massive": ("M_Coral", (12.6, 0.35, 0.35, 0), (1, 0.10, 0.15, 0.010), None),
    "finger": ("M_Coral", (12.6, 0.35, 0.35, 0), (1, 0.12, 0.10, 0.010), None),
    "brain": ("M_Coral", (9, 0.35, 0.30, 0), (1, 0.18, 0.08, 0.018), None),
    "plate": ("M_Coral", (8.4, 0.40, 0.35, 0), (1, 0.12, 0.06, 0.010), None),
    "encrusting": ("M_Coral", (7.56, 0.45, 0.35, 0), (1, 0.12, 0.06, 0.014), None),
    "fire": ("M_Coral", (16.8, 0.12, 0.15, 0), (1, 0.18, 0.03, 0.012), None),
    "mushroom": ("M_Coral", (8, 0.20, 0.20, 0), (1, 0.15, 0.0, 0.015), None),
    "sponge": ("M_Coral", (10, 0.50, 0.55, 0), (1, 0.10, 0.0, 0.0), None),
    "clam": ("M_Coral", (12, 0.20, 0.20, 0), (1, 0.20, 0.0, 0.02), None),
    "goniopora": ("M_CoralSoft", (12, 0.15, 0.20, 0), (1, 0.35, 0.0, 0.020), (0.45, 1.05, 0.6)),
    "leather": ("M_CoralSoft", (14.3, 0.25, 0.25, 0), (1, 0.35, 0.0, 0.010), (0.24, 0.78, 0.35)),
    "softtree": ("M_CoralSoft", (16.8, 0.20, 0.15, 0), (1, 0.55, 0.0, 0.012), (0.28, 0.78, 0.4)),
    "anemone": ("M_CoralSoft", (40, 0.05, 0.05, 0), (1, 0.50, 0.0, 0.020), (0.55, 1.05, 0.8)),
    "fan": ("M_CoralThin", (19.3, 0.25, 0.25, 0), (1, 0.55, 0.0, 0.006), (0.15, 0.35, 0.2)),
    "featherstar": ("M_CoralThin", (40, 0.10, 0.10, 0), (1, 0.35, 0.0, 0.0), (0.22, 0.70, 0.5)),
    "rubble": ("M_Coral", (9.24, 0.50, 0.40, 0), (1, 0.0, 0.55, 0), None),
    "recruit": ("M_Coral", (10.9, 0.40, 0.35, 0), (1, 0.15, 0.0, 0.015), None),
}
# Living tissue, linear, for a piece that carries no texture of its own (art-direction.md section 4: corals are dark brown).
PLAIN = {"table": (0.15, 0.095, 0.032), "staghorn": (0.15, 0.095, 0.032), "bushy": (0.15, 0.10, 0.034), "pocillopora": (0.17, 0.085, 0.085),
         "massive": (0.21, 0.15, 0.065), "finger": (0.21, 0.15, 0.065), "brain": (0.15, 0.105, 0.045), "plate": (0.13, 0.075, 0.035),
         "encrusting": (0.13, 0.075, 0.035), "fire": (0.26, 0.17, 0.035), "goniopora": (0.13, 0.12, 0.05), "mushroom": (0.15, 0.09, 0.05),
         "leather": (0.24, 0.19, 0.11), "softtree": (0.42, 0.09, 0.12), "fan": (0.20, 0.06, 0.09), "sponge": (0.11, 0.07, 0.05),
         "clam": (0.10, 0.12, 0.14), "anemone": (0.20, 0.15, 0.08), "featherstar": (0.05, 0.035, 0.02), "rubble": (0.26, 0.20, 0.125),
         "recruit": (0.15, 0.095, 0.036)}
RED = (0.24, 0.085, 0.095)


def stamp(p: Path) -> str:
    st = p.stat()
    return f"{st.st_size}:{st.st_mtime_ns}"


def default_view() -> dict:
    """The first pane straight on (docs/AQUARIUM.md): 3.2 x 1.8 m of reef, 58 degrees across, the eye a little low."""
    return {"eye": [0.0, -0.3, 2.9], "ll": [-1.6, -0.9, 0.0], "lr": [1.6, -0.9, 0.0], "ul": [-1.6, 0.9, 0.0]}


def camera(view: dict) -> dict:
    """The off-axis window as a cine camera: position (cm), rotation, sensor and focal length (mm), shift in half screens."""
    e, ll, lr, ul = (C @ np.array(view[k], float) for k in ("eye", "ll", "lr", "ul"))
    y, z = lr - ll, ul - ll
    w, h = np.linalg.norm(y), np.linalg.norm(z)
    y, z = y / w, z / h
    x = np.cross(y, z)                              # algebraic; Unreal's axes are left-handed, so this is forward
    d = float((ll - e) @ x)
    l, r, b, t = (ll - e) @ y, (lr - e) @ y, (ll - e) @ z, (ul - e) @ z
    return {"loc": [float(v) * 100 for v in e], "rot": rotator(np.stack([x, y, z], 1)), "near": d * 100,
            "sensor": [36.0, 36.0 * h / w], "focal": 36.0 * d / w, "shift": [float((r + l) / w), float((t + b) / h)]}


def prepare(view: dict | None = None) -> dict:
    ws, a = workspace(), assets()
    out = ws / "unreal" / "made"
    out.mkdir(parents=True, exist_ok=True)
    make_common(out)
    amb = (0.55, 0.80, 1.0)
    make_sky(out / "T_Sky.hdr", [1.7 * v for v in amb], [0.42 * v for v in (0.35, 0.75, 1.0)], [0.10 * v for v in (0.5, 0.8, 0.9)])
    tex: dict = {}
    meshes: dict = {}

    def texture(name: str, file: Path, kind: str) -> str:
        tex[name] = {"file": win(file), "kind": kind, "stamp": stamp(file)}
        return name

    for n, kind in (("T_Polyps", "mask"), ("T_Rough", "mask"), ("T_Noise", "mask"), ("T_White", "linear"), ("T_Flat", "normal")):
        texture(n, out / f"{n}.png", kind)
    texture("T_Sky", out / "T_Sky.hdr", "hdr")
    texture("T_SandColor", a / "sand" / "coast_sand_01_diff_2k.jpg", "color")
    texture("T_SandNormal", a / "sand" / "coast_sand_01_nor_gl_2k.jpg", "normal")

    def mesh(name: str, folder: str, file: Path, material: dict, nanite: bool) -> None:
        meshes[name] = {"folder": folder, "file": win(file), "stamp": stamp(file), "nanite": nanite, "material": material}

    def own_textures(file: Path) -> dict:
        got = json.loads(cache.read_text()) if (cache := out / f"{file.stem}.json").exists() else {}
        if got.get("stamp") != stamp(file):
            got = {"stamp": stamp(file), **glb_textures(file, out)}
            cache.write_text(json.dumps(got))
        roles = {"base": ("BaseTex", "color"), "normal": ("NormalTex", "normal"), "orm": ("OrmTex", "linear")}
        return {roles[r][0]: texture(f"T_{file.stem}_{r}", out / got[r], roles[r][1]) for r in roles if r in got}

    mesh("SM_Snow", "Mesh", out / "SM_Snow.glb", {"parent": "M_Snow"}, False)
    mesh("SM_Sea", "Mesh", out / "SM_Sea.glb", {"parent": "M_Surface"}, False)
    groups: dict = {}
    reef = json.loads((ws / "scene" / "reef.json").read_text())
    for o in reef["objects"]:
        file = a / o["asset"]
        name, role, kind = file.stem, o["role"], o["kind"]
        if name not in meshes:
            if role in ("rock", "sand"):
                mesh(name, "Mesh", file, {"parent": "M_Rock" if role == "rock" else "M_Sand"}, True)
            else:
                parent, polyp, look, bend = CORAL.get(kind, CORAL["massive"])
                own = own_textures(file)
                v = {"Polyp": polyp, "Look": look, "Tissue": (*((1, 1, 1) if "BaseTex" in own else PLAIN[kind]), 1)}
                if kind == "rubble":
                    v["Tip"] = (*RED, 1)
                if bend:
                    v["Bend"] = bend
                mesh(name, "Coral", file, {"parent": parent, "vectors": v, "textures": own}, True)
        u, r = o["unreal"], o["unreal"]["rotator_deg"]
        groups.setdefault(name, []).append([*u["location_cm"], r["pitch"], r["yaw"], r["roll"], u["scale"], *o.get("tint", (1, 1, 1))])
    cast = json.loads((AQ / "scene" / "species.json").read_text())["species"]
    for s in cast:
        name = s["mesh"].rsplit("/", 1)[1]
        for v in range(len(s.get("variants", [1]))):
            n = name if v == 0 else f"{name}_v{v}"
            f = a / "fish" / name / f"{n}.glb"
            if not f.exists():
                f = a / "fish" / n / f"{n}.glb"
            if f.exists():
                w = s["wave"]
                wave = (*w["half_amp"], 1 / w["wavelengths_bl"]) if w["kind"] == "body" else (w["tip_half_amp"], w["tip_power"], w["waves_per_chord"], -1)
                mesh(n, "Fish", f, {"parent": "M_Fish", "vectors": {"Wave": wave}, "textures": own_textures(f)}, True)
    sc = {"textures": tex, "meshes": meshes, "groups": groups, "camera": camera(view or default_view()),
          "surface_y": reef["surface_y"], "sun": {"to_sun": reef["sun"]["unreal_to_sun"], "colour": reef["sun"]["colour"]}}
    p = ws / "unreal" / "scene.json"
    p.write_text(json.dumps(sc))
    print(f"scene.json: {len(meshes)} meshes, {len(tex)} textures, {sum(map(len, groups.values()))} instances")
    return sc


def record_fish(frames: int, start_s: float, seed: int = 3, view: dict | None = None, events: tuple[str, ...] = ()) -> None:
    """The world service's own animals for a still or a clip: runs its simulation and writes swim.json (who) and swim.bin
    (per frame the surge's 8 floats, then per animal x y z cm, quaternion, phase, amp, bend, pect, pamp, hidden)."""
    from aquarium.service import protocol as P
    from aquarium.service.world.sim import World
    ws = workspace()
    w = World(ws / "scene", seed, [view or default_view()])
    lead = round(start_s * 60)
    for i in range(lead):
        if events and i == max(lead - 60 * 12, 0):
            for e in events:
                w.event(e)
        w.step()
    roster = {int(r["slot"]): r for r in w.cast.roster()}
    who = [{"mesh": s["mesh"], "scale": float(r["scale"]), "variant": int(r["variant"]), "seed": (int(r["seed"]) % 4096) / 4096}
           for s in w.cast.species for r in (roster[k] for k in range(w.cast.first[s["id"]], w.cast.first[s["id"]] + s["count"]))]
    with open(ws / "unreal" / "swim.bin", "wb") as f:
        for i in range(frames):
            w.step()
            m = w.message(i, w.t)
            surge, groups = P.unpack_state(P.unpack_header(m[:32]), m[32:])
            rec = np.concatenate([g[2] for g in groups])
            row = np.zeros((len(rec), 13), "<f4")
            row[:, 0:3], row[:, 3:7] = rec["p"], rec["q"] / 32767
            for k, (n, div) in enumerate((("phase", 65536), ("amp", 255), ("bend", 127), ("pect", 65536), ("pamp", 255)), 7):
                row[:, k] = rec[n] / div
            row[:, 12] = rec["flags"] & P.HIDDEN
            np.array([*surge[:5], (surge[4] * w.t - surge[5]), *surge[6:]], "<f4").tofile(f)
            row.tofile(f)
    (ws / "unreal" / "swim.json").write_text(json.dumps({"frames": frames, "who": who}))
    print(f"recorded {len(who)} animals over {frames} frames: {w.report()['in_view']} in view")
