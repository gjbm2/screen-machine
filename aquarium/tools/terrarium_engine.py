"""What Unreal needs to draw the terrarium (aquarium/unreal/Python/aq_terrarium.py): the two enclosures' shells, the import rows and moments of the
world for stills. No Unreal and no graphics card. All of it goes into <workspace>/assets/terrarium/; how it went: aquarium/handover/wip/terrarium/together.md.

    PY="aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_engine"
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_export     # first: the meshes and maps (and terrarium_fish export, terrarium_frog export)
    $PY record                                  # tank_shell.json (both TVs' enclosures) and terrarium.json (what to import)
    $PY moments --at 40,70 --seed 2             # the world at those seconds, as the poses a, b: turtles, frogs, fish, the boa (and points.exr: its line at a)

The enclosures are the world's own (terrarium.py builds them with TS.terrarium(depth, water) from the scene file), with two changes that only the
picture sees: the back and the ends are "none", because this view draws its own walls (SM_Terrarium_Wall_*: bark and earth, with the moss on
them), and the lamps are the scene file's, tank by tank ([u, y above the glass's middle, behind the glass, power]).

The set's meshes are in each enclosure's own frame, whose origin is the MIDDLE of the glass (terrarium_set.py); the shell's is the middle of the
picture's bottom edge. aq_terrarium.py places a set mesh at the shell's (0, height / 2, 0).
"""
from __future__ import annotations

import argparse
import json
import re
import struct

import numpy as np

from aquarium.service import panes
from aquarium.service import protocol as P
from aquarium.service.world import tank_shell as TS
from aquarium.tools import scene_glb as G
from aquarium.tools import tank_shell_export as TE

VIEW, OUT = "terrarium", G.folder("terrarium")
TVS = ("south-screen", "north-screen")
SET = {"Log": "Log", "Ground_South": "Ground_South", "Ground_North": "Ground_North", "Litter_South": "Litter", "Litter_North": "Litter",
       "Limbs_South": "Bark", "Limbs_North": "Bark", "Rocks_South": "Stone", "Rocks_North": "Stone", "Wall_South": "Wall_South", "Wall_North": "Wall_North",
       "Plants_South": "Leaves", "Plants_North": "Leaves", "Moss_South": "Moss", "Moss_North": "Moss"}      # mesh -> its maps and material (SM_/T_Terrarium_)
MAPS = sorted(set(SET.values()) | {"Turtle", "Boa"})
WHERE = {"Log": "south-screen", **{k: "south-screen" if k.endswith("South") else "north-screen" for k in SET if k != "Log"}}


def the_panes() -> dict:
    return panes.panes(**G.eye(G.scene_file(VIEW)))


def shells() -> dict:
    sc = G.scene_file(VIEW)
    out = {}
    for t in sc["tanks"]:
        s = TS.terrarium(depth=t["shell"]["depth"], water=sc["water_share"], back="none", ends=("none", "none"))
        h, wl = s.height, sc["water_share"] * s.height
        lamps = tuple(TS.Lamp(x=u, z=-d, above=round(h / 2 + y - wl, 4), length=.06, width=.06, cone=70, power=pw) for u, y, d, pw in t["lamps"])
        out[t["screen"]] = TS.with_(s, lamps=lamps)
    return out


def record() -> None:
    f = TE.write(VIEW, "Terrarium", shells(), the_panes())
    print(f, TE.counts(json.loads(f.read_text())))
    spec()


def numbers() -> dict:
    """What the materials fill their shaders' @NAMES@ with: the same numbers terrarium_move_check.py checks them with."""
    from aquarium.tools import terrarium_move_check as MC
    from aquarium.tools import terrarium_turtle as TU
    fish = json.loads((OUT / "fish-rows.json").read_text())
    return {"turtle": TU.shader_numbers(), "frog": MC.frog_numbers(), "boa": MC.boa_numbers(MC.boa_still()[4]), **fish["numbers"]}


