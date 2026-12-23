"""Films of schools without the renderer: the window above, the tank seen from above below it. Fish in flight are red.

    python -m aquarium.tools.school_film out.png --events big_school@0 shark@12 --start 20 --secs 40 --every 2 [--mp4]
    python -m aquarium.tools.school_film hunt.png --events hunt@0 --charge 1 --secs 9 --every 1

On the processor, a second or two a picture; ``--mp4`` makes a film beside the sheet too. ``--charge`` starts at a hunt's nth charge.
``--screens devtest-l devtest-r`` shows what those two are windows on, side by side; without it, one screen straight on.
"""
from __future__ import annotations

import argparse
import math
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from aquarium.service import config, views
from aquarium.service.world.sim import World
from aquarium.service.world.window import DEFAULT_VIEW
from aquarium.tools import world_view as V


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out", type=Path)
    ap.add_argument("--events", nargs="*", default=[], help="name@seconds")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--secs", type=float, default=40.0)
    ap.add_argument("--every", type=float, default=2.0)
    ap.add_argument("--charge", type=int, default=0)
    ap.add_argument("--width", type=int, default=760)
    ap.add_argument("--cols", type=int, default=3)
    ap.add_argument("--x", type=float, nargs=2, default=(-7, 7), help="the plan's sides, metres")
    ap.add_argument("--z", type=float, nargs=2, default=(-9, 0))
    ap.add_argument("--mp4", action="store_true")
    ap.add_argument("--scene", type=Path, default=None, help="a folder with reef.json and reef_sdf.npz; default: the one in use")
    ap.add_argument("--screens", nargs="*", default=[])
    ap.add_argument("--count", type=int, help="so many in a big school")
    o = ap.parse_args()

    panes = [{k: views.windows()[s][k] for k in ("eye", "ll", "lr", "ul")} for s in o.screens] or None
    w = World(o.scene or config.built_scene(), o.seed, panes)
    w.programme.next = dict.fromkeys(w.programme.next, 1e9)          # nothing but what is asked for
    for _ in range(120):
        w.step()
    looks = [{k: np.array(v, float) for k, v in p.items()} for p in panes or [DEFAULT_VIEW]]
    size = o.width // len(looks), o.width // len(looks) * 9 // 16
    plan = o.width, int(o.width * (o.z[1] - o.z[0]) / (o.x[1] - o.x[0]))
    eyes = [V.Eye(v, size) for v in looks]
    seen = [V.backdrop(e, w.terrain) for e in eyes]
    ground, to = V.plan_backdrop(w.terrain, plan, tuple(o.x), tuple(o.z))

    def frame():
        s = V.unpack(w.message(0, w.t), w.cast.length)
        above = V.draw_plan(ground, to, s)
        fleeing = np.flatnonzero(w.animals.active & (w.animals.state == 2))
        if len(fleeing):
            pen = ImageDraw.Draw(above)
            for q in to(V.outlines(s, fleeing)[1]):
                pen.polygon([tuple(v) for v in q], fill=(255, 30, 30))
        im = Image.new("RGB", (o.width, size[1] + plan[1]))
        for n, (eye, (back, deep)) in enumerate(zip(eyes, seen)):
            im.paste(V.draw(eye, back, deep, s), (n * size[0], 0))
        im.paste(above, (0, size[1]))
        ImageDraw.Draw(im).text((8, 6), f"{w.t - 2:.1f} s  {' '.join(w.report()['on'])}", fill=(255, 255, 255))
        return im

    events = sorted((float(e.split("@")[1]), e.split("@")[0]) for e in o.events)
    pipe = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{o.width}x{size[1] + plan[1]}",
                             "-r", "30", "-i", "-", "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-c:v", "libx264", "-threads", "1", "-crf", "22",
                             "-pix_fmt", "yuv420p", str(o.out.with_suffix(".mp4"))], stdin=subprocess.PIPE) if o.mp4 else None
    shots, charges, last, start = [], 0, 0.0, None if o.charge else o.start
    n = 0
    while start is None or n < 60 * (start + o.secs):
        while events and 60 * events[0][0] <= n:
            name = events.pop(0)[1]
            print(name, bool(w.programme._visit("river", count=o.count)) if name == "big_school" and o.count else w.event(name))
        w.step()
        n += 1
        if start is None:
            hunt = next((p.hunt for p in w.passes if p.hunt), None)
            if hunt and hunt.stop.max() > max(w.t, last):
                charges, last = charges + 1, hunt.stop.max()
            if charges >= o.charge:
                start = n / 60
            elif n > 240 * 60:
                raise SystemExit("no charge in four minutes")
            continue
        since = n - int(60 * start)
        if since < 0:
            continue
        shot = since % int(60 * o.every) == 0
        if shot or (pipe and n % 2 == 0):
            im = frame()
            if shot:
                shots.append(im)
            if pipe and n % 2 == 0:
                pipe.stdin.write(im.tobytes())
    if pipe:
        pipe.stdin.close()
        pipe.wait()
    if shots:
        a, b = shots[0].size
        sheet = Image.new("RGB", (o.cols * a, math.ceil(len(shots) / o.cols) * b))
        for i, im in enumerate(shots):
            sheet.paste(im, (i % o.cols * a, i // o.cols * b))
        sheet.thumbnail((2600, 2600))
        sheet.save(o.out)
        print(o.out, len(shots), "pictures")


if __name__ == "__main__":
    main()
