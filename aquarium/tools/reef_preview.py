"""A still of reef.json without the GPU or Unreal, for composing: Cycles on the CPU, then the water laid over by distance.

    nice -n 19 taskset -c 0-2 ~/.venvs/sm-bpy/bin/python -m aquarium.tools.reef_preview [--view main|right|left|plan] [--width 960] [--samples 24]

Its own venv because bpy wants Python 3.11: uv venv --python 3.11 ~/.venvs/sm-bpy; uv pip install bpy==4.5.4 pyyaml
(--extra-index-url https://download.blender.org/pypi/). Writes <workspace>/renders/reef_<view>.png and prints the numbers
art-direction.md judges a still by. The colours are rough: it is for shape, cover, depth and light and dark.
"""
from __future__ import annotations

import argparse
import json
import math
import tempfile
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

from aquarium.tools.common import assets, renders, workspace

C = np.array([[0, 0, -1], [1, 0, 0], [0, 1, 0]], float)            # world to Unreal, as layout.py
B = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)            # world to Blender
VIEWS = {"main": (0.0, 0.0), "right": (4.2, 0.0), "left": (-4.2, 0.0)}
TISSUE = {"table": (.15, .095, .032), "staghorn": (.15, .095, .032), "bushy": (.14, .098, .034), "pocillopora": (.17, .085, .085),
          "massive": (.21, .15, .065), "finger": (.21, .15, .065), "brain": (.15, .10, .035), "plate": (.13, .075, .035),
          "encrusting": (.13, .075, .035), "fire": (.26, .17, .035), "goniopora": (.13, .12, .05), "leather": (.24, .19, .11),
          "softtree": (.42, .09, .12), "fan": (.20, .06, .09), "sponge": (.16, .10, .06), "recruit": (.16, .10, .05),
          "rubble": (.28, .22, .14), "clam": (.10, .14, .20), "anemone": (.25, .20, .10)}


def matrix(u: dict) -> Matrix:
    """The Unreal transform back to Blender's frame: this also proves the numbers Unreal will read."""
    r, p, y = (math.radians(u["rotator_deg"][k]) for k in ("roll", "pitch", "yaw"))
    sr, cr, sp, cp, sy, cy = math.sin(r), math.cos(r), math.sin(p), math.cos(p), math.sin(y), math.cos(y)
    Ru = np.array([[cp * cy, cp * sy, sp], [sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp],
                   [-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp]]).T
    M = np.eye(4)
    M[:3, :3] = B @ (C.T @ Ru @ C) @ B.T * u["scale"]
    M[:3, 3] = B @ (C.T @ np.array(u["location_cm"]) / 100)
    return Matrix(M.tolist())


