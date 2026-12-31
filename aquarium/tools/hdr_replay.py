"""stream_service's own engine showing an HDR stream recorded by private_engine.py, on the P4000: is it sent on as it came, and drawn again as soon as
something is over it? A job of the queue; it starts no Unreal, and it reaches no service: the recording is played to it from a socket of its own.

    unreal_jobs add open-ocean --minutes 3 --who "HDR" "hdr_replay --name hdr_ab --view hdr --sdr sdr"

Writes <workspace>/renders/private/<name>/replay.{json,mp4 parts} and prints the numbers: the decode with the way back to SDR (ms a picture, and how far it is from
the engine's own SDR of the same moment), then the scene drawn, sent on, drawn under the panel, sent on, and a cut away.
"""
from __future__ import annotations

import argparse
import asyncio
import ctypes
import dataclasses
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def card() -> str:
    rows = subprocess.run(["nvidia-smi", "--query-gpu=name,uuid", "--format=csv,noheader"], capture_output=True, text=True).stdout.splitlines()
    return next(r.split(", ")[1] for r in rows if "P4000" in r)


def units(folder: Path, view: str):
    """[(seq, key, access unit)] of a recording."""
    said = json.loads((folder / f"{view}.json").read_text())
    data, at, out = (folder / f"{view}.h265").read_bytes(), 0, []
    for seq, _, size, key in said["pictures"]:
        out.append((seq, key, data[at:at + size]))
        at += size
    return said["hello"], out


def server(hello: dict, aus: list, port_out: list, asked: list) -> None:
    """The aquarium service as a viewer sees it, over and over the same recording at its own rate."""
    from aiohttp import web

    from aquarium.service import protocol as P

    async def view(request):
        ws = web.WebSocketResponse(max_msg_size=1 << 16)
        await ws.prepare(request)

        async def hear():
            async for m in ws:
                asked.append((round(time.monotonic(), 2), json.loads(m.data)))
                if asked[-1][1]["op"] == "idr":
                    again.set()
        again = asyncio.Event()                      # a key frame is asked for: the recording from its first picture, which is one
        ears = asyncio.create_task(hear())
        live = {"state": "live", "w": hello["w"], "h": hello["h"], "fps": hello["fps"], "codec": "hevc", "pixfmt": hello["pixfmt"], "matrix": hello["matrix"]}
        start, k, wanted = time.monotonic(), 0, False
        try:
            await ws.send_str(json.dumps({**live, "epoch": 1}))
            while not ws.closed:
                for i, (_, key, au) in enumerate(aus):
                    await asyncio.sleep(max(0.0, start + k / hello["fps"] - time.monotonic()))
                    if i and again.is_set():
                        break                        # (as the engine does it: the next picture is a key frame, and no number is left out)
                    again.clear()
                    jump = P.DISCONTINUITY if not i and k and not wanted else 0
                    await ws.send_bytes(P.pack_header(P.VIDEO, len(au), flags=(P.KEY if key else 0) | jump, seq=k) + au)
                    k += 1
                wanted = again.is_set()
        except (ConnectionError, asyncio.CancelledError):
            pass
        ears.cancel()
        return ws

    async def go():
        app = web.Application()
        app.router.add_get("/v1/view", view)
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        port_out.append(site._server.sockets[0].getsockname()[1])
        await asyncio.Event().wait()
    asyncio.run(go())


