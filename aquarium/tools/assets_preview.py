"""Render finished assets with Blender's Cycles on the CPU, to judge them by eye. Runs in the bpy venv, not the aquarium one:

    ~/.venvs/sm-aquarium-bpy/bin/python aquarium/tools/assets_preview.py OUT.png FILE.glb[@view] ... [--size 700] [--cols 3]

view: side, front, top, quarter, eye, below, or yaw,pitch,zoom in degrees.
"""
from __future__ import annotations

import argparse
import math
import tempfile
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from PIL import Image

VIEWS = {"side": (0, 0, 1.0), "right": (180, 0, 1.0), "front": (-78, 4, 1.0), "quarter": (-38, 12, 1.0), "top": (0, 78, 1.0),
         "below": (0, -60, 1.0), "coral": (30, 18, 1.45), "eye": (-14, 5, 3.4)}


def scene(size: int, height: int, samples: int, sky=(0.035, 0.16, 0.30)) -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device, s.cycles.samples, s.cycles.use_denoising = "CPU", samples, True
    s.cycles.max_bounces = 4
    s.render.threads_mode, s.render.threads = "FIXED", 3
    s.render.resolution_x, s.render.resolution_y = size, height
    s.view_settings.view_transform = "Standard"
    s.world = bpy.data.worlds.new("w")
    s.world.use_nodes = True
    s.world.node_tree.nodes["Background"].inputs[0].default_value = (*[c * 1.0 for c in sky], 1)
    s.world.node_tree.nodes["Background"].inputs[1].default_value = 1.6
    for name, energy, colour, angle, rot in (("sun", 4.2, (1, .97, .93), 8, (32, 0, -35)), ("fill", .7, (.6, .82, 1), 60, (70, 0, 150))):
        light = bpy.data.objects.new(name, bpy.data.lights.new(name, "SUN"))
        light.data.energy, light.data.color, light.data.angle = energy, colour, math.radians(angle)
        light.rotation_euler = [math.radians(a) for a in rot]
        s.collection.objects.link(light)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 85
    s.collection.objects.link(cam)
    s.camera = cam


def ignore_masks(objects) -> None:
    """glTF viewers multiply the vertex colours into the base colour; ours are masks, so wire the texture straight in."""
    for m in {slot.material for o in objects for slot in o.material_slots}:
        tree = m.node_tree
        bsdf = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
        for n in tree.nodes:
            if n.type == "TEX_IMAGE" and n.image and n.image.colorspace_settings.name == "sRGB":
                tree.links.new(n.outputs["Color"], bsdf.inputs["Base Color"])


def shoot(path: str, view: str, out: Path) -> None:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    ignore_masks(new)
    pts = np.array([o.matrix_world @ Vector(c) for o in new if o.type == "MESH" for c in o.bound_box])
    centre, radius = (pts.min(0) + pts.max(0)) / 2, np.linalg.norm(pts.max(0) - pts.min(0)) / 2
    yaw, pitch, zoom = VIEWS[view] if view in VIEWS else (float(x) for x in view.split(","))
    if view == "eye":                                       # Blender's frame: glTF -Z is +Y, up is +Z
        centre = np.array([0, pts[:, 1].max() - 0.13, 0.03])
    # yaw 0 looks along +X at the left side, so the nose is on the left
    y, p = math.radians(yaw), math.radians(pitch)
    away = Vector((-math.cos(y) * math.cos(p), -math.sin(y) * math.cos(p), math.sin(p)))
    cam = bpy.context.scene.camera
    cam.location = Vector(centre) + away * radius * 4.6 / zoom
    cam.rotation_euler = (-away).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    for o in new:
        bpy.data.objects.remove(o)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("shots", nargs="+")
    ap.add_argument("--size", type=int, default=620)
    ap.add_argument("--cols", type=int, default=3)
    ap.add_argument("--samples", type=int, default=24)
    ap.add_argument("--height", type=int, default=0)
    a = ap.parse_args()
    scene(a.size, a.height or a.size, a.samples)
    tiles = []
    with tempfile.TemporaryDirectory() as d:
        for k, shot in enumerate(a.shots):
            path, _, view = shot.partition("@")
            shoot(path, view or "side", Path(d) / f"{k}.png")
            tiles.append(Image.open(Path(d) / f"{k}.png").convert("RGB"))
    w, h = tiles[0].size
    sheet = Image.new("RGB", (w * min(a.cols, len(tiles)), h * -(-len(tiles) // a.cols)))
    for k, im in enumerate(tiles):
        sheet.paste(im, ((k % a.cols) * w, (k // a.cols) * h))
    sheet.save(a.out)


if __name__ == "__main__":
    main()
