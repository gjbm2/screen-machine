"""Time a start of the aquarium's engine from the private copy FastStart, and take a still of it (RESUME.md beside this file).

    cd <repo>; P=aquarium/handover/wip/fast-start/bench.sh
    aquarium/tools/builder_cpu.sh python aquarium/handover/wip/fast-start/start_bench.py capture     # once: one moment of each real world
    $P run before reef --still            # process start -> first video access unit, on the P4000; then a still at a fixed world time
    $P run after reef big-tank            # variants are in VARIANTS
    $P gaps <log>                         # where a start's time went
    $P compare a.png b.png

It never touches the live service: its own link port, its own copy, Unreal adapter 1. It does not start while a screen shows a live picture
or an aquarium is watched, and ends its engine at once if somebody begins to watch.
"""
from __future__ import annotations

import argparse
import asyncio
import fcntl
import json
import os
import pickle
import re
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))

import numpy as np  # noqa: E402

from aquarium.service import config, protocol as P, views  # noqa: E402
from aquarium.tools.common import win, workspace  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
import slot_lean  # noqa: E402  (beside this file)

COPY = workspace() / "unreal" / "FastStart"
OUT = COPY / "bench"
GAME = workspace() / "unreal" / "FastCook"
LIVE = workspace() / "unreal" / "Live_b"          # only read
PORT = 18708
CVARS = ["sm.OneFamily=1", "r.AllowOcclusionQueries=0", "r.RDG.Validation=0"]       # as deployments/finsbury/services/sm-aquarium.env
SHOT_AT = 25.0                              # seconds of world time after the state link is up
# a variant: which .uproject and Config of the copy, and what is added to the live command line
VARIANTS = json.loads((Path(__file__).parent / "variants.json").read_text())


def processor(seconds: int) -> subprocess.Popen:
    """Windows' processor over the next ``seconds``: one sample, so it costs nothing itself."""
    return subprocess.Popen(["powershell.exe", "-NoProfile", "-Command", "(Get-Counter '\\Hyper-V Hypervisor Logical Processor(_Total)\\% Total Run Time' "
                             f"-SampleInterval {seconds}).CounterSamples[0].CookedValue"], stdout=subprocess.PIPE, text=True, cwd="/mnt/c")


def ps(cmd: str) -> str:
    return subprocess.run(["powershell.exe", "-NoProfile", "-Command", cmd], capture_output=True, text=True, cwd="/mnt/c").stdout.strip()


def watched() -> str:
    """What bench.sh last heard; nothing when nobody watches."""
    f = Path(os.environ["BENCH_WATCH"])
    try:
        said, old = f.read_text().strip(), time.time() - f.stat().st_mtime
    except OSError:
        return "no answer about who is watching"
    return f"an answer {old:.0f} s old about who is watching" if old > 12 else "" if said == "quiet" else said or "no answer about who is watching"


def capture() -> None:
    from aquarium.service.world.runner import WorldRunner, load
    OUT.mkdir(exist_ok=True)
    for name in ("reef", "big-tank"):
        e = config.EXHIBITS[name]
        win_ = views.windows(strength=0.5 if e.eye_strength is None else e.eye_strength, scale=e.scale, eye_back=e.eye_back, eye_drop=e.eye_drop)
        view = win_["devtest-l"]
        r = WorldRunner(COPY / "scene", 1, [view], world=e.world, cast=e.cast, events=e.events)
        w = load(e.world)(COPY / "scene", 1, [view], night=0.0)
        for _ in range(600):
            w.step()
        msg = w.message(seq=0, time=10.0, epoch=1)
        with open(OUT / f"{name}.pkl", "wb") as f:
            pickle.dump({"map": e.map, "species": r.species(), "roster": P.pack_roster(np.asarray(r.roster()[1]), epoch=1), "msg": msg, "view": view}, f)
        print(name, len(r.species()), "species,", len(msg), "bytes a tick", flush=True)


def restamp(msg: bytes, seq: int, t: float) -> bytes:
    """The same moment again, with another time: every message in the bytes gets it."""
    out, at = b"", 0
    while at < len(msg):
        h = P.unpack_header(msg[at:at + P.HEADER_BYTES])
        body = msg[at + P.HEADER_BYTES:at + P.HEADER_BYTES + h.size]
        out += P.pack_header(h.type, h.size, flags=h.flags, seq=seq, time=t, index=h.index, epoch=1) + body
        at += P.HEADER_BYTES + h.size
    return out