def back(folder: Path, view: str, sdr: str) -> dict:
    """The decoder's SDR picture of each HDR one, beside the engine's own."""
    import cupy as cp
    import numpy as np

    from aquarium.service import protocol as P
    from stream_service.gpu import RENDER_PRIORITY, priority_stream
    from stream_service.plugins._lib import aquarium_feed as af
    stream, got, ms = priority_stream(cp, RENDER_PRIORITY), {}, {}
    hdr_seq = {s for s, _, _ in units(folder, view)[1]}
    both = [s for s, _, _ in units(folder, sdr)[1] if s in hdr_seq]
    want = set(both[30::90])
    for name in (view, sdr):
        hello, aus = units(folder, name)
        fmt = af.Format(1, hello["w"], hello["h"], 60.0, hello["pixfmt"] == "p010")
        slot, dec, took = af._new_slots(cp, fmt)[0], af._Decoder(cp, 0, stream, fmt), []
        if dec.to_sdr is not None:                   # what the decoder gives, said once
            real = dec.to_sdr

            def told(planes, *rest):
                if "planes" not in ms:
                    ms["planes"] = [{k: str(v) for k, v in p.__cuda_array_interface__.items()} for p in planes]
                return real(planes, *rest)
            dec.to_sdr = told
        for seq, key, au in aus:
            t = time.perf_counter()
            ok = dec.into(af.Packet(seq, key, fmt, bytes(P.HEADER_BYTES) + au), slot)
            took.append((time.perf_counter() - t) * 1000)
            if ok and seq in want:
                got[(name, seq)] = slot.arr.get().astype(np.int16)
        ms[name] = round(float(np.median(took[10:])), 2)
    rows = []
    from PIL import Image
    for (name, seq), a in got.items():
        if seq == sorted(want)[1]:
            Image.fromarray(a.astype(np.uint8)).save(folder / f"back_{name}.png")
    for seq in sorted(want):
        a, b = got.get((view, seq)), got.get((sdr, seq))
        if a is None or b is None:
            continue
        d = a[:fmt.h, :fmt.w] - b[:fmt.h, :fmt.w]
        c = a[fmt.h:] - b[fmt.h:]
        rows.append({"seq": seq, "luma mean": round(float(d.mean()), 2), "within 2 codes": round(float((abs(d) <= 2).mean()), 4), "99% within": float(np.percentile(abs(d), 99)),
                     "chroma mean": round(float(c.mean()), 2), "chroma 99% within": float(np.percentile(abs(c), 99))})
    return {"decode ms": ms, "beside the engine's own SDR (codes of 8 bits)": rows}


def spans(data: bytes) -> list:
    """(when it starts, how long it is) of every sample in a message's fragments: the player's timeline."""
    import struct
    out, at = [], 0
    while (at := data.find(b"tfdt", at)) >= 0:
        v = data[at + 4]
        start = struct.unpack(">Q" if v else ">I", data[at + 8:at + (16 if v else 12)])[0]
        run = data.find(b"trun", at)
        flags, count = int.from_bytes(data[run + 5:run + 8], "big"), int.from_bytes(data[run + 8:run + 12], "big")
        p = run + 12 + 4 * bool(flags & 1) + 4 * bool(flags & 4)
        for _ in range(count):
            ticks = int.from_bytes(data[p:p + 4], "big")
            out.append((start, ticks))
            start, p = start + ticks, p + 4 * bin(flags & 0xF00).count("1")
        at += 4
    return out


