"""Make a slot's stand-alone program: our plug-in, the engine and the slot's own content, cooked, with nothing of the editor.

    ~/.venvs/sm-aquarium/bin/python aquarium/handover/wip/fast-start/slot_program.py <slot folder> [--to <folder>] [--no-sync]

It works in a project of its own (<workspace>/unreal/FastCook): the slot's Content, Config and plug-in are mirrored there, the program is built
again when the plug-in's source has changed, what has changed is cooked (Zen remembers the rest), and the result is staged as one container.
Only a complete result is copied to <slot>/Program. The slot's Content stays: with it the editor can still draw the slot (the way back).
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[3]), str(HERE)]

import slot_lean  # noqa: E402
from aquarium.tools.common import AQ, host_tool, win, workspace  # noqa: E402
from aquarium.tools.unreal_build import files  # noqa: E402

PROJECT = workspace() / "unreal" / "FastCook"
EXE = Path("Aquarium/Binaries/Win64/Aquarium.exe")           # in the staged folder
PAKS = Path("Aquarium/Content/Paks")
# the engine's Config asks for two of Niagara's settings, which is not there: they alone make a good cook end with "2 errors"
HARMLESS = re.compile(r"RendererSettings failed to find console variable fx\.GPUSimulationTextureSize[XY]\b")
ENGINE_INI = """
; --- the cooking project's own (slot_program.py)
[/Script/WindowsTargetPlatform.WindowsTargetSettings]
!D3D11TargetedShaderFormats=ClearArray
[DevOptions.Shaders]
NumUnusedShaderCompilingThreads=17
NumUnusedShaderCompilingThreadsDuringGame=17
ShaderCompilerCoreCountThreshold=64
PercentageUnusedShaderCompilingThreads=85
"""
GAME_INI = """[/Script/EngineSettings.GeneralProjectSettings]
ProjectID=5B7F0C2E4D1A4E6F9A3C8D2E1F604B71
ProjectName=Aquarium

; everything of ours is named by path at run time (species, their _v1 looks, parameter collections, levels), so the whole folder is cooked
[/Script/UnrealEd.ProjectPackagingSettings]
+DirectoriesToAlwaysCook=(Path="/Game/Aquarium")
bCookMapsOnly=False
IncludePrerequisites=False
IncludeCrashReporter=False
"""


def job(name: str, command: str) -> tuple[int, str]:
    t0 = time.time()
    log = PROJECT / f"{name}.log"
    code = subprocess.run([str(HERE / "win_job.sh"), str(log), "6", command]).returncode
    print(f"{name}: exit {code}, {time.time() - t0:.0f} s", flush=True)
    return code, log.read_text(errors="replace")


def mirror(src: Path, dst: Path, *extra: str) -> None:
    p = subprocess.run(["robocopy.exe", win(src), win(dst), "/MIR", *extra, "/R:2", "/W:1", "/MT:3", "/NJH", "/NDL", "/NFL", "/NP"],
                       capture_output=True, text=True, errors="replace", cwd=PROJECT)
    if p.returncode >= 8:
        sys.exit(f"copying {src} failed ({p.returncode}): {p.stdout[-400:]}")


def write(p: Path, text: str) -> None:
    if not p.exists() or p.read_text() != text:                # an unchanged file keeps its time, and the cook its memory
        p.write_text(text)


def code(src: Path, dst: Path) -> None:
    """Source files, by what is in them. A changed one gets today's date: the compiler goes by dates, and would not see an older version put back."""
    have, there = files(src), files(dst) if dst.exists() else {}
    for rel, p in have.items():
        if rel not in there or there[rel].read_bytes() != p.read_bytes():
            (dst / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, dst / rel)
    for rel in there.keys() - have.keys():
        there[rel].unlink()


