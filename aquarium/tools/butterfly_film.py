"""The butterflyfish as the world moves them, drawn on the processor: their own mesh and skin, bent and beating as fish_move.hlsl does it, among the
corals' own meshes, through one real window. For judging movement, not light.

    python -m aquarium.tools.butterfly_film record trace.npz --secs 600 --alone          # the world once, 30 pictures a second kept
    python -m aquarium.tools.butterfly_film draw trace.npz out.mp4 --glb FISH.glb --at 120 --secs 12 [--on 4 | --middle x y z] [--wide 1.6] [--sheet out.png]
"""
from __future__ import annotations

import argparse
import json
import math
import struct
import subprocess
from io import BytesIO
from pathlib import Path

import numpy as np
from numba import njit
from PIL import Image

from aquarium.service import config, protocol as P, views
from aquarium.tools import coral_mouths, world_view as V

NAME, SCREENS = "butterflyfish", ("devtest-l", "devtest-r")


def record(o) -> None:
    from aquarium.service.world.sim import World
    w = World(config.built_scene(), o.seed, [views.windows()[s] for s in SCREENS], night=o.night)
    f, a = w.butterflies, w.animals
    if o.alone:
        a.active[np.setdiff1d(np.arange(w.cast.n), f.i)] = False
        w.programme.next = dict.fromkeys(w.programme.next, 1e9)
    keep, doing, modes, first = [], [], [], int(f.i[0])
    for n in range(int(o.secs * 60)):
        for name, at in o.events:
            if n == int(at * 60):
                w.event(name)
        w.step()
        if n % 2 == 0:
            s = V.unpack(w.message(n, w.t), w.cast.length)
            m = P.unpack_state(P.unpack_header(w.message(n, w.t)[:32]), w.message(n, w.t)[32:])[1]
            k = np.concatenate([g[2] for g in m])[f.i]["k"] / 127.0
            keep.append(np.concatenate([s["pos"][f.i], s["axes"][f.i].reshape(-1, 9), np.stack([s["phase"], s["amp"], s["pect"], s["pamp"]], 1)[f.i], k[:, :3]], 1))
            doing.append(f.doing[f.i].copy()); modes.append(w.brain.mode[f.i].copy())
    np.savez_compressed(o.trace, rows=np.array(keep, np.float32), doing=np.array(doing), mode=np.array(modes), L=a.L[f.i], first=first,
                        met=np.array(f.met, dtype=object).astype(str), middle=f.middle)
    print("met", f.met)


# ------------------------------------------------------------------ the fish
def load(path: Path):
    raw = Path(path).read_bytes()
    n = struct.unpack("<I", raw[12:16])[0]
    doc, rest = json.loads(raw[20:20 + n]), raw[28 + n:]

    def read(i):
        a = doc["accessors"][i]
        v = doc["bufferViews"][a["bufferView"]]
        kind, wide = {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}[a["componentType"]], {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        x = np.frombuffer(rest, kind, a["count"] * wide, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, wide)
        return x / {"u1": 255.0, "<u2": 65535.0}.get(kind, 1.0) if a.get("normalized") else x
    p = doc["meshes"][0]["primitives"][0]
    q = p["attributes"]
    m = doc["materials"][p["material"]]["pbrMetallicRoughness"]["baseColorTexture"]["index"]
    v = doc["bufferViews"][doc["images"][doc["textures"][m]["source"]]["bufferView"]]
    skin = Image.open(BytesIO(rest[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]])).convert("RGB")
    pos, nrm = read(q["POSITION"]).astype(float), read(q["NORMAL"]).astype(float)
    to = lambda x: np.stack([-x[:, 2], x[:, 0], x[:, 1]], -1)                      # noqa: E731    forward, right, up
    return to(pos), to(nrm), read(q["TEXCOORD_0"]).astype(float), read(q["COLOR_0"])[:, 0].astype(float), read(p["indices"]).reshape(-1, 3).astype(np.int64), skin


