"""The portal window's edge: a painted steel plate and reveal, a dark seal and the rim of a thick acrylic pane, rendered once with
Cycles and relit every frame by ``stream_service/plugins/_lib/portal.py`` from the picture itself.

It is modelled at the television's true size and seen from the sofa.

* **light** (Cycles): how the metal and the seal answer to each patch of the sea outside (white, linear), and to a lamp in
  the room and the dim walls about it. The sea stands behind the glass as a wall of small lamps, brighter downwards than
  upwards as water is; those outermost reach on past the picture. They are mixed into a GRID of overlapping soft patches,
  so none shows an edge in the paint.
* **glass** (traced here, so without noise): where each pixel's ray ends up after the pane, and how much of it survives:
  the rubbed-down front edge is a small lens, and starts so gently that no line shows. The pane's side is behind the ledge,
  out of sight. The picture inside the rim is left alone.

    nice -n 19 taskset -c 0-2 ~/.venvs/sm-aquarium-bpy/bin/python -m aquarium.tools.make_portal --spp 128 --out /tmp/x
    flock /tmp/aquarium-gpu.lock ~/.venvs/sm-aquarium-bpy/bin/python -m aquarium.tools.make_portal --gpu --light-only
    ~/.venvs/sm-aquarium-bpy/bin/python -m aquarium.tools.make_portal --glass-only        # the rest: a minute of CPU

Writes <workspace>/assets/portal/portal.npz.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import struct
import tempfile
import time
from pathlib import Path

import numpy as np

W, H = 3840, 2160
MM = 1430.0 / W                         # a 65 inch screen
HW, HH = 715.0, 715.0 * H / W           # its half size, mm
EYE = 3000.0                            # the viewer, mm in front of the screen

DEPTH = 27.0                            # the reveal, from the screen's face to the pane
RADIUS = 54.0                           # its corners
# the section, from the room in: a plate facing the room (seen only in the corners), rolled over into a straight wall, and a
# cove where the wall meets the ledge that carries the seal
LIP, ROLL, COVE = 1.0, 5.0, 1.2         # how far the wall stands in from the screen's edge, and the two radii
FAIR, LEAN = 14.0, 27.0                 # the plate begins to turn towards the opening this far before the roll, and has turned this much (degrees) by then
BEZEL = 7.0                             # the television's own rim stands this proud and shades the plate beside it
SEAL, WANDER = 1.0, 0.2                 # the rubber, and how unevenly it was laid
EDGE, TILT, EASE = 2.6, 34.0, 2.6       # the pane's rounded front edge: how wide, how steep where it meets the seal (degrees), how gently it starts
NEAR = 90.0                             # how far behind the pane what is seen in its edge lies: its neighbours, not the far side of the reef
FROST = 0.7                             # how far up it (of 1) some light still comes straight through
SATIN = 0.72                            # what its rubbed-down end lets through, by the seal
DIES, LEFT = 0.45, 0.20                 # over this last part of it the light dies into the seal, down to this much
BLUR = 0.9                              # px: the edge is rubbed down, not ground to a line
PANE = 13.0
IOR = 1.49                              # acrylic
SEA = 420.0                             # the lit sea, behind the pane: near enough that a big fish or a shaft of sun shows where it passes
DOWN = 0.95                             # sea light mostly comes down: exp(DOWN x how steeply), so the sill is lit and the head in shade
REACH = 0.6                             # how far it goes on past the picture, in picture widths

FINE = (18, 6)                          # lamps rendered
GRID = (9, 4)                           # patches kept
STRIP = 112                             # px of border rendered
FORMAT = 2
SUB = 10                                # rays a pixel through the glass, each way


# -- the shape ---------------------------------------------------------------------------------------------------------

def outline(hw: float, hh: float, r: float, arc: int = 64, side: int = 96) -> np.ndarray:
    """A rounded rectangle, anticlockwise from the right side: (N, 2). The same number of points whatever its size."""
    pts = []
    for sx, sy, a0 in ((1, 1, 0.0), (-1, 1, 0.5), (-1, -1, 1.0), (1, -1, 1.5)):
        a = (a0 + np.linspace(0.0, 0.5, arc + 1)) * math.pi
        pts.append(np.stack([sx * (hw - r) + r * np.cos(a), sy * (hh - r) + r * np.sin(a)], -1))
    out = []
    for i in range(4):
        a, b = pts[i][-1], pts[(i + 1) % 4][0]
        out += [pts[i], a + (b - a) * np.linspace(0, 1, side + 2)[1:-1, None]]
    return np.concatenate(out)


def loft(rings: list) -> tuple:
    """Quads through outlines at heights: rings = [(outline, z)]."""
    n = len(rings[0][0])
    v = np.concatenate([np.column_stack([o, np.full(n, z)]) for o, z in rings])
    i = np.arange(n)
    j = (i + 1) % n
    f = np.concatenate([np.stack([k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i], -1) for k in range(len(rings) - 1)])
    return v, f


def ring(off) -> np.ndarray:
    """The outline this far outside the wall (mm; one number, or one a point)."""
    lo, hi = (outline(HW - LIP + o, HH - LIP + o, RADIUS + o) for o in (-10.0, 10.0))
    return lo + (hi - lo) * ((np.broadcast_to(off, len(lo)) + 10.0) / 20.0)[:, None]


def reveal() -> tuple:
    quarter = lambda n: np.linspace(0, math.pi / 2, n)
    lean = math.radians(LEAN)
    edge = ROLL * (1 - math.sin(lean))              # where the roll proper begins; the plate has sunk a little by then
    sunk = lambda x: -FAIR * math.tan(lean) / 3 * x ** 3
    section = [(60.0, 0.0), (30.0, 0.0)] + [(edge + FAIR * (1 - x), sunk(x)) for x in np.linspace(0, 1, 13)]
    section += [(ROLL * (1 - math.sin(a)), sunk(1) - ROLL * (math.cos(lean) - math.cos(a))) for a in np.linspace(lean, math.pi / 2, 15)[1:]]
    section += [(0.0, z) for z in np.linspace(section[-1][1] - 0.3, -DEPTH + COVE + 0.3, 8)]
    section += [(-COVE * (1 - math.cos(a)), -DEPTH + COVE - COVE * math.sin(a)) for a in quarter(13)]
    section += [(-COVE - SEAL + 0.05, -DEPTH - 0.02)]
    return loft([(ring(o), z) for o, z in section])


def seal() -> tuple:
    """A low bead on the ledge. Its inner edge is true; the outer one wanders a little up the cove."""
    o = ring(0.0)
    s = np.cumsum(np.linalg.norm(o - np.roll(o, 1, 0), axis=1))
    s = s / s[-1] * 2 * math.pi
    outer = -COVE + 0.6 + WANDER * (np.sin(7 * s + 1.0) + 0.6 * np.sin(17 * s + 2.0))
    inner = -COVE - SEAL
    return loft([(ring(outer + (inner - outer) * x), -DEPTH + 0.55 * math.sin(math.pi * x ** 1.2) + 0.02) for x in np.linspace(0, 1, 15)])


# -- Blender -----------------------------------------------------------------------------------------------------------

def build(bpy):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.world = bpy.data.worlds.new("dark")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0, 0, 0, 1)

    def add(name, v, f, mat):
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(p) for p in np.asarray(v, float) * 0.001], [], [tuple(int(i) for i in q) for q in f])
        me.update()
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        ob = bpy.data.objects.new(name, me)
        me.materials.append(mat)
        sc.collection.objects.link(ob)
        return ob

    def material(name):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        t = m.node_tree
        t.nodes.clear()
        return m, t, t.nodes.new("ShaderNodeOutputMaterial")

    def emission(name, strength=1.0, down=0.0):
        m, t, out = material(name)
        e = t.nodes.new("ShaderNodeEmission")
        e.inputs["Strength"].default_value = strength
        if down:                                    # brighter to what lies below it: "Incoming" points at what is lit
            way, y, by, ex = (t.nodes.new("ShaderNode" + n) for n in ("NewGeometry", "SeparateXYZ", "Math", "Math"))
            by.operation, ex.operation = "MULTIPLY", "EXPONENT"
            by.inputs[1].default_value = -down
            t.links.new(way.outputs["Incoming"], y.inputs[0])
            t.links.new(y.outputs["Y"], by.inputs[0])
            t.links.new(by.outputs[0], ex.inputs[0])
            t.links.new(ex.outputs[0], e.inputs["Strength"])
        t.links.new(e.outputs[0], out.inputs["Surface"])
        return m

    def paint(name, base, rough, bumps, uneven=0.0):
        m, t, out = material(name)
        b = t.nodes.new("ShaderNodeBsdfPrincipled")
        geo = t.nodes.new("ShaderNodeNewGeometry")
        b.inputs["Base Color"].default_value = (base, base, base, 1)
        b.inputs["Roughness"].default_value = rough
        if uneven:                                  # the coat is a little thicker here than there: the sheen swells and fades
            n, by = t.nodes.new("ShaderNodeTexNoise"), t.nodes.new("ShaderNodeMapRange")
            n.inputs["Scale"].default_value = 1000.0 / 190.0
            n.inputs["Detail"].default_value = 1.0
            t.links.new(geo.outputs["Position"], n.inputs["Vector"])
            for k, v in (("From Min", 0.3), ("From Max", 0.7), ("To Min", rough - uneven), ("To Max", rough + uneven)):
                by.inputs[k].default_value = v
            t.links.new(n.outputs[0], by.inputs["Value"])
            t.links.new(by.outputs[0], b.inputs["Roughness"])
        normal = None
        for size_mm, height_mm in bumps:            # sprayed paint is never flat: orange peel over a hand-faired plate
            n = t.nodes.new("ShaderNodeTexNoise")
            n.inputs["Scale"].default_value = 1000.0 / size_mm
            n.inputs["Detail"].default_value = 2.0
            t.links.new(geo.outputs["Position"], n.inputs["Vector"])
            u = t.nodes.new("ShaderNodeBump")
            u.inputs["Strength"].default_value = 1.0
            u.inputs["Distance"].default_value = height_mm * 0.001
            t.links.new(n.outputs[0], u.inputs["Height"])
            if normal is not None:
                t.links.new(normal, u.inputs["Normal"])
            normal = u.outputs["Normal"]
        if normal is not None:
            t.links.new(normal, b.inputs["Normal"])
        t.links.new(b.outputs[0], out.inputs["Surface"])
        return m

    add("reveal", *reveal(), paint("steel", 0.065, 0.58, [(150.0, 0.8), (3.2, 0.022)], uneven=0.10))
    add("seal", *seal(), paint("rubber", 0.06, 0.62, []))

    m, t, out = material("bezel")
    t.links.new(t.nodes.new("ShaderNodeBsdfDiffuse").outputs[0], out.inputs["Surface"])
    t.nodes["Diffuse BSDF"].inputs["Color"].default_value = (0.02, 0.02, 0.02, 1)
    x, y = HW + 0.6, HH + 0.6
    for i, q in enumerate(([(-x, y), (x, y)], [(x, y), (x, -y)], [(x, -y), (-x, -y)], [(-x, -y), (-x, y)])):
        add(f"bezel{i}", [(*q[0], -2), (*q[1], -2), (*q[1], BEZEL), (*q[0], BEZEL)], [(0, 1, 2, 3)], m).visible_camera = False

    z = -(DEPTH + PANE + SEA)
    lamp, vl = emission("lamp", down=DOWN), sc.view_layers[0]
    ex, ey = (np.linspace(-1, 1, n + 1) for n in FINE)
    ex, ey = ex * HW * (EYE - z) / EYE, ey * HH * (EYE - z) / EYE       # the picture as it lies on the plane of the sea
    ex[[0, -1]] *= 1 + 2 * REACH
    ey[[0, -1]] *= 1 + 2 * REACH * W / H
    for j in range(FINE[1]):
        for i in range(FINE[0]):
            ob = add(f"sea{j}_{i}", [(ex[i], ey[j], z), (ex[i + 1], ey[j], z), (ex[i + 1], ey[j + 1], z), (ex[i], ey[j + 1], z)],
                     [(0, 1, 2, 3)], lamp)
            ob.visible_camera = False
            ob.lightgroup = f"s{j}_{i}"
            vl.lightgroups.add(name=ob.lightgroup)
    # a shaded lamp up behind the sofa, and what the room about it gives back: its far wall, sides, ceiling and floor
    x, up, down, far = 3500, 1700, -1200, 5000
    for name, power, quad in (
            ("shade", 0.45, [(-1700, 1500, 2600), (900, 1500, 2600), (900, 700, 3400), (-1700, 700, 3400)]),
            ("wall", 0.07, [(-x, up, far), (x, up, far), (x, down, far), (-x, down, far)]),
            ("left", 0.06, [(-x, up, 60), (-x, up, far), (-x, down, far), (-x, down, 60)]),
            ("right", 0.06, [(x, up, 60), (x, up, far), (x, down, far), (x, down, 60)]),
            ("ceiling", 0.10, [(-x, up, 60), (x, up, 60), (x, up, far), (-x, up, far)]),
            ("floor", 0.12, [(-x, down, 60), (x, down, 60), (x, down, far), (-x, down, far)])):
        ob = add(name, quad, [(0, 1, 2, 3)], emission(name, power))
        ob.lightgroup = "room"
    vl.lightgroups.add(name="room")

    cam = bpy.data.cameras.new("eye")
    cam.sensor_fit, cam.sensor_width, cam.lens = "HORIZONTAL", 2 * HW, EYE
    cam.clip_start, cam.clip_end = 0.01, 100.0
    ob = bpy.data.objects.new("eye", cam)
    ob.location = (0, 0, EYE * 0.001)
    sc.collection.objects.link(ob)
    sc.camera = ob
    return sc


def strips() -> list:
    """x0, y0 (down from the top), x1, y1 of the pieces rendered; none is wide, so the lamps' films fit a small card."""
    s, half = STRIP, W // 2
    return [(0, 0, half, s), (half, 0, W, s), (0, H - s, half, H), (half, H - s, W, H), (0, s, s, H - s), (W - s, s, W, H - s)]


