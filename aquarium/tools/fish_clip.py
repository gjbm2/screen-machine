"""Single fish, large, to judge how they swim: some of the world's own animals, each followed by the camera and shown at one size.

    flock /tmp/aquarium-unreal.lock python -m aquarium.tools.fish_clip fish_first anthias,surgeonfish,wrasse [--frames 120 --mp4 fish_first.mp4]
    ... --event shark reef_shark                 # send for a visitor first

Of each kind it takes the one that turns most in the time shown. All of them stand in open water in front of the reef, in rows
of three, about their own middle; their way through the water is left out but its unevenness is not. Same kind twice: name it twice.
"""
from __future__ import annotations

import argparse
import json

import numpy as np

from aquarium.service import config, protocol as P
from aquarium.service.world.sim import World
from aquarium.tools import unreal_run as ur
from aquarium.tools.common import renders, workspace

LEAD = 160                                  # frames that the engine plays before the first one it keeps (its two warm-ups)


def record(kinds: list[str], frames: int, seed: int, start_s: float, events: list[str], show_m: float, across: float) -> None:
    w = World(config.built_scene(), seed)
    a, n = w.animals, frames + LEAD + 30
    for i in range(round(60 * start_s)):
        if events and i == max(0, round(60 * (start_s - 12))):
            [w.event(e) for e in events]
        w.step()
    here, rows, turns = a.active.copy(), [], np.zeros(a.n)
    for i in range(n):
        w.step()
        rec = P.records(a.pos, a.yaw, a.pitch, a.roll, a.phase, a.pect, a.amp, a.pamp, a.bend, a.bends.K, np.zeros(a.n))
        rows.append((a.pos.copy(), a.yaw.copy(), rec))
        here &= a.active
        turns += np.abs(a.turning) * (LEAD <= i < LEAD + frames)
    taken, out, who = set(), np.zeros((n, len(kinds), 16), "<f4"), []
    roster = w.cast.roster()
    for c, kind in enumerate(kinds):
        k = [j for j in w.cast.slots(kind)[np.argsort(-turns[w.cast.slots(kind)])] if here[j] and j not in taken]
        if not k:
            raise SystemExit(f"no {kind} is there")
        j, L = k[0], a.L[k[0]]
        taken.add(j)
        size = show_m / L
        p, yaw = np.array([r[0][j] for r in rows]), np.unwrap([r[1][j] for r in rows])
        soft = np.exp(-0.5 * (np.arange(-60, 61) / 25) ** 2)
        smooth = np.stack([np.convolve(np.pad(p[:, x], 60, "edge"), soft / soft.sum(), "valid") for x in range(3)], 1)
        # turned about the vertical so that on the whole it goes across the picture, a little towards us
        by = np.radians(across) - yaw[LEAD: LEAD + frames].mean()
        off = np.clip((p - smooth) * size, -0.2, 0.2)
        off = np.c_[off[:, 0] * np.cos(by) - off[:, 2] * np.sin(by), off[:, 1], off[:, 0] * np.sin(by) + off[:, 2] * np.cos(by)]
        rowsof = (len(kinds) + 2) // 3
        mid = np.array([(c % 3 - 1) * 1.28, (0.5 * (rowsof - 1) - c // 3) * 0.72 - 0.05, -0.8])
        out[:, c, 0:3] = P.unreal_pos(mid + off)
        q = np.array([r[2][j] for r in rows], dtype=P.REC)
        turn = np.array([np.cos(by / 2), np.sin(by / 2)])       # a turn about Unreal's z, before the fish's own
        x, y, z, s = (q["q"] / 32767).T
        out[:, c, 3:7] = np.stack([turn[0] * x - turn[1] * y, turn[0] * y + turn[1] * x, turn[0] * z + turn[1] * s, turn[0] * s - turn[1] * z], 1)
        for m, (name, div) in enumerate((("phase", 65536), ("amp", 255), ("bend", 127), ("pect", 65536), ("pamp", 255)), 7):
            out[:, c, m] = q[name] / div
        out[:, c, 12:15] = q["k"] / 127
        who.append({"mesh": w.cast.species[w.cast.sp[j]]["mesh"], "scale": show_m, "variant": int(roster["variant"][j]),
                    "seed": (int(roster["seed"][j]) % 4096) / 4096})
        s = slice(LEAD, LEAD + frames)
        beats = np.diff(np.unwrap(q["phase"][s] / 65536 * 2 * np.pi)).sum() / (2 * np.pi) / (frames / 60)
        print(f"{c}: {kind} {j}, {100 * L:.0f} cm, turns {np.degrees(np.abs(np.diff(yaw[s])).sum()):.0f} deg, {beats:.1f} tail beats a second, "
              f"bend up to {np.abs(q['bend'][s]).max() / 127:.2f}, spine {np.round(np.abs(q['k'][s]).max(0) / 127 * P.FULL_K, 1)}")
    surge = np.array([*w.water.params(w.t)], "<f4")
    with open(workspace() / "unreal" / "swim.bin", "wb") as f:
        for i in range(n):
            surge.tofile(f)
            out[i].tofile(f)
    (workspace() / "unreal" / "swim.json").write_text(json.dumps({"frames": n, "who": who}))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name")
    ap.add_argument("kinds", type=lambda s: s.split(","))
    ap.add_argument("--frames", type=int, default=120)
    ap.add_argument("--seed", type=int, default=3)
    ap.add_argument("--t", type=float, default=20)
    ap.add_argument("--event", action="append", default=[])
    ap.add_argument("--metres", type=float, default=0.8, help="how long each fish is shown")
    ap.add_argument("--across", type=float, default=115, help="the way they face on the whole: 90 to the right, 180 at us")
    ap.add_argument("--size", default="1280x720")
    ap.add_argument("--mp4")
    ap.add_argument("--only", choices=["record", "render"])
    a = ap.parse_args()
    if a.only != "render":
        record(a.kinds, a.frames, a.seed, a.t, a.event, a.metres, a.across)
    if a.only != "record":
        from aquarium.tools import unreal_server as us
        ur.sync_project()
        out = us.render(a.name, tuple(int(x) for x in a.size.split("x")), a.frames, 100, "laptop", 60, {}, True)
        if a.mp4:
            us.film(out, renders() / "clips" / a.mp4)


if __name__ == "__main__":
    main()