class Run:
    def __init__(self, variant: str, scene: str, still: bool, n: int, views: int = 1, then: tuple = ()):
        self.v, self.scene, self.still = VARIANTS[variant], scene, still
        self.name = f"{variant}_{scene}_{n}"
        self.views, self.then, self.level = views, then, 0
        self.d = pickle.loads((OUT / f"{scene}.pkl").read_bytes())
        self.run = uuid.uuid4().hex[:12]
        self.at: dict[str, float] = {}
        self.pid, self.next, self.waiting, self.frames = 0, 0, {}, 0
        self.control = None
        self.first, self.stated = asyncio.Event(), asyncio.Event()
        self.set_up = asyncio.Event()
        self.says: list[str] = []

    def mark(self, what: str) -> None:
        self.at.setdefault(what, round(time.monotonic() - self.t0, 2))

    def command(self, host: str) -> list[str]:
        opts = config.parse(["--port", "18707", "--link-port", str(PORT), "--link-host", host, "--adapter", "1", *sum([["--cvar", c] for c in CVARS], [])])
        argv, _ = config.command(opts, self.run, self.scene)
        live = win(config._paths()[1])
        argv = [a.replace(live, win(COPY)) if a.endswith(".uproject") else a for a in argv if not a.startswith("-AbsLog")]
        assert "FastStart" in argv[1] and "-graphicsadapter=1" in argv
        if "program" in self.v:                             # the cooked stand-alone program: no project, nothing of the editor's
            drop = {"-game", "-NoVerifyGC", "-NoLiveCoding", "-NoP4", "-AssetGatherAll=false"} | set(self.v.get("drop", []))
            exe = GAME / self.v["program"]
            assert exe.exists(), f"not there: {exe}"
            return [str(exe)] + [a for a in argv[2:] if a not in drop] + [f"-AbsLog={win(OUT)}\\{self.name}.log"] + self.v.get("add", [])
        d = json.loads((config.REPO / "aquarium" / "unreal" / "Aquarium.uproject").read_text())       # the variant's project file, written each time
        if "plugins" in self.v:                             # these, and none that the engine turns on by itself
            d["DisableEnginePluginsByDefault"] = True
            d["Plugins"] = [{"Name": n, "Enabled": True} for n in self.v["plugins"]]
        (COPY / "Aquarium.uproject").write_text(json.dumps(d, indent="\t") + "\n")
        (COPY / "Config").mkdir(exist_ok=True)
        for f in (LIVE / "Config").iterdir():               # the live slot's settings, and the variant's after them
            shutil.copyfile(f, COPY / "Config" / f.name)
        for f in (COPY / "Config").iterdir():
            if not (LIVE / "Config" / f.name).exists():
                f.unlink()
        for name, lines in self.v.get("ini", {}).items():
            with (COPY / "Config" / name).open("a") as f:
                f.write("\n; faster start (aquarium/handover/wip/fast-start)\n" + "\n".join(lines) + "\n")
        if self.v.get("lean"):                              # what publish would do to a slot
            slot_lean.apply(COPY)
        drop = self.v.get("drop", [])
        return [a for a in argv if a not in drop] + [f"-AbsLog={win(OUT)}\\{self.name}.log"] + self.v.get("add", [])

    async def ask(self, op: str, timeout: float = 90, **f) -> dict:
        self.next += 1
        fut = self.waiting[self.next] = asyncio.get_running_loop().create_future()
        self.control.write(json.dumps({"id": self.next, "op": op, **f}).encode() + b"\n")
        r = await asyncio.wait_for(fut, timeout)
        if not r.get("ok"):
            self.says.append(f"{op} {f.get('name', '')}: {r.get('error')}")
        return r

    async def serve(self, r, w) -> None:
        try:
            hello = json.loads(await r.readline())
            if hello.get("run") != self.run:
                return
            self.pid = hello["pid"]
            role = hello["role"]
            self.mark(role + " link")
            level, d, ready = self.level, self.d, self.set_up
            if role == "control":
                self.control = w
                task = asyncio.create_task(self.setup())
                while line := await r.readline():
                    m = json.loads(line)
                    if m.get("id") in self.waiting:
                        self.waiting.pop(m["id"]).set_result(m)
                    else:
                        self.says.append(line.decode().strip())
                task.cancel()
            elif role == "state":
                await ready.wait()
                w.write(d["roster"])
                t, k = time.monotonic(), 0
                self.stated_at = t
                self.stated.set()
                while True:
                    w.write(restamp(d["msg"], k, 100.0 + k / 60))
                    await w.drain()
                    k += 1
                    await asyncio.sleep(max(0.0, t + k / 60 - time.monotonic()))
            else:
                while True:
                    h = P.unpack_header(await r.readexactly(P.HEADER_BYTES))
                    await r.readexactly(h.size)
                    if level == self.level:             # not the last of the scene before
                        self.mark("first picture")
                        self.frames += 1
                        self.first.set()
        except (OSError, asyncio.IncompleteReadError):
            pass
        finally:
            w.close()

    async def setup(self) -> None:
        own = dict(c.split("=", 1) for c in CVARS)
        asks = [self.ask("cvar", name=name, value=str(value)) for name, value in {**config.quality()["laptop"], **own}.items()]
        if self.v.get("at_once"):                           # one frame for all of them instead of one each
            await asyncio.gather(*asks)
        else:
            for a in asks:
                await a
        await self.ask("species", list=self.d["species"])
        self.mark("species")
        self.set_up.set()
        for v in range(self.views):
            await self.ask("view_open", view=v, screen=f"bench{v}", w=2560, h=1440, fps=60, resolution=0.5, bitrate=120_000_000, **self.d["view"])
        self.mark("view open")

    async def main(self) -> dict:
        host = os.environ["BENCH_HOST"]
        server = await asyncio.start_server(self.serve, host, PORT, limit=4 << 20)
        argv = self.command(host)
        cpu = processor(12)
        self.t0 = time.monotonic()
        session = workspace() / "unreal" / "session.log"
        was = session.stat().st_size if session.exists() else 0
        from aquarium.service.supervisor import _environment
        with open(OUT / f"{self.name}.out", "wb") as out:
            proc = subprocess.Popen(argv, cwd=COPY, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, env=_environment(), start_new_session=True)
        res = {"run": self.name}
        guard = asyncio.create_task(self.guard(proc))
        try:
            await asyncio.wait_for(self.first.wait(), 280)
            await asyncio.sleep(6)
            n, t = self.frames, time.monotonic()
            await asyncio.sleep(4)
            res["fps"] = round((self.frames - n) / (time.monotonic() - t), 1)
            res["stats"] = {k: v for k, v in (await self.ask("stats")).items() if k in ("fps", "gt_ms", "rt_ms", "gpu_ms", "vram_mb", "map")}
            res["memory"] = await asyncio.to_thread(ps, f"$p = Get-Process -Id {self.pid}; '{{0:N0}} MB in memory, {{1:N0}} MB private, {{2}} modules, {{3}}' -f "
                                                    "($p.WorkingSet64/1MB), ($p.PrivateMemorySize64/1MB), $p.Modules.Count, $p.PriorityClass")
            if self.still:
                await asyncio.sleep(max(0.0, self.stated_at + SHOT_AT - time.monotonic()))
                path = OUT / f"{self.name}.png"
                path.unlink(missing_ok=True)
                res["still"] = [(await self.ask("shot", view=0, path=win(OUT) + f"\\{self.name}.png")).get("ok"), path.exists()]
            for scene in self.then:                     # another scene in the same engine, as the service changes it
                t = time.monotonic()
                self.first, self.set_up, self.d, self.level = asyncio.Event(), asyncio.Event(), pickle.loads((OUT / f"{scene}.pkl").read_bytes()), self.level + 1
                yes = await self.ask("map", map=self.d["map"])
                await asyncio.wait_for(self.first.wait(), 60)
                took = round(time.monotonic() - t, 1)
                await asyncio.sleep(12)
                stats = await self.ask("stats")
                path = OUT / f"{self.name}_then_{scene}_{self.level}.png"
                path.unlink(missing_ok=True)
                await self.ask("shot", view=self.views - 1, path=win(OUT) + f"\\{path.name}")
                res.setdefault("then", []).append([scene, yes.get("ok"), took, stats.get("map"), stats.get("fps"), stats.get("vram_mb"), path.exists()])
        except asyncio.TimeoutError:
            res["failed"] = f"no picture; links {self.at}"
        except (AssertionError, RuntimeError, AttributeError) as e:
            res["failed"] = repr(e)
        finally:
            guard.cancel()
            if self.control and proc.poll() is None:
                self.control.write(b'{"id":0,"op":"quit"}\n')
            for _ in range(40):
                if proc.poll() is not None:
                    break
                await asyncio.sleep(0.5)
            res["left with"] = proc.poll()
            if proc.poll() is None:
                kill(self.run)
                proc.wait(20)
            server.close()
        if session.exists():                                # what the shared build session did meanwhile, on the same card
            with session.open(errors="replace") as f:
                f.seek(was)
                other = f.read()
            res["build session"] = {"renders": other.count("AQ: RENDER_STARTED"), "render lines": other.count("LogMovieRenderPipeline"), "lines": other.count("\n")}
        res |= {"at": self.at, "windows_busy_%": round(float(cpu.communicate()[0].strip().replace(",", ".")), 1), "says": self.says[:12]}
        log = (OUT / f"{self.name}.log")
        res["log"] = look(log) if log.exists() else "no log"
        return res

    async def guard(self, proc) -> None:
        while proc.poll() is None:
            await asyncio.sleep(1.0)
            if why := await asyncio.to_thread(watched):
                self.says.append(f"ended: {why}")
                kill(self.run)
                return