def swim(lp, nrm, red, phase, amp, pect, pamp, K):
    """fish_move.hlsl for one body, lengths instead of centimetres. (where, normals)."""
    s = np.clip(0.5 - lp[:, 0], 0, 1)
    bend = K * 7.0

    def bent(x):
        u = np.clip((np.asarray(x)[..., None] - [0.30, 0.55, 0.80]) * 4, -1, 1)
        return (0.25 * (0.5 * u + 0.5 + np.sin(np.pi * u) / (2 * np.pi))) @ bend
    a0 = np.clip(bend @ [0.0183, -0.0552, -0.0107], -0.22, 0.22) - bent(0.38)
    c = np.stack([0 * s, 0 * s + bend @ [-0.0071, -0.0046, -0.0005]], 1)
    ds = (s - 0.38) / 4
    for i in range(4):
        A = bent(0.38 + ds * (i + 0.5)) + a0
        c += ds[:, None] * np.stack([np.cos(A), np.sin(A)], 1)
    A, th = bent(s) + a0, 2 * np.pi * (phase - s * 1.075)
    env, denv = 0.025 - 0.065 * s + 0.14 * s * s, -0.065 + 0.28 * s
    c += np.stack([-np.sin(A), np.cos(A)], 1) * (amp * env * np.sin(th))[:, None]
    A = A + np.arctan(amp * (denv * np.sin(th) - env * 2 * np.pi * 1.075 * np.cos(th)))
    q = lp.copy(); q[:, 0] -= 0.5 - s
    beat, reach, side = 2 * np.pi * pect, red * 0.11, np.sign(lp[:, 1])
    sweep = pamp * 0.8 * np.sin(beat)
    q[:, 0] -= reach * np.sin(sweep)
    q[:, 1] += side * reach * (np.cos(sweep) - 1) * 0.5 + side * pamp * reach * 0.35
    q[:, 2] += pamp * 0.35 * reach * np.cos(beat)
    sn, cs = np.sin(-A), np.cos(-A)
    out = np.stack([0.12 - c[:, 0] + cs * q[:, 0] - sn * q[:, 1], c[:, 1] + sn * q[:, 0] + cs * q[:, 1], q[:, 2]], 1)
    return out, np.stack([cs * nrm[:, 0] - sn * nrm[:, 1], sn * nrm[:, 0] + cs * nrm[:, 1], nrm[:, 2]], 1)


@njit(cache=False)
def raster(xy, depth, uv, light, faces, skin, img, z):
    h, w = z.shape
    th, tw = skin.shape[0], skin.shape[1]
    for f in range(len(faces)):
        a, b, c = faces[f]
        x0, y0, x1, y1, x2, y2 = xy[a, 0], xy[a, 1], xy[b, 0], xy[b, 1], xy[c, 0], xy[c, 1]
        area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(area) < 1e-9:
            continue
        for py in range(max(int(min(y0, y1, y2)), 0), min(int(max(y0, y1, y2)) + 2, h)):
            for px in range(max(int(min(x0, x1, x2)), 0), min(int(max(x0, x1, x2)) + 2, w)):
                X, Y = px + 0.5, py + 0.5
                k1 = ((X - x0) * (y2 - y0) - (x2 - x0) * (Y - y0)) / area
                k2 = ((x1 - x0) * (Y - y0) - (X - x0) * (y1 - y0)) / area
                k0 = 1 - k1 - k2
                if k0 < -1e-6 or k1 < -1e-6 or k2 < -1e-6:
                    continue
                d = k0 * depth[a] + k1 * depth[b] + k2 * depth[c]
                if d >= z[py, px]:
                    continue
                z[py, px] = d
                u = min(max(int((k0 * uv[a, 0] + k1 * uv[b, 0] + k2 * uv[c, 0]) * tw), 0), tw - 1)
                v = min(max(int((k0 * uv[a, 1] + k1 * uv[b, 1] + k2 * uv[c, 1]) * th), 0), th - 1)
                l = k0 * light[a] + k1 * light[b] + k2 * light[c]
                for q in range(3):
                    img[py, px, q] = skin[v, u, q] * l


SUN = np.array([0.35, 0.88, 0.32])