def spec(poses=None) -> None:
    fish, kept = json.loads((OUT / "fish-rows.json").read_text()), OUT / "moments.json"
    meshes = {"SM_Terrarium_Turtle": dict(material="Turtle", uv_sets=5, nanite=False, wpo_cm=16),
              "SM_Terrarium_Frog": dict(material="Frog", uv_sets=4, nanite=False, wpo_cm=3),
              "SM_Terrarium_Frog_v1": dict(material="Frog", uv_sets=4, nanite=False, wpo_cm=3),      # its second look is its own file (other colours on the points)
              "SM_Terrarium_Boa": dict(material="Boa", uv_sets=3, nanite=False, wpo_cm=200),
              **{f"SM_Terrarium_{k}": dict(material=v, nanite=True, uv_sets=1) for k, v in SET.items()}}
    maps = {f"T_Terrarium_{m}_{c}": (f"T_Terrarium_{m}_{c}.png", kind) for m in MAPS for c, kind in (("C", "color"), ("N", "normal"), ("R", "linear"))}
    meshes.update(fish["meshes"])                                           # the fish: terrarium_fish.py's rows, in write_spec's own words
    maps.update({k: tuple(v) for k, v in fish["maps"].items()})
    poses = poses if poses is not None else json.loads(kept.read_text()) if kept.is_file() else {}
    for a in (a for many in poses.values() for a in many):                 # a look with no file of its own is drawn as the first (the plug-in's and the level's rule; write_spec's pose check does not know it)
        if a["mesh"] not in meshes and re.sub(r"_v\d+$", "", a["mesh"]) in meshes:
            a["mesh"] = re.sub(r"_v\d+$", "", a["mesh"])
    G.write_spec(VIEW, meshes=meshes, maps=maps, numbers=numbers(), poses=poses)


def world(seed: int):
    from aquarium.service.world.terrarium import World
    return World(None, seed, panes.as_views(the_panes()))


def drawn(w) -> list[dict]:
    raw = w.message(1, w.t, 1)
    raw = bytes(raw if isinstance(raw, (bytes, bytearray)) else b"".join(raw))
    h = P.unpack_header(raw[:P.HEADER_BYTES])
    rows, who = {r["id"]: r for r in w.cast.control_list()}, {int(r["slot"]): r for r in w.cast.roster()}
    out = []
    for s, first, rec in P.unpack_state(h, raw[P.HEADER_BYTES:P.HEADER_BYTES + h.size])[1]:
        for i, r in enumerate(rec):
            if r["flags"] & P.HIDDEN or first + i not in who:
                continue
            q = who[first + i]
            out.append(G._drawn(rows[s]["mesh"].rsplit("/", 1)[-1], r, float(q["scale"]), int(q["seed"]) / 2 ** 32, int(q["variant"])))
    return out


def exr(path, a: np.ndarray) -> None:
    """An OpenEXR file of 32-bit floats, one scan line a block, not compressed: a [high, wide, RGBA] (the jellies' writer's way)."""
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
    lines = np.ascontiguousarray(a[:, :, ::-1].transpose(0, 2, 1), "<f4")
    path.write_bytes(head + at.astype("<u8").tobytes() + b"".join(struct.pack("<ii", y, line) + lines[y].tobytes() for y in range(high)))


def points(w) -> np.ndarray:
    """The plug-in's points as they would be in this moment: the boa's line in row 0, and again in row 80 (the frame before: nothing moves in a still)."""
    out = np.zeros((160, 64, 4), np.float32)
    if w.boa:
        P, r = w.boa.line(64)
        out[0] = out[80] = np.column_stack([-100 * P[:, 2], 100 * P[:, 0], 100 * P[:, 1], 100 * r])
    return out


def moments(at: list[float], seed: int) -> None:
    w, poses = world(seed), {}
    for name, t in zip("abcdefgh", sorted(at)):
        while w.t < t:
            w.step()
        poses[name] = drawn(w)
        if name == "a":
            exr(OUT / "points.exr", points(w))
        print(name, f"{w.t:.1f} s, seed {seed}: {len(poses[name])} animals", flush=True)
    (OUT / "moments.json").write_text(json.dumps(poses))
    spec(poses)


WARM = 30                                          # frames played before Movie Render Queue keeps one: the engine's history fills from real movement