def kill(run: str) -> None:
    """Our own engine only: the one whose command line has this run's name."""
    ps(f"Get-CimInstance Win32_Process -Filter \"Name='UnrealEditor-Cmd.exe' or Name='Aquarium.exe'\" | Where-Object {{ $_.CommandLine -like '*-SMRun={run}*' }} | "
       "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")


def look(log: Path) -> dict:
    text = log.read_text(errors="replace")
    return {"plugins": len(re.findall(r"Mounting (?:Engine|Project) plugin", text)), "modules": text.count("InternalLoadLibrary:"),
            "errors": [x[:220] for x in re.findall(r"^.*Error: .*$", text, re.M) if "UnifiedErrorTest" not in x and "Error test" not in x][:12],
            "shader_compiling": len(re.findall(r"LogShaderCompilers.*(?:Compil|Submitted|jobs)", text)),
            "missing_shadermaps": len(re.findall(r"(?i)missing cached shader|compiling.*shaders|shaders? left to compile", text))}


def gaps(path: Path, least: float = 0.1) -> None:
    s = last = None
    prev = ""
    for line in path.read_text(errors="replace").splitlines():
        m = re.match(r"\[(\d{4}\.\d\d\.\d\d)-(\d\d)\.(\d\d)\.(\d\d):(\d{3})\]", line)
        if not m:
            continue
        t = int(m[2]) * 3600 + int(m[3]) * 60 + int(m[4]) + int(m[5]) / 1000
        s = t if s is None else s
        if last is not None and t - last >= least:
            print(f"{t - s:6.2f} +{t - last:.2f}  {prev[31:140]}\n                -> {line[31:140]}")
        last, prev = t, line


