"""The fire's gate: run before any change to log_fire goes live (owner, 22 Dec: "victorian fire has died ... need
proper evals for this to manage the risk over time").

Every fireplace burns for --hours of fuel (long_burn, at 60x) from two layings (seeds), and must pass, in every
run: never out, never a blaze, flames standing over the logs, and no sag in the flames' height.  One run is not
enough: a fire on the edge passes one laying and dies in the next (the Victorian, 22 Dec).  Each run is its own
process, one after another, at the lowest priority on four cores (the laptop is shared).

    python -m stream_service.tools.fire.gate                         # the live file, all fireplaces
    python -m stream_service.tools.fire.gate --src path/log_fire.py --styles victorian,hearth

Exit 0 only if everything passed.  long_burn's own "no sag (flame %)" (max/min under 2 and so on) is shown but not
gated: the share of the picture that is flame swings with every thin tongue.  What is gated of it is "flame area":
its weakest 20 minutes at least half its median (a hearth's flames stood over its logs for 20 minutes while
covering a sixth of their usual area: seen as the fire dying down).  Then each fireplace's first five minutes, over
four lays (openings.py; owner, 23 Dec: a new fire sank within three minutes, before anything here looked at it).
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time

GATED = ("never out", "never a blaze", "flames stand", "no sag (flames over logs", "flame area")
SHOWN = GATED + ("no sag (flame %",)
AREA_MIN = 0.5      # the weakest 20 minutes' flame area against its median: under half is a fire seen dying down
STYLES = ("hearth", "victorian", "palace", "great_hall", "bonfire", "stove", "hanging")
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))


def run(src: str, style: str, seed: int, hours: float, size: str) -> dict:
    cmd = ["nice", "-n", "19", "taskset", "-c", "0-3", sys.executable, os.path.join(HERE, "long_burn.py"),
           "--styles", style, "--hours", str(hours), "--settle", "10", "--window", "10", "--size", size,
           "--seed", str(seed), "--src", f"run={src}"]
    t0 = time.monotonic()
    out = subprocess.run(cmd, capture_output=True, text=True, cwd=REPO).stdout
    res = {"style": style, "seed": seed, "secs": time.monotonic() - t0, "checks": {}, "strip": ""}
    for line in out.splitlines():
        m = re.match(r"\s+(PASS|FAIL)\s+(.*?):\s*(.*)", line)
        if m:
            for name in SHOWN:
                if m.group(2).startswith(name):
                    res["checks"][name] = (m.group(1) == "PASS", m.group(3))
            if m.group(2).startswith("no sag (flame %"):
                r_ = re.search(r"lowest window [\d.]+% \(([\d.]+) of it\)", m.group(3))
                ratio = float(r_.group(1)) if r_ else 0.0
                res["checks"]["flame area"] = (ratio >= AREA_MIN, f"weakest 20 min {ratio:.2f} of the median (needs {AREA_MIN})")
        if re.match(r"\s+\d+\s+[ .:\-=+*#%@|]+$", line):
            res["strip"] = line.strip()
    res["ok"] = bool(res["checks"]) and all(res["checks"].get(n, (False, ""))[0] for n in GATED)
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=os.path.join(REPO, "stream_service", "plugins", "sources", "log_fire.py"))
    ap.add_argument("--styles", default=",".join(STYLES))
    ap.add_argument("--seeds", default="1,2")
    ap.add_argument("--hours", type=float, default=1.5)
    ap.add_argument("--size", default="640x360")
    a = ap.parse_args()
    ok_all = True
    for style in a.styles.split(","):
        for seed in (int(s) for s in a.seeds.split(",")):
            r = run(os.path.abspath(a.src), style, seed, a.hours, a.size)
            ok_all &= r["ok"]
            print(f"{'PASS' if r['ok'] else 'FAIL'}  {style:10s} seed {seed}  ({r['secs']:.0f} s)  {r['strip']}", flush=True)
            for name in SHOWN:
                if name in r["checks"]:
                    good, why = r["checks"][name]
                    gate = "" if name in GATED else "  (not gated)"
                    if not good:
                        print(f"      FAIL {name}: {why[:150]}{gate}", flush=True)
            if not r["checks"]:
                print("      no result (the run failed)", flush=True)
        o = subprocess.run(["nice", "-n", "19", "taskset", "-c", "0-3", sys.executable, "-m", "stream_service.tools.fire.openings",
                            "--src", os.path.abspath(a.src), "--styles", style], capture_output=True, text=True, cwd=REPO)
        ok_all &= o.returncode == 0
        print("\n".join(x for x in o.stdout.splitlines() if x.startswith(("PASS", "FAIL")) or "SINKS" in x)
              or f"FAIL  {style:10s} the opening: no result: {o.stderr.strip()[-200:]}", flush=True)
    print("GATE PASSED" if ok_all else "GATE FAILED", flush=True)
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
