"""Build the Unreal project's C++ (aquarium/unreal/Source and Plugins/SMAquarium) in the workspace.

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_build            # sync, build the editor target, check
    ... unreal_build --only Plugins/SMAquarium/Source/SMAquarium/Private/SMView.cpp      # copy these files alone, then build
    ... unreal_build --check                                                  # is the built plug-in up to date?
    ... unreal_build --project AquariumDev                                    # a second copy, to work on the plug-in
                                                                              # while others use the main one

Uses the compiler that ``get_compiler`` unpacks into the workspace. An Unreal that is running keeps the plug-in it loaded:
its DLL is moved aside, not overwritten, and the new one is used from the next start.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from aquarium.tools.common import AQ, host_tool, win, workspace

SRC = AQ / "unreal"
CODE = ["Source", "Plugins/SMAquarium"]             # ours alone: a file gone from the repo goes from the workspace too
SHARED = ["Aquarium.uproject", "Config"]
DLL = "Plugins/SMAquarium/Binaries/Win64/UnrealEditor-SMAquarium.dll"
BUILT = {"Binaries", "Intermediate"}


def project_dir(name: str = "Aquarium") -> Path:
    return workspace() / "unreal" / name


def files(root: Path) -> dict[Path, Path]:
    return {p.relative_to(root): p for p in root.rglob("*") if p.is_file() and not BUILT & set(p.relative_to(root).parts)}


def sync(dst: Path) -> list[str]:
    changed = []
    for part in [*CODE, *SHARED]:
        src = SRC / part
        have = files(src) if src.is_dir() else {Path("."): src}
        for rel, p in have.items():
            q = dst / part / rel
            if not q.exists() or q.read_bytes() != p.read_bytes():
                q.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(p, q)
                changed.append(str(Path(part) / rel))
        if part in CODE and (dst / part).exists():
            for rel, q in files(dst / part).items():
                if rel not in have:
                    q.unlink()
                    changed.append(f"removed {Path(part) / rel}")
    return changed


def copy_only(dst: Path, paths: list[str]) -> list[str]:
    for rel in paths:
        if not (SRC / rel).is_file() or not any(Path(rel).is_relative_to(part) for part in CODE):
            sys.exit(f"not a file of the code in {SRC}: {rel}")
    changed = [rel for rel in paths if not (dst / rel).exists() or (dst / rel).read_bytes() != (SRC / rel).read_bytes()]
    for rel in changed:
        (dst / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SRC / rel, dst / rel)
    return changed


def stale(dst: Path) -> str:
    """Why the built plug-in cannot be used, or nothing."""
    dll = dst / DLL
    if not dll.exists():
        return f"not built: {dll}"
    for part in CODE:
        for rel, p in files(SRC / part).items():
            if p.suffix in (".h", ".cpp", ".cs", ".uplugin"):
                q = dst / part / rel
                if not q.exists() or q.read_bytes() != p.read_bytes():
                    return f"{part}/{rel} has changed since the build"
                if q.stat().st_mtime > dll.stat().st_mtime:
                    return f"{part}/{rel} is newer than the DLL"
    return ""


def share_content(dst: Path) -> None:
    """A second copy of the project uses the main one's assets, through a Windows folder link."""
    main = project_dir() / "Content"
    if dst != project_dir() and main.exists() and not (dst / "Content").exists():
        subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", win(dst / "Content"), win(main)], cwd=workspace(), check=True, capture_output=True)


def free_dlls(dst: Path) -> None:
    """Windows lets a loaded DLL be renamed but not replaced."""
    for old in [*dst.glob("Binaries/Win64/*.in-use-*"), *dst.glob("Plugins/SMAquarium/Binaries/Win64/*.in-use-*")]:
        try:
            old.unlink()
        except OSError:
            pass
    for dll in [*dst.glob("Binaries/Win64/UnrealEditor-*.dll"), *dst.glob("Plugins/SMAquarium/Binaries/Win64/UnrealEditor-*.dll")]:
        try:
            dll.open("r+b").close()
        except OSError:
            print(f"an Unreal has {dll.name} open: moved aside")
            dll.rename(f"{dll}.in-use-{int(time.time())}")


def compact(log: str) -> list[str]:
    out = []
    for line in log.splitlines():
        if re.search(r"\b(fatal )?error\b( [A-Z]+\d+)?\s*:|\bError:|^ERROR|unresolved external|Result: |Total execution", line):
            line = re.sub(r"[A-Z]:\\[^:()]*\\([^\\:()]+\.(?:h|cpp|cs|usf|inl))", r"\1", line.strip())
            if line not in out:
                out.append(line)
    return out


def build(dst: Path, config: str, jobs: int) -> bool:
    ue = win(host_tool("unreal_engine") / "Engine" / "Build" / "BatchFiles" / "Build.bat")
    env = dict(os.environ)
    sdks = workspace() / "toolchain" / "AutoSDK"
    if sdks.exists():
        env["UE_SDKS_ROOT"] = win(sdks)
        env["WSLENV"] = ":".join(["UE_SDKS_ROOT", *filter(None, [env.get("WSLENV")])])
    free_dlls(dst)
    t0 = time.time()
    # taskset and nice do not reach Windows' programs: the shell that starts the compiler takes our cores, and the compiler takes the shell's
    cores = sum(1 << c for c in os.sched_getaffinity(0))
    p = subprocess.run(["powershell.exe", "-NoProfile", "-Command", f"$me = Get-Process -Id $PID; $me.ProcessorAffinity = {cores}; $me.PriorityClass = 'BelowNormal'; "
                        f"& '{ue}' AquariumEditor Win64 {config} '-Project={win(dst / 'Aquarium.uproject')}' -WaitMutex -NoHotReload -MaxParallelActions={jobs}; exit $LASTEXITCODE"],
                       cwd=workspace(), env=env, capture_output=True, text=True, errors="replace")
    log = p.stdout + p.stderr
    (dst / "build.log").write_text(log)
    lines = compact(log)
    for line in lines[:40]:
        print("  ", line[:260])
    if len(lines) > 40:
        print(f"   ... {len(lines) - 40} more in {dst / 'build.log'}")
    print(f"build {'done' if p.returncode == 0 else 'FAILED'} in {time.time() - t0:.0f} s")
    return p.returncode == 0


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", default="Aquarium", help="folder under <workspace>/unreal")
    ap.add_argument("--config", default="Development", choices=["Debug", "DebugGame", "Development"])
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--only", nargs="+", metavar="PATH", help="files under aquarium/unreal: these are copied and nothing else")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    dst = project_dir(a.project)
    if not a.check:
        changed = copy_only(dst, a.only) if a.only else sync(dst)
        share_content(dst)
        print(f"synced to {dst}: " + (", ".join(changed[:8]) + (f" and {len(changed) - 8} more" if len(changed) > 8 else "") or "no change"))
        if not build(dst, a.config, a.jobs):
            sys.exit(1)
    if why := stale(dst):
        sys.exit(f"plug-in out of date: {why}")
    print("plug-in is up to date")


if __name__ == "__main__":
    main()
