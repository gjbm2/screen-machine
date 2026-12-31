"""What the home reef shows, measured: an hour of its world without drawing, as each TV would have seen it, by the platform's counter (aquarium/tools/encounters.py,
which says what every line means). Nothing in the world schedules any of it: this is how the numbers in aquarium/scene/home-reef.json are judged and tuned.
What only this scene counts (a fish among the fingers, every clownfish at the anemone ...) is `also` in aquarium/service/world/home_reef.py.

    CPU="aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_encounters"
    $CPU 20 1 --json=A.json [--night=0] [--scene=PATH]              # so many minutes of one seed: a turn at the processor is ten minutes
    python -m aquarium.tools.home_reef_encounters merge A.json B.json C.json [--md]     # an hour in three pieces, as one table
"""
from __future__ import annotations

import json
import sys

from aquarium.service.world import home_reef as H
from aquarium.tools import encounters as E


def merge(runs: list[dict]) -> dict:
    """Several counts as one: shares and rates by their minutes, the longest and the most the longest of any."""
    w = [r["minutes"] / sum(q["minutes"] for q in runs) for r in runs]

    def mix(name, vs):
        some = next((v for v in vs if v is not None), None)
        if isinstance(some, dict):
            return {k: mix(k, [(v or {}).get(k) for v in vs]) for k in dict.fromkeys(k for v in vs for k in (v or {}))}
        if isinstance(some, list) and some and not isinstance(some[0], str):       # middle and most; a visit's rate, middle and longest
            return [mix("", [v[j] if v else 0 for v in vs]) if j < len(some) - 1 else max(v[j] if v else 0 for v in vs) for j in range(len(some))]
        if isinstance(some, (str, list, bool)) or some is None:
            return some
        return max(v or 0 for v in vs) if name.startswith("longest") else round(sum(q * (v or 0) for q, v in zip(w, vs)), 3)
    out = {k: mix(k, [r[k] for r in runs]) for k in runs[0]}
    return {**out, "minutes": sum(r["minutes"] for r in runs), "seed": "+".join(str(r["seed"]) for r in runs), "processor s": sum(r["processor s"] for r in runs), "numbers": runs[0]["numbers"]}


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    opt = dict(x[2:].split("=", 1) for x in sys.argv[1:] if x.startswith("--") and "=" in x)
    if a and a[0] == "merge":
        return E.show([merge([json.load(open(p)) for p in a[1:]])], "--md" in sys.argv)
    got = E.run(H.World, float(a[0]) if a else 20.0, int(a[1]) if len(a) > 1 else 1, float(opt.get("night", 0)), opt.get("scene"), **H.SEEN)
    E.show([got], "--md" in sys.argv)
    if "json" in opt:
        with open(opt["json"], "w") as f:
            json.dump(got, f, indent=1)


if __name__ == "__main__":
    main()
