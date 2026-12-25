"""One Unreal session that stays running, and pushes into it (no engine start per change).

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_server start      # once; about 20 s
    ... unreal_server push --name look1                 # import what changed, rebuild materials and level, render a still
    ... unreal_server materials water,sun               # rebuild some materials in place; the level keeps them
    ... unreal_server level                             # place the reef, light and camera again
    ... unreal_server render --name look2 [--frames 600 --percent 60 --quality laptop --cvar r.Name=1]
    ... unreal_server py "log(aq_lib.ROOT)"             # any Python, run inside the session
    ... unreal_server status | stop

The session is the Unreal editor with its Python plugin's remote execution on (this machine only); the client is
aquarium/unreal/Python/rc_client.py under Windows Python. A restart is needed only for engine settings (Config/*.ini)
or plugins. It has no window: it runs off-screen, and Movie Render Queue renders inside it. Renders hold the GPU lock.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

from aquarium.tools import unreal_run as ur
from aquarium.tools.common import host_tool, renders, win, workspace


def call(code: str, wait: float = 60.0, timeout: int = 600) -> dict:
    """Run Python inside the session; returns the plugin's result ({'success', 'output', 'result'})."""
    proj = ur.proj_dir()
    cmd_file = workspace() / "unreal" / "push_cmd.py"
    cmd_file.write_text(code, encoding="utf-8")
    eng_py = host_tool("unreal_engine") / "Engine" / "Plugins" / "Experimental" / "PythonScriptPlugin" / "Content" / "Python"
    p = subprocess.run([str(host_tool("unreal_python")), win(proj / "Python" / "rc_client.py"), win(eng_py),
                        win(cmd_file), str(wait)], capture_output=True, text=True, timeout=timeout, errors="replace")
    line = next((l for l in reversed(p.stdout.splitlines()) if l.startswith("{")), "")
    if not line:
        return {"success": False, "error": (p.stdout + p.stderr)[-800:]}
    return json.loads(line)


def alive() -> bool:
    """Is the process there, even if it is too busy to answer?"""
    pid = workspace() / "unreal" / "session.pid"
    if not pid.exists():
        return False
    p = subprocess.run(["powershell.exe", "-NoProfile", "-Command", f"(Get-Process -Id {int(pid.read_text())} -ErrorAction SilentlyContinue).ProcessName"],
                       capture_output=True, text=True)
    return "UnrealEditor" in p.stdout


def running(wait: float = 3.0) -> bool:
    if call("pass", wait=wait).get("success"):
        return True
    return alive() and bool(call("pass", wait=120).get("success"))       # compiling shaders, or loading a map


def start(timeout: int = 420, spare: int = 0, adapter: int | None = None) -> None:
    """Start the session: no window (off-screen, unattended, so nothing can wait on a dialog), shader model 6 or it stops."""
    proj = ur.sync_project()
    if running():
        print("the session is already running")
        return
    log = workspace() / "unreal" / "session.log"
    log.unlink(missing_ok=True)
    args = ",".join(f"'{a}'" for a in (win(proj / "Aquarium.uproject"), "/Engine/Maps/Entry", "-RenderOffscreen", "-unattended",
                    "-nosplash", "-NoSound", "-NoP4", "-NoLiveCoding", "-NoVerifyGC", f"-abslog={win(log.parent)}\\session.log",
                    *(["-ini:Engine:[DevOptions.Shaders]:NumUnusedShaderCompilingThreads=" + str(spare)] if spare else []),
                    *([f"-graphicsadapter={adapter}"] if adapter is not None else [])))
    p = subprocess.run(["powershell.exe", "-NoProfile", "-Command",
                        f"(Start-Process -FilePath '{win(ur.engine(False))}' -ArgumentList {args} -WindowStyle Hidden -PassThru).Id"],
                       check=True, capture_output=True, text=True)
    pid = p.stdout.strip()
    (workspace() / "unreal" / "session.pid").write_text(pid)
    t0 = time.time()
    while time.time() - t0 < timeout:
        if call("pass", wait=4.0).get("success"):
            if "PCD3D_SM6" not in log.read_text(errors="replace"):
                stop()
                sys.exit("the session came up without shader model 6 (Lumen, Nanite and virtual shadow maps would be off): stopped")
            call("import unreal\nunreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_set_viewport_realtime(False)")
            subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", win(Path(__file__).with_name("yield.ps1")),
                            "-id", pid], check=False)      # a live picture on the same card comes first
            print(f"session up in {time.time() - t0:.0f}s, Windows pid {pid}, shader model 6")
            return
        time.sleep(3)
    sys.exit(f"the Unreal session (pid {pid}) did not come up; see {log}")


