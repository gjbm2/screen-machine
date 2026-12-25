"""The deep sea's own steps for the engine stage (aquarium/handover/wip/deep-sea/engine.md): the world's animals at chosen seconds, as the plug-in would
place them, for aq_deep_sea.level(screen, "moment").

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.deep_sea_engine moments SEED SECONDS [COUNT] [GAP_TICKS]
        # moment_0.json .. moment_{COUNT-1}.json in <workspace>/assets/deep-sea/: the world SEED at SECONDS and every GAP_TICKS ticks (1/60 s) after
    python -m aquarium.tools.deep_sea_engine use N          # moment_N.json -> moment.json (a step of a queue job, before a level step; no work)
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.deep_sea_engine tape SEED AT SECONDS
        # tape.json, tape.bin: the world SEED from second AT, one world tick an engine frame (60 a second), for aq_deep_sea.film() and clip()

scene_glb.moment does the first for a scene that has its record in aquarium/exhibits/; this view's record is not there yet, so this is that one with
the deep sea's world named. Strings (the siphonophores) are drawn from the points texture, which only the running service fills: a moment's still
shows the anglerfish, the comb jellies and the lanternfish.
"""
from __future__ import annotations

import json
import shutil
import sys

from aquarium.tools import scene_glb as G

VIEW = "deep-sea"


def moments(seed: int, seconds: float, count: int = 1, gap: int = 2, tick: float = 1 / 60) -> list:
    from aquarium.service import protocol as P
    from aquarium.service.world import deep_sea as D
    world = D.World(None, seed)
    rows, who = {r["id"]: r for r in world.cast.control_list()}, None
    out = []
    while world.t < seconds - tick / 2:
        world.step()
    for k in range(count):
        if k:
            for _ in range(gap):
                world.step()
        raw = world.message(1, world.t, 1)
        raw = raw if isinstance(raw, (bytes, bytearray)) else b"".join(raw)
        h = P.unpack_header(bytes(raw[:P.HEADER_BYTES]))
        _, groups = P.unpack_state(h, bytes(raw[P.HEADER_BYTES:P.HEADER_BYTES + h.size]))
        who = {int(r["slot"]): r for r in world.cast.roster()}
        animals = []
        for species, first, rec in groups:
            for i, r in enumerate(rec):
                slot = who.get(first + i)
                if slot is None or r["flags"] & P.HIDDEN or not rows[species].get("mesh"):
                    continue
                animals.append(G._drawn(rows[species]["mesh"], r, float(slot["scale"]), int(slot["seed"]) / 2 ** 32, int(slot["variant"])))
        path = G.folder(VIEW) / f"moment_{k}.json"
        path.write_text(json.dumps({"view": VIEW, "second": round(world.t, 4), "seed": seed, "animals": animals}))
        out.append(path)
        print(f"{path.name}: {len(animals)} animals at {world.t:.4f} s", flush=True)
    return out


STRINGS = ("nanomia", "rope")                  # drawn from the points texture: not on a tape


def tape(seed: int, at: float, seconds: float, tick: float = 1 / 60, warm: int = 60) -> None:
    """Every animal but the strings, frame by frame: tape.json (who: mesh, seed, variant, how many numbers; wide; frames; warm) and tape.bin (float32,
    [frame][who][wide]: x y z cm, pitch yaw roll, scale, then the row's numbers as the plug-in sets them this frame, each pair's two the same: aq_deep_sea's
    player puts the frame before's into the second of each pair). An animal hidden in a frame has scale 0 there."""
    import numpy as np
    from aquarium.service import protocol as P
    from aquarium.service.world import deep_sea as D
    world = D.World(None, seed)
    rows = {r["id"]: r for r in world.cast.control_list()}
    while world.t < at - tick / 2:
        world.step()
    frames, who, index, data = round(seconds / tick) + warm, [], {}, []
    for f in range(frames):
        world.step()
        raw = world.message(1, world.t, 1)
        raw = raw if isinstance(raw, (bytes, bytearray)) else b"".join(raw)
        h = P.unpack_header(bytes(raw[:P.HEADER_BYTES]))
        _, groups = P.unpack_state(h, bytes(raw[P.HEADER_BYTES:P.HEADER_BYTES + h.size]))
        slots = {int(r["slot"]): r for r in world.cast.roster()}
        now = {}
        for species, first, rec in groups:
            if rows[species]["name"] in STRINGS or not rows[species].get("mesh"):
                continue
            for i, r in enumerate(rec):
                slot = slots.get(first + i)
                if slot is None or r["flags"] & P.HIDDEN:
                    continue
                d = G._drawn(rows[species]["mesh"], r, float(slot["scale"]), int(slot["seed"]) / 2 ** 32, int(slot["variant"]))
                key = (species, i)
                if key not in index:
                    if f:
                        continue                                    # one that comes later is left out: the actors are made before the play
                    index[key] = len(who)
                    who.append({"mesh": d["mesh"], "variant": int(slot["variant"]), "n": len(d["row"]) - 7, "name": rows[species]["name"]})
                now[index[key]] = d["row"]
        data.append(now)
    wide = 7 + max(w["n"] for w in who)
    out = np.zeros((frames, len(who), wide), np.float32)
    for f, now in enumerate(data):
        for k, row in now.items():
            out[f, k, :len(row)] = row
    folder = G.folder(VIEW)
    (folder / "tape.bin").write_bytes(out.tobytes())
    (folder / "tape.json").write_text(json.dumps({"view": VIEW, "seed": seed, "at": at, "frames": frames, "warm": warm, "wide": wide, "who": who}))
    names = {}
    for w in who:
        names[w["name"]] = names.get(w["name"], 0) + 1
    print(f"tape: {frames} frames ({warm} to warm), {len(who)} animals {names}, {out.nbytes / 1e6:.1f} MB, from {at:g} s", flush=True)


def use(k: int) -> None:
    src, dst = G.folder(VIEW) / f"moment_{k}.json", G.folder(VIEW) / "moment.json"
    shutil.copyfile(src, dst)
    print(f"{dst}: {json.loads(dst.read_text())['second']} s", flush=True)


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] == ["moments"]:
        moments(int(a[1]), float(a[2]), int(a[3]) if len(a) > 3 else 1, int(a[4]) if len(a) > 4 else 2)
    elif a[:1] == ["tape"]:
        tape(int(a[1]), float(a[2]), float(a[3]))
    elif a[:1] == ["use"]:
        use(int(a[1]))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