def render(bpy, sc, box, spp: int, gpu: bool, threads: int, file: Path) -> dict:
    r, c = sc.render, sc.cycles
    r.engine = "CYCLES"
    r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, 100
    r.use_border = r.use_crop_to_border = True
    r.border_min_x, r.border_max_x = (box[0] + 0.2) / W, (box[2] + 0.2) / W         # it rounds down
    r.border_min_y, r.border_max_y = (H - box[3] + 0.2) / H, (H - box[1] + 0.2) / H
    r.film_transparent = False
    r.threads_mode, r.threads = "FIXED", threads
    c.device = "GPU" if gpu else "CPU"
    if gpu:
        p = bpy.context.preferences.addons["cycles"].preferences
        p.compute_device_type = "CUDA"
        p.get_devices()
        for d in p.devices:
            d.use = d.type == "CUDA"
    c.samples, c.use_adaptive_sampling, c.use_denoising = spp, False, False
    c.sample_clamp_direct = c.sample_clamp_indirect = 0.0
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces = 6, 3, 4, 0
    c.blur_glossy = 0.0
    c.pixel_filter_type, c.filter_width = "BLACKMAN_HARRIS", 1.5
    f = r.image_settings
    if hasattr(f, "media_type"):
        f.media_type = "MULTI_LAYER_IMAGE"
    f.file_format, f.color_depth, f.exr_codec = "OPEN_EXR_MULTILAYER", "32", "NONE"
    if hasattr(f, "use_exr_interleave"):
        f.use_exr_interleave = True
    r.filepath, r.use_file_extension = str(file), False
    bpy.ops.render.render(write_still=True)
    return exr(file)


