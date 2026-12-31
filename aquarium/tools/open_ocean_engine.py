"""What Unreal needs to draw the open ocean's own world (aquarium/unreal/Python/aq_open_ocean.py): moments of it for stills, and a recording for a clip.
No Unreal, no graphics card. All of it goes into <workspace>/assets/open-ocean/.

    PY="aquarium/tools/builder_cpu.sh python -m aquarium.tools.open_ocean_engine"
    $PY moments --at 30,60,90 --seed 1        # the world lives, and is kept at those seconds: moment.json (the first), and as poses a, b, c ...
    $PY double b [--times 2]                  # moment b with every fish there twice, a small way off: only to see how many it takes (pose `bx2`)
    $PY tape --at 60 --seconds 8 --seed 1     # that stretch of the world, 30 pictures a second, for level(..., "tape") and clip()
    $PY look b OUT.png [--screen north-screen]        # the moment drawn on the processor by the shaders' own text, without the surface
    $PY moments --at 90 --add --night 1               # a moment of the night's school (scene/open-ocean-day.yaml: night), beside those kept
    $PY tape --at 60 --seconds 6 --swell 6            # in a gale's swell (the breeze's `swell`, 1 = the scene's own): the school and the sharks heave with it

`moments` and `tape` end by writing open-ocean.json, which aq_scene.py reads. Then, as a job of the queue:
    scene_still --module aq_open_ocean --name ocean_a --steps level,still --size 2560x1440 --call "level=level('south-screen', 'b')"
"""
from __future__ import annotations

import argparse
import json
import re
import time

import numpy as np

from aquarium.service import protocol as P
from aquarium.tools import scene_glb as G

VIEW, RATE, WIDE = "open-ocean", 30, 4096
OUT = G.folder(VIEW)
OURS = {"/Game/Aquarium/BigTank/SM_BigTankBlacktip": "/Game/Aquarium/OpenOcean/SM_OpenOcean_Whaler"}      # the big tank's shark in this water: our own copy of the mesh

FISH = re.compile("Sardine|_Shoal")            # the sardine's mesh: one fish, or several drawn for each of the world's


def world(seed: int, scene=None, night: float = 0.0, swell: float = 1.0):
    """night: 0 day .. 1 night, as the service sets it; swell: the breeze's, 1 = the scene's own."""
    from aquarium.service import panes
    from aquarium.service.world.open_ocean import World
    w = World(None, seed, panes.as_views(panes.panes(**G.eye(G.scene_file(VIEW)))), night=night, scene=scene)
    w.water.swell = swell
    return w


def groups(w):
    """[(species row, first slot, its records)] as they would go to the plug-in."""
    raw = bytes(w.message(1, w.t, 1))
    h = P.unpack_header(raw[:P.HEADER_BYTES])
    rows = {r["id"]: r for r in w.cast.control_list()}
    return [(rows[s], first, rec.copy()) for s, first, rec in P.unpack_state(h, raw[P.HEADER_BYTES:P.HEADER_BYTES + h.size])[1]]


def drawn(w) -> list[dict]:
    """Every animal as an instance's row: scene_glb's rules, which are the plug-in's."""
    who = w.cast.roster()
    return [G._drawn(OURS.get(row["mesh"], row["mesh"]), r, float(who[first + i]["scale"]), int(who[first + i]["seed"]) / 2 ** 32, 0)
            for row, first, rec in groups(w) for i, r in enumerate(rec) if not r["flags"] & P.HIDDEN]


def kept() -> dict:
    f = OUT / "moments.json"
    return json.loads(f.read_text()) if f.is_file() else {}


