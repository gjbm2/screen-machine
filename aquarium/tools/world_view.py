"""Look at the animals without Unreal: the front window and a plan, drawn on the CPU from the world's own STATE messages.

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.world_view --at 0 --seconds 12 [--event shark] [--mp4 out.mp4] [--sheet out.png]

``--at`` runs the world that far first. Fish are bent spindles: profile and tail in one plane, width in the other. Their
colours are only for telling them apart.
"""
from __future__ import annotations

import argparse
import math
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from aquarium.service import protocol as P
from aquarium.service.world.sim import World
from aquarium.service.world.window import DEFAULT_VIEW

COLOUR = {0: (255, 122, 40), 1: (120, 225, 200), 2: (240, 240, 240), 3: (90, 160, 255), 4: (60, 110, 255), 5: (250, 240, 130),
          6: (255, 190, 40), 7: (240, 215, 110), 8: (60, 200, 150), 9: (90, 220, 90), 10: (225, 215, 190), 11: (205, 215, 225),
          12: (120, 80, 70), 13: (120, 190, 255), 14: (255, 90, 20), 15: (150, 160, 170), 16: (70, 80, 110), 17: (255, 205, 0), 18: (235, 70, 60)}
# along the body, snout to tail tip: half depth and half width in body lengths
S = np.array([0.0, 0.07, 0.2, 0.36, 0.55, 0.72, 0.84, 0.9, 1.0])
DEEP = np.array([0.0, 0.07, 0.14, 0.165, 0.13, 0.065, 0.03, 0.045, 0.13])
WIDE = np.array([0.0, 0.045, 0.075, 0.08, 0.06, 0.03, 0.012, 0.006, 0.004])
SLIM = {3: 0.72, 15: 0.62, 9: 0.75, 13: 0.6, 12: 1.05, 5: 1.7, 6: 1.35, 2: 1.35, 4: 1.35}
HAZE = np.array([8, 62, 120.0])


class Eye:
    def __init__(self, view: dict, size: tuple[int, int]):
        e, ll, lr, ul = (np.array(view[k], float) for k in ("eye", "ll", "lr", "ul"))
        self.e, self.size = e, size
        self.x, self.y = lr - ll, ul - ll
        self.n = np.cross(self.x, self.y)
        self.n /= np.linalg.norm(self.n)
        self.ll, self.d = ll, (e - ll) @ self.n

    def project(self, p: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """(pixels, metres behind the glass)."""
        r = p - self.e
        depth = -(r @ self.n)
        hit = self.e + r * (self.d / np.maximum(depth, 1e-3))[..., None] - self.ll
        u, v = hit @ self.x / (self.x @ self.x), hit @ self.y / (self.y @ self.y)
        return np.stack([u * self.size[0], (1 - v) * self.size[1]], -1), depth - self.d

    def rays(self) -> np.ndarray:
        w, h = self.size
        u, v = (np.arange(w) + 0.5) / w, 1 - (np.arange(h) + 0.5) / h
        p = self.ll + u[None, :, None] * self.x + v[:, None, None] * self.y - self.e
        return p / np.linalg.norm(p, axis=-1, keepdims=True)


def backdrop(eye: Eye, terrain) -> tuple[np.ndarray, np.ndarray]:
    """The reef by sphere tracing: (picture, metres behind the glass at each pixel)."""
    f = eye.rays()
    t = np.full(f.shape[:2], eye.d / 1.0) / np.maximum(-(f @ eye.n), 1e-3)
    live = np.ones(t.shape, bool)
    for _ in range(90):
        d, _n = terrain.sample(eye.e + f[live] * t[live][:, None])
        t[live] += np.clip(d * 0.8, 0.004, 1.0)
        now = live.copy()
        now[live] = (d > 0.01) & (t[live] < 34)
        live = now
    p = eye.e + f * t[..., None]
    d, n = terrain.sample(p)
    depth = -((p - eye.e) @ eye.n) - eye.d
    lit = np.clip(n @ np.array([0.45, 0.8, 0.3]), 0, 1) * 0.75 + 0.25
    rock = np.where((n[..., 1:2] > 0.9) & (p[..., 1:2] < -0.9), (165, 150, 120), (96, 78, 58)) * lit[..., None]
    hit = (d < 0.05) & (t < 33)
    keep = np.exp(-0.14 * np.maximum(depth, 0))[..., None]
    water = HAZE * (0.75 + 0.9 * np.clip(f[..., 1:2] + 0.2, 0, 1))
    return np.where(hit[..., None], rock * keep + water * (1 - keep), water), np.where(hit, depth, 99.0)


def unpack(message: bytes, scale: np.ndarray) -> dict:
    """A STATE message as Unreal would read it, back in the world's frame."""
    h = P.unpack_header(message[:32])
    surge, groups = P.unpack_state(h, message[32:])
    r = np.concatenate([g[2] for g in groups])[:len(scale)]                         # the animals; anemones come after them
    sp = np.concatenate([np.full(len(g[2]), g[0]) for g in groups])[:len(scale)]
    p = r["p"].astype(float) / 100
    q = r["q"].astype(float) / 32767
    x, y, z, w = q.T
    axes = np.stack([1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w),
                     2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w),
                     2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y)], -1).reshape(-1, 3, 3)
    return dict(time=h.time, sp=sp, L=scale, pos=np.stack([p[:, 1], p[:, 2], -p[:, 0]], -1), axes=axes @ P.C,
                phase=r["phase"] / 65536, pect=r["pect"] / 65536, amp=r["amp"] / 255, pamp=r["pamp"] / 255,
                bend=r["bend"] / 127, flags=r["flags"], surge=surge)