def exr(file: Path) -> dict:
    """An uncompressed single-part scanline EXR of floats, as Blender writes them: channel name -> (h, w) array."""
    b = file.read_bytes()
    magic, version = struct.unpack_from("<II", b, 0)
    if magic != 20000630 or version & 0x1A00:
        raise ValueError(f"{file}: not a single-part scanline EXR ({version:#x})")
    at, head = 8, {}

    def text(p):
        e = b.index(b"\0", p)
        return b[p:e].decode(), e + 1
    while b[at]:
        name, at = text(at)
        _, at = text(at)
        n = struct.unpack_from("<I", b, at)[0]
        head[name] = b[at + 4:at + 4 + n]
        at += 4 + n
    if head["compression"] != b"\0":
        raise ValueError(f"{file}: compressed")
    x0, y0, x1, y1 = struct.unpack("<4i", head["dataWindow"])
    w, h, chans, p, c = x1 - x0 + 1, y1 - y0 + 1, [], 0, head["channels"]
    while c[p]:
        e = c.index(b"\0", p)
        kind = struct.unpack_from("<i", c, e + 1)[0]
        if kind != 2:
            raise ValueError(f"{file}: {c[p:e]!r} is not float")
        chans.append(c[p:e].decode())
        p = e + 17
    offsets = np.frombuffer(b, "<u8", h, at + 1)
    out = np.empty((len(chans), h, w), np.float32)
    for o in offsets:
        y = struct.unpack_from("<i", b, int(o))[0] - y0
        out[:, y] = np.frombuffer(b, "<f4", w * len(chans), int(o) + 8).reshape(len(chans), w)
    return dict(zip(chans, out))


