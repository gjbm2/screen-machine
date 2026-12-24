"""What Unreal needs to draw the cichlid tanks (aquarium/unreal/Python/aq_cichlid.py): the shells, the import rows, moments of the world for stills and a
recording of it for a clip. No Unreal and no graphics card. All of it goes into <workspace>/assets/cichlid/; how it went: aquarium/handover/wip/cichlid/engine.md.

    PY="aquarium/tools/builder_cpu.sh python -m aquarium.tools.cichlid_engine"
    $PY record                                  # tank_shell.json (both TVs' tanks, and the close cameras) and cichlid.json (what to import), from shapes.json
    $PY moments --at 40,55,70 --seed 1          # the world at those seconds, as the poses a, b, c
    $PY scan --at 20 --seconds 120              # which seconds of the world are busy, for each TV: how many fish are under way in open view
    $PY tape --at 60 --seconds 12 [--screen south-screen]       # that stretch, 60 a second, for film() and clip(): tape.json, tape.bin

Every number of the scene is in aquarium/scene/cichlid.json, the world's builder's file. LIGHT below is this stage's own: what the stills asked for.
"""
from __future__ import annotations

import argparse
import copy
import json

import numpy as np

from aquarium.service import panes
from aquarium.service import protocol as P
from aquarium.service.world import tank_shell as TS
from aquarium.tools import scene_glb as G
from aquarium.tools import tank_shell_export as TE

VIEW, OUT = "cichlid", G.folder("cichlid")
# laid over each tank's `shell` of the scene file
LIGHT = {"ruffle": .085, "ends": ["painted", "painted"], "meniscus": .0002, "paint": [.010, .020, .068], "veil": [.005, .009, .018],
         "lamps": [{"above": .45, "z": -.34, "length": 1.12, "width": .04, "colour": [.96, .985, 1.0], "power": 2.4},
                   {"above": .55, "z": -.28, "length": .05, "width": .05, "colour": [1.0, .98, .94], "power": 1.15}]}     # the bar, and a small bright one, whose net of light runs over sand and stones
UNDER = .024                     # m: the shell's own bed lies this far below the sand of the set, which dips under the stones
# windows of a TV's glass for a nearer still: x0, x1 from the glass's middle and y0 above its bottom edge, metres; a third of the glass at 1280 across is the TV's own pixels
CLOSE = {"south-close": ("south-screen", -.45, .10, .28), "north-close": ("north-screen", -.10, .45, .28), "south-foot": ("south-screen", .10, .65, 0.0)}
WARM = 90                        # frames of the recording that the engine warms up on: the water and the fish move already


def the_panes() -> dict:
    return panes.panes(**G.eye(G.scene_file(VIEW)))


def shells() -> dict:
    """The tanks as Unreal draws them."""
    from aquarium.service.world.cichlid import read
    out = {}
    for t in read()["tanks"]:
        s = {**copy.deepcopy(t["shell"]), **LIGHT}
        out[t["screen"]] = TS.read(s)
    return out


def part_of(pane: dict, x0: float, x1: float, y0: float) -> dict:
    """The same eye looking at a part of the glass."""
    ll, lr, ul = (np.asarray(pane[k], float) for k in ("ll", "lr", "ul"))
    w, h = np.linalg.norm(lr - ll), np.linalg.norm(ul - ll)
    a, b = (lr - ll) / w, (ul - ll) / h
    at, tall = ll + a * (w / 2), (x1 - x0) * h / w
    return {**pane, "ll": at + a * x0 + b * y0, "lr": at + a * x1 + b * y0, "ul": at + a * x0 + b * (y0 + tall)}


def record() -> None:
    p = the_panes()
    f = TE.write(VIEW, "Cichlid", shells(), p)
    rec = json.loads(f.read_text())
    for e in rec["screens"].values():                                   # only the shell's bed goes down: its mirrors still take the bed to be where the sand is
        e["lights"] = [l for l in e["lights"] if l["which"][:2] != [1, 2]]       # a lamp each costs some 2 ms on the P4000: the small one's light off the front glass is not worth that
        e["line"][2] += 3.0                                             # the shell's line of glints along the waterline is a row of white dashes on the picture's top edge: out of the picture
        for row in e["solids"]:
            if row[-1] == TE.GRAINS:
                row[2] -= 100 * UNDER
            elif row[8] < .01:                                          # the ruled dark line along an end wall's top: the wall goes on up in its place, as the back wall does
                row[2], row[8], row[9:12] = row[2] + 1.0, .024, LIGHT["paint"]
    for name, (screen, *window) in CLOSE.items():
        rec["cameras"][name] = TE.camera(part_of(p[screen], *window))
    f.write_text(json.dumps(rec, indent=1))
    print(f, TE.counts(rec))
    spec()


LOOKS = {"cobalt": "Cobalt", "barred": "Cobalt_v1", "pale": "Cobalt_v2", "red": "Red", "demasoni": "Demasoni", "junior": "Demasoni_v1", "lab": "Lab"}


def by_hand() -> list[dict]:
    """The shapes stage's thirty fish, where its pictures of the two TVs have them: for a look before the world has been asked."""
    from aquarium.tools.cichlid_shapes import CAST
    rec = json.loads((OUT / "tank_shell.json").read_text())
    return [G.pose(f"SM_Cichlid_{LOOKS[n]}", np.array(rec["screens"][tv]["origin"]) + at, metres, yaw, pitch, phase=(i * .37) % 1, amp=.3, bend=float(np.sin(i * 2.4) * .28), pect=(i * .29) % 1, pamp=.5,
                   k=(.25, .15, .1), x=(0, 0, .3 if n in ("pale", "junior") else .85, .35), seed=(i * .618) % 1)
            for tv, rows in CAST.items() for i, (n, metres, at, yaw, pitch) in enumerate(rows)]