def stop() -> None:
    call("import unreal\nunreal.SystemLibrary.quit_editor()\n")
    print("asked the session to quit")


def show(res: dict, keep: int = 30) -> bool:
    out = [o.get("output", "").rstrip() for o in res.get("output", [])]
    lines = [l for l in out if "AQ:" in l or "Error" in l or "Traceback" in l]
    for l in lines[-keep:]:
        print("  ", l[-1500:])
    if not res.get("success"):
        print("   FAILED:", str(res.get("result") or res.get("error") or res)[:800])
    return bool(res.get("success")) and not any("AQ: FAILED" in l for l in lines)


def session(body: str, timeout: int = 3600) -> bool:
    """Run Python in the session with the aquarium's build scripts freshly loaded."""
    head = f"""import sys, importlib, traceback
sys.path.insert(0, r'{win(ur.proj_dir() / "Python")}') if r'{win(ur.proj_dir() / "Python")}' not in sys.path else None
import aq_lib, aq_waves, aq_sea, aq_quality, aq_import, aq_materials, aq_level, aq_fish, aq_render
for m in (aq_lib, aq_waves, aq_sea, aq_quality, aq_import, aq_materials, aq_level, aq_fish, aq_render): importlib.reload(m)
from aq_lib import log
sc = aq_lib.scene()
try:
"""
    code = head + "".join("    " + l + "\n" for l in body.splitlines()) + "except Exception:\n    log('FAILED', traceback.format_exc())\n"
    log = workspace() / "unreal" / "session.log"
    t0, at = time.time(), log.stat().st_size if log.exists() else 0
    ok = show(call(code, timeout=timeout), 60)
    with open(log, errors="replace") as f:                      # a material that does not compile says so only here
        f.seek(at)
        lines = f.read().splitlines()
    bad: dict[str, list[str]] = {}
    for i, l in enumerate(lines):
        if "Failed to compile Material" in l:                   # "... Material for X" or "... Material /Game/... for platform X"
            name = next((w for w in l.split("Failed to compile Material")[1].split() if w.startswith("/")), l.split("[AssetLog]")[-1].split(":")[0].strip())
            bad[name] = [x.strip() for x in lines[i + 1:i + 14] if "error" in x]
    for name, why in bad.items():
        ok = False
        print("   DID NOT COMPILE", name, *(f"\n      {w[:300]}" for w in why))
    print(f"{'ok' if ok else 'FAILED'} in {time.time() - t0:.0f}s")
    return ok


def render(name: str, size: tuple[int, int], frames: int, percent: float, quality: str, warmup: int, cvars: dict, fish: bool, timeout: int = 3600) -> Path:
    out = renders() / "unreal" / name
    out.mkdir(parents=True, exist_ok=True)
    for f in [*out.glob("*.png"), out / "done.txt"]:
        f.unlink(missing_ok=True)
    with ur.gpu_lock():
        t0 = time.time()
        if not session(f"aq_render.render(r'{win(out)}', {size[0]}, {size[1]}, {frames}, 60, {warmup}, {percent}, '{quality}', {cvars!r}, {fish})"):
            sys.exit(1)
        while not (out / "done.txt").exists() and time.time() - t0 < timeout:
            time.sleep(0.5)
    files = sorted(out.glob("*.png"))
    state = (out / "done.txt").read_text() if (out / "done.txt").exists() else "timed out"
    print(f"render {state}: {len(files)} frame(s) in {out} after {time.time() - t0:.0f}s")
    if state != "ok" or not files:
        sys.exit(1)
    return out