def outlines(s: dict, k: np.ndarray, sample=S) -> tuple[np.ndarray, np.ndarray]:
    """Per animal two closed curves in world metres: the profile (back and belly) and the plan (left and right)."""
    L, ax = s["L"][k, None], s["axes"][k]
    wave = (0.025 - 0.065 * sample + 0.14 * sample ** 2) * np.sin(2 * math.pi * (s["phase"][k, None] - sample / 0.93))
    past = np.clip(sample - 0.3, 0, None)
    side = s["amp"][k, None] * wave + s["bend"][k, None] * 0.35 * past ** 2 / 0.49
    slim = np.array([SLIM.get(int(i), 1.0) for i in s["sp"][k]])[:, None]
    ray = (s["sp"][k] == 16)[:, None]
    deep, wide = DEEP * slim, WIDE + 0 * slim
    wing = np.interp(sample, [0, .1, .45, .75, 1], [0, .12, .5, .1, .01])
    deep, wide = np.where(ray, 0.05 * np.sin(np.pi * sample), deep), np.where(ray, wing, wide)
    flap = np.where(ray, 0.18 * np.sin(2 * math.pi * s["phase"][k, None]) * (wide / 0.5) ** 1.5, 0)
    mid = s["pos"][k][:, None] + L[..., None] * ((0.5 - sample)[None, :, None] * ax[:, 0][:, None] + side[..., None] * ax[:, 1][:, None])
    up, out = L[..., None] * ax[:, 2][:, None], L[..., None] * ax[:, 1][:, None]
    profile = np.concatenate([mid + deep[..., None] * up, (mid - deep[..., None] * up)[:, ::-1]], 1)
    plan = np.concatenate([mid + wide[..., None] * out + flap[..., None] * up,
                           (mid - wide[..., None] * out + flap[..., None] * up)[:, ::-1]], 1)
    return profile, plan


def draw(eye: Eye, back: np.ndarray, deep: np.ndarray, s: dict) -> Image.Image:
    k = np.flatnonzero((s["flags"] & P.HIDDEN) == 0)
    _, depth = eye.project(s["pos"][k])
    k = k[np.argsort(-depth)]
    sun = np.array([0.45, 0.85, 0.25]) / 1.0
    img = Image.fromarray(back.astype(np.uint8))
    pen = ImageDraw.Draw(img)
    profile, plan = outlines(s, k)
    (a, da), (b, _) = eye.project(profile), eye.project(plan)
    mid = da.mean(1)
    for m, i in enumerate(k):
        if mid[m] < 0:
            continue
        c = np.array(COLOUR[int(s["sp"][i])], float)
        x, y = a[m, :, 0].mean(), a[m, :, 1].mean()
        if not (-200 < x < eye.size[0] + 200 and -200 < y < eye.size[1] + 200):
            continue
        ix, iy = int(np.clip(x, 0, eye.size[0] - 1)), int(np.clip(y, 0, eye.size[1] - 1))
        if deep[iy, ix] < mid[m]:
            continue
        flank = s["axes"][i][1] * (1 if s["axes"][i][1][2] > 0 else -1)
        light = 0.5 + 0.65 * max(0.0, float(flank @ sun))
        keep = math.exp(-0.14 * mid[m])
        fill = lambda q: tuple(int(v) for v in np.clip(c * q * keep + HAZE * (1 - keep), 0, 255))     # noqa: E731
        pen.polygon([tuple(q) for q in a[m]], fill=fill(light))
        pen.polygon([tuple(q) for q in b[m]], fill=fill(light * 0.7))
        n = len(S)
        ey = a[m][1] * 0.65 + a[m][2 * n - 2] * 0.35
        r = 0.018 * np.linalg.norm(a[m][0] - a[m][n - 1])
        if r > 0.7:
            pen.ellipse([ey[0] - r, ey[1] - r, ey[0] + r, ey[1] + r], fill=(10, 10, 14))
    return img


