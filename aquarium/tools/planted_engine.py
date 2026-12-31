"""What Unreal needs to draw the planted tanks (aquarium/unreal/Python/aq_planted.py): the shells, the import rows and moments of the world for stills.
No Unreal and no graphics card. All of it goes into <workspace>/assets/planted/; how it went: aquarium/handover/wip/planted/together.md.

    PY="aquarium/tools/builder_cpu.sh python -m aquarium.tools.planted_engine"
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.planted_export     # first: the meshes, the maps and shapes.json
    $PY record                                  # tank_shell.json (both TVs' tanks) and planted.json (what to import), from shapes.json
    $PY moments --at 40,55 --seed 5             # the world at those seconds, as the poses a, b: every discus, tetra and the falling leaves
    $PY tape --at 40 --seconds 10 --seed 5 --screen south-screen     # one TV's animals, 60 frames a second, for aq_planted_play.py's film() and clip()

Every number of the tanks is in aquarium/scene/planted.json ("shell" of each tank), the world's: the shells here are those, so the engine's tank is the
world's tank. The poses "hand" are the shapes stage's own picture of the discus (planted_shapes.CAST), for a still with the hero posed before the world is asked.
"""
from __future__ import annotations

import argparse
import json

import numpy as np

from aquarium.service import panes
from aquarium.service import protocol as P
from aquarium.service.world import tank_shell as TS
from aquarium.tools import scene_glb as G
from aquarium.tools import tank_shell_export as TE

VIEW, OUT = "planted", G.folder("planted")


def the_panes() -> dict:
    return panes.panes(**G.eye(G.scene_file(VIEW)))


def shells() -> dict:
    return {t["screen"]: TS.read(t["shell"]) for t in G.scene_file(VIEW)["tanks"]}


def record() -> None:
    f = TE.write(VIEW, "Planted", shells(), the_panes())
    print(f, TE.counts(json.loads(f.read_text())))
    spec()


def by_hand() -> list[dict]:
    """The shapes stage's seven discus where its picture of the left TV has them, mid-stroke."""
    from aquarium.tools.planted_shapes import CAST
    from aquarium.tools.planted_discus import LOOKS
    rec = json.loads((OUT / "tank_shell.json").read_text())
    names = list(LOOKS)
    out = []
    for i, (n, metres, at, yaw, pitch, roll) in enumerate(CAST):
        v = names.index(n)
        out.append(G.pose("SM_Planted_Discus", np.array(rec["screens"]["south-screen"]["origin"]) + at, metres, yaw, pitch, roll, phase=(i * .37) % 1, amp=.10,
                          bend=float(.25 * np.sin(2.4 * i)), pect=(i * .29) % 1, pamp=.45, k=(.3 * np.sin(i), -.3 * np.sin(i), .1), x=(0, 0, .5, .6, 0), seed=(i * .618) % 1, variant=v))      # x: the fins' two, bars, fins raised, press
    return out


def spec(poses=None) -> None:
    d, kept = json.loads((OUT / "shapes.json").read_text()), OUT / "moments.json"
    G.write_spec(VIEW, meshes=d["meshes"], maps={k: tuple(v) for k, v in d["maps"].items()}, numbers=d["numbers"],
                 poses={"hand": by_hand(), **(poses if poses is not None else json.loads(kept.read_text()) if kept.is_file() else {})})


def world(seed: int):
    from aquarium.service.world.planted import World
    return World(None, seed, panes.as_views(the_panes()))


def drawn(w) -> list[dict]:
    raw = bytes(w.message(1, w.t, 1))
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


def moments(at: list[float], seed: int) -> None:
    w, poses = world(seed), {}
    for name, t in zip("abcdefgh", sorted(at)):
        while w.t < t:
            w.step()
        poses[name] = drawn(w)
        print(name, f"{w.t:.1f} s, seed {seed}: {len(poses[name])} animals", flush=True)
    (OUT / "moments.json").write_text(json.dumps(poses))
    spec(poses)


WARM = 30                                          # frames played before Movie Render Queue keeps one: the engine's history fills from real movement


def tape(at: float, seconds: float, seed: int, screen: str) -> None:
    """The recording of one TV's animals for aq_planted_play.py (the goldfish's and cichlid's way, written again here for this world): per frame and
    animal its place (Unreal cm), quaternion, the record's five, k's three and its own numbers, each as the material gets them. 60 frames a second, as live.
    An animal belongs to the TV whose tank origin is nearest across (the two tanks stand well apart); one hidden at the first frame is left out."""
    w = world(seed)
    shell = json.loads((OUT / "tank_shell.json").read_text())["screens"]
    across = {s: 100.0 * float(v["origin"][0]) for s, v in shell.items()}           # Unreal Y of each tank's middle
    while w.t < at - WARM / 60 - 1e-6:
        w.step()
    who, frames = {int(r["slot"]): r for r in w.cast.roster()}, WARM + int(seconds * 60)
    rows = {r["id"]: r for r in w.cast.control_list()}
    cast, keep, data, wide = [], None, [], 0
    for f in range(frames):
        raw = bytes(w.message(1, w.t, 1))
        h = P.unpack_header(raw[:P.HEADER_BYTES])
        groups = P.unpack_state(h, raw[P.HEADER_BYTES:P.HEADER_BYTES + h.size])[1]
        wide = max(wide, 15 + max((len(rec[0]["x"]) if "x" in rec.dtype.names and len(rec) else 0) for _, _, rec in groups))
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
    (OUT / "tape.json").write_text(json.dumps({"screen": screen, "from": at, "seed": seed, "warm": WARM, "frames": frames, "wide": int(data.shape[2]), "who": cast}))
    print(f"{OUT / 'tape.bin'}: {frames} frames, {len(cast)} animals, {data.shape[2]} numbers each; {screen}, seconds {at - WARM / 60:.1f} to {w.t:.1f}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("do", choices=("record", "spec", "moments", "tape"))
    ap.add_argument("--at", default="40,55")
    ap.add_argument("--seed", type=int, default=5)
    ap.add_argument("--seconds", type=float, default=10)
    ap.add_argument("--screen", default="south-screen")
    a = ap.parse_args()
    if a.do == "record":
        record()
    elif a.do == "spec":
        spec()
    elif a.do == "tape":
        tape(float(a.at), a.seconds, a.seed, a.screen)
    else:
        moments([float(v) for v in a.at.split(",")], a.seed)


if __name__ == "__main__":
    main()
