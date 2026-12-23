"""What a frame costs: the level in a live, windowless run of the engine, timed pass by pass with its own CSV profiler.

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.bench --size 2560x1440 --percent 60 [--quality laptop] [--cvar r.X=1 ...]
    ... bench --read FILE.csv ...                      # print the table of earlier runs again

Holds the GPU lock while it runs (about 40 s). It is the level alone: no plug-in, no encoder.
"""
from __future__ import annotations

import argparse
import csv
import shutil
import statistics as st
import subprocess
import sys
import time
from pathlib import Path

from aquarium.tools import unreal_run as ur
from aquarium.tools.common import AQ, win, workspace

sys.path.insert(0, str(AQ / "unreal" / "Python"))
from aq_quality import QUALITY  # noqa: E402

FRAMES, SKIP = 600, 300                       # the first frames are still warming up
LIMIT_S = 150                                 # a machine busy with something else would take minutes, and hold the GPU for it


def run(name: str, size: str, percent: float, quality: str, cvars: list[str]) -> Path:
    proj = ur.sync_project()
    w, h = size.split("x")
    out = workspace() / "unreal" / "bench"
    out.mkdir(exist_ok=True)
    cmds = [f"{k} {v}" for k, v in QUALITY[quality].items()] + [f"r.ScreenPercentage {percent:g}", "t.MaxFPS 0", "r.VSync 0"]
    args = [win(ur.engine(False)), win(proj / "Aquarium.uproject"), "/Game/Aquarium/Reef", "-game", "-RenderOffscreen", "-ForceRes",
            f"-ResX={w}", f"-ResY={h}", "-unattended", "-NoSound", "-NoLoadingScreen", "-nosplash", "-novsync", "-NoVerifyGC",
            f"-csvCaptureFrames={FRAMES}", "-ExitAfterCsvProfiling", "-csvGpuStats", '-ExecCmds="' + ",".join(cmds) + '"',
            f"-abslog={win(out)}\\{name}.log"] + (["-dpcvars=" + ",".join(cvars)] if cvars else [])
    user = subprocess.run(["cmd.exe", "/c", "echo %LOCALAPPDATA%"], capture_output=True, text=True, cwd="/mnt/c").stdout.strip()
    local = Path(subprocess.run(["wslpath", user], capture_output=True, text=True).stdout.strip())
    places = [local / "UnrealEngine" / "5.9" / "Saved" / "Profiling" / "CSV", proj / "Saved" / "Profiling" / "CSV"]
    with ur.gpu_lock():
        t0 = time.time()
        quoted = ",".join("'" + a.replace("'", "''") + "'" for a in args[1:])
        ended = subprocess.run(["powershell.exe", "-NoProfile", "-Command",
                                f"$p = Start-Process -FilePath '{args[0]}' -ArgumentList {quoted} -WindowStyle Hidden -PassThru; "
                                f"if ($p.WaitForExit({LIMIT_S * 1000})) {{ 'done' }} else {{ $p.Kill(); 'killed' }}"],
                               capture_output=True, text=True).stdout.strip()
    if ended != "done":
        sys.exit(f"stopped after {LIMIT_S} s: {ended or 'the engine did not start'}; is the GPU busy?")
    found = [f for p in places if p.exists() for f in p.glob("*.csv") if f.stat().st_mtime > t0]
    if not found:
        sys.exit(f"no profile was written; see {out / (name + '.log')}")
    dst = out / f"{name}.csv"
    shutil.move(max(found, key=lambda f: f.stat().st_mtime), dst)
    return dst


def table(path: Path, top: int = 26) -> None:
    csv.field_size_limit(10 ** 9)
    rows = list(csv.reader(open(path, errors="replace")))
    head = rows[0]
    at = {n: i for i, n in enumerate(head)}

    def number(r, n):
        try:
            return float(r[at[n]])
        except (ValueError, IndexError):
            return None
    data = [r for r in rows[1:] if number(r, "FrameTime") is not None][SKIP:]
    print(f"== {path.stem}: {len(data)} frames")
    for n in ("FrameTime", "GameThreadTime", "RenderThreadTime", "GPUTime"):
        v = sorted(x for r in data if n in at and (x := number(r, n)) is not None)
        if v:
            print(f"  {n:18s} median {st.median(v):6.2f}   95% {v[int(0.95 * len(v))]:6.2f} ms")
    passes = [(st.median([number(r, n) or 0 for r in data]), n[4:]) for n in head if n.startswith("GPU/")]
    for v, n in sorted(passes, reverse=True)[:top]:
        if v >= 0.05:
            print(f"    {n:38s} {v:5.2f}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--size", default="2560x1440")
    ap.add_argument("--percent", type=float, default=60)
    ap.add_argument("--quality", default="laptop", choices=list(QUALITY))
    ap.add_argument("--cvar", action="append", default=[], help="name=value, more than once if need be")
    ap.add_argument("--name", default="bench")
    ap.add_argument("--read", nargs="*", type=Path)
    a = ap.parse_args()
    for f in a.read or [run(a.name, a.size, a.percent, a.quality, a.cvar)]:
        table(f)


if __name__ == "__main__":
    main()
