"""home-reef: what Unreal reads, written here from the scene file (aquarium/scene/home-reef.json) and the world (aquarium/service/world/home_reef.py).

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_engine shell          # <workspace>/assets/home-reef/tank_shell.json: one enclosure for each TV
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_engine moment 40      # moment.json and T_HomeReef_PointsStill.exr: the world at second 40
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_engine numbers        # print the shaders' numbers (the export puts them in the spec)

The meshes, maps and import rows are home_reef_shapes.py's `export` (it calls `numbers()` and `points_exr()` here). The tanks' shell settings (depth, bed,
back, lamps) are each tank's `shell` row in the scene file and nowhere else; the world reads the same rows (tank_shell.read).
`moment` is scene_glb.moment's work, done here because that one finds a world only through aquarium/exhibits/<view>.yaml, which this view must not
have yet (run 5's brief); the rows are scene_glb._drawn's, the plug-in's own rules.
The scene script is aquarium/unreal/Python/aq_home_reef.py; the stage note aquarium/handover/wip/home-reef/together.md.
"""
from __future__ import annotations

import json
import struct
import sys

import numpy as np

from aquarium.service.world import tank_shell as TS

VIEW, NAME = "home-reef", "HomeReef"
TVS = ("south-screen", "north-screen")
WIDE, ROWS, OLD = 2048, 80, 80              # the plug-in's points texture: 2048 wide, 80 rows now and 80 the frame before (SMShape.h)


def scene():
    from aquarium.service.world.base import SCENES
    return json.loads((SCENES / f"{VIEW}.json").read_text())


def tv_of() -> dict[int, str]:
    """Tank k -> the TV it stands behind. The scene file's tanks go from left to right (aquarium/service/world/tanks.py); `screen` is that order."""
    panes = TS.panes()
    order = sorted(TVS, key=lambda tv: float(panes[tv]["ll"][0] + panes[tv]["lr"][0]))
    return {k: order[int(t["screen"])] for k, t in enumerate(scene()["tanks"])}


def shells():
    """{screen: Shell}, one enclosure for each TV."""
    tv = tv_of()
    return {tv[k]: TS.read(t["shell"]) for k, t in enumerate(scene()["tanks"])}


def shell():
    from aquarium.tools import tank_shell_export as TE
    path = TE.write(VIEW, NAME, shells())
    rec = json.loads(path.read_text())
    print("wrote", path, "|", TE.counts(rec), flush=True)
    return path


def numbers() -> dict:
    """What the shaders' @NAME@s are filled with: each one the Python's own number (home_reef_move_check.py fills them the same way)."""
    from aquarium.tools import home_reef_anemone as A
    from aquarium.tools import home_reef_seahorse as SH
    shrimp = next(s for s in scene()["species"] if s["name"] == "shrimp")
    return {"fingers": {"OLD": float(OLD), "RINGS": float(A.RINGS), "SIDES": float(A.SIDES), "CAP": A.CAP, "SINK": A.SINK},
            "seahorse": {"END": SH.END, "FIXED": SH.FIXED, "NS": 32.0, "AT_UP": SH.AT[0], "AT_BACK": SH.AT[1], "SPREAD": SH.SPREAD, "TURN_HEAD": SH.TURN_HEAD,
                         "BOW": SH.BOW, "LIFT": SH.LIFT, "LO": float(SH.line(SH.TWIST[0])), "HI": float(SH.line(SH.TWIST[1]))},
            "shrimp": {"ROCK_MOST": float(shrimp["shows"]["rock_most"])}}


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


def points_exr(points: np.ndarray, path=None):
    """The fingers' points as the plug-in's texture has them (home_reef_core.for_shader: a row each point along a finger, a column each finger, Unreal's
    axes, cm), now and as the frame before alike, for a still: T_HomeReef_PointsStill.exr."""
    from aquarium.tools import scene_glb as G
    wide = np.zeros((2 * ROWS, WIDE, 4), np.float32)
    n, s = points.shape[:2]
    wide[:n, :s], wide[OLD:OLD + n, :s] = points, points
    path = path or G.folder(VIEW) / "T_HomeReef_PointsStill.exr"
    exr(path, wide)
    return path


def world_points(nx: np.ndarray) -> np.ndarray:
    """(9, strands, 4) from the world's fingers (strands, 9, 3), world metres."""
    from aquarium.service.world import home_reef_core as C
    out = np.zeros((nx.shape[1], nx.shape[0], 4), np.float32)
    C.for_shader(np.ascontiguousarray(nx, np.float64), out)
    return out


def moment(seconds: float, seed: int = 1, night: float = 0.0, tick: float = 1 / 60):
    """The world's animals at that second as the plug-in would place them (moment.json, for level(..., "moment")), and its fingers' points (the still's texture)."""
    from aquarium.service import panes
    from aquarium.service import protocol as P
    from aquarium.service.world import home_reef as HR
    from aquarium.tools import scene_glb as G
    world = HR.World(G.folder(VIEW), seed, panes.as_views(TS.panes()), night=night)        # the standing eye (panes.panes(VIEW) needs an exhibit)
    for _ in range(round(seconds / tick)):
        world.step()
    raw = world.message(1, seconds, 1)
    raw = raw if isinstance(raw, (bytes, bytearray)) else b"".join(raw)
    h = P.unpack_header(bytes(raw[:P.HEADER_BYTES]))
    _, groups = P.unpack_state(h, bytes(raw[P.HEADER_BYTES:P.HEADER_BYTES + h.size]))
    rows, who = {r["id"]: r for r in world.cast.control_list()}, {int(r["slot"]): r for r in world.cast.roster()}
    out = []
    for species, first, rec in groups:
        for i, r in enumerate(rec):
            slot = who.get(first + i)
            if slot is None or r["flags"] & P.HIDDEN:
                continue
            out.append(G._drawn(rows[species]["mesh"], r, float(slot["scale"]), int(slot["seed"]) / 2 ** 32, int(slot["variant"])))
    path = G.folder(VIEW) / "moment.json"
    path.write_text(json.dumps({"view": VIEW, "second": seconds, "seed": seed, "animals": out}))
    exr_path = points_exr(world.points)
    print(f"{path}: {len(out)} animals at {seconds:g} s; {exr_path.name}: {world.points.shape[1]} fingers", flush=True)
    return path


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    what = a[0] if a else ""
    if what == "shell":
        shell()
    elif what == "moment":
        moment(float(a[1]) if len(a) > 1 else 40.0)
    elif what == "numbers":
        print(json.dumps(numbers(), indent=1))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