def plan_backdrop(terrain, size: tuple[int, int], x=(-8, 8), z=(-14.5, 0.3)) -> tuple[np.ndarray, callable]:
    w, h = size
    X, Z = np.meshgrid(np.linspace(*x, w), np.linspace(*z, h))
    y = np.full(X.shape, 2.6)
    for _ in range(40):
        y -= np.clip(terrain.sample(np.stack([X, y, Z], -1))[0], 0, 0.3)
    shade = np.clip((y + 1.4) / 2.6, 0, 1)[..., None]
    back = (40, 52, 66) * (1 - shade) + np.array((120, 104, 84)) * shade
    return back, lambda p: np.stack([(p[..., 0] - x[0]) / (x[1] - x[0]) * w, (p[..., 2] - z[0]) / (z[1] - z[0]) * h], -1)


def draw_plan(back: np.ndarray, to, s: dict) -> Image.Image:
    img = Image.fromarray(back.astype(np.uint8))
    pen = ImageDraw.Draw(img)
    k = np.flatnonzero((s["flags"] & P.HIDDEN) == 0)
    _, plan = outlines(s, k)
    for q, i in zip(to(plan), k):
        pen.polygon([tuple(v) for v in q], fill=COLOUR[int(s["sp"][i])], outline=COLOUR[int(s["sp"][i])])
    e = to(np.array([[0, 0, 0.0], [0.552 * 16.5 + 1.6, 0, -16.5], [-0.552 * 16.5 - 1.6, 0, -16.5]]))
    c = to(np.array([[1.6, 0, 0.0], [-1.6, 0, 0]]))
    pen.line([tuple(c[0]), tuple(e[1])], fill=(210, 210, 210))
    pen.line([tuple(c[1]), tuple(e[2])], fill=(210, 210, 210))
    return img


def main() -> None:
    from aquarium.tools.common import renders, workspace
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scene", type=Path, default=None, help="default: the workspace's scene folder")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--at", type=float, default=0.0)
    ap.add_argument("--seconds", type=float, default=12.0)
    ap.add_argument("--event", default=None)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--size", default="1280x720")
    ap.add_argument("--mp4", type=Path, default=None)
    ap.add_argument("--sheet", type=Path, default=None)
    ap.add_argument("--every", type=float, default=1.0, help="seconds between the sheet's frames")
    ap.add_argument("--plan", action="store_true", help="the plan beside the window")
    ap.add_argument("--crop", default=None, help="x,y,w,h of the window to draw, 0..1: a closer look")
    a = ap.parse_args()
    w, h = map(int, a.size.split("x"))
    view = {k: np.array(v, float) for k, v in DEFAULT_VIEW.items()}
    if a.crop:
        cx, cy, cw, ch = map(float, a.crop.split(","))
        ll, X, Y = view["ll"], view["lr"] - view["ll"], view["ul"] - view["ll"]
        o = ll + cx * X + (1 - cy - ch) * Y
        view.update(ll=o, lr=o + cw * X, ul=o + ch * Y)
    world = World(a.scene or workspace() / "scene", a.seed)
    eye = Eye(view, (w, h))
    back, deep = backdrop(eye, world.terrain)
    plan_back, to = plan_backdrop(world.terrain, (h, h)) if a.plan else (None, None)
    for _ in range(int(a.at * 60)):
        world.step()
    if a.event:
        print(a.event, world.event(a.event))
    out = a.mp4 or (None if a.sheet else renders() / "world_view.mp4")
    width = w + (h if a.plan else 0)
    pipe = out and subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{h}",
                                     "-r", str(a.fps), "-i", "-", "-c:v", "libx264", "-threads", "2", "-crf", "20", "-pix_fmt",
                                     "yuv420p", str(out)], stdin=subprocess.PIPE)
    shots, each = [], 60 // a.fps
    for n in range(int(a.seconds * 60)):
        world.step()
        message = world.message(n, world.t)
        shot = a.sheet and n % int(a.every * 60) == 0
        if not (shot or (pipe and n % each == 0)):
            continue
        s = unpack(message, world.cast.length)
        img = Image.new("RGB", (width, h))
        img.paste(draw(eye, back, deep, s), (0, 0))
        if a.plan:
            img.paste(draw_plan(plan_back, to, s), (w, 0))
        ImageDraw.Draw(img).text((8, 6), f"{world.t:.1f} s  {' '.join(world.report()['on'])}", fill=(255, 255, 255))
        if pipe and n % each == 0:
            pipe.stdin.write(img.tobytes())
        if shot:
            shots.append(img)
    if pipe:
        pipe.stdin.close()
        pipe.wait()
        print(out)
    if a.sheet:
        cols = max(1, round(math.sqrt(len(shots) * h / width * 1.6)))
        rows = math.ceil(len(shots) / cols)
        sheet = Image.new("RGB", (cols * width, rows * h))
        for m, img in enumerate(shots):
            sheet.paste(img, (m % cols * width, m // cols * h))
        sheet.save(a.sheet)
        print(a.sheet, sheet.size)


if __name__ == "__main__":
    main()
