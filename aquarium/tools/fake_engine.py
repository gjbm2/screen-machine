"""A stand-in for Unreal: the engine's side of the link (docs/AQUARIUM.md section 3) with a pre-encoded picture.

It opens the three roles on the link port, answers every control op and, for each open view, sends a looping HEVC pan
over one of our reef stills at an exact 60 a second. For working on the service and the scene without Unreal.

Make the loop once (NVENC, a few seconds of GPU; needs stream_service's venv):

    flock /tmp/aquarium-gpu.lock ~/.venvs/sm-stream/bin/python -m aquarium.tools.fake_engine make

Then let the service start it instead of Unreal, on spare ports if the real service is up:

    ~/.venvs/sm-aquarium/bin/python -m aquarium.service --engine fake --port 18707 --link-port 18708

and connect a viewer to ws://127.0.0.1:18707/v1/view?screen=vj&w=2560&h=1440&fps=60&exhibit=reef . Faults come in through
the environment, which the service passes on: AQ_FAKE="--load-s 2 --cap-fps 45 --jitter-ms 10 --stall-after 20".

By hand (the service only keeps an engine it started, so give it the run id in GET /api/v1/status):
    python -m aquarium.tools.fake_engine run --link 127.0.0.1:8708 --run <id>
"""
from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import logging
import os
import random
import shlex
import sys
import time
from pathlib import Path

import numpy as np

from aquarium.service import protocol as P

log = logging.getLogger("aquarium.fake_engine")

LOOP_S = 8.0          # one there-and-back pan
KEY_EVERY = 30        # the real engine has no regular key frames; here an "idr" jumps to the next of these
ORPHAN_S = 30.0       # leave when the service has been gone this long


# ---------------------------------------------------------------- the loop file: VIDEO messages, one after another

def loop_dir() -> Path:
    from aquarium.tools.common import workspace
    d = workspace() / "fake_engine"
    d.mkdir(exist_ok=True)
    return d


def pick_loop(w: int, h: int) -> Path:
    """The loop of that size, else any."""
    exact = loop_dir() / f"loop_{w}x{h}.smaq"
    if exact.exists():
        return exact
    found = sorted(loop_dir().glob("loop_*.smaq"))
    if not found:
        raise FileNotFoundError(f"no loop in {loop_dir()}: run the 'make' step (see this file's docstring)")
    return found[-1]


def read_loop(path: Path) -> list[tuple[bool, bytes]]:
    data, at, out = path.read_bytes(), 0, []
    while at < len(data):
        head = P.unpack_header(data[at:at + P.HEADER_BYTES])
        at += P.HEADER_BYTES
        out.append((bool(head.flags & P.KEY), data[at:at + head.size]))
        at += head.size
    return out


def find_still() -> Path:
    from aquarium.tools.common import renders
    names = ["compare/unreal_4k.png", *(str(p.relative_to(renders())) for p in sorted(renders().glob("unreal/*/0000.png"))),
             "compare/godot_4k.png"]
    for n in names:
        if (renders() / n).exists():
            return renders() / n
    raise SystemExit(f"no reef still in {renders()}: give one with --still")