def tape(at: float, seconds: float, seed: int, screen: str, ask: str = "") -> None:
    """One TV's animals as the record gives them, 60 frames a second, for aq_terrarium_play.py (the motion check and the clip; planted's way, written
    again for this world): per frame and animal its place (Unreal cm), quaternion, the record's five (phase, amp, bend, pect, pamp), k's three and its
    own numbers, each as the material gets them. An animal belongs to the TV whose tank is nearest across. For the left TV also points.exr from the
    first kept frame, so that the boa's body (a moment's points in a still or clip) and its head (the record) are of the same moment (then the boa's
    material is made again, `materials(['boa'])`, before the clip). ask: an event asked of the world at
    the start of the warm-up (as the climbs harness asks `turtle_climb`), or nothing."""
    w = world(seed)
    shell = json.loads((OUT / "tank_shell.json").read_text())["screens"]
    across = {s: 100.0 * float(v["origin"][0]) for s, v in shell.items()}
    while w.t < at - WARM / 60 - 1e-6:
        w.step()
    if ask:
        print("asked:", ask, w.event(ask))
    if screen == "south-screen":                         # the boa's TV only: points.exr is also what MI_Terrarium_BoaStill imports for moment a's stills
        exr(OUT / "points.exr", points(w))
    who, frames = {int(r["slot"]): r for r in w.cast.roster()}, WARM + int(seconds * 60)
    rows = {r["id"]: r for r in w.cast.control_list()}
    cast, keep, data, wide = [], None, [], 0
    for f in range(frames):
        raw = w.message(1, w.t, 1)
        raw = bytes(raw if isinstance(raw, (bytes, bytearray)) else b"".join(raw))
        h = P.unpack_header(raw[:P.HEADER_BYTES])
        groups = P.unpack_state(h, raw[P.HEADER_BYTES:P.HEADER_BYTES + h.size])[1]
        if keep is None:
            keep = []
            for s, first, rec in groups:
                for i, r in enumerate(rec):
                    y = float(r["p"][1])
                    if r["flags"] & P.HIDDEN or first + i not in who or min(across, key=lambda q: abs(across[q] - y)) != screen:
                        continue
                    q = who[first + i]
                    v = int(q["variant"])
                    keep.append((s, i))
                    cast.append({"mesh": rows[s]["mesh"].rsplit("/", 1)[-1] + (f"_v{v}" if v else ""), "scale": float(q["scale"]),
                                 "seed": int(q["seed"]) / 2 ** 32, "variant": v})
            wide = 15 + max([len(rec[0]["x"]) for s, _, rec in groups if "x" in rec.dtype.names and len(rec) and any(k[0] == s for k in keep)] or [0])
        by = {s: rec for s, _, rec in groups}
        out = np.zeros((len(keep), wide))
        for n, (s, i) in enumerate(keep):
            r = by[s][i]
            q = np.array(r["q"], float)
            own = np.array(r["x"], float) / 127 if "x" in r.dtype.names else np.zeros(0)
            row = np.concatenate([np.array(r["p"], float), q / np.linalg.norm(q), [r["phase"] / 65536, r["amp"] / 255, r["bend"] / 127, r["pect"] / 65536, r["pamp"] / 255],
                                  np.array(r["k"], float) / 127, own])
            out[n, :len(row)] = row
        data.append(out)
        w.step()
    data = np.array(data, "<f4")
    (OUT / "tape.bin").write_bytes(data.tobytes())
    (OUT / "tape.json").write_text(json.dumps({"screen": screen, "from": at, "seed": seed, "warm": WARM, "frames": frames, "wide": int(data.shape[2]), "who": cast,
                                               "ask": ask}))
    print(f"{OUT / 'tape.bin'}: {frames} frames, {len(cast)} animals, {data.shape[2]} numbers each; {screen}, seconds {at - WARM / 60:.1f} to {w.t:.1f}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("do", choices=("record", "spec", "moments", "tape"))
    ap.add_argument("--at", default="40,70")
    ap.add_argument("--seed", type=int, default=2)
    ap.add_argument("--seconds", type=float, default=10)
    ap.add_argument("--screen", default="south-screen")
    ap.add_argument("--ask", default="")
    a = ap.parse_args()
    if a.do == "record":
        record()
    elif a.do == "spec":
        spec()
    elif a.do == "tape":
        tape(float(a.at), a.seconds, a.seed, a.screen, a.ask)
    else:
        moments([float(v) for v in a.at.split(",")], a.seed)


if __name__ == "__main__":
    main()