def spec(poses=None, tape=None) -> None:
    """open-ocean.json. What is not given stays as it was."""
    f = OUT / f"{VIEW}.json"
    old = json.loads(f.read_text()) if f.is_file() else {}
    if not (OUT / "ambient.hdr").is_file():
        from aquarium.tools.open_water import ambient
        ambient(VIEW)
    scene = json.loads(json.dumps(G.scene_file(VIEW)))
    for s in scene["species"]:
        s["mesh"] = OURS.get(s["mesh"], s["mesh"])
    tape = tape or old.get("numbers", {}).get("tape")
    # the sardine is brought by aq_open_ocean.bring_fish, the shark copied inside Unreal: neither is a row here
    G.write_spec(VIEW, maps={"T_OpenOcean_Ambient": ("ambient.hdr", "hdr"), **({"T_OpenOcean_Tape": ("tape.exr", "hdr", "clamp")} if tape else {})},
                 numbers={"tape": tape} if tape else {}, poses=poses if poses is not None else old.get("poses", {}), waiting=("sardine", "shark"), scene=scene)


def moments(at: list[float], seed: int, scene=None, add=False, night=0.0, swell=1.0) -> None:
    w = world(seed, scene, night, swell)
    poses, begun = kept() if add else {}, time.time()
    for name, t in zip([c for c in "abcdefghijklmnop" if c not in poses], sorted(at)):
        while w.t < t:
            w.step()
        poses[name] = drawn(w)
        print(name, "%.0f s of the world, seed %d," % (w.t, seed), len(poses[name]), "animals;", w.report().get("school"), "%.0f s so far" % (time.time() - begun), flush=True)
    (OUT / "moments.json").write_text(json.dumps(poses))
    (OUT / "moment.json").write_text(json.dumps({"view": VIEW, "second": min(at), "seed": seed, "animals": poses[min(poses)]}))
    spec(poses)


def double(name: str, times: int) -> None:
    """More fish by eye alone: each again, up to two thirds of its length off, turned a little. No school lives like this."""
    poses, rng = kept(), np.random.default_rng(1)
    rows, more = poses[name], []
    for _ in range(times - 1):
        for a in rows:
            if FISH.search(a["mesh"]):
                r = list(a["row"])
                d = rng.normal(size=3)
                r[:3] = (np.array(r[:3]) + d / np.linalg.norm(d) * rng.uniform(5, 13)).round(3).tolist()
                r[3], r[4], r[5] = (float(r[k] + rng.normal(0, 3)) for k in (3, 4, 5))
                r[7] = r[8] = float(rng.random())
                r[17] = float(rng.random())
                more.append({"mesh": a["mesh"], "row": r})
    poses[f"{name}x{times}"] = rows + more
    (OUT / "moments.json").write_text(json.dumps(poses))
    spec(poses)
    print(f"{name}x{times}:", len(rows + more), "animals")


