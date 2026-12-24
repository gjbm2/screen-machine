"""The sea alone (Plugins/SMAquarium, SMSea.cpp), on an empty map: its maps as files, their statistics, a film and what it costs.

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.sea_check                      # the maps at 60 s and a week later, and the numbers
    ... sea_check --film --seconds 12                                                # height and caustics as a film
    ... sea_check --bench                                                            # GPU milliseconds
    ... sea_check --warp                                                             # without the graphics card
    ... --project Aquarium                                                           # another copy of the project; --cvar sm.Sea.Wind=9 ...

Holds the GPU lock while the engine runs (under a minute), and stops the engine if the card fills up. Files land in <workspace>/renders/sea.
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

from aquarium.tools import unreal_run as ur
from aquarium.tools.common import renders, win, workspace

TILE, TILE_X = (23.0, 7.3, 2.4), ((1.0, 0.0), (0.7986, 0.6018), (0.9336, -0.3584))            # m, as in SMSeaSample.ush
DEPTHS, CAUSTIC_M, CAUSTIC_N = (1.2, 2.0, 3.3), 8, 640
FULL_MIB, NEEDS_MIB, LIMIT_S = 7900, 650, 100
WEEK = 604800
ADAPTER = 0


def on_card() -> int:                                  # of the card that ADAPTER names
    p = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True)
    return int(p.stdout.splitlines()[ADAPTER])


def engine(project: str, cmds: list[str], cvars: list[str], extra: list[str], log: str, card: bool) -> str:
    """Run the empty map with these console commands; returns the log's text. Off the card, Windows' own software renderer
    draws, at idle priority: the same maps, no memory of the card and no lock."""
    proj = workspace() / "unreal" / project / "Aquarium.uproject"
    out = renders() / "sea" / f"{log}.log"
    out.unlink(missing_ok=True)
    light = ["r.Nanite=0", "r.Lumen.DiffuseIndirect.Allow=0", "r.VolumetricFog=0", "r.AntiAliasingMethod=0", "r.ScreenPercentage=50", "r.VSync=0",
             "r.Streaming.PoolSize=100", f"t.MaxFPS={60 if card else 4}"]
    args = [win(proj), "/Engine/Maps/Entry", "-game", "-RenderOffscreen", "-ForceRes", "-ResX=320", "-ResY=180", "-unattended", "-nosplash", "-NoSound",
            "-NoVerifyGC", "-NoLiveCoding", "-NoP4", "-NoLoadingScreen", "-dpcvars=" + ",".join(light + cvars), '-ExecCmds="' + ",".join(cmds) + '"', f"-abslog={win(out)}", *extra]
    args += [f"-graphicsadapter={ADAPTER}"] if card else ["-warp", "-AllowSoftwareRendering"]
    quoted = ",".join("'" + a + "'" for a in args)
    limit = LIMIT_S if card else 420
    cores = sum(1 << c for c in os.sched_getaffinity(0))         # taskset holds the engine to its cores too
    for _ in range(40):                                        # another engine may be about to leave
        if not card or on_card() < FULL_MIB - NEEDS_MIB:
            break
        time.sleep(15)
    with ur.gpu_lock() if card else contextlib.nullcontext():
        used = on_card()
        if card and used > FULL_MIB - NEEDS_MIB:
            sys.exit(f"the card has {used} MiB in use: no room for another engine (--warp needs none)")
        t0, most, why = time.time(), used, ""
        pid = subprocess.run(["powershell.exe", "-NoProfile", "-Command", f"(Start-Process -FilePath '{win(ur.engine(True))}' -ArgumentList {quoted} -WindowStyle Hidden "
                              "-PassThru | % { $_.PriorityClass = '" + ("BelowNormal" if card else "Idle") + "'; $_.ProcessorAffinity = " + str(cores) + "; $_.Id })"],
                             capture_output=True, text=True, check=True).stdout.strip()
        while pid in subprocess.run(["tasklist.exe", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True, errors="replace").stdout:
            most = max(most, on_card())
            why = "the card was full" if card and most > FULL_MIB else f"still running after {limit} s" if time.time() - t0 > limit else ""
            if why:
                subprocess.run(["taskkill.exe", "/F", "/PID", pid], capture_output=True)
                break
            time.sleep(1)
    print(f"engine ran {time.time() - t0:.0f} s; card {used} MiB before, {most} at most")
    text = out.read_text(errors="replace") if out.exists() else ""
    for line in [l for l in text.splitlines() if "sea:" in l or "Fatal error" in l or ": error:" in l or "Ensure condition" in l][:20]:
        print("  ", line[-300:])
    if why:
        sys.exit("stopped the engine: " + why)
    return text


def load(folder: Path, name: str, i: int, slices: int) -> np.ndarray:
    a = np.fromfile(folder / f"{name}_{i:04d}.bin", np.float16).astype(np.float32)
    n = round((a.size / 4 / slices) ** 0.5)
    return a.reshape(slices, n, n, 4)


def lookup(m: np.ndarray, i: int, p: np.ndarray) -> np.ndarray:
    """Tile i of a map at points p (m), bilinear."""
    n = m.shape[1]
    x, y = TILE_X[i]
    u = np.stack([p[..., 0] * x + p[..., 1] * y, p[..., 1] * x - p[..., 0] * y], -1) / TILE[i] * n - 0.5
    c = np.floor(u).astype(int)
    f = (u - c)[..., None]
    at = lambda dx, dy: m[i, (c[..., 1] + dy) % n, (c[..., 0] + dx) % n]
    return (at(0, 0) * (1 - f[..., 0, :]) + at(1, 0) * f[..., 0, :]) * (1 - f[..., 1, :]) + (at(0, 1) * (1 - f[..., 0, :]) + at(1, 1) * f[..., 0, :]) * f[..., 1, :]


def surface(move: np.ndarray, slope: np.ndarray, p: np.ndarray):
    """The sum of the tiles at p: moved (3), slope (2), fold, gust."""
    a, b, c = (lookup(move, i, p) for i in range(3))
    g = (a[..., 3] * b[..., 3])[..., None]
    sa, sb, sc = (lookup(slope, i, p) for i in range(3))
    fold = sa[..., 2] * (1 + (sb[..., 2] - 1) * g[..., 0]) * (1 + (sc[..., 2] - 1) * g[..., 0])
    return a[..., :3] + (b[..., :3] + c[..., :3]) * g, sa[..., :2] + (sb[..., :2] + sc[..., :2]) * g, fold, g[..., 0]


def grid(side: float, n: int, corner=(0.0, 0.0)) -> np.ndarray:
    x = (np.arange(n) + 0.5) / n * side
    return np.stack(np.meshgrid(x + corner[0], x + corner[1]), -1)


def statistics_of(folder: Path) -> None:
    move, slope, light = load(folder, "move", 0, 3), load(folder, "slope", 0, 3), load(folder, "caustic", 0, len(DEPTHS))
    print(f"== {folder.name}: all finite: {all(np.isfinite(x).all() for x in (move, slope, light))}; swell {move[2, 0, 0, 3]:.3f} m; steepness {move[2, 0, 1, 3]:.3f} (1 = in a wind of 7 m/s)")
    for i in range(3):
        s, h = slope[i, ..., :2], move[i, ..., 2]
        print(f"   tile {TILE[i]:4.1f} m: height rms {h.std():.4f} ({h.min():+.3f} to {h.max():+.3f}) m, slope rms {np.sqrt((s ** 2).sum(-1).mean()):.3f},"
              f" sideways rms {np.sqrt((move[i, ..., :2] ** 2).sum(-1).mean()):.4f} m, fold {slope[i, ..., 2].min():.2f} to {slope[i, ..., 2].max():.2f}")
    m, s, fold, gust = surface(move, slope, grid(60, 1500))
    skew = lambda x: float((fold * (x - (fold * x).mean() / fold.mean()) ** 3).mean() / fold.mean() / ((fold * x ** 2).mean() / fold.mean()) ** 1.5)     # over the moved surface
    print(f"   all, 60 m square: height rms {m[..., 2].std():.3f} ({m[..., 2].min():+.2f} to {m[..., 2].max():+.2f}) m, slope rms {np.sqrt((s ** 2).sum(-1).mean()):.3f}, 99.9% {np.quantile(np.hypot(*np.moveaxis(s, -1, 0)), 0.999):.2f}")
    print(f"      height skewness {skew(m[..., 2]):+.2f}, slope kurtosis {float(((s[..., 0] - s[..., 0].mean()) ** 4).mean() / s[..., 0].var() ** 2):.2f} (3 = no crests),"
          f" fold 0.1% {np.quantile(fold, 0.001):.2f}, folded {100 * (fold < 0).mean():.3f}%, gust {gust.min():.2f} to {gust.max():.2f}, foam over 0.5 {100 * (slope[..., 3] > 0.5).mean():.2f}%")
    f = np.abs(np.fft.fft2(m[..., 2] - m[..., 2].mean())) ** 2
    ac = np.fft.ifft2(f).real
    ac /= ac[0, 0]
    y, x = np.indices(ac.shape)
    far = np.hypot(np.minimum(x, 1500 - x), np.minimum(y, 1500 - y)) * 0.04
    k = np.argmax(np.where((far > 4) & (far < 29), ac, -1))
    print(f"      height most like itself {ac.flat[k]:.2f} at {far.flat[k]:.1f} m aside")
    for i, d in enumerate(DEPTHS):
        g = light[i, ..., :3]
        q = np.quantile(g[..., 1], (0.01, 0.5, 0.99, 0.999))
        print(f"   caustics {d} m: mean {g.reshape(-1, 3).mean(0).round(3)}, contrast {g[..., 1].std() / g[..., 1].mean():.2f}, 1% 50% 99% 99.9%: {q.round(2)}, most {g.max():.1f},"
              f" red to blue {np.abs(g[..., 0] - g[..., 2]).mean():.3f}")


def picture(a: np.ndarray, path: Path) -> None:
    Image.fromarray((np.clip(a, 0, 1) * 255).astype("u1")).save(path)


def shaded(folder: Path, i: int, side=24.0, n=720) -> tuple[np.ndarray, np.ndarray]:
    """The surface from above in slanting light, and its height, with the swell left out."""
    m, s, _, _ = surface(load(folder, "move", i, 3), load(folder, "slope", i, 3), grid(side, n))
    lit = 0.45 + 1.1 * (s[..., 0] * 0.8 + s[..., 1] * 0.6)
    h = 0.5 + m[..., 2] / 0.5
    return lit, h


def pictures(folder: Path) -> None:
    lit, h = shaded(folder, 0, n=1024)
    picture(lit, folder / "surface.png")
    picture(h, folder / "height.png")
    light = load(folder, "caustic", 0, len(DEPTHS))[..., :3]
    tone = lambda x: (x / 4) ** (1 / 2.2)
    picture(np.concatenate([tone(x) for x in light], 1), folder / "caustics.png")
    wrap = np.concatenate([light[1]] * 2, 1)
    picture(tone(np.concatenate([wrap] * 2, 0)[::2, ::2]), folder / "caustics_2x2.png")
    print(f"   pictures in {folder}: surface.png (24 m, slope), height.png, caustics.png ({CAUSTIC_M} m each: {DEPTHS} m deep), caustics_2x2.png (the seam)")


def film(folder: Path, frames: int, fps: int) -> None:
    out = folder.parent / f"{folder.name}.mp4"
    p = subprocess.Popen(["nice", "-n", "19", "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1440x720", "-r", str(fps), "-i", "-",
                          "-threads", "3", "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE)
    for i in range(frames):
        lit, _ = shaded(folder, i)
        a = np.fromfile(folder / f"caustic_{i:04d}.bin", np.float16).reshape(CAUSTIC_N // 2, CAUSTIC_N // 2, 4)[..., :3].astype(np.float32)
        a = np.asarray(Image.fromarray((np.clip((a / 4) ** (1 / 2.2), 0, 1) * 255).astype("u1")).resize((720, 720), Image.BILINEAR))
        left = np.repeat((np.clip(lit, 0, 1) * 255).astype("u1")[..., None], 3, -1)
        p.stdin.write(np.concatenate([left, a], 1).tobytes())
    p.stdin.close()
    p.wait()
    print(f"{out}: left the surface, 24 m; right the caustics {DEPTHS[1]} m down, {CAUSTIC_M} m")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", default="AquariumDev")
    ap.add_argument("--cvar", action="append", default=[])
    ap.add_argument("--film", action="store_true")
    ap.add_argument("--warp", action="store_true", help="draw on the processor, slowly, when the card has no room")
    ap.add_argument("--bench", action="store_true")
    ap.add_argument("--seconds", type=float, default=10)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--t", type=float, default=60)
    ap.add_argument("--name", default="")
    ap.add_argument("--adapter", type=int, default=0, help="which graphics card, by its number in Unreal's log (and nvidia-smi's): not the one that draws the live picture")
    a = ap.parse_args()
    global ADAPTER
    ADAPTER = a.adapter
    root = renders() / "sea"
    root.mkdir(exist_ok=True)
    if a.bench:
        engine(a.project, ["t.MaxFPS 60"], ["sm.Sea=2", *a.cvar], ["-csvCaptureFrames=600", "-ExitAfterCsvProfiling", "-csvGpuStats"], "bench", True)
        user = subprocess.run(["cmd.exe", "/c", "echo %LOCALAPPDATA%"], capture_output=True, text=True, cwd="/mnt/c").stdout.strip()
        local = Path(subprocess.run(["wslpath", user], capture_output=True, text=True).stdout.strip())
        places = (local / "UnrealEngine" / "5.9" / "Saved" / "Profiling" / "CSV", workspace() / "unreal" / a.project / "Saved" / "Profiling" / "CSV")
        found = max((f for p in places if p.exists() for f in p.glob("*.csv")), key=lambda f: f.stat().st_mtime)
        csv.field_size_limit(10 ** 9)
        rows = list(csv.reader(open(found, errors="replace")))
        for n in sorted(x for x in rows[0] if "SMSea" in x):
            v = []
            for r in rows[1:]:
                try:
                    v.append(float(r[rows[0].index(n)]))
                except (ValueError, IndexError):
                    pass
            v = sorted(v[200:])
            print(f"   {n}: median {statistics.median(v):.3f} ms, 95% {v[int(0.95 * len(v))]:.3f}, least {v[0]:.3f}, {len(v)} frames")
        return
    name = a.name or ("film" if a.film else "maps")
    folder = root / name
    folder.mkdir(exist_ok=True)
    if a.film:
        n = int(a.seconds * a.fps)
        engine(a.project, [f"sm.Sea.Dump {win(folder)} {a.t} {1 / a.fps:.6f} {n} film", "quit"], a.cvar, [], name, not a.warp)
        film(folder, n, a.fps)
        for f in folder.glob("*.bin"):
            f.unlink()
        return
    later = root / f"{name}_week"
    later.mkdir(exist_ok=True)
    engine(a.project, [f"sm.Sea.Dump {win(folder)} {a.t} 0.016667 2", f"sm.Sea.Dump {win(later)} {a.t + WEEK} 0.016667 2", "quit"], a.cvar, [], name, not a.warp)
    for f in (folder, later):
        statistics_of(f)
    pictures(folder)


if __name__ == "__main__":
    main()