def compare(a: Path, b: Path) -> dict:
    from PIL import Image
    x, y = (np.asarray(Image.open(p).convert("RGB"), np.float32) for p in (a, b))
    d = np.abs(x - y)
    blur = [np.asarray(Image.open(p).convert("RGB").resize((160, 90), Image.BOX), np.float32) for p in (a, b)]
    return {"mean_diff": round(float(d.mean()), 3), "p99": float(np.percentile(d, 99)), "psnr_db": round(float(10 * np.log10(255 ** 2 / max(1e-9, ((x - y) ** 2).mean()))), 2),
            "mean_level": [x.mean((0, 1)).round(2).tolist(), y.mean((0, 1)).round(2).tolist()],
            "small_mean_diff": round(float(np.abs(blur[0] - blur[1]).mean()), 3), "small_max_diff": round(float(np.abs(blur[0] - blur[1]).max()), 1)}


def busy() -> str:
    """Why no engine may start now, or "": somebody watches, or Windows' memory is short."""
    free = float(ps("(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB").replace(",", ".") or 0)
    return watched() or ("" if free >= 6.0 else f"{free:.1f} GB of memory free")


def our_turn(lock) -> None:
    """A quiet house first, then the card's lock: the build session's jobs must never stand behind a bench that only waits."""
    while True:
        while why := busy():
            print("   waiting:", why, flush=True)
            time.sleep(15)
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not busy():                                                       # the wait for the lock may have been long
            return
        fcntl.flock(lock, fcntl.LOCK_UN)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="do", required=True)
    sub.add_parser("capture")
    r = sub.add_parser("run")
    r.add_argument("variants", help="names of variants.json with commas between, taken in turns")
    r.add_argument("scenes", nargs="+")
    r.add_argument("--times", type=int, default=1)
    r.add_argument("--still", action="store_true")
    r.add_argument("--views", type=int, default=1, help="windows open at once")
    r.add_argument("--then", nargs="+", default=[], help="scenes to change to afterwards, in the same engine")
    g = sub.add_parser("gaps")
    g.add_argument("log", type=Path)
    g.add_argument("--least", type=float, default=0.1)
    c = sub.add_parser("compare")
    c.add_argument("a", type=Path)
    c.add_argument("b", type=Path)
    a = ap.parse_args()
    if a.do == "capture":
        capture()
    elif a.do == "gaps":
        gaps(a.log, a.least)
    elif a.do == "compare":
        print(json.dumps(compare(a.a, a.b)))
    else:
        for k in range(a.times):
            for scene in a.scenes:
                for v in a.variants.split(","):
                    n = 1 + max([int(p.stem.rsplit("_", 1)[1]) for p in OUT.glob(f"{v}_{scene}_*.log") if p.stem.rsplit("_", 1)[1].isdigit()], default=0)
                    with open("/tmp/aquarium-gpu.lock", "a") as lock:         # the build session's jobs hold it while they draw
                        our_turn(lock)
                        res = asyncio.run(Run(v, scene, a.still, n, a.views, tuple(a.then)).main())
                    print(json.dumps(res), flush=True)
                    with (OUT / "results.jsonl").open("a") as f:
                        f.write(json.dumps({"when": time.strftime("%F %T"), **res}) + "\n")
                    time.sleep(3)


if __name__ == "__main__":
    main()