def film(frames: Path, out: Path, fps: int = 60) -> None:
    """The frames of a clip as HEVC, by the GPU's encoder."""
    out.parent.mkdir(parents=True, exist_ok=True)
    with ur.gpu_lock():
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-framerate", str(fps), "-i", str(frames / "%04d.png"),
                        "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-pix_fmt", "yuv420p", "-c:v", "hevc_nvenc", "-preset", "p6",
                        "-rc", "vbr", "-cq", "19", "-b:v", "0", "-maxrate", "120M", "-bufsize", "120M", "-colorspace", "bt709",
                        "-color_primaries", "bt709", "-color_trc", "bt709", "-tag:v", "hvc1", "-movflags", "+faststart", str(out)], check=True)
    print(f"{out}: {out.stat().st_size / 1e6:.1f} MB")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["start", "stop", "status", "import", "materials", "level", "push", "render", "py"])
    ap.add_argument("code", nargs="?", default="", help="py: the code; materials: which, comma separated (water wash sun reef soft fish boat anemone moray treeworm watchman instances)")
    ap.add_argument("--name", default="still")
    ap.add_argument("--frames", type=int, default=1)
    ap.add_argument("--warmup", type=int, default=60)
    ap.add_argument("--size", default="2560x1440")
    ap.add_argument("--percent", type=float, default=60)
    ap.add_argument("--quality", default="laptop")
    ap.add_argument("--cvar", action="append", default=[], help="name=number, more than once if need be")
    ap.add_argument("--no-fish", action="store_true")
    ap.add_argument("--t", type=float, default=40, help="how long the animals have been swimming, seconds")
    ap.add_argument("--event", action="append", default=[], help="send for a visitor 12 s before the picture (shark, eagle_ray, trevally, fusiliers ...)")
    ap.add_argument("--timeout", type=int, default=420, help="start: how long to wait for it, seconds")
    ap.add_argument("--spare", type=int, default=0, help="start: processor threads that the shader compilers leave free (0: as in DefaultEngine.ini)")
    ap.add_argument("--adapter", type=int, default=None, help="start: which graphics card, by its number in Unreal's log (not the one that draws the live picture)")
    ap.add_argument("--mp4", help="render: also make a film of the frames, named so in renders/clips")
    a = ap.parse_args()
    if a.cmd == "start":
        return start(a.timeout, a.spare, a.adapter)
    if a.cmd == "status":
        return print("running" if running() else "there, but not answering" if alive() else "not running")
    if a.cmd == "stop":
        return stop()
    if a.cmd == "py":
        return sys.exit(0 if session(a.code) else 1)
    if not running():
        start()
    ur.sync_project()
    if a.cmd in ("import", "level", "push", "materials"):
        ur.prepare()
        only = repr([x for x in a.code.split(",") if x])
        steps = {"import": ["aq_import.run(sc)"], "materials": [f"aq_materials.build(sc, {only})"], "level": ["aq_level.build(sc)"],
                 "push": ["aq_import.run(sc)", "aq_materials.build(sc)", "aq_level.build(sc)"]}[a.cmd]
        for s in steps:
            if not session(s):
                sys.exit(1)
        if a.cmd in ("level", "push"):                          # publish.py puts these live with the level that was built from them
            (ur.proj_dir() / "scene").mkdir(exist_ok=True)
            for f in ("reef.json", "reef_sdf.npz"):
                shutil.copyfile(ur.workspace() / ur.draft("scene") / f, ur.proj_dir() / "scene" / f)
    if a.cmd in ("push", "render"):
        fish = not a.no_fish and any((ur.assets() / "fish").glob("*/*.glb"))
        if fish:
            ur.record_fish(a.frames + 2 * a.warmup + 30, a.t, events=tuple(a.event))
        out = render(a.name, tuple(int(x) for x in a.size.split("x")), a.frames, a.percent, a.quality, a.warmup,
                     {k: float(v) for k, v in (c.split("=") for c in a.cvar)}, fish)
        if a.mp4:
            film(out, renders() / "clips" / a.mp4)


if __name__ == "__main__":
    main()
