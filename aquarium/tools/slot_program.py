"""Make a slot's stand-alone program: our plug-in, the engine and the slot's own content, cooked, with nothing of the editor.

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.slot_program <slot folder> [--to <folder>] [--no-sync]        (publish.py calls make())

It works in a project of its own (<workspace>/unreal/FastCook): the slot's Content, Config and plug-in are mirrored there, the program is built
again when the plug-in's source has changed, what has changed is cooked (Zen remembers the rest), and the result is staged as one container.
Only a complete result comes to <slot>/Program, at once, by a new name: an engine that runs from the slot meanwhile is not touched, the next start
takes it. The slot's Content stays: with it the editor can still draw the slot (the way back).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from aquarium.service.config import EXHIBITS
from aquarium.tools import slot_lean
from aquarium.tools.common import AQ, host_tool, win, workspace
from aquarium.tools.unreal_build import files

HERE = Path(__file__).resolve().parent

PROJECT = workspace() / "unreal" / "FastCook"
EXE = Path("Aquarium/Binaries/Win64/Aquarium.exe")           # in the staged folder
PAKS = Path("Aquarium/Content/Paks")
# the engine's Config asks for two of Niagara's settings, which is not there: they alone make a good cook end with "2 errors"
HARMLESS = re.compile(r"RendererSettings failed to find console variable fx\.GPUSimulationTextureSize[XY]\b")
ENGINE_INI = """
; --- the cooking project's own (slot_program.py)
; hardware ray tracing for Lumen's light where the card has it (the RTX 4060). On one without (the P4000) Unreal switches it off by itself, and
; Lumen traces its distance fields as before: one program, and each card at its best. The way back on one card: --arg=-noraytracing
[/Script/Engine.RendererSettings]
r.RayTracing=True
r.PathTracing=False
r.SkinCache.CompileShaders=True
r.Lumen.HardwareRayTracing=1
[/Script/WindowsTargetPlatform.WindowsTargetSettings]
!D3D11TargetedShaderFormats=ClearArray
[DevOptions.Shaders]
NumUnusedShaderCompilingThreads=14
NumUnusedShaderCompilingThreadsDuringGame=14
ShaderCompilerCoreCountThreshold=64
PercentageUnusedShaderCompilingThreads=70
"""
GAME_INI = """[/Script/EngineSettings.GeneralProjectSettings]
ProjectID=5B7F0C2E4D1A4E6F9A3C8D2E1F604B71
ProjectName=Aquarium