def sync(slot: Path) -> None:
    PROJECT.mkdir(exist_ok=True)
    mirror(slot / "Content", PROJECT / "Content")
    code(AQ / "unreal" / "Source", PROJECT / "Source")
    code(slot / "Plugins", PROJECT / "Plugins")
    for d in ("Binaries/Win64", "Plugins/SMAquarium/Binaries/Win64"):          # the editor's half, which cooks
        (PROJECT / d).mkdir(parents=True, exist_ok=True)
        for f in (slot / d).glob("*"):
            if f.is_file() and ".in-use-" not in f.name:
                shutil.copy2(f, PROJECT / d / f.name)
    (PROJECT / "Config").mkdir(exist_ok=True)
    tmp = PROJECT / "Saved" / "slot"                                           # slot_lean writes into a copy, compared before it replaces
    shutil.rmtree(tmp, ignore_errors=True)
    (tmp / "Config").mkdir(parents=True)
    shutil.copyfile(slot / "Aquarium.uproject", tmp / "Aquarium.uproject")
    for f in (slot / "Config").glob("*.ini"):
        shutil.copyfile(f, tmp / "Config" / f.name)
    slot_lean.apply(tmp)
    with (tmp / "Config" / "DefaultEngine.ini").open("a") as f:
        f.write(ENGINE_INI)
    (tmp / "Config" / "DefaultGame.ini").write_text(GAME_INI)
    for f in [tmp / "Aquarium.uproject", *(tmp / "Config").iterdir()]:
        write(PROJECT / f.relative_to(tmp), f.read_text())
    for f in (PROJECT / "Config").iterdir():
        if not (tmp / "Config" / f.name).exists():
            f.unlink()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slot", type=Path)
    ap.add_argument("--to", type=Path, help="default: <slot>/Program")
    ap.add_argument("--no-sync", action="store_true", help="take the cooking project as it is")
    a = ap.parse_args()
    to, t0 = a.to or a.slot / "Program", time.time()
    engine, project = win(host_tool("unreal_engine")), win(PROJECT / "Aquarium.uproject") if (PROJECT / "Aquarium.uproject").exists() else win(PROJECT) + "\\Aquarium.uproject"
    if not a.no_sync:
        sync(a.slot)
        print(f"copied from {a.slot.name}, {time.time() - t0:.0f} s", flush=True)
    bad, _ = job("build", f"& '{engine}\\Engine\\Build\\BatchFiles\\Build.bat' Aquarium Win64 Development '-Project={project}' -WaitMutex -NoHotReload -MaxParallelActions=3")
    if bad:
        sys.exit(f"the program did not build: {PROJECT / 'build.log'}")
    _, log = job("cook", f"& '{engine}\\Engine\\Binaries\\Win64\\UnrealEditor-Cmd.exe' '{project}' -run=cook -targetplatform=Windows -unattended -nop4 -nosplash -nosound "
                            "-notraceserver -cookincremental -stdout")
    bad = [x for x in re.findall(r"^.*(?:Error: |Failed to compile Material).*$", log, re.M) if not HARMLESS.search(x)]
    count = re.findall(r"Cooked packages (\d+) Packages Remain (\d+)", log)
    if "LogCook: Display: Done!" not in log or bad:
        sys.exit("the cook failed:\n   " + "\n   ".join(x[:240] for x in bad[:12]))
    print("cooked", *(re.findall(r"LogCook: Display: (?:.*Incremental.*skipped.*|Peak Used.*|Packages Cooked:.*)", log)[:4] or count[-1:]))
    failed, _ = job("stage", f"& '{engine}\\Engine\\Build\\BatchFiles\\RunUAT.bat' BuildCookRun '-project={project}' -target=Aquarium -platform=Win64 -clientconfig=Development -nop4 "
                             f"-unattended -utf8output -skipbuild -skipbuildeditor -skipcook -stage -pak -iostore -nodebuginfo '-stagingdirectory={win(PROJECT)}\\Staged'")
    done = PROJECT / "Staged" / "Windows"
    if failed or not (done / EXE).exists() or not list((done / PAKS).glob("*.ucas")):
        sys.exit(f"staging failed: {PROJECT / 'stage.log'}")
    if to.resolve() != done.resolve():
        to.mkdir(exist_ok=True)
        mirror(done, to)
    (to / "made.json").write_text(json.dumps({"from": a.slot.name, "at": time.strftime("%F %T")}) + "\n")
    print(f"{to}: {sum(f.stat().st_size for f in to.rglob('*') if f.is_file()) / 1e9:.2f} GB, {time.time() - t0:.0f} s in all")


if __name__ == "__main__":
    main()