class Nodes:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.t = self.mat.node_tree
        self.bsdf = self.t.nodes["Principled BSDF"]
        self.bsdf.inputs["Roughness"].default_value = 0.85
        self.bsdf.inputs["Specular IOR Level"].default_value = 0.06

    def new(self, kind, **inputs):
        n = self.t.nodes.new(kind)
        for k, v in inputs.items():
            i = n.inputs[int(k[1:])] if k[0] == "i" and k[1:].isdigit() else n.inputs[k]
            if isinstance(v, bpy.types.NodeSocket):
                self.t.links.new(v, i)
            else:
                i.default_value = v
        return n

    def mix(self, f, a, b, mode="MIX"):
        n = self.new("ShaderNodeMix")
        n.data_type, n.blend_type = "RGBA", mode
        for i, v in ((0, f), (6, a), (7, b)):
            if isinstance(v, bpy.types.NodeSocket):
                self.t.links.new(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v if i == 0 else (*v, 1)
        return n.outputs[2]

    def done(self, colour, bump=0.0, scale=400.0):
        self.t.links.new(colour, self.bsdf.inputs["Base Color"])
        if bump:
            at = self.new("ShaderNodeNewGeometry").outputs["Position"]
            tex = self.new("ShaderNodeTexNoise", Vector=at, Scale=scale, Detail=3.0)
            n = self.new("ShaderNodeBump", Strength=bump, Distance=0.004, Height=tex.outputs[0])
            self.t.links.new(n.outputs[0], self.bsdf.inputs["Normal"])
        return self.mat


def material(role: str, kind: str, colours: str | None, image) -> bpy.types.Material:
    m = Nodes(f"{role}_{kind}")
    at = m.new("ShaderNodeNewGeometry").outputs["Position"]
    if not colours:
        return m.done(m.mix(0, TISSUE.get(kind, (.15, .1, .04)), (0, 0, 0)))
    v = m.new("ShaderNodeVertexColor"); v.layer_name = colours
    r, g, b = m.new("ShaderNodeSeparateColor", i0=v.outputs[0]).outputs
    if role == "rock":
        speck = m.new("ShaderNodeTexNoise", Vector=at, Scale=55.0, Detail=5.0).outputs[0]
        c = m.mix(r, (.055, .042, .028), (.215, .163, .088))
        c = m.mix(g, c, (.193, .077, .069))
        c = m.mix(v.outputs[1], c, (.42, .34, .23))
        c = m.mix(0.75, c, m.mix(speck, (.15, .15, .15), (1.5, 1.5, 1.5)), "MULTIPLY")
    elif role == "sand":
        c = m.mix(r, (.36, .28, .20), (.565, .448, .327))
        c = m.mix(g, c, (.34, .27, .18))
    else:
        c = m.mix(g, TISSUE.get(kind, (.15, .1, .04)), (.45, .40, .28) if kind != "rubble" else (.30, .15, .13))
        if image:
            tex = m.t.nodes.new("ShaderNodeTexImage"); tex.image = image
            c = tex.outputs[0]
        info = m.new("ShaderNodeObjectInfo")
        c = m.mix(1.0, c, info.outputs["Color"], "MULTIPLY")
    dark = m.mix(b, (.12, .12, .12), (1, 1, 1))
    return m.done(m.mix(1.0, c, dark, "MULTIPLY"), 0.5 if role != "sand" else 0.25, 400 if role != "sand" else 900)


def build(scene: dict, view: str) -> None:
    root = bpy.context.scene.collection
    meshes = {}
    for o in scene["objects"]:
        depth, x = o["unreal"]["location_cm"][0] / 100, o["unreal"]["location_cm"][1] / 100
        if o["role"] in ("rubble", "recruit") and (depth > 9 or abs(x - VIEWS.get(view, (0,))[0]) > 1.8 + 0.6 * depth):
            continue
        if o["asset"] not in meshes:
            before = set(bpy.data.objects)
            bpy.ops.import_scene.gltf(filepath=str(assets() / o["asset"]))
            got = [ob for ob in set(bpy.data.objects) - before if ob.type == "MESH"]
            me = got[0].data
            img = next((n.image for s in me.materials if s and s.use_nodes for n in s.node_tree.nodes if n.type == "TEX_IMAGE"
                        and n.image and n.image.colorspace_settings.name == "sRGB"), None)
            me.materials.clear()
            me.materials.append(material(o["role"], o["kind"], me.color_attributes[0].name if len(me.color_attributes) else None, img))
            for ob in set(bpy.data.objects) - before:
                bpy.data.objects.remove(ob)
            meshes[o["asset"]] = me
        ob = bpy.data.objects.new(o["asset"], meshes[o["asset"]])
        ob.matrix_world = matrix(o["unreal"])
        ob.color = (*o["tint"], 1)
        root.objects.link(ob)


def surroundings(scene: dict, view: str, width: int, samples: int) -> None:
    s = bpy.context.scene
    d = scene["sun"]["to_sun"]
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.data.color, sun.data.angle = 3.6, scene["sun"]["colour"], math.radians(2)
    sun.rotation_euler = Vector((B @ np.array(d)).tolist()).to_track_quat("Z", "Y").to_euler()
    s.collection.objects.link(sun)
    s.world = bpy.data.worlds.new("water")
    s.world.use_nodes = True
    t = s.world.node_tree
    up = t.nodes.new("ShaderNodeSeparateXYZ")
    t.links.new(t.nodes.new("ShaderNodeTexCoord").outputs["Generated"], up.inputs[0])
    ramp = t.nodes.new("ShaderNodeMapRange")
    t.links.new(up.outputs[2], ramp.inputs[0])
    for i, v in ((1, -0.6), (2, 0.8), (3, 0.04), (4, 0.62)):
        ramp.inputs[i].default_value = v
    bg = t.nodes["Background"]
    bg.inputs[0].default_value = (*scene["ambient"], 1)
    t.links.new(ramp.outputs[0], bg.inputs[1])

    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    s.collection.objects.link(cam)
    s.camera = cam
    ex, ey, ez = scene["eye"]
    s.render.resolution_x, s.render.resolution_y = width, width * 9 // 16
    if view == "plan":
        cam.data.type, cam.data.ortho_scale = "ORTHO", 30
        cam.matrix_world = Matrix.Translation((0, 12, 2.9))
        s.render.resolution_y = width * 28 // 30
    else:
        cam.data.angle, cam.data.shift_y = 2 * math.atan(1.6 / ez), -ey / 3.2
        cam.data.clip_start = ez
        cam.matrix_world = Matrix.Translation((VIEWS[view][0] + ex, -ez, ey)) @ Matrix.Rotation(math.pi / 2, 4, "X")
    s.render.engine = "CYCLES"
    s.cycles.samples, s.cycles.use_denoising, s.cycles.max_bounces, s.cycles.diffuse_bounces = samples, True, 3, 2
    s.render.threads_mode, s.render.threads = "FIXED", 3
    s.view_settings.view_transform = "Raw"


def render(width: int) -> tuple[np.ndarray, np.ndarray]:
    """(linear colour, distance along the view axis), top row first."""
    s = bpy.context.scene
    s.view_layers[0].use_pass_z = True
    s.use_nodes = True
    t = s.node_tree
    tmp = Path(tempfile.mkdtemp())
    out = t.nodes.new("CompositorNodeOutputFile")
    out.base_path = str(tmp)
    out.format.file_format, out.format.color_depth = "OPEN_EXR", "32"
    out.file_slots.clear()
    for n, src in (("rgb", "Image"), ("z", "Depth")):
        out.file_slots.new(n)
        t.links.new(t.nodes["Render Layers"].outputs[src], out.inputs[n])
    bpy.ops.render.render()
    got = []
    for n in ("rgb", "z"):
        im = bpy.data.images.load(str(next(tmp.glob(f"{n}*.exr"))))
        im.colorspace_settings.name = "Non-Color"
        px = np.empty(im.size[0] * im.size[1] * 4, np.float32)
        im.pixels.foreach_get(px)
        got.append(px.reshape(im.size[1], im.size[0], 4)[::-1])
    return got[0][..., :3], got[1][..., 0]


def water(rgb, z, scene: dict) -> np.ndarray:
    """Haze from the glass on, white-balanced as a cameraman does; the surface is a bright ceiling broken by waves."""
    ex, ey, ez = scene["eye"]
    h, w = z.shape
    px = (np.arange(w) + .5) / w * 3.2 - 1.6
    py = 0.9 - (np.arange(h) + .5) / h * 1.8
    X, Y = np.meshgrid(px, py)
    ray = np.stack([X, Y - ey, np.full_like(X, -ez)], -1)
    length = np.linalg.norm(ray, axis=-1)
    w_ = scene["water"]
    ceil = np.where(ray[..., 1] > 0, (scene["surface_y"] - ey) / np.maximum(ray[..., 1], 1e-6), 1e9)
    k = np.where(z < 1e4, z / ez, 1e9)                                  # in pane distances along the ray
    top = ceil < k
    q = np.minimum(k, ceil)
    path = np.clip((q - 1) * length, 0, 200)[..., None]
    low, mid, high = (np.array(w_[n]) for n in ("veil_low", "veil_mid", "veil_top"))
    e = (ray[..., 1] / length)[..., None]
    veil = np.where(e < 0.12, low + (mid - low) * np.clip(e / 0.12, 0, 1), mid + (high - mid) * np.clip((e - 0.12) / 0.3, 0, 1))
    veil = veil * (1 + 0.12 * X[..., None] / 1.6)
    sx, sz = ray[..., 0] * ceil, ray[..., 2] * ceil
    wave = sum(np.sin(a * sx + b * sz + c) for a, b, c in ((1.9, 2.3, 0), (-1.2, 3.4, 1), (3.1, 1.1, 2), (5.3, 6.1, 4), (-6.7, 4.9, 5))) / 5
    ceiling = (np.array([0.05, 0.34, 0.55]) * (0.7 + 0.9 * np.clip(wave + 0.1, 0, 1)[..., None] ** 2 * 3))
    rgb = np.where(top[..., None], ceiling, rgb)
    a, c = np.array(w_["absorption"]), np.array(w_["extinction"])
    neutral = np.exp(a * w_["neutral_at_m"])
    return rgb * neutral * np.exp(-c * path) + veil * (1 - np.exp(-c * path))


def report(img, z) -> None:
    Y = img @ [0.2126, 0.7152, 0.0722]
    s = np.where(img <= 0.0031308, 12.92 * img, 1.055 * np.maximum(img, 1e-9) ** (1 / 2.4) - 0.055)
    warm = (s[..., 0] > 1.02 * s[..., 1]) & (s[..., 0] > 1.15 * s[..., 2])
    reef = z < 9
    print(f"Y 1% {np.quantile(Y, .01):.3f}  median {np.median(Y):.3f}  99% {np.quantile(Y, .99):.3f}  warm {warm.mean():.0%}  "
          f"solid within 14 m {(z < 17).mean():.0%}  near reef sd/mean {Y[reef].std() / Y[reef].mean():.2f} mean {Y[reef].mean():.3f}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--view", default="main", choices=[*VIEWS, "plan"])
    ap.add_argument("--width", type=int, default=960)
    ap.add_argument("--samples", type=int, default=24)
    ap.add_argument("--dry", action="store_true", help="without the water")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    scene = json.loads((workspace() / "scene" / "reef.json").read_text())
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build(scene, a.view)
    surroundings(scene, a.view, a.width, a.samples)
    rgb, z = render(a.width)
    if a.view != "plan" and not a.dry:
        rgb = water(rgb, z, scene)
        report(np.clip(rgb, 0, 1), z)
    img = np.clip(rgb, 0, 1)
    img = np.where(img <= 0.0031308, 12.92 * img, 1.055 * np.maximum(img, 1e-9) ** (1 / 2.4) - 0.055)
    out = Path(a.out) if a.out else renders() / f"reef_{a.view}.png"
    im = bpy.data.images.new("out", img.shape[1], img.shape[0])
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(np.concatenate([img[::-1], np.ones((*img.shape[:2], 1))], -1).astype(np.float32).ravel())
    im.filepath_raw, im.file_format = str(out), "PNG"
    im.save()
    print(out)


if __name__ == "__main__":
    main()