def spec(poses=None) -> None:
    d, kept = json.loads((OUT / "shapes.json").read_text()), OUT / "moments.json"
    for m in d["meshes"].values():
        m["lods"] = [tuple(q) for q in m.get("lods", [])]
        if not m["lods"]:
            m.pop("lods")
    G.write_spec(VIEW, meshes=d["meshes"], maps={k: tuple(v) for k, v in d["maps"].items()}, numbers=d["numbers"],
                 poses={"hand": by_hand(), **(poses if poses is not None else json.loads(kept.read_text()) if kept.is_file() else {})})


def world(seed: int):
    from aquarium.service.world.cichlid import World
    return World(None, seed, panes.as_views(the_panes()))


def groups(w):
    raw = bytes(w.message(1, w.t, 1))
    h = P.unpack_header(raw[:P.HEADER_BYTES])
    rows = {r["id"]: r for r in w.cast.control_list()}
    return [(rows[s], first, rec.copy()) for s, first, rec in P.unpack_state(h, raw[P.HEADER_BYTES:P.HEADER_BYTES + h.size])[1]]


def drawn(w) -> list[dict]:
    who = {int(r["slot"]): r for r in w.cast.roster()}
    return [G._drawn(row["mesh"], r, float(who[first + i]["scale"]), int(who[first + i]["seed"]) / 2 ** 32, int(who[first + i]["variant"]))
            for row, first, rec in groups(w) for i, r in enumerate(rec) if not r["flags"] & P.HIDDEN]


def moments(at: list[float], seed: int) -> None:
    w, poses = world(seed), {}
    for name, t in zip("abcdefgh", sorted(at)):
        while w.t < t:
            w.step()
        poses[name] = drawn(w)
        print(name, f"{w.t:.1f} s, seed {seed}: {len(poses[name])} fish;", sorted(w.doing().values()), flush=True)
    (OUT / "moments.json").write_text(json.dumps(poses))
    spec(poses)


def scan(at: float, seconds: float, seed: int) -> None:
    """Every second: how many of a TV's fish no stone hides, how many of those are under way, and what they do."""
    from aquarium.service.world.cichlid import hidden
    w = world(seed)
    eyes = [np.asarray(the_panes()[t["screen"]]["eye"], float) for t in w.scene["tanks"]]
    while w.t < at:
        w.step()
    for _ in range(int(seconds)):
        X0 = w.b.X.copy()
        for _ in range(60):
            w.step()
        gone, words = np.linalg.norm(w.b.X - X0, axis=1) / w.L, w.doing()
        line = []
        for k, eye in enumerate(eyes):
            mine = np.where(w.tank == k)[0]
            seen = mine[~hidden(w, eye, w.b.X[mine])]
            near = -(w.b.X[seen, 2] - w.origin[k][2])
            line.append(f"{w.scene['tanks'][k]['screen'][:5]}: seen {len(seen):2d} moving {(gone[seen] > .5).sum():2d} near {(near < .2).sum():2d} "
                        + ",".join(sorted(words[i] for i in seen if words.get(i) in ("sees off", "shows", "flees", "gives way", "darts"))))
        print(f"{w.t:6.1f}  " + "  |  ".join(line), flush=True)


def tape(at: float, seconds: float, seed: int, screen: str) -> None:
    """The recording of one TV's fish: per frame and fish x y z cm, quaternion, the record's five, k's three, x's four."""
    w = world(seed)
    k = [t["screen"] for t in w.scene["tanks"]].index(screen)
    while w.t < at - WARM / 60 - 1e-6:
        w.step()
    who, frames = {int(r["slot"]): r for r in w.cast.roster()}, WARM + int(seconds * 60)
    cast, data = [], []
    for f in range(frames):
        rows = []
        for row, first, rec in groups(w):
            mine = [i for i in range(len(rec)) if w.tank[first + i] == k]
            if not f:
                cast += [{"mesh": row["mesh"] + (f"_v{v}" if (v := int(who[first + i]["variant"])) else ""), "scale": float(who[first + i]["scale"]),
                          "seed": int(who[first + i]["seed"]) / 2 ** 32, "variant": v} for i in mine]
            r = rec[mine]
            q = r["q"] / np.linalg.norm(r["q"].astype(float), axis=1, keepdims=True)
            rows.append(np.column_stack([r["p"], q, r["phase"] / 65536, r["amp"] / 255, r["bend"] / 127, r["pect"] / 65536, r["pamp"] / 255, r["k"] / 127, r["x"] / 127]))
        data.append(np.concatenate(rows))
        w.step()
    data = np.array(data, "<f4")
    (OUT / "tape.bin").write_bytes(data.tobytes())
    (OUT / "tape.json").write_text(json.dumps({"screen": screen, "from": at, "seed": seed, "warm": WARM, "frames": frames, "wide": data.shape[2], "who": cast}))
    print(f"{OUT / 'tape.bin'}: {frames} frames, {len(cast)} fish, {data.shape[2]} numbers each; {screen}, seconds {at - WARM / 60:.1f} to {w.t:.1f}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("do", choices=("record", "spec", "moments", "scan", "tape"))
    ap.add_argument("--at", default="40")
    ap.add_argument("--seconds", type=float, default=12)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--screen", default="south-screen")
    a = ap.parse_args()
    if a.do == "record":
        record()
    elif a.do == "spec":
        spec()
    elif a.do == "moments":
        moments([float(v) for v in a.at.split(",")], a.seed)
    elif a.do == "scan":
        scan(float(a.at), a.seconds, a.seed)
    else:
        tape(float(a.at), a.seconds, a.seed, a.screen)


if __name__ == "__main__":
    main()