# -- the layers --------------------------------------------------------------------------------------------------------

def tents(n: int, m: int) -> np.ndarray:
    """(m, n): how much of each of n fine patches belongs to each of m overlapping soft ones. Columns sum to 1."""
    x = np.clip((np.arange(n) + 0.5) / n * m - 0.5, 0, m - 1)
    return np.clip(1 - np.abs(x[None] - np.arange(m)[:, None]), 0, 1)


def patches(got: dict) -> np.ndarray:
    """One strip of the light render -> (pixels, patches + 1): the soft patches from the top left, then the room."""
    def group(name):
        r = [v for k, v in got.items() if f"_{name}." in k and k.rsplit(".", 1)[1] in "RGB"]
        if len(r) != 3:
            raise ValueError(f"no light group {name} among {sorted(got)[:8]}")
        return sum(r) / 3
    fine = np.stack([[group(f"s{FINE[1] - 1 - j}_{i}") for i in range(FINE[0])] for j in range(FINE[1])])
    b = np.einsum("mj,ni,jihw->hwmn", tents(FINE[1], GRID[1]), tents(FINE[0], GRID[0]), fine)
    return np.concatenate([b.reshape(-1, GRID[0] * GRID[1]), group("room").reshape(-1, 1)], -1).astype(np.float32)


