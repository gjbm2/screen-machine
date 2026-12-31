"""The kelp forest's animals moving in their own skins among the clothed, moving plants (kelp_look.py's drawing, light through the blades), for judging
what the grey films cannot: small fish among leaves, a fin that hinges where the shape is cut, a body that stretches or tears, sizes beside the film.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_skins strip --at 21 --screen south-screen --n 8 --every 0.25 --out S.jpg [--crop l,t,r,b] [--width 640]
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_skins film  --at 21 --seconds 4 --fps 8 --width 480 --out F.mp4       # both TVs side by side
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_skins beside --at 21 --out B.jpg                                       # the film's twelve frames above twelve of ours, the left TV

`--at` is the world's own second (kelp_world_film.py's Both: the world runs there undrawn, the plants take up its clock). `--far` leaves out plants further back,
`--cells` the light grid's size: both make a frame cheaper. SCENE_FILM_SS=1 in front draws at single size. A frame at 640 x 360, single size: about a minute.
"""
from __future__ import annotations

import argparse
import subprocess
import tempfile
import time
from pathlib import Path

import numpy as np

from aquarium.tools import kelp_look as KL
from aquarium.tools import kelp_motion as KM
from aquarium.tools import kelp_world_film as WF
from aquarium.tools.common import workspace


def frames(a, screens, n, every):
    """n frames of each of these TVs, `every` seconds apart, from the world's second a.at."""
    from aquarium.tools import kelp_plant_skin as S
    began = time.time()
    both = WF.Both(a.seed, a.at)
    maps = S.maps()
    ps = KL._panes()
    out = {s: [] for s in screens}
    for k in range(n):
        if k:
            both.advance(every)
        for s in screens:
            pane = ps[s]
            size = (a.width, a.width * 9 // 16)
            if a.crop:
                box = [float(v) for v in a.crop.split(",")]
                pane = KL.part(pane, box)
                size = (a.width, int(round(a.width * pane["height"] / pane["width"])))
            out[s].append(KL.view(both.forest, pane, size, None, a.far, a.cells, rim=not a.crop, maps=maps, world=both.world))
        print(f"   frame {k} at {both.world.t:.2f} s, {time.time() - began:.0f} s", flush=True)
    return out, both


def main():
    from PIL import Image
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("strip", "film", "beside"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--at", type=float, default=21.0)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--screen", default=KM.SCREENS[0])
    ap.add_argument("--n", type=int, default=8)
    ap.add_argument("--every", type=float, default=.25)
    ap.add_argument("--seconds", type=float, default=4.0)
    ap.add_argument("--fps", type=float, default=8.0)
    ap.add_argument("--width", type=int, default=640)
    ap.add_argument("--crop", default="")
    ap.add_argument("--far", type=float, default=99.0)
    ap.add_argument("--cells", type=float, default=2.0e6)
    a = ap.parse_args()
    if a.what == "strip":
        got, both = frames(a, [a.screen], a.n, a.every)
        cells = [Image.fromarray(f) for f in got[a.screen]]
        sheet = KM.sheet_of(cells, 4, lambda k: f"ours, {a.at + k * a.every:6.2f} s")
        sheet.save(a.out, quality=90)
        return print(a.out, sheet.size)
    if a.what == "beside":
        a.every, a.n = 1 / 3, 12
        got, both = frames(a, [KM.SCREENS[0]], a.n, a.every)
        cells = [Image.fromarray(f) for f in got[KM.SCREENS[0]]]
        w, h = cells[0].size
        ours = KM.sheet_of(cells, 4, lambda k: f"ours, {a.at + k * a.every:5.2f} s")
        path = workspace() / "assets" / "kelp" / "references" / "film-lnP38P34_vw-33m20s-34m00s.mp4"
        theirs = [c.resize((w, h), Image.LANCZOS) for c in KM.film_frames(path, 1.3, a.every, a.n, 1280)]
        top = KM.sheet_of(theirs, 4, lambda k: f"the film, {k * a.every:4.1f} s")
        sheet = KL.stack([top, ours], gap=10)
        sheet.save(a.out, quality=88)
        return print(a.out, sheet.size)
    n = int(round(a.seconds * a.fps))
    got, both = frames(a, list(KM.SCREENS), n, 1 / a.fps)
    with tempfile.TemporaryDirectory() as d:
        for k in range(n):
            l, r = (got[s][k] for s in KM.SCREENS)
            Image.fromarray(np.concatenate([l, np.full((l.shape[0], 12, 3), 16, np.uint8), r], 1)).save(f"{d}/{k:04d}.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-threads", "1", "-framerate", str(a.fps), "-i", f"{d}/%04d.png", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        "-crf", "20", "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", a.out], check=True)
    print(a.out, n, "frames")


if __name__ == "__main__":
    main()
