"""Does the big tank's school read as a school? The measures, over some minutes of the world, for tuning the row's numbers (nothing is staged:
only the row and the rules change).

    aquarium/tools/bigtank_cpu.sh python -m aquarium.tools.bigtank_school_measure [minutes=10] [seed=1] [--scene=PATH] [--body] [key=value ...]

`key=value` overrides numbers of the school's row for this run ("apart=1.2", "weights.align=2"). `--body`: the fish on their own bodies.

What a school of jacks looks like in numbers (Partridge, Pitcher, Cullen and Wilson 1980 for saithe, herring and cod in a tank: nearest
neighbour 0.6 to 1.0 body lengths, neighbours' headings within 10 to 20 degrees; Tunstrom et al. 2013 for the states a school moves between:
polarised, order above 0.65; milling, rotation above 0.65; swarming, both low. Both from memory: carangid figures I do not have):
- polarisation: the length of the mean of the fish's unit headings, 0 (every way) to 1 (all one way);
- rotation: how much they circle one way about their middle, 0 to 1 (a mill has low polarisation and high rotation: still a school);
- neighbours: the angle between a fish's heading and its nearest neighbour's (a mill keeps this small though its polarisation is low);
- spacing: the nearest neighbour's distance, in body lengths;
- pitch and bank: a trevally changes level on a slope of 10 to 20 degrees and hardly banks.
"""
from __future__ import annotations

import json
import sys

import numpy as np

from aquarium.service.world import bigtank as B


def run(minutes=10.0, seed=1, scene=None, body=False, over=None, tmp=None):
    path = scene or B.SCENE
    if over:
        d = json.loads(open(path).read())
        row = next(s for s in d["species"] if s["make"] == "school")
        for key, v in over.items():
            at = row
            *first, last = key.split(".")
            for k in first:
                at = at[k]
            at[last] = v
        import tempfile
        path = tempfile.mkdtemp(prefix="school-", dir=tmp) + "/big-tank.json"
        open(path, "w").write(json.dumps(d))
    propel = None
    if body:                                                           # with whatever else the scene has on its own body
        has = str(json.loads(open(path).read())["tank"].get("propel") or "")
        propel = has if has == "body" or "school" in has.split(",") else ",".join(filter(None, [has, "school"]))
    w = B.World(None, seed, None, scene=path, propel=propel)
    at, sc = w.schools[0]
    plain = ~sc.pilot
    P, Rot, ang, nnd, pitch, bank, near, spread, local = [], [], [], [], [], [], [], [], []
    for n in range(int(minutes * 3600)):
        w.step()
        if n % 30 or n < 20 * 60:                                      # twice a second, after the first 20 s
            continue
        yaw, pit, roll = (sc.yaw, sc.pitch, sc.roll) if sc.att is None else sc.att
        h = np.stack([np.sin(yaw) * np.cos(pit), np.sin(pit), -np.cos(yaw) * np.cos(pit)], 1)
        p = sc.pos
        P.append(np.linalg.norm(h[plain].mean(0)))
        r = p[plain] - p[plain].mean(0)
        r[:, 1] = 0
        rn = r / np.maximum(np.linalg.norm(r, axis=1), 1e-9)[:, None]
        Rot.append(abs(np.cross(rn, h[plain])[:, 1].mean()))
        d = np.linalg.norm(p[:, None] - p[None], axis=2) + np.eye(sc.n) * 1e9
        j = d.argmin(1)
        ang.append(np.degrees(np.arccos(np.clip((h * h[j]).sum(1), -1, 1)))[plain])
        nnd.append((d.min(1) / sc.len)[plain])
        k6 = np.argsort(d, 1)[:, :6]
        local.append(np.linalg.norm(h[k6].mean(1), axis=1)[plain])
        pitch.append(np.degrees(pit[plain]))
        bank.append(np.degrees(roll[plain]))
        near.append((sc.alarm > .05)[plain].mean())
        spread.append(np.linalg.norm(p - p.mean(0), axis=1).mean())
    P, Rot, ang, nnd, pitch, bank, local = (np.array(a) for a in (P, Rot, ang, nnd, pitch, bank, local))
    return {"minutes": minutes, "seed": seed, "body": body, "over": over or {},
            "polarisation": {"median": float(np.median(P)), "share of the time above 0.65": float((P > .65).mean()), "below 0.3": float((P < .3).mean())},
            "rotation": {"median": float(np.median(Rot)), "above 0.65": float((Rot > .65).mean())},
            "a school (polarised or milling above 0.65)": float(((P > .65) | (Rot > .65)).mean()),
            "among its six nearest (order)": float(np.median(local)),
            "angle to its nearest neighbour, degrees": {"median": float(np.median(ang)), "within 20": float((ang < 20).mean()), "over 60": float((ang > 60).mean())},
            "nearest neighbour, body lengths": {"median": float(np.median(nnd)), "tenth": float(np.percentile(nnd, 10)), "ninetieth": float(np.percentile(nnd, 90))},
            "pitch, degrees": {"over 20": float((np.abs(pitch) > 20).mean()), "ninety-fifth": float(np.percentile(np.abs(pitch), 95)), "most": float(np.abs(pitch).max())},
            "bank, degrees": {"over 10": float((np.abs(bank) > 10).mean()), "ninety-fifth": float(np.percentile(np.abs(bank), 95))},
            "fish with a big animal on their mind": float(np.mean(near)), "spread_m": float(np.median(spread)), "report": sc.report()}


def show(r):
    f = lambda d: ", ".join(f"{k} {v:.2f}" for k, v in d.items())      # noqa: E731
    return (f"{r['minutes']:g} min, seed {r['seed']}, {'own bodies' if r['body'] else 'point fish'}{', ' + json.dumps(r['over']) if r['over'] else ''}\n"
            f"  polarisation: {f(r['polarisation'])}; rotation: {f(r['rotation'])}; a school (either above 0.65): {r['a school (polarised or milling above 0.65)']:.2f} of the time\n"
            f"  neighbours: order among the six nearest {r['among its six nearest (order)']:.2f}; angle to the nearest, degrees: {f(r['angle to its nearest neighbour, degrees'])}\n"
            f"  spacing, body lengths: {f(r['nearest neighbour, body lengths'])}; spread {r['spread_m']:.2f} m\n"
            f"  pitch, degrees: {f(r['pitch, degrees'])}; bank: {f(r['bank, degrees'])}; a big animal on their mind: {r['fish with a big animal on their mind']:.2f} of the fish\n"
            f"  last resort per fish-minute: {r['report']['stopped per fish-minute']}")


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--") and "=" not in x]
    over = {k: json.loads(v) for k, v in (x.split("=", 1) for x in sys.argv[1:] if "=" in x and not x.startswith("--"))}
    scene = next((x.split("=", 1)[1] for x in sys.argv[1:] if x.startswith("--scene=")), None)
    print(show(run(float(a[0]) if a else 10.0, int(a[1]) if len(a) > 1 else 1, scene, "--body" in sys.argv, over)), flush=True)