def within(p: np.ndarray) -> tuple:
    """Points on the pane's front, mm -> (how far inside the seal, the way out)."""
    hw, hh, r = (v - COVE - SEAL for v in (HW - LIP, HH - LIP, RADIUS))
    q = np.abs(p) - np.array([hw - r, hh - r])
    c = np.maximum(q, 0)
    corner = np.linalg.norm(c, axis=-1)
    inside = r - np.where((q > 0).all(-1), corner, q.max(-1))
    n = np.where((q > 0).all(-1)[..., None], c / np.maximum(corner, 1e-9)[..., None], np.eye(2)[q.argmax(-1)]) * np.sign(p)
    return inside, np.concatenate([n, np.zeros_like(inside)[..., None]], -1)


def through_pane(x: np.ndarray, y: np.ndarray) -> tuple:
    """Rays from the eye through the screen at (x, y) mm, traced through the pane. -> (how much comes through, where in the
    picture it was looking: mm, how much of it was bent at all), both relative to a pane without edges, which is the picture as it is."""
    def refract(d, n, eta):                         # n against d; eta = from / to. -> (direction, what is let through)
        cos = -(d * n).sum(-1)
        s2 = eta * eta * (1 - cos * cos)
        ct = np.sqrt(np.maximum(1 - s2, 0))
        rs, rp = (eta * cos - ct) / (eta * cos + ct), (cos - eta * ct) / (cos + eta * ct)
        return eta * d + (eta * cos - ct)[..., None] * n, np.where(s2 < 1, 1 - (rs * rs + rp * rp) / 2, 0)

    def out(p, g):                                  # from the pane's back to the sea
        o, t = refract(g, np.array([0, 0, 1.0]), IOR)
        far = p[..., :2] + g[..., :2] / -g[..., 2:] * PANE + o[..., :2] / np.maximum(-o[..., 2:], 0.05) * NEAR
        return t, far * EYE / (EYE + DEPTH + PANE + NEAR)

    d = np.stack([x, y, np.full_like(x, -EYE)], -1)
    d /= np.linalg.norm(d, axis=-1, keepdims=True)
    p = np.stack([x, y], -1) * (EYE + DEPTH) / EYE
    up = np.zeros_like(d)
    up[..., 2] = 1
    g, t0 = refract(d, up, 1 / IOR)
    t1, at0 = out(p, g)
    flat = t0 * t1

    inside, n = within(p)
    a = np.radians(TILT) * np.clip(1 - inside / EDGE, 0, 1) ** EASE
    g, t0 = refract(d, np.cos(a)[..., None] * up + np.sin(a)[..., None] * n, 1 / IOR)
    g = g / np.linalg.norm(g, axis=-1, keepdims=True)
    t1, at = out(p, g)
    out_ = np.clip(1 - inside / EDGE, 0, 1)
    dies = np.clip((out_ - 1 + DIES) / DIES, 0, 1)
    t = t0 * t1 * (1 - (1 - SATIN) * out_) * (1 - (1 - LEFT) * dies * dies * (3 - 2 * dies))
    bent = np.clip((1 - inside / EDGE) / FROST, 0, 1)
    return np.where(inside > 0, t / flat, 0), at - at0, bent * bent * (3 - 2 * bent)


