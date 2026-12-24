"""A stand-in for the aquarium service: a school of cones, one or two views, and a look at what Unreal sends back.

For working on the Unreal plug-in without the service (docs/AQUARIUM.md section 3 is the link they share):

    flock /tmp/aquarium-gpu.lock ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.fake_world --engine Aquarium --seconds 20

starts that project's Unreal with no window, draws for so long, writes each view's video (video_<view>.h265) and a still
(shot_<view>.png) to <workspace>/fake_world, prints frame rate, times and gaps, and tells the engine to leave. Without
--engine it waits for one that you start.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import time
import uuid
from pathlib import Path

import numpy as np

from aquarium.service import protocol as P
from aquarium.tools.common import host_tool, win, workspace


def out_dir() -> Path:
    d = workspace() / "fake_world"
    d.mkdir(exist_ok=True)
    return d


def start_engine(project: str, level: str, port: int, run: str, extra: list[str]) -> subprocess.Popen:
    exe = host_tool("unreal_engine") / "Engine" / "Binaries" / "Win64" / "UnrealEditor-Cmd.exe"
    up = workspace() / "unreal" / project / "Aquarium.uproject"
    return subprocess.Popen([str(exe), win(up), level, "-game", "-RenderOffscreen", "-unattended", "-nosplash", "-nosound", "-NoVerifyGC",
                             f"-SMLink=127.0.0.1:{port}", f"-SMRun={run}", *extra], cwd=workspace(),
                            stdout=(out_dir() / "engine.log").open("w"), stderr=subprocess.STDOUT)


class School:
    """Animals going round in a ring behind the glass, noses first; half of them teleport now and then."""

    def __init__(self, n: int, still: bool, own: int = 0):
        self.own = own
        rng = np.random.default_rng(3)
        self.n, self.still = n, still
        self.r = rng.uniform(1.0, 3.0, n)
        self.at = rng.uniform(0, 2 * np.pi, n)
        self.y = rng.uniform(-0.9, 0.9, n)
        self.speed = rng.uniform(0.3, 0.9, n)
        self.roster = np.zeros(n, P.ROST)
        self.roster["slot"] = np.arange(n)
        self.roster["scale"] = rng.uniform(0.06, 0.16, n)
        self.roster["tint"] = 255
        self.roster["seed"] = rng.integers(0, 2 ** 32, n)

    def records(self, t: float) -> np.ndarray:
        t = 0.0 if self.still else t
        a = self.at + self.speed * t / self.r
        pos = np.stack([self.r * np.sin(a), self.y, -4.0 - self.r * np.cos(a)], -1)
        yaw = np.arctan2(np.cos(a), -np.sin(a))         # along the ring: (cos a, sin a) in x, -z ... heading() agrees
        o = np.ones(self.n)
        rec = P.records(pos, yaw, 0 * o, 0 * o, t * 2 + self.at, 0 * o, 0.5 * o, 0 * o, 0 * o, 0 * pos, 0)
        if not self.own:
            return rec
        more = np.zeros(self.n, P.rec_with(self.own))       # number i is 1 for every (i + 2)th animal
        for f in P.REC.names:
            more[f] = rec[f]
        more["x"] = 127 * (np.arange(self.n)[:, None] % (np.arange(self.own) + 2) == 0)
        return more


class FakeWorld:
    def __init__(self, a: argparse.Namespace):
        self.a, self.run_id = a, uuid.uuid4().hex[:8]
        self.t0 = time.monotonic()
        self.school = School(a.animals, a.still, a.own)
        self.waiting: dict[int, asyncio.Future] = {}
        self.control: asyncio.StreamWriter | None = None
        self.linked = asyncio.Event()
        self.pid = 0
        self.frames: dict[int, list[tuple[float, P.Header]]] = {}
        self.next_id = 0

    def now(self) -> float:
        return time.monotonic() - self.t0

    async def serve(self, r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
        hello = json.loads(await r.readline())
        print("   hello", json.dumps(hello), flush=True)
        self.pid = hello["pid"]
        try:
            await {"state": self.state, "control": self.control_role, "video": self.video}[hello["role"]](r, w, hello)
        except (asyncio.IncompleteReadError, OSError):
            print(f"   {hello['role']} link closed", flush=True)
        finally:
            w.close()

    async def state(self, r, w, hello) -> None:
        w.write(P.pack_roster(self.school.roster, epoch=1))
        k = 0
        start = time.monotonic()
        while True:
            t = self.now()
            surge = (1.0, 0.0, 0.05, 1.2, 1.5, 0.0, 0.02, 0.0)
            w.write(P.pack_state([(0, 0, self.school.records(t))], surge, seq=k, time=t, epoch=1))
            await w.drain()
            k += 1
            await asyncio.sleep(max(0.0, start + k / 60 - time.monotonic()))

    async def control_role(self, r, w, hello) -> None:
        self.control = w
        self.linked.set()
        while line := await r.readline():
            m = json.loads(line)
            if m.get("id") in self.waiting:
                self.waiting.pop(m["id"]).set_result(m)
            else:
                print("   engine says", line.decode().strip(), flush=True)
        for fut in self.waiting.values():
            fut.set_exception(ConnectionError("the engine has gone"))

    async def video(self, r, w, hello) -> None:
        got = self.frames.setdefault(hello["view"], [])
        with (out_dir() / f"video_{hello['view']}.h265").open("wb") as f:
            while True:
                h = P.unpack_header(await r.readexactly(P.HEADER_BYTES))
                f.write(await r.readexactly(h.size))
                got.append((self.now(), h))

    async def ask(self, op: str, timeout: float = 120, **fields) -> dict:
        self.next_id += 1
        fut = self.waiting[self.next_id] = asyncio.get_running_loop().create_future()
        self.control.write(json.dumps({"id": self.next_id, "op": op, **fields}).encode() + b"\n")
        return await asyncio.wait_for(fut, timeout)

    def report(self) -> None:
        for view, got in self.frames.items():
            if len(got) < 10:
                print(f"view {view}: only {len(got)} frames")
                continue
            at = np.array([x[0] for x in got])
            seq = np.array([x[1].seq for x in got], np.int64)
            size = np.array([x[1].size for x in got])
            drawn = np.array([x[1].time for x in got])
            half = len(got) // 2                      # the second half: shaders compiled, GPU clocks up
            keys = [i for i, x in enumerate(got) if x[1].flags & P.KEY]
            gaps = np.diff(at[half:]) * 1000
            print(f"view {view}: {len(got)} frames, {(len(got) - 1 - half) / (at[-1] - at[half]):.2f} fps in the second half; "
                  f"{int((np.diff(seq[half:]) - 1).sum())} of {seq[-1] - seq[half]} grid frames missed there, "
                  f"{int((np.diff(seq) - 1).sum())} in all; key frames at {keys[:6]}; "
                  f"{size[half:].sum() * 8 / (at[-1] - at[half]) / 1e6:.0f} Mbit/s, key {size[keys].max() / 1e6:.2f} MB; "
                  f"arrival gap median {np.median(gaps):.1f} p99 {np.percentile(gaps, 99):.1f} max {gaps.max():.1f} ms; "
                  f"world time to arrival median {np.median(at[half:] - drawn[half:]) * 1000:.0f} ms", flush=True)

    async def main(self) -> None:
        a = self.a
        server = await asyncio.start_server(self.serve, "127.0.0.1", a.port, limit=1 << 24)
        engine = start_engine(a.engine, a.level, a.port, self.run_id, a.extra) if a.engine else None
        t = time.monotonic()
        try:
            while not self.linked.is_set():
                if engine and engine.poll() is not None:
                    raise SystemExit(f"the engine left with {engine.returncode}: see {out_dir() / 'engine.log'}")
                if time.monotonic() - t > a.load_s:
                    raise SystemExit("the engine did not link up in time")
                await asyncio.sleep(0.5)
            print(f"linked after {time.monotonic() - t:.0f} s", flush=True)
            print("species", await self.ask("species", list=[{"id": 0, "name": "cone", "mesh": a.mesh, "capacity": a.animals, "wpo_cm": 0, "extra": a.own}]))
            hh = 0.9 * a.h / a.w
            for v in range(a.views):
                x = 2.2 * v
                print("view_open", await self.ask(
                    "view_open", view=v, screen=f"test{v}", w=a.w, h=a.h, fps=a.fps, eye=[0.3, -0.1, 1.6], ll=[x - 0.9, -hh, 0], lr=[x + 0.9, -hh, 0],
                    ul=[x - 0.9, hh, 0], resolution=a.resolution, bitrate=a.bitrate), flush=True)
            for text in a.do:
                op = json.loads(text)
                print(text, await self.ask(**op), flush=True)
            t = time.monotonic()
            while time.monotonic() - t < a.seconds:
                await asyncio.sleep(min(5.0, a.seconds))
                print("stats", json.dumps(await self.ask("stats")), flush=True)
            for v in range(a.views):
                path = out_dir() / f"shot_{v}.png"
                path.unlink(missing_ok=True)
                print("shot", await self.ask("shot", view=v, path=win(out_dir()) + f"\\shot_{v}.png"), path.exists(), flush=True)
            print("idr", await self.ask("idr", view=0), "| unknown path:", await self.ask("set", path="no.such", value=1),
                  "| unknown view:", await self.ask("idr", view=99))
            await asyncio.sleep(0.5)
            self.report()
            print("quit", await self.ask("quit"))
            if engine:
                for _ in range(60):
                    if engine.poll() is not None:
                        break
                    await asyncio.sleep(0.5)
                print("engine left with", engine.poll())
        finally:
            if engine and engine.poll() is None and self.pid:
                subprocess.run(["taskkill.exe", "/PID", str(self.pid), "/F"], capture_output=True)
            server.close()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=18718)
    ap.add_argument("--engine", help="folder of the project under <workspace>/unreal to start")
    ap.add_argument("--level", default="/Game/Aquarium/Reef")
    ap.add_argument("--load-s", type=float, default=300)
    ap.add_argument("--seconds", type=float, default=15)
    ap.add_argument("--views", type=int, default=1)
    ap.add_argument("--animals", type=int, default=500)
    ap.add_argument("--own", type=int, default=0, help="how many numbers of its own each animal has (protocol.rec_with)")
    ap.add_argument("--mesh", default="/Engine/BasicShapes/Cone")
    ap.add_argument("--still", action="store_true", help="nothing moves: motion vectors must be zero")
    ap.add_argument("--w", type=int, default=2560)
    ap.add_argument("--h", type=int, default=1440)
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--resolution", type=float, default=0.5)
    ap.add_argument("--bitrate", type=int, default=120_000_000)
    ap.add_argument("--do", action="append", default=[], help='a control request to make first, as {"op":...}')
    ap.add_argument("--extra", action="append", default=[], help="another word for Unreal's command line")
    asyncio.run(FakeWorld(ap.parse_args()).main())


if __name__ == "__main__":
    main()
