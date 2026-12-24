"""One picture of the jellies from the running Unreal session, without the live service: a moment of their world goes in as a texture and a list of
places. Take the session's lock first, a step at a time so that others get in between:

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.jellies_export                                # the meshes; needs neither lock nor card
    ... python -m aquarium.tools.jellies_still --steps points --seconds 40                          # nor does this
    flock /tmp/aquarium-unreal.lock nice -n 10 ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.jellies_still --steps bring     # then materials, then level,still
    ... jellies_still --steps still --cvar r.AntiAliasingMethod=0 --name jellies_noaa
    ... jellies_still --steps live                                                                   # the level that the service's engine opens

It never starts or stops the session. Only the jellies' own files are copied into the project, so nobody else's unfinished shaders go with them, and the
level that was open before is opened again at the end, whatever happens. The same picture without Unreal: jellies_shader_check picture --scene service.
"""
from __future__ import annotations

import argparse
import json
import shutil
import struct
import time

import numpy as np

from aquarium.tools.common import AQ, assets, renders, win, workspace

OUT = assets() / "jellies"
WIDTH, ROWS = 576, 80
KINDS = ("Moon", "Crystal")
LOAD = "import importlib, aq_jellies\nimportlib.reload(aq_jellies)\n"


def panes() -> dict[str, dict]:
    """Each screen's window in the scene's own metres: this scene is at the room's scale, whatever the reef's is."""
    from aquarium.service import views
    return {s: {k: [x / views.SCALE for x in v] for k, v in w.items()} for s, w in views.windows().items()}


def moment(seconds: float, seed: int = 1):
    """The world after so many seconds, read back from its own message: points [160, 576, 4], each animal's place (cm) and kind."""
    from aquarium.service import protocol as pr
    from aquarium.service import shapes
    from aquarium.service.world.jellies import World
    w = World(None, seed, list(panes().values()))
    for _ in range(int(seconds * 60)):
        w.step()
    points, homes, kinds = np.zeros((2 * ROWS, WIDTH, 4), np.float32), {}, {}
    for h, body in shapes.split(w.message(0, 0.0)):
        if h.type == pr.STATE:
            for kind, first, rec in pr.unpack_state(h, body)[1]:
                for i, r in enumerate(rec):
                    homes[first + i], kinds[first + i] = r["p"].astype(float), int(kind)
        elif h.type == shapes.SHAPE:
            for row, _, _, a in shapes.unpack_shapes(h, body):
                points[row] = a
    points[ROWS:] = points[:ROWS]                               # nothing has moved since the last frame
    n = len(homes)
    return points, np.array([homes[i] for i in range(n)]), [kinds[i] for i in range(n)]


def exr(path, a: np.ndarray) -> None:
    """An OpenEXR file of 32-bit floats, one scan line a block, not compressed: a [high, wide, RGBA]."""
    high, wide = a.shape[:2]
    text = lambda s: s.encode() + b"\0"                                                                     # noqa: E731
    item = lambda name, kind, data: text(name) + text(kind) + struct.pack("<i", len(data)) + data          # noqa: E731
    box = struct.pack("<4i", 0, 0, wide - 1, high - 1)
    head = struct.pack("<II", 20000630, 2) + b"".join((
        item("channels", "chlist", b"".join(text(c) + struct.pack("<iB3xii", 2, 0, 1, 1) for c in "ABGR") + b"\0"), item("compression", "compression", b"\0"),
        item("dataWindow", "box2i", box), item("displayWindow", "box2i", box), item("lineOrder", "lineOrder", b"\0"), item("pixelAspectRatio", "float", struct.pack("<f", 1)),
        item("screenWindowCenter", "v2f", struct.pack("<2f", 0, 0)), item("screenWindowWidth", "float", struct.pack("<f", 1)))) + b"\0"
    line = wide * 16
    at = len(head) + 8 * high + (8 + line) * np.arange(high)
    lines = np.ascontiguousarray(a[:, :, ::-1].transpose(0, 2, 1), "<f4")                                   # each line: all A, all B, all G, all R
    path.write_bytes(head + at.astype("<u8").tobytes() + b"".join(struct.pack("<ii", y, line) + lines[y].tobytes() for y in range(high)))