def corals(scene: Path, eye, back, deep):
    """The corals' own meshes as clouds of points, over the smooth reef."""
    rng, img, z, seen = np.random.default_rng(0), back.copy(), deep.copy(), {}
    tint = dict(staghorn=(176, 140, 84), bushy=(170, 132, 88), pocillopora=(188, 116, 120), table=(150, 118, 70), plate=(150, 108, 74), finger=(176, 146, 84),
                massive=(168, 140, 78), brain=(150, 128, 66), encrusting=(150, 106, 72), leather=(180, 160, 110), sponge=(170, 100, 140))
    from aquarium.service.world.butterfly import _rotation
    from aquarium.tools.common import assets
    wide = eye.size[0] / np.linalg.norm(eye.x)
    for o in json.loads((scene / "reef.json").read_text())["objects"]:
        if o["role"] != "coral":
            continue
        q, d = eye.project(np.array([o["at"]], float))
        scale = wide * eye.d / max(eye.d + d[0], 0.1)
        if not (-0.2 < d[0] < 9 and -scale * o["radius"] - 40 < q[0, 0] < eye.size[0] + scale * o["radius"] + 40 and -300 < q[0, 1] < eye.size[1] + 300):
            continue
        if o["asset"] not in seen:
            t = coral_mouths.triangles(assets() / o["asset"])
            n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            size = np.linalg.norm(n, axis=1)
            seen[o["asset"]] = t, n / np.maximum(size, 1e-12)[:, None], np.cumsum(size) / size.sum()
        t, n, share = seen[o["asset"]]
        m = int(np.clip(12 * (scale * o["radius"]) ** 2, 500, 900000))
        k = np.searchsorted(share, rng.random(m)).clip(0, len(t) - 1)
        a, b = rng.random((2, m, 1))
        a, b = np.where(a + b > 1, 1 - a, a), np.where(a + b > 1, 1 - b, b)
        turn = _rotation(o["unreal"]["rotator_deg"])
        p = (t[k, 0] + a * (t[k, 1] - t[k, 0]) + b * (t[k, 2] - t[k, 0])) @ turn.T * o["unreal"]["scale"] + o["at"]
        lit = np.abs(n[k] @ turn.T @ SUN) * 0.75 + 0.30
        high = np.clip((p - o["at"]) @ np.array(o["up"]) / max(o["height"], 0.02), 0, 1)
        q, d = eye.project(p)
        x, y = q.astype(int).T
        ok = (x >= 0) & (x < eye.size[0]) & (y >= 0) & (y < eye.size[1]) & (d > 0)
        x, y, d, lit, high = x[ok], y[ok], d[ok], lit[ok], high[ok]
        keep = np.exp(-0.14 * d)[:, None]
        c = np.array(tint.get(o["kind"], (150, 120, 80)), float) * 1.5 * (lit * (0.45 + 0.55 * high))[:, None] * keep + V.HAZE * 1.2 * (1 - keep)
        k = np.argsort(-d)
        x, y, d, c = x[k], y[k], d[k], c[k]
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):         # each point four pixels, so that nothing shows through
            u, v = (x + dx).clip(0, eye.size[0] - 1), (y + dy).clip(0, eye.size[1] - 1)
            k = d < z[v, u] + (0.22 if o["radius"] > 0.1 else 0.05)
            img[v[k], u[k]], z[v[k], u[k]] = c[k], d[k]
    return img, z