def show(folder: Path, view: str, profile: str, fps: int) -> dict:
    """The engine, the scene and the encoder as a session has them."""
    from stream_service import renderer as R
    from stream_service.plugins._lib import aquarium_feed
    from stream_service.plugins.sources.aquarium import Aquarium
    from stream_service.plugins.sources.image import ImageSource
    from stream_service.plugins.transitions.crossfade import Crossfade
    from stream_service.profiles import PROFILES
    hello, aus = units(folder, view)
    hello["fps"] = fps
    aquarium_feed.save_poster = lambda *a: False     # (the posters are the live renderer's)
    port, asked, out, faults = [], [], [], []
    threading.Thread(target=server, args=(hello, aus, port, asked), daemon=True).start()
    while not port:
        time.sleep(0.05)
    os.environ["SM_AQUARIUM_URL"] = f"ws://127.0.0.1:{port[0]}"
    lis = R.EngineListener()
    lis.on_encoder_config = lambda s, m, i: out.append(("config", m, i))
    lis.on_media = lambda n, k, m: out.append((n, k, m, time.monotonic()))
    lis.on_failed = lis.on_plugin_error = lambda d: faults.append(d)
    eng = R.Engine(profile=dataclasses.replace(PROFILES[profile], fps=fps), gpu=0, post=lambda fn, *a: fn(*a), listener=lis, name="s-replay")
    eng.encoder, eng.degrade_mode = "nvenc", "off"
    eng.create_context()
    eng.ctx.screen = "replay"
    anchor = eng.prepare(ImageSource(rgb=(10, 20, 30)), {})
    tank = Aquarium()
    scene = eng.prepare(tank, Aquarium.validate({"exhibit": "open-ocean"}))

    def fade(s):
        return eng.prepare_transition(Crossfade(Crossfade.validate({"duration_s": s})))
    part = {}

    def stage(name, secs):
        secs *= 1.0 if fps > 30 else 2.0
        n0, d0, r0 = eng.frames, eng.direct_frames, eng.rendered
        time.sleep(secs)
        w = eng.window_stats(min(2.0, secs))
        part[name] = {"slots": eng.frames - n0, "sent on": eng.direct_frames - d0, "drawn": eng.rendered - r0, "on": eng.direct.on,
                      "scene": tank.fade.state, "render_ms": w["render_ms"]["p50"], "mbps": w["mbps"], "repeats": w["repeats"]}
    try:
        eng.start(anchor)
        time.sleep(1.0)
        eng.submit(R.StartTransition("in", 1, scene, fade(1.0)))
        for _ in range(120):                         # out of its loading water first: on a busy PC that takes a while
            if tank.fade.state == "live" and tank.fade.mix >= 1.0:
                break
            time.sleep(0.5)
        stage("drawn (no hdr)", 3.0)
        eng.direct_ok = True
        stage("hdr asked for", 4.0)
        eng.hud.on = True                            # the details panel over it
        stage("under the panel", 2.0)
        eng.hud.on = False
        stage("hdr again", 4.0)
        eng.direct_ok = False
        stage("not asked for", 2.0)
        eng.direct_ok = True
        stage("and again", 3.0)
        eng.submit(R.StartTransition("out", 2, eng.prepare(ImageSource(rgb=(200, 60, 30)), {}), fade(1.0)))
        stage("leaving", 2.5)
    finally:
        eng.stop()
    files, starts = [], []                           # each stretch between two configs is a file that plays
    for m in out:
        if m[0] == "config":
            files.append({"codec": m[1]["codec_string"], "hdr": bool(m[1].get("hdr")), "file": f"replay{len(files)}.mp4", "frames": 0})
            f = open(folder / files[-1]["file"], "wb")
            f.write(m[2][1:])
        else:
            f.write(m[2][6:])
            files[-1]["frames"] += 1
            starts += spans(m[2][6:])
    f.close()
    gaps = [b[3] - a[3] for a, b in zip([m for m in out if m[0] != "config"], [m for m in out if m[0] != "config"][1:])]
    off = [(a, b) for a, b in zip(starts, starts[1:]) if a[0] + a[1] != b[0]]
    return {"stages": part, "files": files, "samples": len(starts), "samples that do not follow the one before": [f"{a} then {b}" for a, b in off][:8], "longest wait between messages ms": round(1000 * max(gaps)), "asked of the service": [a for _, a in asked if a["op"] != "params"][:20],
            "faults": [str(x)[:300] for x in faults], "messages": len(out)}


