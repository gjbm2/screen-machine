"""Records a scene's start on the real displays, picture by picture, at every step of the way there.

    python tools/room/start_profile.py OUT --step aquarium-reef:75 --step aquarium-jellies:45 [--cold] [--screens north-screen,south-screen]

It opens the first scene on the screens, as the Room page does, holds it for the given seconds, changes to the next, and ends on art. In OUT:

    engine-<screen>.jsonl    each picture as the aquarium service passes it on (its own time, bytes, key)
    renderer-<screen>.jsonl  the renderer's record of each frame
    page-<screen>.jsonl      each picture the TV page showed (requestVideoFrameCallback), its buffer, stalls and drops
    status.jsonl             the engines' figures and share, sessions, cards, processors
    events.jsonl             what this script did, with times

All times are this machine's time.time(). It never starts with a screen in use, and it stops, with the screens back on art, when somebody else uses one
or when the desktop's monitors are asleep (the cards' driver has stalled then: 26 Dec).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import subprocess
import time
from pathlib import Path

import aiohttp

ROOM, STREAM, TANK = "http://127.0.0.1:8700/api/v1", "http://127.0.0.1:8702/api", "http://127.0.0.1:8707"
WATCH = Path("/mnt/c/Users/Greg/monitor-wake-test/display-watch.log")
KIOSK, PORTS = "gjbm2@192.168.1.10", {"north-screen": 9222, "south-screen": 9223}

# In the page: every picture shown, and four times a second the buffer. `quiet`: its sounds go nowhere, until it is reloaded.
PAGE = r"""(() => { if (window.__sp) return Date.now(); const P = window.__sp = {f: [], b: [], e: []}; const off = performance.timeOrigin;
 const quiet = %s; if (quiet) { const c = AudioNode.prototype.connect; AudioNode.prototype.connect = function (d, ...a) {
   if (d instanceof AudioDestinationNode) { const g = d.context.createGain(); g.gain.value = 0; c.call(g, d); return c.call(this, g, ...a); } return c.call(this, d, ...a); };
   const play = HTMLMediaElement.prototype.play; HTMLMediaElement.prototype.play = function () { if (this.tagName === 'AUDIO') this.muted = true; return play.call(this); }; }
 const seen = new WeakSet();
 const hook = v => { seen.add(v); for (const n of ['waiting','stalled','seeking','pause','playing']) v.addEventListener(n, () => P.e.push([off + performance.now(), n, v.currentTime]));
   const cb = (now, m) => { P.f.push([off + m.presentationTime, off + m.expectedDisplayTime, m.mediaTime, m.presentedFrames, m.processingDuration || 0]); v.requestVideoFrameCallback(cb); };
   v.requestVideoFrameCallback(cb); };
 let last = performance.now(); const raf = t => { if (t - last > 40) P.e.push([off + t, 'raf-gap', t - last]); last = t; requestAnimationFrame(raf); }; requestAnimationFrame(raf);
 setInterval(() => { for (const v of document.querySelectorAll('video')) { if (!seen.has(v)) hook(v); if (!v.requestVideoFrameCallback || !v.buffered.length) continue;
   P.b.push([Date.now(), v.buffered.end(v.buffered.length - 1) - v.currentTime, v.readyState, v.playbackRate, v.getVideoPlaybackQuality().droppedVideoFrames]); } }, 100);
 return Date.now(); })()"""
TAKE = "(() => { const P = window.__sp; if (!P) return null; const o = JSON.stringify({f: P.f.splice(0), b: P.b.splice(0), e: P.e.splice(0)}); return o; })()"


class Stop(Exception):
    pass


def monitors_on() -> bool:
    said = re.findall(r"display(?:=| state -> )(\d)", WATCH.read_text(errors="replace")[-20000:])
    return bool(said) and said[-1] != "0"


class Run:
    def __init__(self, a, http):
        self.a, self.http, self.out = a, http, Path(a.out)
        self.screens = a.screens.split(",")
        self.out.mkdir(parents=True, exist_ok=False)
        self.files, self.mine, self.over = {}, False, asyncio.Event()
        self.exhibit, self.why = "", None

    def put(self, name: str, row) -> None:
        f = self.files.get(name) or self.files.setdefault(name, open(self.out / f"{name}.jsonl", "w"))
        f.write(json.dumps(row, default=str) + "\n")

    def say(self, what: str, **kw) -> None:
        self.put("events", {"t": time.time(), "what": what, **kw})
        print(time.strftime("%H:%M:%S"), what, kw or "", flush=True)

    async def get(self, url: str) -> dict:
        async with self.http.get(url, timeout=aiohttp.ClientTimeout(total=4)) as r:
            return await r.json()

    async def want(self, body: dict) -> None:
        """One request for all the screens, as the Room page sends it."""
        targets = {f"screens.{s}": body["desired"] for s in self.screens}
        async with self.http.put(f"{ROOM}/room/targets", json={"values": targets, "source": "web"}, timeout=aiohttp.ClientTimeout(total=20)) as r:
            if r.status >= 300:
                raise Stop(f"{r.status} {(await r.text())[:300]}")

    # -- the recorders

    async def engine(self, screen: str) -> None:
        """What the engine sends for this screen, as one more viewer who decides nothing. It joins only once the renderer has, so it starts no engine."""
        while not self.over.is_set():
            try:
                st = await self.get(f"{TANK}/api/v1/status")
                if not any(screen in (e.get("screens") or ()) for e in st["engines"]):
                    await asyncio.sleep(0.3)
                    continue
                scene = st["exhibit"]
                async with self.http.ws_connect(f"{TANK.replace('http', 'ws')}/v1/view?screen={screen}&exhibit={scene}", max_msg_size=0) as ws:
                    await ws.send_json({"op": "hdr", "on": True})
                    async for m in ws:
                        t = time.time()
                        if m.type == aiohttp.WSMsgType.BINARY:
                            h = P.unpack_header(m.data[:P.HEADER_BYTES])
                            self.put(f"engine-{screen}", [t, h.seq, h.time, h.size, int(bool(h.flags & P.KEY))])
                        elif m.type == aiohttp.WSMsgType.TEXT:
                            self.put(f"engine-{screen}", {"t": t, **json.loads(m.data)})
                        if self.over.is_set() or self.exhibit and scene != self.exhibit:
                            break
            except (aiohttp.ClientError, TimeoutError, OSError) as e:
                self.put(f"engine-{screen}", {"t": time.time(), "lost": repr(e)})
            await asyncio.sleep(0.3)

    async def renderer(self) -> None:
        since = {}
        while not self.over.is_set():
            try:
                d = await self.get(f"{STREAM}/state")
                self.put("status", {"t": time.time(), "sessions": d["sessions"]})
                self.look_out(d["sessions"])
                for s in d["sessions"]:
                    sid = s.get("id") or s["session"]
                    if s["screen"] in self.screens:
                        got = await self.get(f"{STREAM}/sessions/{sid}/frames?since={since.get(sid, -1)}")
                        offset = time.time() - time.clock_gettime(time.CLOCK_MONOTONIC_RAW)      # (its pace_clock)
                        for r in got["frames"]:
                            self.put(f"renderer-{s['screen']}", {"sid": sid, "offset": offset, **r})
                            since[sid] = max(since.get(sid, -1), r.get("n", -1))
            except (aiohttp.ClientError, TimeoutError, KeyError) as e:
                self.put("status", {"t": time.time(), "lost": repr(e)})
            await asyncio.sleep(1.0)

    def look_out(self, sessions: list) -> None:
        others = [s["screen"] for s in sessions if s["screen"] not in self.screens]
        if others:
            self.stop(f"somebody opened {others}")
        for s in sessions:
            now = s.get("current_scene")
            if self.mine and s["screen"] in self.screens and now and now not in [x for x, _ in self.a.steps]:
                self.stop(f"somebody chose {now} on {s['screen']}")

    def stop(self, why: str) -> None:
        self.why = self.why or why
        self.over.set()

    async def figures(self) -> None:
        smi = await asyncio.create_subprocess_exec(
            "nvidia-smi", "--query-gpu=index,utilization.gpu,utilization.encoder,utilization.decoder,memory.used,clocks.gr,power.draw,temperature.gpu",
            "--format=csv,noheader,nounits", "-lms", "500", stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

        async def cards():
            async for line in smi.stdout:
                self.put("status", {"t": time.time(), "card": line.decode().strip()})
        task, cpu = asyncio.create_task(cards()), None
        try:
            while not self.over.is_set():
                if not self.a.monitors_asleep_ok and not await asyncio.to_thread(monitors_on):
                    self.stop("the desktop's monitors went to sleep")
                now = [int(x) for x in Path("/proc/stat").read_text().split("\n", 1)[0].split()[1:]]
                busy = None if cpu is None else round(100 - 100 * (now[3] - cpu[3]) / max(1, sum(now) - sum(cpu)), 1)
                cpu = now
                try:
                    st = await self.get(f"{TANK}/api/v1/status")
                    self.put("status", {"t": time.time(), "cpu": busy, "exhibit": st["exhibit"], "engines": [
                        {k: e.get(k) for k in ("adapter", "state", "why", "screens", "resolution", "stats")} for e in st["engines"]]})
                except (aiohttp.ClientError, TimeoutError) as e:
                    self.put("status", {"t": time.time(), "cpu": busy, "lost": repr(e)})
                await asyncio.sleep(0.5)
        finally:
            task.cancel()
            smi.terminate()
            await smi.wait()

    async def page(self, screen: str, ready: asyncio.Event) -> None:
        port = PORTS[screen]
        tunnel = await asyncio.create_subprocess_exec("ssh", "-o", "BatchMode=yes", "-o", "ExitOnForwardFailure=yes", "-N", "-L", f"1{port}:127.0.0.1:{port}", KIOSK)
        try:
            for _ in range(20):
                await asyncio.sleep(0.5)
                try:
                    pages = await (await self.http.get(f"http://127.0.0.1:1{port}/json")).json(content_type=None)
                    break
                except aiohttp.ClientError:
                    pass
            else:
                raise Stop(f"{screen}: no way to its page")
            url = next(p for p in pages if p["type"] == "page")["webSocketDebuggerUrl"].replace(f":{port}", f":1{port}")
            async with self.http.ws_connect(url, max_msg_size=0) as ws:
                no = 0

                async def run(js: str):
                    nonlocal no
                    no += 1
                    await ws.send_json({"id": no, "method": "Runtime.evaluate", "params": {"expression": js, "returnByValue": True}})
                    while (m := json.loads((await ws.receive(timeout=10)).data)).get("id") != no:
                        pass
                    return m["result"]["result"].get("value")
                await run(PAGE % ("false" if self.a.sound else "true"))
                # the page's clock against this one: the quickest of a few round trips
                trips = []
                for _ in range(12):
                    t0 = time.time()
                    there = await run("performance.timeOrigin + performance.now()")
                    trips.append((time.time() - t0, there / 1000 - (t0 + time.time()) / 2))
                self.put(f"page-{screen}", {"ahead_s": min(trips)[1], "trip_s": min(trips)[0]})
                ready.set()
                while not self.over.is_set():
                    await asyncio.sleep(1.0)
                    if (got := await run(TAKE)) is None:         # it was reloaded
                        await run(PAGE % ("false" if self.a.sound else "true"))
                        self.put(f"page-{screen}", {"reloaded": time.time()})
                    else:
                        self.put(f"page-{screen}", json.loads(got))
                await asyncio.sleep(1 if self.a.dry else 6)      # its sounds again, and nothing of this left in it
                await run("location.reload()")
        finally:
            tunnel.terminate()
            await tunnel.wait()

    # -- the run

    async def go(self) -> None:
        a = self.a
        if not a.monitors_asleep_ok and not monitors_on():
            raise Stop("the desktop's monitors are asleep: not started")
        if live := [s["screen"] for s in (await self.get(f"{STREAM}/state"))["sessions"]]:
            raise Stop(f"in use: {live}")
        ready = {s: asyncio.Event() for s in self.screens if s in PORTS}
        tasks = [asyncio.create_task(t) for t in (self.renderer(), self.figures(), *map(self.engine, self.screens), *(self.page(s, e) for s, e in ready.items()))]
        try:
            await asyncio.wait_for(asyncio.gather(*(e.wait() for e in ready.values())), 30)
            if a.cold:
                async with self.http.post(f"{TANK}/api/v1/engine/stop") as r:
                    self.say("the engines are stopped", ok=r.status)
                await asyncio.sleep(8)
            for scene, hold in ([] if a.dry else a.steps):
                self.exhibit = scene.removeprefix("aquarium-")
                self.mine = True
                self.say("asked", scene=scene)
                await self.want({"desired": {"live": {"scene": scene, "auto": False, **({"profile": a.profile} if a.profile else {})}}})
                await self.wait(hold)
                if self.over.is_set():
                    break
            if a.dry:
                await self.wait(5)
        finally:
            if not a.dry and self.mine:
                await self.home()
            self.over.set()
            done = await asyncio.wait(tasks, timeout=20)
            for t in done[1]:
                t.cancel()
            for t in done[0]:
                if t.exception():
                    self.say("a recorder failed", error=repr(t.exception()))
            for f in self.files.values():
                f.close()
        if self.why:
            raise Stop(self.why)

    async def wait(self, seconds: float) -> None:
        try:
            await asyncio.wait_for(self.over.wait(), seconds)
        except TimeoutError:
            pass

    async def home(self) -> None:
        """Both screens on art, seen to be so: asked again if one is not."""
        for _ in range(4):
            await self.want({"desired": "art"})
            for _ in range(20):
                await asyncio.sleep(1)
                if not [s for s in (await self.get(f"{STREAM}/state"))["sessions"] if s["screen"] in self.screens]:
                    return self.say("on art again")
        self.say("NOT ON ART")


async def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("out")
    p.add_argument("--step", dest="steps", action="append", default=[], type=lambda s: (s.split(":")[0], float(s.split(":")[1])))
    p.add_argument("--screens", default="north-screen,south-screen")
    p.add_argument("--profile", help="the screen's own if not given")
    p.add_argument("--cold", action="store_true", help="the engines are stopped first")
    p.add_argument("--sound", action="store_true", help="the TV pages' sounds stay on")
    p.add_argument("--monitors-asleep-ok", action="store_true")
    p.add_argument("--dry", action="store_true", help="connects the recorders and opens nothing")
    a = p.parse_args()
    async with aiohttp.ClientSession() as http:
        try:
            await Run(a, http).go()
        except Stop as e:
            print("STOPPED:", e)
            return 1
    return 0


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from aquarium.service import protocol as P
    raise SystemExit(asyncio.run(main()))