def draw(o) -> None:
    from aquarium.service.world.terrain import Terrain
    T = np.load(o.trace, allow_pickle=True)
    rows, L, scene = T["rows"], T["L"], config.built_scene()
    a, b = int(o.at * 30), int((o.at + o.secs) * 30)
    look = np.array(o.middle) if o.middle else rows[a:b, o.on, :3].mean((0, 1))
    whole = [V.Eye(views.windows()[s], (3840, 2160)) for s in SCREENS]
    off = [np.abs(e.project(look[None])[0][0] / e.size - 0.5).max() for e in whole]
    view = {k: np.array(v, float) for k, v in views.windows()[SCREENS[int(np.argmin(off))]].items()}
    e = whole[int(np.argmin(off))]
    (u, v), depth = e.project(look[None])[0][0] / e.size, e.project(look[None])[1][0]
    part = o.wide * e.d / (e.d + depth) / np.linalg.norm(e.x)                        # so many metres across at that depth
    X, Y = view["lr"] - view["ll"], view["ul"] - view["ll"]
    size, S = (o.width, o.width * 9 // 16), 2
    ll = view["ll"] + (u - part / 2) * X + (1 - v - part / 2) * Y
    view.update(ll=ll, lr=ll + part * X, ul=ll + part * Y)
    small, big = V.Eye(view, size), V.Eye(view, (size[0] * S, size[1] * S))
    back, deep = V.backdrop(small, Terrain.load(scene))
    back, deep = corals(scene, small, back.astype(float), deep.astype(float))
    print(f"looking at {look.round(2)}, {depth:.1f} m behind the glass; 13 cm is {0.13 * size[0] / o.wide:.0f} pixels, on the 4K window {0.13 * 3840 * part / o.wide:.0f}")
    lp, nrm, uv, red, faces, skin = load(o.glb)
    texels = max(64, int(1024 * min(1, 1.6 * 0.13 * size[0] * S / o.wide / 1084)))
    skin = (np.asarray(skin.resize((texels, texels), Image.LANCZOS), float) / 255) ** 2.2
    pipe = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0]}x{size[1]}", "-r", "30", "-i", "-", "-c:v", "libx264",
                             "-threads", "2", "-crf", "18", "-pix_fmt", "yuv420p", str(o.out)], stdin=subprocess.PIPE)
    tiles = []
    every = max(1, (b - a) // o.tiles)
    for n in range(a, min(b, len(rows))):
        img, z = back / 255, deep.copy()
        for i, r in enumerate(rows[n]):
            (at,), d = small.project(r[None, :3].astype(float))
            if not 0 < d[0] < 9 or not (-200 < at[0] < size[0] + 200 and -200 < at[1] < size[1] + 200):
                continue
            axes = r[3:12].reshape(3, 3).astype(float)
            p, m = swim(lp, nrm, red, *r[12:16].astype(float), r[16:19].astype(float))
            q, depths = big.project(p @ axes * L[i] + r[:3])
            m = m @ axes
            light = 0.42 + 0.85 * np.clip(m @ SUN, 0, 1) + 0.18 * np.clip(-m[:, 1], 0, 1)
            x0, y0 = np.clip(np.floor(q.min(0) / S).astype(int) - 1, 0, size)          # only its own box of the picture
            x1, y1 = np.clip(np.ceil(q.max(0) / S).astype(int) + 1, 0, size)
            if x1 <= x0 or y1 <= y0:
                continue
            box = slice(y0, y1), slice(x0, x1)
            was = z[box].repeat(S, 0).repeat(S, 1)
            now, fish = was.copy(), np.zeros(was.shape + (3,))
            raster(q - [x0 * S, y0 * S], depths, uv, light, faces, skin, fish, now)
            on = (now < was).astype(float)
            keep = math.exp(-0.14 * d[0])
            fish = np.clip(fish, 0, 1) ** (1 / 2.2) * keep + V.HAZE / 255 * 1.2 * (1 - keep)
            less = lambda x: x.reshape(y1 - y0, S, x1 - x0, S, -1).mean((1, 3))      # noqa: E731
            cover = less(on)
            img[box] = img[box] * (1 - cover) + less(fish * on[..., None])
            z[box] = np.where(cover[..., 0] > 0.5, less(now)[..., 0], z[box])
        frame = (255 * np.clip(img, 0, 1)).astype(np.uint8)
        pipe.stdin.write(frame.tobytes())
        if (n - a) % every == 0:
            tiles.append(Image.fromarray(frame))
    pipe.stdin.close(); pipe.wait()
    if o.sheet:
        cols = o.cols
        w, h = o.tile, o.tile * 9 // 16
        sheet = Image.new("RGB", (w * cols, h * -(-len(tiles) // cols)))
        for k, t in enumerate(tiles):
            sheet.paste(t.resize((w, h), Image.LANCZOS), (k % cols * w, k // cols * h))
        sheet.save(o.sheet)
    print(o.out, len(tiles), "pictures in the sheet, one every", round(every / 30, 2), "s")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="what", required=True)
    r = sub.add_parser("record"); r.add_argument("trace"); r.add_argument("--secs", type=float, default=300); r.add_argument("--seed", type=int, default=1)
    r.add_argument("--alone", action="store_true"); r.add_argument("--night", type=float, default=0.0)
    r.add_argument("--events", nargs="*", default=[], type=lambda s: (s.split("@")[0], float(s.split("@")[1])))
    d = sub.add_parser("draw"); d.add_argument("trace"); d.add_argument("out"); d.add_argument("--glb", required=True)
    d.add_argument("--at", type=float, default=0); d.add_argument("--secs", type=float, default=10); d.add_argument("--on", type=int, nargs="*", default=[0, 1])
    d.add_argument("--middle", type=float, nargs=3); d.add_argument("--wide", type=float, default=1.4); d.add_argument("--width", type=int, default=1280)
    d.add_argument("--sheet"); d.add_argument("--tiles", type=int, default=12); d.add_argument("--cols", type=int, default=3); d.add_argument("--tile", type=int, default=640)
    o = ap.parse_args()
    record(o) if o.what == "record" else draw(o)


if __name__ == "__main__":
    main()
