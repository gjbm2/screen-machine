"""What Unreal needs to draw the goldfish tanks (aquarium/unreal/Python/aq_goldfish.py): the two tanks' shells, the import rows, a posed hero and moments of the
world for stills. No Unreal and no graphics card. All of it goes into <workspace>/assets/goldfish/; how it went: aquarium/handover/wip/goldfish/together.md.

    PY="aquarium/tools/builder_cpu.sh python -m aquarium.tools.goldfish_engine"
    $PY record                                  # tank_shell.json (both TVs' tanks and a close camera of each) and goldfish.json (what to import, with the poses)
    $PY moments --at 40,55 --seed 1             # the world at those seconds, as the poses a, b (kept in moments.json, joined to goldfish.json)
    $PY tape --at 30 --seconds 10 --screen south-screen     # one TV's fish, 60 a second, for aq_goldfish.film() and clip() (tape.bin, tape.json)

The meshes and maps themselves are goldfish_props.py's `export` (which runs goldfish_v2_fish.py's): run it first, alone in its job (1.7 GB at its peak), then `record`.
Every number of the scene is in aquarium/scene/goldfish.json. LIGHT below is laid over each tank's `shell` there for the engine: docs/AQUARIUM_PLATFORM.md,
"Light and tone" (light from above in pools, a back that falls into darkness, a bed no paler than .42). It is the first try, to be judged on the first still.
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

VIEW, NAME, OUT = "goldfish", "Goldfish", G.folder("goldfish")
MESH = f"/Game/Aquarium/{NAME}/SM_{NAME}_Common"
# laid over each tank's `shell`: a dark painted back, the bed under our gravel no paler than the engine allows, and one hood bar over most of the tank's length,
# a little nearer the glass than the middle (v2, 27 Dec: a home tank's hood, owner "lighting from a hood above"; v1 had a 0.9 m bar and a small spot: the same
# number of shadowing lights, 3 pieces and the 2 in the end panes' mirrors)
LIGHT = {"paint": [.055, .080, .095], "sand": [.40, .36, .29], "ruffle": .06, "veil": [.035, .045, .05]}
LAMPS = {"south-screen": [{"x": 0.0, "above": .30, "z": -.30, "length": 1.3, "width": .035, "cone": 60.0, "colour": [1.0, .98, .93], "power": 2.6}],
         "north-screen": [{"x": 0.0, "above": .30, "z": -.30, "length": 1.3, "width": .035, "cone": 60.0, "colour": [1.0, .98, .93], "power": 2.6}]}
# of each bar's pieces under water, only the middle one casts a shadow (28 Dec, the P4000 at 2560 x 1440: 26.7 -> 21.9 ms, the lights 8.3 -> 4.2; the
# bar's shadows are soft and look the same, goldfish_v3_s_all beside goldfish_v3_s_mid)
SHADOWED = "middle"
# a nearer still of each TV: x0, x1 from the glass's middle and y0 above its bottom edge, metres; the hero is posed in the first
CLOSE = {"south-close": ("south-screen", -.05, .50, .02), "north-close": ("north-screen", -.45, .10, .02)}
# the hero: a red-orange common cruising past over open gravel in the castle tank, 14 cm behind the glass, side on
HERO = {"tv": "south-screen", "at": (.22, .20, -.14), "length": .19, "yaw": 90.0, "pitch": -4.0, "look": 0}


def the_panes() -> dict:
    return panes.panes(**G.eye(G.scene_file(VIEW)))


def shells() -> dict:
    """Both tanks as Unreal draws them."""
    out = {}
    for t in G.scene_file(VIEW)["tanks"]:
        s = {**copy.deepcopy(t["shell"]), **LIGHT, "lamps": LAMPS[t["screen"]]}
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
    f = TE.write(VIEW, NAME, shells(), p)
    rec = json.loads(f.read_text())
    if SHADOWED == "middle":
        for sc in rec["screens"].values():
            for j in {l["which"][0] for l in sc["lights"]}:
                cast = [l for l in sc["lights"] if l["which"][0] == j and l["shadows"]]
                for i, l in enumerate(cast):
                    l["shadows"] = i == len(cast) // 2
    for name, (screen, *window) in CLOSE.items():
        rec["cameras"][name] = TE.camera(part_of(p[screen], *window))
    f.write_text(json.dumps(rec, indent=1))
    print(f, TE.counts(rec))
    spec()


def hero() -> list[dict]:
    """One fish posed by hand, for the first still with an animal."""
    rec = json.loads((OUT / "tank_shell.json").read_text())
    h = HERO
    at = np.array(rec["screens"][h["tv"]]["origin"]) + h["at"]
    return [G.pose(MESH + (f"_v{h['look']}" if h["look"] else ""), at, h["length"], h["yaw"], h["pitch"], phase=.3, amp=.4, pect=.3, pamp=.3, k=(-.1, -.1, .05), x=[0.0, 0.0], seed=.37)]


def spec(poses=None) -> None:
    d, kept = json.loads((OUT / "shapes.json").read_text()), OUT / "moments.json"
    for m in d["meshes"].values():
        m["lods"] = [tuple(q) for q in m.get("lods", [])]
        if not m["lods"]:
            m.pop("lods")
    G.write_spec(VIEW, meshes=d["meshes"], maps={k: tuple(v) for k, v in d["maps"].items()}, numbers=d["numbers"],
                 poses={"hero": hero(), **(poses if poses is not None else json.loads(kept.read_text()) if kept.is_file() else {})})


def world(seed: int):
    from aquarium.service.world.goldfish import World
    return World(None, seed, panes.as_views(the_panes()))


def drawn(w) -> list[dict]:
    raw = bytes(w.message(1, w.t, 1))
    h = P.unpack_header(raw[:P.HEADER_BYTES])
    rows = {r["id"]: r for r in w.cast.control_list()}
    who = {int(r["slot"]): r for r in w.cast.roster()}
    return [G._drawn(rows[s]["mesh"], r, float(who[first + i]["scale"]), int(who[first + i]["seed"]) / 2 ** 32, int(who[first + i]["variant"]))
            for s, first, rec in P.unpack_state(h, raw[P.HEADER_BYTES:P.HEADER_BYTES + h.size])[1] for i, r in enumerate(rec) if not r["flags"] & P.HIDDEN]


def moments(at: list[float], seed: int) -> None:
    w, poses = world(seed), {}
    for name, t in zip("abcdefgh", sorted(at)):
        while w.t < t:
            w.step()
        poses[name] = drawn(w)
        print(name, f"{w.t:.1f} s, seed {seed}: {len(poses[name])} fish", flush=True)
    (OUT / "moments.json").write_text(json.dumps(poses))
    spec(poses)


WARM = 30                                          # frames played before Movie Render Queue keeps one: the engine's history fills from real movement


def tape(at: float, seconds: float, seed: int, screen: str) -> None:
    """The recording of one TV's fish (as aq_cichlid's, read for the pattern): per frame and fish its place (Unreal cm), quaternion, the record's five,
    k's three and its own numbers (x), each as the material gets it (phase / 65536, k / 127 ...). The world steps 60 times a second, as live."""
    w = world(seed)
    k = [t["screen"] for t in w.scene["tanks"]].index(screen)
    while w.t < at - WARM / 60 - 1e-6:
        w.step()
    who, frames = {int(r["slot"]): r for r in w.cast.roster()}, WARM + int(seconds * 60)
    rows = {r["id"]: r for r in w.cast.control_list()}
    cast, data = [], []
    for f in range(frames):
        raw = bytes(w.message(1, w.t, 1))
        h = P.unpack_header(raw[:P.HEADER_BYTES])
        out = []
        for s, first, rec in P.unpack_state(h, raw[P.HEADER_BYTES:P.HEADER_BYTES + h.size])[1]:
            mine = [i for i in range(len(rec)) if w.tank[first + i] == k]
            if not f:
                cast += [{"mesh": rows[s]["mesh"] + (f"_v{v}" if (v := int(who[first + i]["variant"])) else ""), "scale": float(who[first + i]["scale"]),
                          "seed": int(who[first + i]["seed"]) / 2 ** 32, "variant": v} for i in mine]
            r = rec[mine]
            q = r["q"] / np.linalg.norm(r["q"].astype(float), axis=1, keepdims=True)
            own = r["x"] / 127 if "x" in r.dtype.names else np.zeros((len(r), 0))
            out.append(np.column_stack([r["p"], q, r["phase"] / 65536, r["amp"] / 255, r["bend"] / 127, r["pect"] / 65536, r["pamp"] / 255, r["k"] / 127, own]))
        data.append(np.concatenate(out))
        w.step()
    data = np.array(data, "<f4")
    (OUT / "tape.bin").write_bytes(data.tobytes())
    (OUT / "tape.json").write_text(json.dumps({"screen": screen, "from": at, "seed": seed, "warm": WARM, "frames": frames, "wide": data.shape[2], "who": cast}))
    print(f"{OUT / 'tape.bin'}: {frames} frames, {len(cast)} fish, {data.shape[2]} numbers each; {screen}, seconds {at - WARM / 60:.1f} to {w.t:.1f}")


