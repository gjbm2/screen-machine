"""The moray in the living world, drawn on the processor in the built reef (moray_view.py): a clip and a sheet of its frames, to be looked at.

    python -m aquarium.tools.moray_clip record <out.npz> --seed 1 --seconds 480 [--event shark@200] [--hole 0]
    python -m aquarium.tools.moray_clip draw <out.npz> <from s> <to s> <out.mp4> --work <moray_holes' folder> --mesh moray.glb [--fps 15] [--wide .16]
"""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


def record(a) -> None:
    from aquarium.service.views import windows
    from aquarium.service.world import moray as W
    from aquarium.service.world.sim import World
    from aquarium.tools import world_view as V
    from aquarium.tools.common import workspace
    v = windows()
    w = World(workspace() / "scene", a.seed, [v["devtest-l"], v["devtest-r"]])
    m = w.moray
    if a.hole is not None:
        m.at, m.h = a.hole, m.holes[a.hole]
        m._settle(); m._place()
    events = sorted((float(e.split("@")[1]), e.split("@")[0]) for e in a.event)
    recs, fish, tell = [], [], []
    for n in range(int(a.seconds * 60)):
        if events and w.t >= events[0][0]:
            print(events[0], w.event(events.pop(0)[1]))
        w.step()
        g = m.groups(0)[0][2][0]
        if n % 4 == 0:                                      # 15 a second
            recs.append(g)
            s = V.unpack(w.message(n, w.t), w.cast.length)
            k = np.flatnonzero((s["flags"] & 1) == 0)
            k = k[np.linalg.norm(s["pos"][k] - m.h.lip, axis=1) < 1.6 + s["L"][k]]
            prof, plan = V.outlines(s, k)
            fish.append((s["sp"][k], prof.astype(np.float32), plan.astype(np.float32)))
            tell.append((w.t, *m.x, m.fear, m.watch, m.gone, m.at))
    np.savez(a.out, recs=np.array(recs), tell=np.array(tell, float), fish=np.array(fish + [None], dtype=object))
    print(a.out, len(recs), "frames, holes", sorted({int(t[-1]) for t in tell}))


def draw(a) -> None:
    from aquarium.service import protocol as P
    from aquarium.service.world import moray as W
    from aquarium.tools import world_view as V
    from aquarium.tools.moray_view import Body, Scene, cached
    from aquarium.tools.reef_near import water
    import json
    z = np.load(a.rec, allow_pickle=True)
    recs, tell, fish = z["recs"], z["tell"], z["fish"]
    i0, i1 = int(a.start * 15), int(a.end * 15)
    hole = json.loads(W.HOLES.read_text())["holes"][int(tell[i0][-1])]
    side = hole["screen"][-1]
    x, y = hole["proof"]["pixel"][0] / 1920, hole["proof"]["pixel"][1] / 1080
    crop = (min(max(x - a.wide / 2, 0), 1 - a.wide), min(max(y - a.wide / 2, 0), 1 - a.wide), a.wide, a.wide)
    s = Scene(*cached(a.work, side), hole["screen"], crop, a.width, 2)
    body = Body(a.mesh)
    size = s.size
    pipe = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0]}x{size[1]}", "-r", str(a.fps), "-i", "-",
                             "-c:v", "libx264", "-threads", "2", "-crf", "18", "-pix_fmt", "yuv420p", a.out], stdin=subprocess.PIPE)
    shots, each = [], 15 // a.fps
    H, W_ = s.shot.z.shape
    for i in range(i0, min(i1, len(recs)), each):
        rgb, _ = s.draw(body, recs[i])
        rgb = rgb.copy()
        sp, prof, plan = fish[i]
        for k in range(len(sp)):                            # the others: only where they are, how large and how they lie
            for q, dim in ((prof[k], 1.0), (plan[k], 0.7)):
                xy, d = s.lens.project(q.astype(float))
                if d.min() < 0.3 or xy[:, 0].max() < 0 or xy[:, 0].min() > W_ or xy[:, 1].max() < 0 or xy[:, 1].min() > H:
                    continue
                im = Image.new("L", (W_, H)); ImageDraw.Draw(im).polygon([tuple(p) for p in xy], fill=255)
                m = (np.asarray(im) > 0) & (s.shot.z > d.mean())
                c = (np.array(V.COLOUR[int(sp[k])]) / 255) ** 2.2 * 0.5 * dim
                rgb[m] = water(np.broadcast_to(c, (int(m.sum()), 3)), np.full(int(m.sum()), d.mean() - s.lens.d))
        im = Image.fromarray(s.finish(rgb, 1.7))
        t = tell[i]
        ImageDraw.Draw(im).text((4, 3), f"{t[0]:.1f} s  out {100 * t[1]:.0f} cm" + ("  looks at " + str(int(t[10])) if t[10] >= 0 else "") + (f"  fear {t[9]:.1f}" if t[9] > .02 else ""), fill=(255, 255, 255))
        pipe.stdin.write(np.asarray(im).tobytes())
        shots.append(im)
    pipe.stdin.close(); pipe.wait()
    n = min(24, len(shots)); pick = [shots[int(k)] for k in np.linspace(0, len(shots) - 1, n)]
    sheet = Image.new("RGB", (size[0] * 4, size[1] * -(-n // 4)))
    for k, im in enumerate(pick):
        sheet.paste(im, (k % 4 * size[0], k // 4 * size[1]))
    sheet.save(Path(a.out).with_suffix(".png"))
    print(a.out, len(shots), "frames; sheet", Path(a.out).with_suffix(".png"))



def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="what", required=True)
    r = sub.add_parser("record")
    r.add_argument("out"); r.add_argument("--seed", type=int, default=1); r.add_argument("--seconds", type=float, default=240)
    r.add_argument("--event", action="append", default=[]); r.add_argument("--hole", type=int)
    d = sub.add_parser("draw")
    d.add_argument("rec"); d.add_argument("start", type=float); d.add_argument("end", type=float); d.add_argument("out")
    d.add_argument("--work", type=Path, required=True); d.add_argument("--mesh", type=Path, required=True)
    d.add_argument("--fps", type=int, default=15); d.add_argument("--wide", type=float, default=0.15); d.add_argument("--width", type=int, default=480)
    a = ap.parse_args()
    record(a) if a.what == "record" else draw(a)


if __name__ == "__main__":
    main()