def points(seconds: float, seed: int) -> None:
    from aquarium.tools import unreal_run as ur
    a, homes, kinds = moment(seconds, seed)
    OUT.mkdir(parents=True, exist_ok=True)
    exr(OUT / "still.exr", a)
    animals = {k: [[*np.round(homes[i], 3).tolist(), i] for i in range(len(kinds)) if kinds[i] == n] for n, k in enumerate(KINDS)}
    (OUT / "still.json").write_text(json.dumps({"seconds": seconds, "animals": {k: v for k, v in animals.items() if v},
                                                "cameras": {s: ur.camera(w) for s, w in panes().items()}}, indent=1))
    print(f"still.exr and still.json: {len(kinds)} animals after {seconds:g} s, {int((a[64:80, :, 3] > 0).sum())} specks, seen from", ", ".join(panes()))


def frame(seconds, size, screen=None):
    """For jellies_shader_check: the same moment, and one screen's camera as eye (cm), pixels a unit of slope, and where the eye looks straight on."""
    a, homes, kinds = moment(seconds)
    w = panes()
    w = w[screen or next(iter(w))]
    e, ll, lr, ul = (np.array(w[k], float) for k in ("eye", "ll", "lr", "ul"))
    f = size[0] * (e[2] - ll[2]) / (lr[0] - ll[0])
    middle = (e[0] - ll[0]) / (lr[0] - ll[0]) * size[0], (ul[1] - e[1]) / (ul[1] - ll[1]) * size[1]
    return a, homes, kinds, np.array([-e[2], e[0], e[1]]) * 100, f, middle


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--steps", default="points", help="of points, bring, materials, level, still, live")
    ap.add_argument("--seconds", type=float, default=40, help="points: how long the world has run")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--only", default="", help="materials: which (moon crystal specks water grade)")
    ap.add_argument("--velocity", action="store_true", help="materials: the animals write how they moved, and depth (to be tried)")
    ap.add_argument("--screen", default="south-screen")
    ap.add_argument("--name", default="jellies_first")
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--cvar", action="append", default=[], help="name=number")
    ap.add_argument("--timeout", type=int, default=600)
    a = ap.parse_args()
    steps, (w, h) = a.steps.split(","), (int(x) for x in a.size.split("x"))
    if "points" in steps:
        points(a.seconds, a.seed)
    if not set(steps) - {"points"}:
        return
    from aquarium.tools import unreal_run as ur
    from aquarium.tools import unreal_server as us
    if not us.running():
        raise SystemExit("the build session is not running")
    with open(workspace() / "unreal" / "session.log", errors="replace") as f:
        if "-graphicsadapter=1" not in f.read(20000):
            raise SystemExit("this session was not started on the P4000 (--adapter 1): nothing done")
    for f in [*(AQ / "unreal" / "Shaders").glob("jellies*.hlsl"), AQ / "unreal" / "Python" / "aq_jellies.py"]:
        shutil.copyfile(f, ur.proj_dir() / f.relative_to(AQ / "unreal"))
    only = [x for x in a.only.split(",") if x]
    try:
        for s, call in (("bring", "bring()"), ("materials", f"points(); aq_jellies.collection(); aq_jellies.materials({only!r}, {a.velocity})"),
                        ("level", f"level({a.screen!r}, True)"), ("live", f"level({a.screen!r})")):
            if s in steps:
                print(s, flush=True)
                if not us.session(LOAD + f"aq_jellies.{call}"):
                    raise SystemExit(1)
        if "still" in steps:
            out = renders() / "unreal" / a.name
            out.mkdir(parents=True, exist_ok=True)
            for f in [*out.glob("*.png"), out / "done.txt"]:
                f.unlink(missing_ok=True)
            cvars = {k: float(v) for k, v in (c.split("=") for c in a.cvar)}
            with ur.gpu_lock():
                t0 = time.time()
                if not us.session(LOAD + f"aq_jellies.still(r'{win(out)}', {w}, {h}, cvars={cvars!r})"):
                    raise SystemExit(1)
                while not (out / "done.txt").exists() and time.time() - t0 < a.timeout:
                    time.sleep(.5)
            done = (out / "done.txt").read_text() if (out / "done.txt").exists() else "timed out"
            print(f"still {done} after {time.time() - t0:.0f}s:", *out.glob("*.png"))
            if done != "ok":
                raise SystemExit(1)
    finally:
        us.session(LOAD + "aq_jellies.leave()")


if __name__ == "__main__":
    main()