class Planes:
    """A decoded 10 bit picture as the encoder wants to be told of it: rows in bytes (the decoder counts them in samples)."""

    def __init__(self, frame, w: int, h: int) -> None:
        from types import SimpleNamespace
        self.frame, self.planes = frame, []
        for p, shape, strides in zip(frame.cuda(), ((h, w, 1), (h // 2, w // 2, 2)), self.told):
            a = p.__cuda_array_interface__
            self.planes.append(SimpleNamespace(__cuda_array_interface__={"shape": shape, "strides": strides or (2 * w, 4, 2), "data": a["data"], "typestr": "|u2", "version": 3}))

    told: list = [None, None]

    def cuda(self) -> list:
        return self.planes

    @classmethod
    def encode(cls, e, frame, w: int, h: int, pp) -> list:
        cls.told[0] = cls.told[0] or (2 * w, 2, 1)
        for _ in range(3):
            try:
                return e.Encode(cls(frame, w, h), pp)
            except RuntimeError as x:                # it says what it expects: that, then
                want = tuple(map(int, re.findall(r"\d+", str(x).partition("expected")[2])))
                if len(want) != 3:
                    raise
                cls.told[1 if cls.told[0] == want or want[1] == 4 else 0] = want
        return e.Encode(cls(frame, w, h), pp)


def rates(folder: Path, view: str, mbps: list) -> dict:
    """A recording encoded again as the plug-in encodes (P4, AQ 12, a tenth of a second of buffer), at several rates."""
    import cupy as cp
    import PyNvVideoCodec as nvc
    hello, aus = units(folder, view)
    w, h, ctx, out = hello["w"], hello["h"], None, {}
    with cp.cuda.Device(0):
        cp.zeros(1)
        ctx, stream = int(cp.cuda.driver.ctxGetCurrent()), cp.cuda.Stream()
        dec = nvc.CreateDecoder(gpuid=0, codec=nvc.cudaVideoCodec.HEVC, cudacontext=ctx, cudastream=int(stream.ptr), usedevicememory=True, maxwidth=w, maxheight=h,
                                outputColorType=nvc.OutputColorType.NATIVE, latency=nvc.DisplayDecodeLatencyType.LOW)
        encs = {}
        for m in mbps:
            most = int(m * 1.25e6)
            encs[m] = nvc.CreateEncoder(w, h, "P010", False, cudacontext=ctx, cudastream=int(stream.ptr), gpu_id="0", codec="hevc", preset="P4", tuning_info="low_latency", rc="vbr",
                                        fps=str(hello["fps"]), gop="600", idrperiod="600", bf="0", bitrate=str(int(m * 1e6)), maxbitrate=str(most), vbvbufsize=str(most // 10),
                                        repeatspspps="1", aq="12", profile="main10")
            out[m] = open(folder / f"at{m}.h265", "wb")
        for n, (_, _, au) in enumerate(aus):
            bits = (ctypes.c_ubyte * len(au)).from_buffer_copy(au)
            p = nvc.PacketData()
            p.bsl_data, p.bsl, p.pts, p.decode_flag = ctypes.addressof(bits), len(au), n, int(nvc.VideoPacketFlag.ENDOFPICTURE.value)
            for frame in dec.Decode(p):
                for m, e in encs.items():
                    for got in Planes.encode(e, frame, w, h, nvc.NV_ENC_PIC_PARAMS()):
                        out[m].write(got["data"])
        for m, e in encs.items():
            for got in e.EndEncode() or []:
                out[m].write(got["data"] if isinstance(got, dict) else bytes(got))
            out[m].close()
    for m in mbps:
        (folder / f"at{m}.json").write_text((folder / f"{view}.json").read_text())
    return {m: round((folder / f"at{m}.h265").stat().st_size * 8 * hello["fps"] / len(aus) / 1e6, 1) for m in mbps}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", required=True)
    ap.add_argument("--view", default="hdr")
    ap.add_argument("--sdr", default="sdr")
    ap.add_argument("--profile", default="hevc-2160p60")
    ap.add_argument("--fps", type=int, default=60, help="slower where the queue's cores are full: the switching is the same, only slower")
    ap.add_argument("--rates", default="", help="only this: the view encoded again at these Mbit/s, as at<rate>.h265")
    ap.add_argument("--here", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args()
    if not a.here:                                   # stream_service has an environment of its own; only the P4000 is there for it
        env = {**os.environ, "CUDA_VISIBLE_DEVICES": card(), "PYTHONPATH": str(ROOT)}
        python = Path.home() / ".venvs" / "sm-stream" / "bin" / "python"
        sys.exit(subprocess.run([str(python), "-B", "-m", "aquarium.tools.hdr_replay", *sys.argv[1:], "--here"], cwd=ROOT, env=env).returncode)
    import logging

    from aquarium.tools.common import workspace
    logging.basicConfig(level=logging.INFO, format="%(relativeCreated)d %(name)s %(message)s")
    folder = workspace() / "renders" / "private" / a.name
    said = {}
    if a.rates:
        print("Mbit/s:", json.dumps(rates(folder, a.view, [int(x) for x in a.rates.split(",")])), flush=True)
        os._exit(0)
    for name, fn in (("back", lambda: back(folder, a.view, a.sdr)), ("show", lambda: show(folder, a.view, a.profile, a.fps))):
        try:
            said[name] = fn()
        except Exception as e:
            import traceback
            traceback.print_exc()
            said[name] = {"failed": repr(e)}
    (folder / "replay.json").write_text(json.dumps(said, indent=1))
    print(json.dumps(said, indent=1), flush=True)
    os._exit(any("failed" in v for v in said.values()))


if __name__ == "__main__":
    main()
