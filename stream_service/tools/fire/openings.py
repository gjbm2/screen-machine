"""The first minutes of a fire, over several lays (owner, 23 Dec, devtest-r: "dipping down rather a lot").

long_burn and the gate look at a fire once it has settled, from two lays; how the logs happened to land decided whether
a new fire stood or sank in its first five minutes, and nothing looked.  Each lay burns for --minutes of fuel, and for
each fuel-minute this prints the wood's gas (against a full hearth's), the share of the picture that is flame over the
logs, and the governor.  Passes when, in every lay, the flame area from the third minute on is at least OWN of its own
first minute's and at least LAYS of the median lay's.

    python -m stream_service.tools.fire.openings [--src path/log_fire.py] [--styles hearth,victorian] [--seeds 1,2,4,7]
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import statistics as st
import sys
import time

OWN, LAYS = 0.5, 0.33
SEEDS = "2,4,7,8"          # (on the hearth: three that sank and one that stood, before the governor held the opening)


def lay(lf, ctx, style: str, seed: int, minutes: float, speed: float) -> dict:
    from stream_service.tools.fire import long_burn
    rec, tick = [], lf.LogFire._fuel_tick

    def seen(s, K, add):
        r = tick(s, K, add)
        rec.append((s.fuel_t / 60.0, s.flame_now / lf.HEARTH_GAS, s.gov))
        return r

    lf.LogFire._fuel_tick = seen
    try:
        run = long_burn.burn(lf, ctx, style, minutes / 60.0, speed, {}, seed=seed, quiet=True)
    finally:
        lf.LogFire._fuel_tick = tick

    def by(rows, k, x=1.0):
        v = [[r[k] * x for r in rows if int(r[0]) == i] for i in range(int(minutes))]
        return [round(st.fmean(a), 3) if a else 0.0 for a in v]

    return {"seed": seed, "gas": by(rec, 1), "gov": by(rec, 2), "area": by(run["fine"], 1, 100.0)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="", help="a copy of log_fire.py (else the live one)")
    ap.add_argument("--styles", default="hearth"); ap.add_argument("--seeds", default=SEEDS)
    ap.add_argument("--minutes", type=float, default=5.0); ap.add_argument("--speed", type=float, default=10.0)
    a = ap.parse_args()
    if a.src:
        sp = importlib.util.spec_from_file_location("lf_openings", os.path.abspath(a.src))
        lf = importlib.util.module_from_spec(sp); sys.modules["lf_openings"] = lf; sp.loader.exec_module(lf)
    else:
        from stream_service.plugins.sources import log_fire as lf
    from stream_service.gpu import RenderContext
    ctx = RenderContext(0, 960, 540, 60, prealloc_buffers=0)
    good = True
    with ctx.device, ctx.stream:
        for style in a.styles.split(","):
            t0, lays = time.monotonic(), [lay(lf, ctx, style, int(s), a.minutes, a.speed) for s in a.seeds.split(",")]
            late = [st.fmean(d["area"][2:]) for d in lays]
            mid = st.median(late)
            ok = True
            for d, x in zip(lays, late):
                bad = x < OWN * d["area"][0] or x < LAYS * mid
                ok &= not bad
                print(f"      {'SINKS' if bad else 'stands'}  seed {d['seed']}: flame % a minute {d['area']}  gas {d['gas']}  governor {d['gov']}")
            print(f"{'PASS' if ok else 'FAIL'}  {style:10s} the opening ({time.monotonic() - t0:.0f} s): every lay from the third minute at "
                  f"least {OWN} of its first and {LAYS} of the median lay's ({mid:.2f} %)", flush=True)
            good &= ok
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