def make(still: Path | None, w: int, h: int, fps: int) -> Path:
    import cupy as cp
    import PyNvVideoCodec as nvc
    from PIL import Image

    from stream_service.encode.bitstream import annexb_nals, hevc_nal_type, hevc_sps_with_colour
    from stream_service.encode.nvenc import Surface

    still = still or find_still()
    img = Image.open(still).convert("RGB").resize((round(w * 1.18), round(h * 1.18)), Image.LANCZOS)
    src = cp.asarray(np.asarray(img, np.float32) / 255.0)
    slack_x, slack_y = src.shape[1] - w - 2, src.shape[0] - h - 2
    # as aquarium's encoder: P1 low latency, no B-frames, no AQ, 120 Mbit/s with a 150 ceiling
    enc = nvc.CreateEncoder(w, h, "NV12", False, codec="hevc", preset="P1", tuning_info="low_latency", rc="vbr",
                            fps=str(fps), gop=str(KEY_EVERY), idrperiod=str(KEY_EVERY), bf="0", bitrate="120000000",
                            maxbitrate="150000000", repeatspspps="1")
    packets: list[bytes] = []
    n = round(LOOP_S * fps)
    for i in range(n):
        a = 2 * np.pi * i / n
        x, y = (0.5 - 0.5 * np.cos(a)) * slack_x, (0.5 + 0.35 * np.sin(2 * a)) * slack_y
        x0, y0 = int(x), int(y)
        fx, fy = x - x0, y - y0
        win = src[y0:y0 + h + 1, x0:x0 + w + 1]
        win = win[:, :-1] * (1 - fx) + win[:, 1:] * fx
        rgb = win[:-1] * (1 - fy) + win[1:] * fy
        luma = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]     # not "@": that needs cuBLAS
        diff = cp.stack([(rgb[..., 2] - luma) / 1.8556, (rgb[..., 0] - luma) / 1.5748], -1)
        rows = (diff[0::2] + diff[1::2]) / 2                                    # left-sited: 1 2 1 across, centred on even x
        left = cp.concatenate([rows[:, :1], rows[:, 1:-1:2]], 1)
        chroma = (left + 2 * rows[:, 0::2] + rows[:, 1::2]) / 4
        nv12 = cp.empty(w * h * 3 // 2, cp.uint8)
        nv12[:w * h] = cp.rint(16 + 219 * luma).clip(0, 255).astype(cp.uint8).ravel()
        nv12[w * h:] = cp.rint(128 + 224 * chroma).clip(0, 255).astype(cp.uint8).ravel()
        cp.cuda.get_current_stream().synchronize()
        packets += [bytes(p["data"]) for p in enc.Encode(Surface(nv12, w, h), nvc.NV_ENC_PIC_PARAMS())]
    packets += [bytes(p["data"]) for p in enc.EndEncode()]
    if len(packets) != n:
        raise SystemExit(f"{len(packets)} packets for {n} frames")
    out = loop_dir() / f"loop_{w}x{h}.smaq"
    tmp = out.with_suffix(".tmp")
    with tmp.open("wb") as f:
        for i, data in enumerate(packets):
            nals = annexb_nals(data)
            key = any(16 <= hevc_nal_type(x) <= 21 for x in nals)
            nals = [hevc_sps_with_colour(x, (1, 1, 1, False)) if hevc_nal_type(x) == 33 else x for x in nals]
            au = b"".join(b"\0\0\0\1" + x for x in nals)
            f.write(P.pack_header(P.VIDEO, len(au), flags=P.KEY if key else 0, seq=i, time=i / fps) + au)
    tmp.replace(out)
    keys = sum(k for k, _ in read_loop(out))
    print(f"{out}: {n} frames, {keys} key frames, {out.stat().st_size * 8 / LOOP_S / 1e6:.0f} Mbit/s, from {still.name}")
    return out


# ---------------------------------------------------------------- the engine's side of the link

class View:
    def __init__(self, engine: "FakeEngine", req: dict):
        self.engine, self.index, self.screen, self.fps = engine, int(req["view"]), req["screen"], int(req["fps"])
        path = pick_loop(int(req["w"]), int(req["h"]))
        self.w, self.h = (int(v) for v in path.stem.split("_")[1].split("x"))
        self.frames = read_loop(path)
        self.at, self.jump, self.sent = 0, True, 0
        self.task = asyncio.create_task(self.run())

    async def run(self) -> None:
        while True:
            with contextlib.suppress(OSError):
                await self.stream()
            await asyncio.sleep(1.0)

    async def stream(self) -> None:
        eng, a = self.engine, self.engine.args
        eng.epoch += 1
        epoch = eng.epoch
        _, w = await eng.connect("video", view=self.index, screen=self.screen, codec="hevc", w=self.w, h=self.h, fps=self.fps,
                                 pixfmt="nv12", matrix="bt709", range="limited", epoch=epoch)
        self.jump = True
        rate = min(self.fps, a.cap_fps or self.fps)
        t0, k = time.monotonic(), 0
        try:
            while not w.is_closing():
                due = t0 + k / rate
                await asyncio.sleep(max(0.0, due + random.uniform(0, a.jitter_ms / 1000) - time.monotonic()))
                if a.stall_after and time.monotonic() - eng.t0 > a.stall_after:
                    await asyncio.sleep(3600)
                if self.jump:
                    while not self.frames[self.at][0]:
                        self.at = (self.at + 1) % len(self.frames)
                    self.jump = False
                key, au = self.frames[self.at]
                w.write(P.pack_header(P.VIDEO, len(au), flags=P.KEY if key else 0, seq=round((due - t0) * self.fps),
                                      time=eng.world_now(), index=self.index, epoch=epoch))
                w.write(au)
                await w.drain()
                self.at = (self.at + 1) % len(self.frames)
                self.sent, k = self.sent + 1, k + 1
        finally:
            w.close()


class FakeEngine:
    def __init__(self, args: argparse.Namespace):
        self.args = args
        self.t0 = self.linked_at = time.monotonic()
        self.epoch = self.roster_epoch = self.animals = self.states = self.ignored = 0
        self.world_at = (0.0, self.t0)              # world time, when it arrived
        self.views: dict[int, View] = {}
        self.quit = asyncio.Event()

    def world_now(self) -> float:
        return self.world_at[0] + time.monotonic() - self.world_at[1] - 0.05

    async def connect(self, role: str, **more) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        host, port = self.args.link.rsplit(":", 1)
        r, w = await asyncio.open_connection(host, int(port), limit=1 << 22)
        w.write(json.dumps({"v": 1, "role": role, "pid": os.getpid(), "run": self.args.run, **more}).encode() + b"\n")
        return r, w

    async def state_link(self) -> None:
        r, w = await self.connect("state")
        try:
            while True:
                head = P.unpack_header(await r.readexactly(P.HEADER_BYTES))
                body = await r.readexactly(head.size)
                if head.type == P.ROSTER:
                    self.roster_epoch, self.animals = head.epoch, len(np.frombuffer(body, P.ROST))
                    log.info("roster %d: %d animals", head.epoch, self.animals)
                elif head.epoch != self.roster_epoch:
                    self.ignored += 1
                else:
                    P.unpack_state(head, body)
                    self.states, self.world_at = self.states + 1, (head.time, time.monotonic())
        finally:
            w.close()

    async def control_link(self) -> None:
        r, w = await self.connect("control")
        for v in self.views.values():               # as the plug-in: a new control session starts with no view open
            v.task.cancel()
        self.views.clear()
        self.linked_at = time.monotonic()
        try:
            while line := await r.readline():
                self.linked_at = time.monotonic()
                req = json.loads(line)
                try:
                    reply = {"ok": True, **(self.op(req) or {})}
                except Exception as e:  # noqa: BLE001 - every failed request gets its reason back, as the plug-in does
                    reply = {"ok": False, "error": f"{type(e).__name__}: {e}"}
                w.write(json.dumps({"id": req.get("id"), **reply}).encode() + b"\n")
                await w.drain()
        finally:
            w.close()

    def op(self, req: dict) -> dict | None:
        op = req["op"]
        if op != "stats":
            log.info("%s", json.dumps(req)[:300])
        if op == "view_open":
            if old := self.views.pop(int(req["view"]), None):
                old.task.cancel()
            self.views[int(req["view"])] = View(self, req)
        elif op == "view_close":
            self.views.pop(int(req["view"])).task.cancel()
        elif op == "idr":
            self.views[int(req["view"])].jump = True
        elif op == "quit":
            self.quit.set()
        elif op == "stats":
            return {"fps": 60.0, "gt_ms": 0.1, "rt_ms": 0.1, "gpu_ms": 0.0, "encode_ms": 0.0, "late": 0,
                    "feed_age_ms": round((time.monotonic() - self.world_at[1]) * 1000, 1), "views": len(self.views),
                    "animals": self.animals, "states": self.states, "states_ignored": self.ignored}
        elif op not in ("species", "set", "cvar", "shot"):
            raise ValueError(f"unknown op {op!r}")
        return None

    async def forever(self, link) -> None:
        while True:
            with contextlib.suppress(OSError, asyncio.IncompleteReadError):
                await link()
            await asyncio.sleep(1.0)

    async def run(self) -> None:
        await asyncio.sleep(self.args.load_s)
        self.linked_at = time.monotonic()
        tasks = [asyncio.create_task(self.forever(x)) for x in (self.state_link, self.control_link)]
        while not self.quit.is_set() and time.monotonic() - self.linked_at < ORPHAN_S:
            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(self.quit.wait(), 1.0)
        await asyncio.sleep(0.1)                    # the reply to quit
        for t in [*tasks, *(v.task for v in self.views.values())]:
            t.cancel()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="step", required=True)
    mk = sub.add_parser("make", help="encode the loop (sm-stream venv)")
    mk.add_argument("--still", type=Path)
    mk.add_argument("--size", default="2560x1440")
    mk.add_argument("--fps", type=int, default=60)
    run = sub.add_parser("run", help="play the engine")
    run.add_argument("--link", default="127.0.0.1:8708")
    run.add_argument("--run", default="")
    run.add_argument("--load-s", type=float, default=2.0, help="seconds before it connects, as an engine loading")
    run.add_argument("--cap-fps", type=float, default=0.0, help="draw fewer frames than the view's rate")
    run.add_argument("--jitter-ms", type=float, default=0.0)
    run.add_argument("--stall-after", type=float, default=0.0, help="stop sending video after this many seconds")
    a = ap.parse_args([*sys.argv[1:], *shlex.split(os.environ.get("AQ_FAKE", ""))] if "run" in sys.argv[1:2] else None)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if a.step == "make":
        make(a.still, *(int(v) for v in a.size.split("x")), a.fps)
    else:
        asyncio.run(FakeEngine(a).run())


if __name__ == "__main__":
    main()
