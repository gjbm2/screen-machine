"""Does the engine give a scene's memory back when it changes to another? Change back and forth and read the card.

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.change_memory                  # five times there and back
    ... --rounds 2 --scenes reef big-tank --settle-s 30 --url http://127.0.0.1:18707

It joins the service as a viewer of one scene, then of the other, each time asking later than anyone else, so IT CHANGES
WHAT EVERY SCREEN OF THE AQUARIUM SHOWS while it runs: for a moment when nobody is watching. After each change it waits
for the picture, lets the scene settle (textures stream in for a while) and reads:

    engine MB   what the engine's process holds on its card, from the engine itself (stats "vram_mb")
    card MB     what the whole card has in use, from nvidia-smi (other programs on the card are in this figure)

The engine must come back to about the same figure every time it returns to a scene. A figure that climbs by a scene's
worth with each round means the scene before is not being let go of. "way" says whether the running engine changed by
itself (quick) or was stopped and started (start): after a start the memory is new in any case.
"""
from __future__ import annotations

import argparse
import asyncio
import contextlib
import subprocess
import time

import aiohttp

import smconfig
from aquarium.service import config


def card_mb() -> str:
    """Every card's memory in use, "0:1234 1:5678", or "?" where there is no nvidia-smi."""
    try:
        done = subprocess.run(["nvidia-smi", "--query-gpu=index,memory.used", "--format=csv,noheader,nounits"],
                              capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return "?"
    rows = [[x.strip() for x in line.split(",")] for line in done.stdout.strip().splitlines()]
    if done.returncode or not rows or any(len(r) != 2 or not r[1].isdigit() for r in rows):
        return "?"                      # it could not read the cards (it says so in words, not figures)
    return " ".join(f"{i}:{mb}" for i, mb in rows)


async def status(session: aiohttp.ClientSession, url: str) -> dict:
    async with session.get(url + "/api/v1/status", timeout=aiohttp.ClientTimeout(total=5)) as r:
        return await r.json()


async def watch(session: aiohttp.ClientSession, url: str, screen: str, scene: str, got: dict, stop: asyncio.Event) -> None:
    """One viewer: ``got`` gets the time of its first picture, and counts its frames."""
    ws_url = f"{url.replace('http', 'ws', 1)}/v1/view?screen={screen}&exhibit={scene}&asked={time.time():.3f}"
    async with session.ws_connect(ws_url, heartbeat=20, max_msg_size=0) as ws:
        async def read() -> None:
            async for msg in ws:
                if msg.type == aiohttp.WSMsgType.BINARY:
                    got.setdefault("picture_at", time.monotonic())
                    got["frames"] = got.get("frames", 0) + 1
                elif msg.type == aiohttp.WSMsgType.TEXT:
                    got["said"] = msg.data
        reader = asyncio.create_task(read())
        await stop.wait()
        reader.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await reader


async def run(a: argparse.Namespace) -> int:
    url = (a.url or smconfig.url("aquarium")).rstrip("/")
    screen = a.screen or smconfig.live_screens()[0]
    rows, viewer, stop = [], None, None
    async with aiohttp.ClientSession() as session:
        first = await status(session, url)
        scenes = a.scenes or [first["exhibit"], next(n for n in config.EXHIBITS if n != first["exhibit"])]
        if len(scenes) != 2 or any(s not in config.EXHIBITS for s in scenes):
            raise SystemExit(f"two of {', '.join(config.EXHIBITS)} are needed")
        order = [scenes[0]] + [scenes[(i + 1) % 2] for i in range(2 * a.rounds)]     # the first one: where it starts from
        print(f"{url}, screen {screen}: {' -> '.join(order)}")
        print(f"{'#':>2}  {'scene':<10} {'way':<6} {'picture s':>9}  {'pid':>7} {'levels':>6}  {'engine MB':>9}  card MB")
        for i, scene in enumerate(order):
            before = (await status(session, url))["engine"]
            if stop:
                stop.set()
                await viewer
            got: dict = {}
            stop, t0 = asyncio.Event(), time.monotonic()
            viewer = asyncio.create_task(watch(session, url, screen, scene, got, stop))
            while "picture_at" not in got:
                if viewer.done() or time.monotonic() - t0 > a.wait_s:
                    print(f"no picture of {scene} in {time.monotonic() - t0:.0f} s; it last said {got.get('said')}")
                    stop.set()
                    return 1
                await asyncio.sleep(0.05)
            await asyncio.sleep(a.settle_s)
            now = await status(session, url)
            e, stats = now["engine"], now["engine"].get("stats") or {}
            way = ("quick" if e.get("quick_changes", 0) > before.get("quick_changes", 0) else
                   "start" if e.get("starts", 0) > before.get("starts", 0) else "-")
            rows.append((scene, way, stats.get("vram_mb", -1)))
            print(f"{i:>2}  {scene:<10} {way:<6} {got['picture_at'] - t0:>9.1f}  {str(e.get('pid')):>7} {str(stats.get('maps', '?')):>6}  "
                  f"{stats.get('vram_mb', -1):>9.0f}  {card_mb()}", flush=True)
            if now["exhibit"] != scene:
                print(f"the service shows {now['exhibit']}, not {scene}: somebody else asked later")
        stop.set()
        await viewer
    for scene in scenes:
        mb = [m for s, _, m in rows if s == scene and m >= 0]
        if len(mb) > 1:
            print(f"{scene}: {mb[0]:.0f} MB the first time, {mb[-1]:.0f} MB the last, {mb[-1] - mb[0]:+.0f} over {len(mb) - 1} returns "
                  f"(from the second time on: {mb[-1] - mb[1]:+.0f})" if len(mb) > 2 else f"{scene}: {mb[0]:.0f} then {mb[-1]:.0f} MB")
    if any(m < 0 for _, _, m in rows):
        print("the engine gave no figure of its own (vram_mb): one built before the change, or the stand-in")
    if e.get("quick_off"):
        print(f"the quick way is off: {e['quick_off']}")
    return 0


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", help="another service than the deployment's")
    ap.add_argument("--screen", help="the screen to watch as (default: the deployment's first live one)")
    ap.add_argument("--scenes", nargs=2, metavar="SCENE", help="default: the one showing and the next")
    ap.add_argument("--rounds", type=int, default=5, help="times there and back")
    ap.add_argument("--settle-s", type=float, default=20.0, help="after the first picture, before the memory is read (the service asks the engine every 5 s)")
    ap.add_argument("--wait-s", type=float, default=400.0, help="give up on a picture after this long")
    raise SystemExit(asyncio.run(run(ap.parse_args())))


if __name__ == "__main__":
    main()
