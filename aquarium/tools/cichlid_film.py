"""The cichlid tanks' world, recorded for the grey pictures of cichlid_draw.py: the same take that the movement stage's model made, now of the whole
cast living by its own habits (24 Dec 2026, Run 2, stage "world").

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.cichlid_film take OUT.npz [seconds=30] [--seed=1] [--after=20] [--night=0]
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.cichlid_film near OUT.npz IN.npz          the 12 fish nearest the glass in each tank (cheap films)
    ... python -m aquarium.tools.cichlid_draw round | still | clip | close TAKE.npz ...              the pictures, from that take

What is kept is what the engine will be told (the record's numbers), so an arched back and a leant tail fin, which the record has no number for, are
not in the picture. `take` prints how they spent their time, beside the film's figures (cichlid_motion.budget), and who saw off whom, when.
"""
from __future__ import annotations

import json
import sys
import time

import numpy as np

from aquarium.service import panes as PN
from aquarium.service.world import cichlid as C
from aquarium.service.world import fins as FN
from aquarium.tools import cichlid_sketch as S

SCREENS = ("south-screen", "north-screen")
FPS = 30


def frame(w):
    """What the drawing needs of this moment: places in each tank's own metres as the sketch has them (y from the TV's middle)."""
    b, life = w.b, w.life
    mid = w.origin[w.tank] + [0, S.TANK["h"] / 2, 0]
    side = b.first_piece[:, None] + FN.SIDE + np.arange(2)
    arm = np.concatenate([g.arm for g in b.groups])[:, None, None]
    e, face = b.p.b[side], b.p.n[side]
    speed = np.linalg.norm(b.vel, axis=1) / w.L
    stage = [life.mem[i].get("stage", "") for i in range(life.n)]
    state = np.array([4 if on in ("dart", "flee") or on.startswith("see_off") else
                      3 if on == "graze" and life.work[i] >= 1 else
                      2 if on == "graze" and stage[i] in ("tip", "off") else
                      0 if life.hang[i] else 1 for i, on in enumerate(life.on)])
    return {"X": b.X - mid, "R": b.R.copy(), "phase": b.now.phase.copy(), "amp": b.now.amp.copy(), "bend": b.now.bend.copy(), "arch": np.zeros(b.n),
            "root": b.p.r[side] - arm * e, "e": e.copy(), "face": face.copy(), "gait": np.where(np.linalg.norm(b.xi[:, :3], axis=1) / w.L > 2.2, 1, 0),
            "state": state, "speed": speed, "work": life.work.copy(), "show": w.fins_up.copy(), "shade": w.shade.copy(), "doing": np.array([w.WORDS.get(o, o) for o in life.on])}


def world(seed=1, night=0.0, scene=None):
    return C.World(None, seed, PN.as_views(S.panes()), night=night, scene=scene)


def take(path, seconds=30.0, seed=1, after=20.0, night=0.0, scene=None):
    t0 = time.thread_time()
    w = world(seed, night, scene)
    for _ in range(int(after * 60)):
        w.step()
    w._forget()
    began, frames, every = w.t, [], 60 // FPS
    for k in range(int(seconds * 60)):
        if k % every == 0:
            frames.append(frame(w))
        w.step()
    out = {k: np.stack([f[k] for f in frames]) for k in frames[0]}
    log = [(round(t - began, 1), int(i), what) for t, what, i in w.history]
    np.savez_compressed(path, fps=FPS, seed=seed, metres=w.L, tank_of=w.tank, screens=np.array(SCREENS), kind=np.array([w.cast.species[k]["name"] for k in w.cast.kind]), log=json.dumps(log), **out)
    print(f"{seconds:.0f} s of {w.cast.n} fish, {time.thread_time() - t0:.0f} s of processor: {path}")
    from aquarium.tools import cichlid_motion as M
    try:                                                    # its figures for the bites look for the movement stage's own first stones: cichlid_encounters.py has them
        M.budget(path)
    except ValueError:
        pass
    print("quarrels:", " ".join(f"{t}:{i}({'LR'[w.tank[i]]}) {what}" for t, i, what in log))
    print("counts:", dict(w.counts), "touched per animal-minute:", w.touched())
    return w


def near(out, path, keep=12):
    """The same take with only the `keep` fish of each tank that are nearest its glass, for films to judge by."""
    d = dict(np.load(path, allow_pickle=False))
    z = np.median(-d["X"][:, :, 2], 0)
    who = np.sort(np.concatenate([np.flatnonzero(d["tank_of"] == k)[np.argsort(z[d["tank_of"] == k])[:keep]] for k in range(2)]))
    np.savez_compressed(out, **{k: v if k in ("fps", "seed", "screens", "log") else v[who] if k in ("metres", "tank_of", "kind") else v[:, who] for k, v in d.items()})
    print(out, who.tolist())


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    o = dict(x[2:].split("=", 1) for x in sys.argv[1:] if x.startswith("--") and "=" in x)
    if a[:1] == ["take"]:
        take(a[1], float(a[2]) if len(a) > 2 else 30.0, int(o.get("seed", 1)), float(o.get("after", 20)), float(o.get("night", 0)), o.get("scene"))
    elif a[:1] == ["near"]:
        near(a[1], a[2])
    else:
        raise SystemExit(__doc__)
