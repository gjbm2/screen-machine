"""The engine itself, as the service runs it, from a private project: its own link, its own world, its video kept. For trying a plug-in build that must not
reach the shared project yet. A job of the queue (unreal_jobs.py), which keeps the card to one job at a time:

    unreal_jobs add open-ocean --minutes 4 --who "HDR" "private_engine --project AquariumHdr --view a=devtest-l --view b=devtest-l,hdr=1 --secs 14 --name hdr_ab"

--view NAME=SCREEN[,field=value ...]: a window as that screen has it, and view_open's own fields (w, h, fps, resolution, bitrate, hdr, hdr_peak ...). Several
views are drawn in the same frames, so the same `seq` is the same moment in both. Written to <workspace>/renders/private/<name>/: <view>.h265, <view>.json (the
engine's hello, and seq, size and key of every picture), result.json (frame rate, card time and memory, errors in the log), engine.log. --shots 3,8: stills then.
--gain VIEW=0.5@6: that view's brightness from second 6. --cvar NAME=VALUE. --still: no animals, and the sea stands still.
--play REC.pkl (aquarium/handover/wip/hdr/record.py): a recorded moment in place of the living world, its last state held, and the sea still: the same picture for two builds.

It never starts while a screen shows a live picture or an aquarium is watched, and ends its engine at once if that begins: only the child that asks
(--watch) says it is a tool of the house, and it only reads two status pages.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import pickle
import re
import subprocess
import sys
import time
import urllib.request
import uuid
from pathlib import Path

HERE = Path(__file__).resolve()
CARD_MOST = 7700                        # MiB in use on the P4000: past it the engine is ended
LIVE = ("Aquarium", "Live_a", "Live_b")


def watch() -> None:
    """One line every 2 s: "quiet", or what is on. The only part that asks the live services anything."""
    import smconfig
    import smconfig.devices
    smconfig.devices.real("private_engine --watch")

    def ask(url):
        with urllib.request.urlopen(url, timeout=6) as r:
            return json.load(r)
    while True:
        try:
            screens = [s["screen"] for s in ask(smconfig.url("stream") + "/api/state")["sessions"]]
            viewers = ask(f"http://127.0.0.1:{smconfig.port('aquarium')}/healthz")["viewers"]
            said = f"live: {screens}, watching: {viewers}" if screens or viewers else "quiet"
        except (OSError, ValueError, KeyError) as e:
            said = f"no answer: {e}"
        print(said, flush=True)
        time.sleep(2)


def card() -> int:
    out = subprocess.run(["nvidia-smi", "-i", "1", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True).stdout
    return int(out or 0)


class Run:
    def __init__(self, a: argparse.Namespace):
        from aquarium.service import config, views
        from aquarium.tools.common import workspace
        self.a, self.config, self.run = a, config, uuid.uuid4().hex[:12]
        self.project = workspace() / "unreal" / a.project
        self.out = workspace() / "renders" / "private" / a.name
        self.out.mkdir(parents=True, exist_ok=True)
        e = self.exhibit = config.EXHIBITS[a.scene]
        self.windows = views.windows(strength=0.5 if e.eye_strength is None else e.eye_strength, scale=e.scale, eye_back=e.eye_back, eye_drop=e.eye_drop, around=e.around)
        self.views = []
        for text in a.view:
            name, _, rest = text.partition("=")
            screen, *more = rest.split(",")
            fields = {k: json.loads(v) for k, v in (m.split("=") for m in more)}
            if "hdr" in fields:
                fields["hdr"] = bool(fields["hdr"])
            self.views.append(dict(name=name, open={"screen": name, "w": 2560, "h": 1440, "fps": 60, "resolution": 1.0, "bitrate": 40_000_000 if fields.get("hdr") else 120_000_000, **self.windows[screen], **fields}, hello=None, got=[]))
        self.control = self.state = self.proc = self.world = None
        self.later: list = []
        self.waiting, self.next, self.says, self.quiet, self.most = {}, 0, [], "not asked yet", 0
        self.linked, self.begun = asyncio.Event(), None
        self.rec = pickle.loads(Path(a.play).read_bytes()) if a.play else None
        assert self.rec is None or self.rec["scene"] == a.scene, "a recording of another scene"

    async def ask(self, op, timeout=180, **fields):
        self.next += 1
        fut = self.waiting[self.next] = asyncio.get_running_loop().create_future()
        self.control.write(json.dumps({"id": self.next, "op": op, **fields}).encode() + b"\n")
        reply = await asyncio.wait_for(fut, timeout)
        if not reply.get("ok"):
            self.says.append(f"{op} {fields.get('name', '')}: {reply.get('error')}")
        return reply

    async def serve(self, r, w):
        from aquarium.service import protocol as P
        try:
            hello = json.loads(await r.readline())
            if hello.get("run") != self.run:
                return
            if hello["role"] == "control":
                self.control = w
                self.linked.set()
                while line := await r.readline():
                    m = json.loads(line)
                    if m.get("id") in self.waiting:
                        self.waiting.pop(m["id"]).set_result(m)
                    else:
                        self.says.append(line.decode().strip()[:240])
            elif hello["role"] == "state":
                self.state = w
                await r.read()
            else:
                v = self.views[int(hello["view"])]
                if v["got"]:                             # opened again (--again): a recording of its own
                    v = dict(name=f"{v['name']}-{1 + sum(o['of'] is v for o in self.later)}", of=v, open=v["open"], hello=None, got=[], reply=v["reply"])
                    self.later.append(v)
                v["hello"] = hello
                with open(self.out / f"{v['name']}.h265", "wb") as f:
                    while True:
                        head = P.unpack_header(await r.readexactly(P.HEADER_BYTES))
                        au = await r.readexactly(head.size)
                        if self.begun is None:
                            continue
                        if not v["got"] and not head.flags & P.KEY:
                            continue
                        f.write(au)
                        v["got"].append((head.seq, head.time, head.size, bool(head.flags & P.KEY), time.monotonic()))
        except (OSError, asyncio.IncompleteReadError):
            pass
        finally:
            w.close()

    def animals(self):
        """The scene's own world, in its own process, as the service has it."""
        from aquarium.service import protocol as P
        from aquarium.service.world.runner import WorldRunner
        import numpy as np
        loop, e = self.loop, self.exhibit
        self.world = WorldRunner(self.config.built_scene(), 1, list(self.windows.values()), 0.0, world=e.world, cast=e.cast, events=e.events)
        told = []

        def send(msg):
            if self.state and not self.state.is_closing():
                if not told:
                    epoch, rows = self.world.roster()
                    self.state.write(P.pack_roster(np.asarray(rows), epoch=epoch))
                    told.append(1)
                self.state.write(msg)
        self.world.on_state(lambda msg: loop.call_soon_threadsafe(send, msg))
        return self.world.species()

    async def play(self):
        """The recording once from the moment the pictures are kept, its last state from then on; its first until then."""
        from aquarium.service import protocol as P
        msgs, n, began = self.rec["msgs"], 0, time.monotonic()
        while self.state is None:
            await asyncio.sleep(0.05)
        self.state.write(self.rec["roster"])
        while not self.state.is_closing():
            at = 0 if self.begun is None else min(len(msgs) - 1, int((time.monotonic() - self.begun) * 60))
            msg, out, i = msgs[at], b"", 0
            while i < len(msg):
                h = P.unpack_header(msg[i:i + P.HEADER_BYTES])
                out += P.pack_header(h.type, h.size, flags=h.flags, seq=n, time=100 + n / 60, index=h.index, epoch=1) + msg[i + P.HEADER_BYTES:i + P.HEADER_BYTES + h.size]
                i += P.HEADER_BYTES + h.size
            self.state.write(out)
            n += 1
            await asyncio.sleep(max(0.0, began + n / 60 - time.monotonic()))

    def end(self):
        subprocess.run(["powershell.exe", "-NoProfile", "-Command", f"Get-CimInstance Win32_Process -Filter \"Name='UnrealEditor-Cmd.exe'\" | Where-Object "
                        f"{{ $_.CommandLine -like '*-SMRun={self.run}*' }} | ForEach-Object {{ Stop-Process -Id $_.ProcessId -Force }}"], cwd="/mnt/c", capture_output=True)

    async def listen(self, watcher):
        silent = 0
        while line := await watcher.stdout.readline():
            said = line.decode().strip()
            silent = silent + 1 if said.startswith("no answer") else 0
            if 0 < silent < 8 and self.quiet == "quiet":    # a service is being started again: 16 s, then it counts
                continue
            self.quiet = said
            if self.proc:
                self.most = max(self.most, await asyncio.to_thread(card))
                if self.quiet != "quiet" or self.most > CARD_MOST:
                    self.says.append(f"ended: {self.quiet}, {self.most} MiB on the card")
                    await asyncio.to_thread(self.end)
                    return

    async def main(self):
        from aquarium.service.supervisor import _environment
        from aquarium.tools.common import win
        a, res, self.loop, playing = self.a, {}, asyncio.get_running_loop(), None
        assert a.project not in LIVE and (self.project / "Aquarium.uproject").exists(), f"not a private project: {a.project}"
        watcher = await asyncio.create_subprocess_exec(sys.executable, "-m", "aquarium.tools.private_engine", "--watch", stdout=asyncio.subprocess.PIPE)
        listening = asyncio.create_task(self.listen(watcher))
        try:
            for _ in range(40):
                await asyncio.sleep(0.5)
                if self.quiet != "not asked yet":
                    break
            if self.quiet != "quiet":
                sys.exit(f"not now: {self.quiet}")
            if (used := card()) > a.room:
                sys.exit(f"no room on the card: {used} MiB in use")
            host = self.config._own_address()
            server = await asyncio.start_server(self.serve, host, 0, limit=4 << 20)
            port = server.sockets[0].getsockname()[1]
            argv = [str(self.config._paths()[0]), win(self.project / "Aquarium.uproject"), self.exhibit.map, "-game", "-RenderOffscreen", "-unattended", "-nosplash", "-nosound",
                    "-NoVerifyGC", "-NoLiveCoding", "-NoP4", "-AssetGatherAll=false", f"-SMLink={host}:{port}", f"-SMRun={self.run}", "-ExecCmds=DisableAllScreenMessages",
                    "-graphicsadapter=1", "-csvGpuStats", "-dpcvars=r.AllowOcclusionQueries=0,r.RDG.Validation=0", f"-AbsLog={win(self.out)}\\engine.log"]
            species = self.rec["species"] if self.rec else [] if a.still else await asyncio.to_thread(self.animals)
            self.proc = subprocess.Popen(argv, cwd=self.project, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT, env=_environment(), start_new_session=True)
            linked = asyncio.create_task(self.linked.wait())
            while not linked.done():
                await asyncio.sleep(0.2)
                if self.proc.poll() is not None:
                    raise RuntimeError("the engine ended before it called")
            for name, value in {**self.config.quality()["laptop"], **self.exhibit.render, **dict(c.split("=", 1) for c in a.cvar), **({"sm.Sea.Time": 40} if a.still or self.rec else {})}.items():
                await self.ask("cvar", name=name, value=str(value))
            await self.ask("species", list=species)
            if self.world:
                self.world.start()
            playing = asyncio.create_task(self.play()) if self.rec else None
            for i, v in enumerate(self.views):
                v["reply"] = await self.ask("view_open", view=i, **v["open"])
            await asyncio.sleep(a.settle)
            self.begun = time.monotonic()                # (before the key frames are asked for: each recording begins with its own)
            for i, _ in enumerate(self.views):
                await self.ask("idr", view=i)
            todo = sorted([(float(s), "shot", None) for s in a.shots.split(",") if s] + [(float(g.split("@")[1]), "gain", g.split("@")[0]) for g in a.gain]
                          + [(float(g.split("@")[1]), "again", g.split("@")[0]) for g in a.again])
            stats = []
            while (at := time.monotonic() - self.begun) < a.secs:
                if self.proc.poll() is not None:
                    raise RuntimeError("the engine ended")
                while todo and at >= todo[0][0]:
                    when, what, which = todo.pop(0)
                    if what == "gain":
                        name, value = which.split("=")
                        await self.ask("view_gain", view=[v["name"] for v in self.views].index(name), gain=float(value))
                    elif what == "again":
                        name, *more = which.split(",")
                        i = [v["name"] for v in self.views].index(name)
                        self.views[i]["open"].update({k: bool(json.loads(x)) if k == "hdr" else json.loads(x) for k, x in (m.split("=") for m in more)})
                        await self.ask("view_open", view=i, **self.views[i]["open"])
                    else:
                        for i, v in enumerate(self.views):
                            await self.ask("shot", view=i, path=f"{win(self.out)}\\{v['name']}_{when:04.1f}.png")
                stats.append(await self.ask("stats"))
                await asyncio.sleep(0.5)
            res["stats"] = {k: sorted(s[k] for s in stats if k in s)[len(stats) // 2] for k in ("fps", "gpu_ms", "rt_ms", "encode_ms", "vram_mb")}
        except Exception as e:
            res["failed"] = repr(e)
        finally:
            if playing:
                playing.cancel()
            if self.world:
                await asyncio.to_thread(self.world.stop)
            if self.proc:
                if self.control and self.proc.poll() is None:
                    self.control.write(b'{"id":0,"op":"quit"}\n')
                for _ in range(40):
                    if self.proc.poll() is not None:
                        break
                    await asyncio.sleep(0.5)
                if self.proc.poll() is None:
                    self.end()
            listening.cancel()
            if watcher.returncode is None:
                watcher.kill()
        for v in self.views + self.later:
            got = v["got"]
            span = got[-1][4] - got[0][4] if len(got) > 1 else 0
            res[v["name"]] = {"pictures": len(got), "a second": round((len(got) - 1) / span, 1) if span else 0, "mbps": round(sum(g[2] for g in got) * 8 / span / 1e6, 1) if span else 0,
                              "gaps": sum(b[0] - x[0] != 1 for x, b in zip(got, got[1:])), "hello": v["hello"], "opened": v.get("reply", {}).get("ok")}
            (self.out / f"{v['name']}.json").write_text(json.dumps({"hello": v["hello"], "open": v["open"], "pictures": [g[:4] for g in got]}))
        log = self.out / "engine.log"
        text = log.read_text(errors="replace") if log.exists() else ""
        res |= {"card most": self.most, "says": self.says[:12], "errors": [x[:260] for x in re.findall(r"^.*(?:Error: |Failed to compile|LogSMAquarium: Warning).*$", text, re.M)][:12]}
        (self.out / "result.json").write_text(json.dumps(res, indent=1))
        print(json.dumps(res, indent=1), flush=True)
        sys.exit(1 if "failed" in res else 0)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--watch", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--project")
    ap.add_argument("--scene", default="open-ocean")
    ap.add_argument("--view", action="append", default=[])
    ap.add_argument("--name", default="run")
    ap.add_argument("--secs", type=float, default=12.0)
    ap.add_argument("--settle", type=float, default=20.0, help="seconds before anything is kept: the first pictures are followed by compiling")
    ap.add_argument("--shots", default="")
    ap.add_argument("--gain", action="append", default=[])
    ap.add_argument("--again", action="append", default=[], help="VIEW,hdr=0@SECONDS: the window opened again with other fields, as the service does it")
    ap.add_argument("--cvar", action="append", default=[])
    ap.add_argument("--still", action="store_true")
    ap.add_argument("--play", metavar="REC.pkl")
    ap.add_argument("--room", type=int, default=5200, help="MiB that may be in use on the card before it starts")
    a = ap.parse_args()
    if a.watch:
        watch()
    os.chdir(HERE.parents[2])
    asyncio.run(Run(a).main())


if __name__ == "__main__":
    main()