def scan(minutes: float, seed: int, name: str, seconds: float) -> None:
    """Which seconds a clip through a close window (CLOSE) shows most: twice a second, the fish of that TV whose place, seen from the standing eye
    through the drawn (squashed) water, falls inside the window and within 30 cm of the glass; a browsing one counts half again. The best few starts
    for a clip of `seconds`. Nothing is drawn."""
    screen, x0, x1, y0 = CLOSE[name]
    pane = the_panes()[screen]
    ll, lr, ul = (np.asarray(pane[k], float) for k in ("ll", "lr", "ul"))
    w_, h_ = np.linalg.norm(lr - ll), np.linalg.norm(ul - ll)
    y1 = y0 + (x1 - x0) * h_ / w_
    eye = G.eye(G.scene_file(VIEW))
    back, drop = float(eye["eye_back"]), float(eye["eye_drop"])
    w = world(seed)
    k = [t["screen"] for t in w.scene["tanks"]].index(screen)
    mine = np.where(w.tank == k)[0]
    o = w.origin[k]
    score, at = [], []
    while w.t < minutes * 60:
        for _ in range(30):
            w.step()
        X = w.b.X[mine]
        deep = -(X[:, 2] - o[2]) / 1.36                                  # drawn nearer the glass by the squash
        f = back / (back + np.maximum(deep, 0))
        eye_y = h_ / 2 - drop
        px = (X[:, 0] - o[0]) * f
        py = eye_y + (X[:, 1] - o[1] - eye_y) * f
        inside = (px > x0) & (px < x1) & (py > y0) & (py < y1) & (deep * 1.36 < .30)
        browse = np.array([w.life.on[i] == "browse" for i in mine])
        score.append(float(inside.sum() + .5 * (inside & browse).sum()))
        at.append(w.t)
    score, at = np.array(score), np.array(at)
    n = int(seconds * 2)
    run = np.convolve(score, np.ones(n) / n, "valid")
    best = np.argsort(run)[::-1]
    picked = []
    for b in best:
        if all(abs(b - q) >= n for q in picked):
            picked.append(b)
        if len(picked) == 5:
            break
    print(f"{name}: {len(mine)} fish in the tank; in the window on average {score.mean():.2f}; best {seconds:.0f} s clips:")
    for b in picked:
        print(f"  from {at[b]:.1f} s: {run[b]:.2f} on average, at least {score[b:b + n].min():.1f}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("do", choices=("record", "spec", "moments", "tape", "scan"))
    ap.add_argument("--minutes", type=float, default=5)
    ap.add_argument("--close", default="south-close")
    ap.add_argument("--at", default="40")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--seconds", type=float, default=10)
    ap.add_argument("--screen", default="south-screen")
    a = ap.parse_args()
    if a.do == "record":
        record()
    elif a.do == "spec":
        spec()
    elif a.do == "scan":
        scan(a.minutes, a.seed, a.close, a.seconds)
    elif a.do == "tape":
        tape(float(a.at), a.seconds, a.seed, a.screen)
    else:
        moments([float(v) for v in a.at.split(",")], a.seed)


if __name__ == "__main__":
    main()
