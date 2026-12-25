"""The penguins' world for Unreal's stills: what the plug-in would place, from the view's own world (no switch record needed, unlike scene_glb.moment).

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_engine moment --at 245 --seed 2      # <workspace>/assets/penguins/moment.json: level(screen, "moment")
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_engine strip --at 245 --seed 2       # the spec's pose "strip": level("south-screen", "strip")
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_engine busy --from 200 --to 320 --seed 2   # which seconds have birds near each window
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_engine tape --at 476 --seconds 10 --seed 2  # tape.bin/json: aq_penguins_play's film and clip

moment: every bird at that second, as the wire carries it (scene_glb._drawn: SMSchool.cpp's own rules), seen from the standing eye's windows.
strip: the bird that beats hardest under water in the second after --at, at six moments a fifteenth of a second apart (a stroke), each with its own record
(pose, wings, legs, coat), its pitch and bank, turned to cross the view, set out in a grid 2 m behind the left TV's glass: one still shows whether the one soft skin holds over the stroke in
the engine (shoulders, hips, the joint skin), beside the processor's films of the same records. The spec is penguins_spec.py's: run this after it.
"""
from __future__ import annotations

import argparse
import json

import numpy as np

from aquarium.service import panes
from aquarium.service import protocol as P
from aquarium.service.world import penguins as PW
from aquarium.service.world.base import DT
from aquarium.tools import scene_glb as G

EYE = dict(scale=1.0, eye_back=1.5, eye_drop=0.065, strength=0.0)       # the scene file's eye (owner, 24 Dec, 09:35)


def world(seed: int):
    return PW.World(None, seed=seed, views=panes.as_views(panes.panes(**EYE)))


def drawn(w) -> list[dict]:
    """Every bird the message carries, as the plug-in places it."""
    raw = w.message(1, 0.0, 1)
    raw = raw if isinstance(raw, (bytes, bytearray)) else b"".join(raw)
    h = P.unpack_header(bytes(raw[:P.HEADER_BYTES]))
    _, groups = P.unpack_state(h, bytes(raw[P.HEADER_BYTES:P.HEADER_BYTES + h.size]))
    rows, who = {r["id"]: r for r in w.cast.control_list()}, {int(r["slot"]): r for r in w.cast.roster()}
    out = []
    for species, first, rec in groups:
        for i, r in enumerate(rec):
            slot = who.get(first + i)
            if slot is None or r["flags"] & P.HIDDEN:
                continue
            out.append({**G._drawn(rows[species]["mesh"], r, float(slot["scale"]), int(slot["seed"]) / 2 ** 32, int(slot["variant"])),
                        "slot": first + i, "amp": int(r["amp"])})
    return out


def run_to(w, seconds: float) -> None:
    for _ in range(round(seconds / DT)):
        w.step()


def moment(at: float, seed: int) -> None:
    w = world(seed)
    run_to(w, at)
    out = [{"mesh": a["mesh"], "row": a["row"]} for a in drawn(w)]
    path = G.folder("penguins") / "moment.json"
    path.write_text(json.dumps({"view": "penguins", "second": at, "seed": seed, "animals": out}))
    print(f"{path}: {len(out)} birds at {at:g} s")


def strip(at: float, seed: int, n: int = 6, every: float = 1 / 15) -> None:
    w = world(seed)
    run_to(w, at)
    ticks = round(every / DT)
    seen = []
    for _ in range(60):                                            # the second after: who beats hardest under water
        w.step()
        seen.append({a["slot"]: a for a in drawn(w)})
    under = lambda a: a["row"][2] < 40.0                           # noqa: E731  Z cm: the surface is at 68
    score = {}
    for frame in seen:
        for s, a in frame.items():
            score[s] = score.get(s, 0) + (a["amp"] if under(a) else -1000)
    slot = max(score, key=score.get)
    w = world(seed)
    run_to(w, at)
    poses = []
    for i in range(n):
        for _ in range(ticks):
            w.step()
        a = next(b for b in drawn(w) if b["slot"] == slot)
        row = list(a["row"])
        col, line = i % 2, i // 2                                    # two across, three down, in time order
        row[0], row[1], row[2] = 220.0, -199.0 + (col - .5) * 80.0, 35.0 - line * 50.0
        row[4] = 95.0                                                # crossing the view, as the hero; its own pitch and roll (the bank) kept
        poses.append({"mesh": a["mesh"], "row": row})
    spec = G.folder("penguins") / "penguins.json"
    d = json.loads(spec.read_text())
    d.setdefault("poses", {})["strip"] = poses
    spec.write_text(json.dumps(d, indent=1))
    print(f"{spec}: pose 'strip', bird {slot} from {at:g} s, {n} moments {every:.3f} s apart, amp {[round(p['row'][9] * 255) for p in poses]}")