; everything of ours is named by path at run time (species, their _v1 looks, parameter collections, levels), so the whole folder is cooked.
; That setting leaves levels out: each is named below (sync adds them), or the program ends by itself when it is asked for one
[/Script/UnrealEd.ProjectPackagingSettings]
+DirectoriesToAlwaysCook=(Path="/Game/Aquarium")
bCookMapsOnly=False
IncludePrerequisites=False
IncludeCrashReporter=False
"""


def levels(content: Path) -> list[str]:
    """The scenes' own; a trial's stays out of the program."""
    ours = sorted({e.map.removeprefix("/Game/") + ".umap" for e in EXHIBITS.values()})
    return [x for x in ours if (content / x).exists()]


def job(name: str, command: str) -> tuple[int, str]:
    t0 = time.time()
    log = PROJECT / f"{name}.log"
    env = {**os.environ, "UE_SDKS_ROOT": win(workspace() / "toolchain" / "AutoSDK")}
    code = subprocess.run([str(HERE / "win_job.sh"), str(log), "6", command], env=env).returncode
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
    keep = set(levels(PROJECT / "Content"))
    for f in (PROJECT / "Content" / "Aquarium").rglob("*.umap"):
        if f.relative_to(PROJECT / "Content").as_posix() not in keep:
            f.unlink()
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
    (tmp / "Config" / "DefaultGame.ini").write_text(GAME_INI + "".join(f'+MapsToCook=(FilePath="/Game/{x[:-5]}")\n' for x in levels(slot / "Content")))
    for f in [tmp / "Aquarium.uproject", *(tmp / "Config").iterdir()]:
        write(PROJECT / f.relative_to(tmp), f.read_text())
    for f in (PROJECT / "Config").iterdir():
        if not (tmp / "Config" / f.name).exists():
            f.unlink()


def mend(slot: Path, engine: str) -> None:
    """Materials made before aq_ray.py was: their code is made legal for rays, here and in the slot, so that it is done once."""
    old = [p for p in (PROJECT / "Content" / "Aquarium").rglob("*.uasset")
           if any(m in (b := p.read_bytes()) for m in (b".Sample(", b".SampleBias(")) and b"RAYHITGROUPSHADER" not in b]
    if not old:
        return
    print(f"{len(old)} assets with code that a ray cannot run", flush=True)
    script = PROJECT / "aq_ray.py"
    shutil.copyfile(AQ / "unreal" / "Python" / "aq_ray.py", script)
    _, log = job("mend", f"& '{engine}\\Engine\\Binaries\\Win64\\UnrealEditor-Cmd.exe' '{win(PROJECT / 'Aquarium.uproject')}' -run=pythonscript '-script={win(script)}' "
                         "'-EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities' -unattended -nop4 -nosplash -nosound -notraceserver -stdout -FullStdOutLogOutput")
    if not re.search(r"aq_ray: \d+ of \d+ materials mended", log) or "NOT SAVED" in log:
        sys.exit(f"the materials were not mended: {PROJECT / 'mend.log'}")
    for x in re.findall(r"aq_ray: /Game/(\S+) mended", log):
        shutil.copy2(PROJECT / "Content" / f"{x}.uasset", slot / "Content" / f"{x}.uasset")
    print(*re.findall(r"aq_ray: \d+ of .*", log)[:1], flush=True)


def make(slot: Path, to: Path | None = None, copy: bool = True) -> Path:
    """The slot's program, in <slot>/Program. SystemExit when any part of it failed: then nothing is left there."""
    to, t0 = to or slot / "Program", time.time()
    done = PROJECT / "Staged" / "Windows"
    if copy:
        sync(slot)
        print(f"copied from {slot.name}, {time.time() - t0:.0f} s", flush=True)
    engine, project = win(host_tool("unreal_engine")), win(PROJECT / "Aquarium.uproject")
    mend(slot, engine)
    failed, _ = job("build", f"& '{engine}\\Engine\\Build\\BatchFiles\\Build.bat' Aquarium Win64 Development '-Project={project}' -WaitMutex -NoHotReload -MaxParallelActions=3")
    if failed:
        sys.exit(f"the program did not build: {PROJECT / 'build.log'}")
    # what is only partly cooked again keeps the shaders of the time before. After a cook that was cut off, or with other settings, those are not all
    # there, and the program ends at its start (26 Dec): then everything is cooked. The compiled shaders are remembered elsewhere, so it costs little
    good, now = PROJECT / "Saved" / "cooked_with.txt", "".join(p.read_text() for p in sorted((PROJECT / "Config").glob("*.ini")))
    again = " -cookincremental" if good.exists() and good.read_text() == now else ""
    good.unlink(missing_ok=True)
    print("cook:", "what has changed" if again else "everything", flush=True)
    _, log = job("cook", f"& '{engine}\\Engine\\Binaries\\Win64\\UnrealEditor-Cmd.exe' '{project}' -run=cook -targetplatform=Windows -unattended -nop4 -nosplash -nosound "
                         f"-notraceserver{again} -stdout")
    bad = [x for x in re.findall(r"^.*(?:Error: |Failed to compile Material).*$", log, re.M) if not HARMLESS.search(x)]
    if "LogCook: Display: Done!" not in log or bad:
        sys.exit("the cook failed:\n   " + "\n   ".join(x[:240] for x in bad[:12]))
    good.write_text(now)
    print(*re.findall(r"Packages Cooked: .*", log)[:1], flush=True)
    failed, _ = job("stage", f"& '{engine}\\Engine\\Build\\BatchFiles\\RunUAT.bat' BuildCookRun '-project={project}' -target=Aquarium -platform=Win64 -clientconfig=Development -nop4 "
                             f"-unattended -utf8output -skipbuild -skipbuildeditor -skipcook -stage -pak -iostore -nodebuginfo '-stagingdirectory={win(PROJECT)}\\Staged'")
    if failed or not (done / EXE).exists() or not list((done / PAKS).glob("*.ucas")):
        sys.exit(f"staging failed: {PROJECT / 'stage.log'}")
    staged = (done / "Manifest_UFSFiles_Win64.txt").read_text(errors="replace")
    missing = [x for x in levels(PROJECT / "Content") if f"Content/{x}\t" not in staged]
    if missing:
        sys.exit(f"levels that did not get into the program: {', '.join(missing)}")
    if to.resolve() != done.resolve():
        new = to.with_name(to.name + ".new")
        new.mkdir(exist_ok=True)
        mirror(done, new)
        if to.exists():
            shutil.rmtree(to)                                  # OSError while an engine runs from it: then the old one stays
        new.rename(to)
    print(f"{to}: {sum(f.stat().st_size for f in to.rglob('*') if f.is_file()) / 1e9:.2f} GB, {time.time() - t0:.0f} s in all")
    return to


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slot", type=Path)
    ap.add_argument("--to", type=Path, help="default: <slot>/Program")
    ap.add_argument("--no-sync", action="store_true", help="take the cooking project as it is")
    a = ap.parse_args()
    make(a.slot, a.to, not a.no_sync)


if __name__ == "__main__":
    main()
