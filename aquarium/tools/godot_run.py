"""Render the test reef in Godot: copy the project and the layout to the Windows workspace, run the Godot binary
(a small window opens on the desktop while it renders), and leave the output under renders/godot/<name>/.

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.godot_run still --name first --aa taa --t 6
    ... frames --frames 600 --name video ...   ... bench --frames 600 --name bench ...
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import time

from aquarium.tools.common import AQ, assets, host_tool, renders, win, workspace


def sync_project():
    dst = workspace() / "godot"
    src = AQ / "godot"
    for p in src.rglob("*"):
        if p.is_file() and ".godot" not in p.parts:
            q = dst / p.relative_to(src)
            q.parent.mkdir(parents=True, exist_ok=True)
            if not q.exists() or q.read_bytes() != p.read_bytes():
                shutil.copyfile(p, q)
    scene = workspace() / "scene"
    scene.mkdir(exist_ok=True)
    shutil.copyfile(AQ / "scene" / "reef_test.json", scene / "reef_test.json")
    return dst, scene / "reef_test.json"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["still", "frames", "bench"])
    ap.add_argument("--name", default="")
    ap.add_argument("--aa", default="taa")
    ap.add_argument("--scale", default="1.0")
    ap.add_argument("--t", default="6")
    ap.add_argument("--frames", default="")
    ap.add_argument("--warmup", default="")
    ap.add_argument("--width", default="")
    ap.add_argument("--height", default="")
    ap.add_argument("--realtime", action="store_true", help="no fixed step (for bench)")
    ap.add_argument("--timeout", type=int, default=900)
    a = ap.parse_args()
    proj, scene = sync_project()
    out = renders() / "godot" / (a.name or f"{a.mode}-{a.aa}")
    out.mkdir(parents=True, exist_ok=True)
    exe = host_tool("godot")
    cmd = [str(exe), "--path", win(proj), "--resolution", "960x540", "--position", "40,40"]
    if not a.realtime:
        cmd += ["--fixed-fps", "60"]
    cmd += ["--", "--manifest", win(scene), "--assets", win(assets()).replace("\\", "/"),
            "--out", win(out).replace("\\", "/"), "--mode", a.mode, "--aa", a.aa, "--scale", a.scale, "--t", a.t]
    for k in ("frames", "warmup", "width", "height"):
        if getattr(a, k):
            cmd += [f"--{k}", getattr(a, k)]
    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=a.timeout, errors="replace")
    log = (p.stdout or "") + (p.stderr or "")
    (out / "godot.log").write_text(log)
    lines = [l for l in log.splitlines() if l.strip()]
    errs = [l for l in lines if "ERROR" in l or "SCRIPT ERROR" in l or "error" in l.lower()]
    ok = any("AQUARIUM_DONE" in l for l in lines)
    print(f"{'ok' if ok else 'FAILED'} exit {p.returncode} in {time.time() - t0:.0f}s -> {out}")
    for l in (errs[:25] if errs else lines[-8:]):
        print("  ", l[:300])
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