WARM = 30                                                          # frames played before Movie Render Queue keeps one: the engine's history fills from real movement


def tape(at: float, seconds: float, seed: int) -> None:
    """Every bird as the plug-in would place it, 60 frames a second (one world tick a frame) from `at` - WARM / 60 for `seconds`, for aq_penguins_play.py
    (the motion check and the clip): <workspace>/assets/penguins/tape.bin (float32 frames x birds x row) and tape.json. A row is G._drawn's
    ([x y z cm, pitch yaw roll, size, floats]), with each float's `before` the last frame's `now`, as SMSchool.cpp keeps them; a bird not drawn in a frame
    has size 0. Both windows look into one pool, so one tape serves either TV."""
    w = world(seed)
    run_to(w, max(at - WARM / 60, 0.0))
    frames = WARM + int(round(seconds * 60))
    seen = []
    for _ in range(frames):
        seen.append({a["slot"]: a for a in drawn(w)})
        w.step()
    slots = sorted({s for f in seen for s in f})
    first = {s: next(f[s] for f in seen if s in f) for s in slots}
    wide = len(first[slots[0]]["row"])
    data = np.zeros((frames, len(slots), wide), "<f4")
    last = {}
    for f, frame in enumerate(seen):
        for i, s in enumerate(slots):
            if s not in frame:
                row = list(last.get(s, first[s]["row"]))
                row[6] = 0.0
                data[f, i] = row
                continue
            row = np.array(frame[s]["row"], float)
            fl, prev = row[7:], np.array(last.get(s, frame[s]["row"]), float)[7:]
            fl[1:10:2] = prev[0:10:2]                               # the record's five: before = the last frame's now
            fl[13::2] = prev[12::2]                                 # k's three and the bird's own: the same
            row[7:] = fl
            data[f, i] = row
            last[s] = frame[s]["row"]
    out = G.folder("penguins")
    (out / "tape.bin").write_bytes(data.tobytes())
    (out / "tape.json").write_text(json.dumps({"view": "penguins", "from": at, "seed": seed, "warm": WARM, "frames": frames, "wide": wide,
                                               "who": [{"mesh": first[s]["mesh"], "slot": s} for s in slots]}))
    moving = np.abs(np.diff(data[:, :, :3], axis=0)).sum(-1).max(0)
    print(f"{out / 'tape.bin'}: {frames} frames, {len(slots)} birds, {wide} numbers each; seconds {at - WARM / 60:.2f} to {at + seconds:.2f}, seed {seed};"
          f" largest step in a frame {moving.max():.1f} cm")


def busy(first: float, last: float, seed: int) -> None:
    """For each second: how many birds are within 2.5 m of each window's glass and under water."""
    w = world(seed)
    run_to(w, first)
    for s in np.arange(first, last, 1.0):
        a = drawn(w)
        near = {k: sum(1 for b in a if b["row"][2] < 40 and b["row"][0] < 250 and abs(b["row"][1] - y) < 150) for k, y in (("left", -199), ("right", 199))}
        print(f"{s:6.0f} s  {len(a):2d} drawn  near left {near['left']}  near right {near['right']}")
        run_to(w, 1.0)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["moment", "strip", "busy", "tape"])
    ap.add_argument("--at", type=float, default=245.0)
    ap.add_argument("--from", dest="first", type=float, default=200.0)
    ap.add_argument("--to", type=float, default=320.0)
    ap.add_argument("--seed", type=int, default=2)
    ap.add_argument("--seconds", type=float, default=10.0)
    a = ap.parse_args(argv)
    if a.what == "moment":
        moment(a.at, a.seed)
    elif a.what == "strip":
        strip(a.at, a.seed)
    elif a.what == "tape":
        tape(a.at, a.seconds, a.seed)
    else:
        busy(a.first, a.to, a.seed)


if __name__ == "__main__":
    main()