def rays() -> np.ndarray:
    """(pixels, 5) for all strips: how much comes through bent, from how far off in the picture (px, right and down), how far
    those rays of the one pixel scatter (px), and how much comes straight through."""
    sub = (np.arange(SUB) + 0.5) / SUB * 4 - 2       # a soft footprint two sigma each way
    wide = np.exp(-0.5 * (sub[:, None] ** 2 + sub[None] ** 2))
    wide, sub = wide / wide.sum(), 0.5 + sub * BLUR
    y, x = np.concatenate([np.mgrid[y0:y1, x0:x1].reshape(2, -1) for x0, y0, x1, y1 in strips()], 1)
    inside = within(np.stack([(x + 0.5 - W / 2) * MM, (H / 2 - y - 0.5) * MM], -1) * (EYE + DEPTH) / EYE)[0]
    got = np.zeros((len(x), 5), np.float32)
    got[inside >= EDGE + 3 * MM, 4] = 1                             # beside the rim it is all of the picture or none
    rim = np.flatnonzero((inside > -3 * MM) & (inside < EDGE + 3 * MM))
    x, y = x[rim], y[rim]
    left, top = np.minimum(x, W - 1 - x), np.minimum(y, H - 1 - y)   # the four quarters are one another's mirror images
    one, of = np.unique(top * W + left, return_inverse=True)
    quarter = np.empty((len(one), 5), np.float32)
    for at in np.array_split(np.arange(len(one)), len(one) // 40000 + 1):
        px, py = (one[at] % W)[:, None, None] + sub[None, :, None], (one[at] // W)[:, None, None] + sub[None, None, :]
        px, py = np.broadcast_arrays(px, py)
        t, move, bent = through_pane((px - W / 2) * MM, (H / 2 - py) * MM)
        move = move / MM * np.array([1, -1])
        t = t * wide
        bent = np.where(np.abs(move).max(-1) < 0.5, 0, bent)
        own, t = (t * (1 - bent)).sum((1, 2)), t * bent
        n = np.maximum(t.sum((1, 2)), 1e-9)
        mean = (move * t[..., None]).sum((1, 2)) / n[:, None]
        var = (((move - mean[:, None, None]) ** 2).sum(-1) * t).sum((1, 2)) / n
        quarter[at] = np.column_stack([t.sum((1, 2)), mean, np.sqrt(var), own])
    got[rim] = quarter[of]
    got[rim, 1] *= np.where(x < W // 2, 1, -1)
    got[rim, 2] *= np.where(y < H // 2, 1, -1)
    return got


def pack(base: np.ndarray, glass: np.ndarray) -> dict:
    idx = np.concatenate([np.add.outer(np.arange(y0, y1) * W, np.arange(x0, x1)).ravel() for x0, y0, x1, y1 in strips()])
    keep = (glass[:, 4] < 0.998) | (base.max(1) > 1e-4)
    idx, base, glass = idx[keep], np.maximum(base[keep], 0), glass[keep]
    glass[glass[:, 0] < 1e-3, :4] = 0
    o = np.argsort(idx)
    scale = float(base.max()) / 65535.0
    in_ = np.zeros((H, W), bool)
    in_.flat[idx] = True
    print(f"{len(idx)} px touched, {100 * len(idx) / (W * H):.2f}% of the picture ({in_[H // 2, :W // 2].sum()} px at the sides, "
          f"{in_[:H // 2, W // 2].sum()} at top and bottom); under a white sea {base[:, :-1].sum(1).max():.3f} at most, to the room {base[:, -1].max():.4f}")
    return {"idx": idx[o].astype(np.uint32), "base": np.round(base[o] / scale).astype(np.uint16), "glass": glass[o],
            "meta": np.array(json.dumps({"format": FORMAT, "w": W, "h": H, "grid": GRID, "scale": scale}))}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--spp", type=int, default=1024)
    ap.add_argument("--gpu", action="store_true", help="hold /tmp/aquarium-gpu.lock around this")
    ap.add_argument("--threads", type=int, default=3)
    ap.add_argument("--light-only", action="store_true", help="render, and keep it as light.npy beside the layers: the part that needs the GPU")
    ap.add_argument("--glass-only", action="store_true", help="make the layers from the last --light-only")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    if a.out is None:
        from aquarium.tools.common import assets
        a.out = assets() / "portal"
    a.out.mkdir(parents=True, exist_ok=True)
    kept = a.out / "light.npy"
    if a.glass_only:
        light = np.load(kept)
    else:
        import bpy
        sc, t = build(bpy), time.monotonic()
        with tempfile.TemporaryDirectory() as tmp:
            light = np.concatenate([patches(render(bpy, sc, box, a.spp, a.gpu, a.threads, Path(tmp) / "strip.exr")) for box in strips()])
        print(f"light: {time.monotonic() - t:.0f} s at {a.spp} samples", flush=True)
        if a.light_only:
            np.save(kept, light)
            return
    part = a.out / ".portal.npz"
    with open(part, "wb") as f:
        np.savez(f, **pack(light, rays()))
    os.replace(part, a.out / "portal.npz")
    print(a.out / "portal.npz", f"{(a.out / 'portal.npz').stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