def tape(at: float, seconds: float, seed: int, scene=None, night=0.0, swell=1.0) -> None:
    from aquarium.tools.jellies_still import exr
    w = world(seed, scene, night, swell)
    while w.t < at:
        w.step()
    n, frames = w.cast.n, int(seconds * RATE)
    fish, sharks = w.cast.slots("sardine"), w.cast.slots("shark")
    base = (fish.stop + 1) // 2 * 2                                     # the sharks begin at an even place, two places each: their four texels lie side by side
    rows = -(-2 * (base + 2 * (sharks.stop - sharks.start)) // WIDE)
    out, places = np.zeros((frames, rows * WIDE, 4), np.float32), np.zeros((frames, n, 3), np.float32)
    for f in range(frames):
        for _ in range(60 // RATE if f else 0):
            w.step()
        for row, first, r in groups(w):
            i = np.arange(first, first + len(r))
            places[f, i] = r["p"]
            x = 2 * i if row["name"] == "sardine" else 2 * (base + 2 * (i - sharks.start))
            q = r["q"] / np.linalg.norm(r["q"].astype(float), axis=1, keepdims=True)
            if row["name"] == "sardine":                                # three numbers say a turn; the fourth's room takes the free place beside the fish (its k)
                q = np.where(q[:, 3:] < 0, -q, q)
                b = r["k"].astype(int) + 128
                q[:, 3] = np.where((r["k"] != 0).any(1), b[:, 0] | b[:, 1] << 8 | b[:, 2] << 16, 0)
            out[f, x, :3], out[f, x + 1] = r["p"], q
            if row["name"] == "sardine":
                bits = (r["phase"].astype(int) >> 6) | np.rint(r["amp"] / 255 * 15).astype(int) << 10 | (np.rint(r["bend"] / 127 * 15).astype(int) + 15) << 14 | np.rint(r["pamp"] / 255 * 31).astype(int) << 19
                out[f, x, 3] = bits
            else:
                out[f, x + 2, :3] = np.stack([r["phase"] / 65536, r["amp"] / 255, r["bend"] / 127], 1)
    exr(OUT / "tape.exr", out.reshape(frames * rows, WIDE, 4))
    mid = (places.max(0) + places.min(0)) / 2                           # each instance stands in the middle of its way, so that the engine culls and simplifies it as if it were there
    reach = float(np.linalg.norm(places - mid, axis=2).max())
    who = w.cast.roster()
    row = lambda i, k: [*(round(float(v), 1) for v in mid[i]), k, round(float(who[i]["scale"]), 5), round(int(who[i]["seed"]) / 2 ** 32, 5)]      # noqa: E731
    spec(tape={"wide": WIDE, "rows": rows, "frames": frames, "rate": RATE, "reach_cm": round(reach + 1, 1), "from": at, "seed": seed,
               "fish": [row(i, i) for i in range(fish.start, fish.stop)], "sharks": [row(i, base + 2 * k) for k, i in enumerate(range(sharks.start, sharks.stop))]})
    np.savez_compressed(OUT / "tape_places.npz", places=places)
    print("recorded", (rows * frames, WIDE), "%.0f MB," % (out.nbytes / 1e6), "the furthest goes %.0f cm;" % reach, w.report().get("school"))


def look(name: str, file: str, screen: str, size=(1280, 720)) -> None:
    from PIL import Image
    from aquarium.service import panes
    from aquarium.tools import open_ocean_fish as O
    f = panes.panes(**G.eye(G.scene_file(VIEW)))[screen]
    eye, glass = f["eye"], f["eye"][2] - f["mid"][2]
    r = np.array([a["row"] for a in kept()[name] if FISH.search(a["mesh"])])
    p = np.stack([r[:, 1], r[:, 2], -r[:, 0]], 1) / 100
    ax = O.axes(*np.radians([r[:, 4], r[:, 3], r[:, 5]]))
    pic = O.picture(p, ax, r[:, 6] * .18, eye, size, tan_half=f["width"] / 2 / glass, shift=((f["mid"][0] - eye[0]) / glass, (f["mid"][1] - eye[1]) / glass),
                    phase=r[:, 7], amp=r[:, 9], bend=r[:, 11], seed=r[:, 17], shade=r[:, 15], light=O.Sea(VIEW), glass=glass)
    Image.fromarray(O.srgb(pic)).save(file)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("do", choices=("moments", "double", "tape", "look", "spec"))
    ap.add_argument("names", nargs="*")
    ap.add_argument("--at", default="30")
    ap.add_argument("--seconds", type=float, default=8)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--times", type=int, default=2)
    ap.add_argument("--screen", default="south-screen")
    ap.add_argument("--scene", help="another scene file than the repo's")
    ap.add_argument("--add", action="store_true", help="moments: beside those that are kept")
    ap.add_argument("--night", type=float, default=0.0, help="0 day .. 1 night, as the service sets it")
    ap.add_argument("--swell", type=float, default=1.0, help="the breeze's swell, 1 = the scene's own")
    a = ap.parse_args()
    if a.do == "moments":
        moments([float(x) for x in a.at.split(",")], a.seed, a.scene, a.add, a.night, a.swell)
    elif a.do == "double":
        double(a.names[0], a.times)
    elif a.do == "tape":
        tape(float(a.at), a.seconds, a.seed, a.scene, a.night, a.swell)
    elif a.do == "look":
        look(a.names[0], a.names[1], a.screen)
    else:
        spec()


if __name__ == "__main__":
    main()
