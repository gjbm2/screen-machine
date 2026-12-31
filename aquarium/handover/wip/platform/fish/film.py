"""The four proof fish swimming by fins.py, drawn from the record alone: what this part must get right in motion. Each has a place it wants to look at next, picked
at random and changed when it has been there a while; nothing else tells it where to be. They do not see each other here (no life.py, no solids.py): they pass through one another.
SCENE_FILM_SS=1 aquarium/tools/builder_cpu.sh python aquarium/handover/wip/platform/fish/film.py OUT.mp4 [seconds]"""
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[5]), str(Path(__file__).resolve().parent)]
import kinds as K                                                              # noqa: E402
from aquarium.service.world import fins as FN                                  # noqa: E402
from aquarium.tools import scene_film, scene_fish as F                         # noqa: E402

DOES = {"clownfish": dict(pace=1.3, cruise=2.0, fastest=4.5, turn=3.2, snap=7.0, bend_most=1.5, idle_amp=.18, idle_hz=2.6, flick_amp=.8, curl=2.2, amp_most=1.4, ease=.7),
        "lab": dict(pace=.7, cruise=1.1, fastest=6.5, stride=.6, turn=2.6, snap=9.0, settle=3.5, bend_most=2.2, nimble=9.0, flick_amp=.8, flick_hz=6.0, curl=2.6),
        "cardinal": dict(pace=1.0, cruise=2.0, fastest=8.0, turn=4.0, snap=9.0, bend_most=1.6, flick_amp=.8, flick_hz=8.0, curl=2.2, row_hz=6.0),
        "goldfish": dict(pace=.6, cruise=.9, fastest=2.0, stride=.45, turn=1.6, snap=3.0, bend_most=1.0, nimble=5.0, flick_amp=.6, flick_hz=3.5, idle_amp=.10, idle_hz=1.2, row_hz=3.5)}
COUNT = {"clownfish": 1, "lab": 1, "cardinal": 4, "goldfish": 1}
SWING = {"clownfish": (.030, -.105, .200), "lab": (.015, -.07, .165), "cardinal": (.015, -.06, .16), "goldfish": (.015, -.05, .16)}
BOX = np.array([[-.17, -.085, -.26], [.17, .085, -.04]])                       # metres behind a window .42 wide


def rows():
    """The scene rows these kinds would have: their outline and their side fins as they are drawn."""
    out, fish = [], []
    for name, m in COUNT.items():
        kind = getattr(K, name)
        kind = replace(kind, size=512, stroke={**kind.stroke, "swing": SWING[name], "bend_full": DOES[name]["bend_most"], "amp_full": DOES[name].get("amp_most", 1.0)})
        f = F.build(kind)
        side = {**f.side(), **{k: v for k, v in kind.row.items()}, "drag": 2.0}
        side.pop("out")
        out.append({"name": name, "count": m, "body": {"outline": f.outline(), "swing": list(SWING[name]), "wave": kind.stroke["wave"], "pivot": kind.stroke["pivot"], "drag": .015,
                                                       "upright": .006, "soft": {"area": .03, "speed": 1.6}, "side": side, "does": DOES[name]}})
        fish.append(F.build(replace(kind, row={**kind.row})))
    return out, fish


def main():
    out, last = sys.argv[1], float(sys.argv[2]) if sys.argv[2:] else 9.0
    rs, fish = rows()
    rng = np.random.default_rng(4)
    L = np.concatenate([getattr(K, r["name"]).length * rng.uniform(.92, 1.08, r["count"]) for r in rs])
    n = len(L)
    b = FN.Bodies(rs, L, rng.uniform(*BOX, (n, 3)), rng.uniform(-3, 3, n), 1)
    place, until, now = rng.uniform(*BOX, (n, 3)), rng.uniform(1.0, 4.0, n), [0.0]
    pane = {"eye": np.array([0., 0, 1.1]), "ll": np.array([-.21, -.118, 0]), "lr": np.array([.21, -.118, 0]), "ul": np.array([-.21, .118, 0]), "mid": np.zeros(3), "width": .42, "height": .23625}
    skins = [f.skin(1) for f in fish]                                          # the middle level: many fish, each some 100 pixels long

    def step(h=1 / 120):
        now[0] += h
        go = now[0] > until
        place[go], until[go] = rng.uniform(*BOX, (int(go.sum()), 3)), now[0] + rng.uniform(1.5, 5.0, int(go.sum()))
        b.go_to(place, pace=.9)
        b.step(h)

    def things(t):
        while now[0] < t + 3.0:                                                # three seconds to settle first
            step()
        s, at = b.state(), []
        for i in range(n):
            f = fish[b.kind[i]]
            P = f.posed(L[i], *(float(s[k][i]) for k in ("phase", "amp", "bend", "pect", "pamp")), s["k"][i], s["x"][i], level=1)
            at.append((skins[b.kind[i]], P @ b.R[i].T + b.X[i], b.R[i]))
        return at
    scene_film.film(out, pane, things, 0, last, size=(640, 360), water=scene_film.Water(np.array([1.0, 1, 1]), np.array([.02, .06, .08]), np.array([.3, .15, .12])))
    print("wrote", out)


main()
