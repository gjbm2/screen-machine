#!/usr/bin/env python3
"""The session journal: everything the running app says and decides while a session records, on one wall clock, next
to the room's audio and the piano's MIDI (owner, 3 Dec: "we need the full session transcript INCLUDING metadata
markers from the running app (e.g. when modes changed, lighting logs etc)"; "the idea is that we could replay parts of
the session wholesale, but also that we could critique, improve and sharpen the a.d. for next time"). The format,
and what each stream is for, is docs/SESSION_RECORDING.md (copied into every session as README.md).

Run by show_service/session_tape.py while a session records (its own process, nice; SIGTERM ends it cleanly):

    ~/.venvs/sm-show/bin/python tools/session_tape/journal.py --id <id> --dir <sessions>/<id>

It writes <dir>/journal/<stream>.<NNNN>.jsonl, one JSON object a line, each with ``t`` (wall clock, s, ms precision)
first; a file is closed every ROTATE_S (or ROTATE_BYTES) and then gzipped, so a crash costs at most the lines not yet
flushed (a second's worth). It reads, never writes, the services: the show bus (decimated), the room's events (its
status as changes only), the renderer's events, the show's decision logs (tailed), the light output (changes only),
the situations, the karaoke player and the clocks (polled). <dir>/config/ holds what the app ran with: a snapshot at
the start, and modes.json again each time its revision changes. <dir>/journal/manifest.json says what was recorded.
Every source reconnects by itself: a service restart is a gap in that stream (a "gap" line says so), never the end.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import gzip
import io
import json
import os
import pathlib
import shutil
import signal
import socket
import subprocess
import sys
import tarfile
import time
from typing import Any, Optional

import aiohttp

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

import smconfig  # noqa: E402

STATE = pathlib.Path.home() / ".local" / "state" / "screen-machine"
ROTATE_S = 600.0                    # a new file every 10 min (then gzipped)
ROTATE_BYTES = 64 * 1024 ** 2
FLUSH_S = 1.0
MIN_FREE = 20 * 1024 ** 3           # below this free on this disk: the heavy streams (bus, lights) pause
FEATURES_HZ = 10.0                  # music.features arrive at 50 Hz: 10 is plenty to see what the director saw
LIGHTS_HZ = 20.0                    # the light output, read this often and kept when it changed
SKIP_BUS = {"show.state"}           # the virtual Maestro's decoded universe again (25/s): the lights stream has it
TAILS = {                           # the show's own decision logs, copied line for line from the session's start
    "director": STATE / "show" / "director.jsonl",
    "autopilot": STATE / "show" / "autopilot.jsonl",
    "cues": STATE / "show" / "cues.jsonl",
    "listener": STATE / "show" / "listener.jsonl",
    "llm": STATE / "llm" / "ledger.jsonl",
}
SNAPSHOT_GLOBS = (                  # what the app ran with (repo-relative), into config/start.tar.gz
    "config/room/*.yaml", "config/room/*.json", "config/live/*.yaml", "config/auth/*.yaml",
    "stream_service/plugins/**/*.yaml", "stream_service/*.json",
    "deployments/{dep}/*.yaml", "deployments/{dep}/*.json", "deployments/{dep}/room/*", "deployments/{dep}/lights/*",
    "deployments/{dep}/calibration/*.json", "deployments/{dep}/services/*.env",
)
STATE_FILES = ("show/state.json", "show/atmosphere.json", "show/taste.json", "show/groove.json",
               "show/haze_calibration.json", "stream/taste.json", "room/state.json")


def now() -> float:
    return time.time()


class Stream:
    """One journal stream: append-only JSON lines, rotated and gzipped."""

    def __init__(self, root: pathlib.Path, name: str) -> None:
        self.root, self.name = root, name
        self.n = 0
        self.f: Optional[io.TextIOBase] = None
        self.opened = 0.0
        self.lines = 0
        self.bytes = 0
        self.files: list[str] = []
        self._next_index()

    def _next_index(self) -> None:
        have = sorted(self.root.glob(f"{self.name}.*.jsonl*"))
        self.n = max((int(p.name.split(".")[1]) for p in have if p.name.split(".")[1].isdigit()), default=0)

    def write(self, obj: dict) -> None:
        if self.f is None or now() - self.opened >= ROTATE_S or self.f.tell() >= ROTATE_BYTES:
            self._open()
        line = json.dumps(obj, separators=(",", ":"), default=str) + "\n"
        self.f.write(line)
        self.lines += 1
        self.bytes += len(line)

    def _open(self) -> None:
        self.close()
        self.n += 1
        path = self.root / f"{self.name}.{self.n:04d}.jsonl"
        self.f = path.open("a", buffering=1 << 16)
        self.opened = now()
        self.files.append(path.name)

    def flush(self) -> None:
        if self.f is not None:
            try:
                self.f.flush()
            except OSError:
                pass

    def close(self) -> None:
        if self.f is None:
            return
        path = pathlib.Path(self.f.name)
        try:
            self.f.close()
        except OSError:
            pass
        self.f = None
        _gzip_later(path)


_GZ: list[pathlib.Path] = []


def _gzip_later(path: pathlib.Path) -> None:
    _GZ.append(path)


def gzip_pending() -> None:
    while _GZ:
        p = _GZ.pop(0)
        try:
            if not p.exists() or p.stat().st_size == 0:
                p.unlink(missing_ok=True)
                continue
            gz = p.with_name(p.name + ".gz")
            with p.open("rb") as src, gzip.open(gz.with_suffix(".gz.tmp"), "wb", compresslevel=6) as dst:
                shutil.copyfileobj(src, dst, 1 << 20)
            os.replace(gz.with_suffix(".gz.tmp"), gz)
            p.unlink()
        except OSError as e:
            print(f"journal: gzip {p.name}: {e}", file=sys.stderr)


class Journal:
    def __init__(self, rid: str, out: pathlib.Path) -> None:
        self.id, self.out = rid, out
        self.jdir = out / "journal"
        self.cdir = out / "config"
        self.jdir.mkdir(parents=True, exist_ok=True)
        self.cdir.mkdir(parents=True, exist_ok=True)
        self.streams: dict[str, Stream] = {}
        self.stop = asyncio.Event()
        self.started = now()
        self.heavy_ok = True
        self.urls = {n: smconfig.url(n) for n in ("room", "show", "stream", "flask")}
        self.room_rev: Optional[str] = None
        self.counts: dict[str, int] = {}
        self.runs = 1

    def w(self, stream: str, obj: dict) -> None:
        s = self.streams.get(stream)
        if s is None:
            s = self.streams[stream] = Stream(self.jdir, stream)
        s.write({"t": round(now(), 3), **obj})

    # -- the start ---------------------------------------------------------------------------------------------------
    def snapshot(self) -> dict:
        """What the app runs with: the config files, the services' remembered state, git (SHA, dirty files, diff)."""
        dep = smconfig.deployment().id
        info: dict = {"at": round(now(), 3), "deployment": dep, "host": socket.gethostname()}
        try:
            git = lambda *a: subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, text=True,  # noqa
                                            timeout=60).stdout
            info["git_sha"] = git("rev-parse", "HEAD").strip()
            info["git_dirty"] = [x[3:] for x in git("status", "--porcelain").splitlines() if x.strip()]
            (self.cdir / "git.diff").write_text(git("diff", "HEAD"))
        except (OSError, subprocess.SubprocessError) as e:
            info["git_error"] = str(e)
        names: list[str] = []
        with tarfile.open(self.cdir / "start.tar.gz", "w:gz") as tar:
            seen = set()
            for pat in SNAPSHOT_GLOBS:
                for p in sorted(REPO.glob(pat.format(dep=dep))):
                    if p.is_file() and p not in seen and p.stat().st_size < 8 * 1024 ** 2:
                        seen.add(p)
                        tar.add(p, arcname=str(p.relative_to(REPO)))
                        names.append(str(p.relative_to(REPO)))
            for rel in STATE_FILES:
                p = STATE / rel
                if p.is_file() and p.stat().st_size < 64 * 1024 ** 2:
                    tar.add(p, arcname=f"state/{rel}")
                    names.append(f"state/{rel}")
        info["files"] = len(names)
        try:
            sys.path.insert(0, str(REPO / "tools" / "room" / "ad_eval"))
            import common  # noqa: E402  the a.d. eval's own fingerprint of the show's code and config
            info["stack_id"] = common.stack_id()
        except Exception as e:                      # noqa: BLE001  nice to have
            info["stack_id_error"] = f"{type(e).__name__}: {e}"
        return info

    def write_manifest(self, final: bool = False) -> None:
        disk: dict[str, dict] = {}
        for p in sorted(self.jdir.glob("*.*.jsonl*")):
            d = disk.setdefault(p.name.split(".")[0], {"files": [], "disk_bytes": 0})
            d["files"].append(p.name)
            d["disk_bytes"] += p.stat().st_size
        for n, s in self.streams.items():      # lines and bytes written by this run (a restart starts them again)
            disk.setdefault(n, {"files": [], "disk_bytes": 0}).update(lines=s.lines, bytes=s.bytes)
        m = {"v": 1, "id": self.id, "started": round(self.started, 3), "stopped": round(now(), 3) if final else None,
             "runs": self.runs, "config": getattr(self, "snap", None), "urls": self.urls, "streams": disk,
             "counts": self.counts, "doc": "README.md (docs/SESSION_RECORDING.md)"}
        tmp = self.jdir / "manifest.json.tmp"
        tmp.write_text(json.dumps(m, indent=1, default=str))
        os.replace(tmp, self.jdir / "manifest.json")

    # -- sources -------------------------------------------------------------------------------------------------------
    async def show_bus(self, http: aiohttp.ClientSession) -> None:
        from show_service import bus as sb
        want = [t for t in (*sb.TYPES, *sb.WANT_ONLY) if t not in SKIP_BUS]
        url = self.urls["show"].replace("http", "ws", 1) + "/v1/show"
        last_feat = 0.0
        async for ws in self._ws(http, url, "bus"):
            await ws.send_str(json.dumps({"type": "hello", "v": 2, "role": "monitor",
                                          "client_id": f"session-journal-{self.id}", "want": want}))
            async for msg in ws:
                if msg.type != aiohttp.WSMsgType.TEXT:
                    continue
                try:
                    o = json.loads(msg.data)
                except ValueError:
                    continue
                typ = o.get("type")
                if typ in SKIP_BUS or not self.heavy_ok:
                    continue
                if typ == "music.features":
                    t = now()
                    if t - last_feat < 1.0 / FEATURES_HZ:
                        continue
                    last_feat = t
                self.counts[f"bus.{typ}"] = self.counts.get(f"bus.{typ}", 0) + 1
                self.w("bus", o)

    async def room_events(self, http: aiohttp.ClientSession) -> None:
        """The room: transitions, its log (every target someone set, and who), screens; its status as changes."""
        url = self.urls["room"].replace("http", "ws", 1) + "/api/v1/events"
        async for ws in self._ws(http, url, "room"):
            prev: dict = {}
            async for msg in ws:
                if msg.type != aiohttp.WSMsgType.TEXT:
                    continue
                try:
                    o = json.loads(msg.data)
                except ValueError:
                    continue
                typ = o.get("type") or o.get("event")
                if typ == "status":
                    flat = _flatten_status(o.get("data", o))
                    changed = {k: v for k, v in flat.items() if _steady(k, prev.get(k, "\0")) != _steady(k, v)}
                    gone = [k for k in prev if k not in flat]
                    if changed or gone:
                        self.w("room", {"type": "believed", "changed": changed, **({"gone": gone} if gone else {}),
                                        **({"full": True} if not prev else {})})
                    prev = flat
                    rev = flat.get("config.revision")
                    if rev and rev != self.room_rev:
                        self.room_rev = rev
                        self._copy_modes(rev)
                else:
                    self.w("room", o)

    async def stream_events(self, http: aiohttp.ClientSession) -> None:
        url = self.urls["stream"].replace("http", "ws", 1) + "/api/events"
        async for ws in self._ws(http, url, "screens"):
            async for msg in ws:
                if msg.type == aiohttp.WSMsgType.TEXT:
                    try:
                        self.w("screens", json.loads(msg.data))
                    except ValueError:
                        pass

    async def lights(self, http: aiohttp.ClientSession) -> None:
        """The light output as sent, kept when it changed: each show output's DMX universe (base64 bytes) and its why,
        and the room's virtual universe with the Hue lamps' frames."""
        last: dict[str, Any] = {}
        outs = ("dmx-a", "hue", "screens")
        base = self.urls["show"] + "/api/v1/rig/frame?output="
        while not self.stop.is_set():
            t0 = time.monotonic()
            if self.heavy_ok:
                for out in outs:
                    try:
                        async with http.get(base + out, timeout=aiohttp.ClientTimeout(total=2)) as r:
                            f = await r.json()
                    except Exception:                                  # noqa: BLE001  the show restarting
                        continue
                    u = f.get("universe") or {}
                    ch = u.get("channels")
                    rec = {"active": f.get("active"), "why": f.get("why"),
                           "dmx": base64.b64encode(bytes(int(c) & 255 for c in ch)).decode() if ch else None,
                           "port": u.get("port_address"),
                           "fx": {k: v.get("hex") for k, v in (f.get("fixtures") or {}).items()} if not ch else None}
                    if rec != last.get(out):
                        last[out] = rec
                        self.w("lights", {"out": out, "seq": f.get("seq"), **{k: v for k, v in rec.items()
                                                                               if v is not None}})
                await self._room_dmx(http, last)
            await self._sleep(max(0.0, 1.0 / LIGHTS_HZ - (time.monotonic() - t0)))

    async def _room_dmx(self, http: aiohttp.ClientSession, last: dict) -> None:
        """The room's virtual universe (the director's Art-Net to the screens' light masks and the Hue lamps, read by
        room_service) and what the Hue output actually sent the lamps (xy + brightness, after the lamps' dimmer)."""
        try:
            async with http.get(self.urls["room"] + "/api/v1/dmx", timeout=aiohttp.ClientTimeout(total=2)) as r:
                f = await r.json()
        except Exception:                                              # noqa: BLE001  the room restarting
            return
        hue = f.get("hue") or {}
        ch = f.get("channels")
        rec = {"active": (f.get("input") or {}).get("online"),
               "dmx": base64.b64encode(bytes(int(c) & 255 for c in ch)).decode() if ch else None,
               "hue": hue.get("state"), "hue_sent": hue.get("sent") if hue.get("state") == "streaming" else None}
        if rec != last.get("room"):
            last["room"] = rec
            self.w("lights", {"out": "room", **{k: v for k, v in rec.items() if v is not None}})

    async def polls(self, http: aiohttp.ClientSession) -> None:
        """Slow things, kept when they change: the situations (1 s), the karaoke player (1 s), the session's own view
        and the box (10 s), the stream clocks (60 s), the disk."""
        prev: dict[str, Any] = {}
        tick = 0
        while not self.stop.is_set():
            jobs = [("situations", self.urls["show"] + "/api/v1/situations", _quiet),
                    ("karaoke", self.urls["flask"] + "/api/karaoke/now", _karaoke_now)]
            if tick % 10 == 0:
                jobs.append(("session", self.urls["show"] + "/api/v1/session", _session_view))
            if tick % 60 == 0:
                jobs.append(("clocks", self.urls["show"] + "/api/v1/state", _clocks))
                self._disk()
            for name, url, pick in jobs:
                try:
                    async with http.get(url, timeout=aiohttp.ClientTimeout(total=5)) as r:
                        o = await r.json()
                except Exception:                                      # noqa: BLE001
                    continue
                o = pick(o) if pick else o
                if o != prev.get(name):
                    prev[name] = o
                    self.w(name, {"v": o})
            tick += 1
            self.write_manifest() if tick % 30 == 0 else None
            await self._sleep(1.0)

    async def tails(self) -> None:
        """The show's decision logs from the session's start (their own rotation followed)."""
        pos: dict[str, tuple[int, int]] = {}
        for name, p in TAILS.items():
            try:
                st = p.stat()
                pos[name] = (st.st_ino, st.st_size)
            except OSError:
                pos[name] = (0, 0)
        while not self.stop.is_set():
            for name, p in TAILS.items():
                ino, off = pos[name]
                try:
                    st = p.stat()
                except OSError:
                    continue
                if st.st_ino != ino:                       # rotated: the rest of the old one is now .1
                    old = p.with_name(p.name + ".1")
                    if ino and old.exists() and old.stat().st_ino == ino:
                        self._copy_lines(name, old, off)
                    ino, off = st.st_ino, 0
                if st.st_size < off:
                    off = 0
                if st.st_size > off:
                    off = self._copy_lines(name, p, off)
                pos[name] = (ino, off)
            await self._sleep(1.0)

    def _copy_lines(self, name: str, p: pathlib.Path, off: int) -> int:
        with p.open("rb") as f:
            f.seek(off)
            data = f.read()
        end = data.rfind(b"\n") + 1                        # a line still being written waits for the next round
        for line in data[:end].splitlines():
            try:
                o = json.loads(line)
            except ValueError:
                continue
            self.w(name, {"v": o})
        return off + end

    # -- helpers -------------------------------------------------------------------------------------------------------
    async def _ws(self, http: aiohttp.ClientSession, url: str, stream: str):
        """Yields a connected websocket, again after every drop (a gap line says how long it was away)."""
        lost: Optional[float] = None
        while not self.stop.is_set():
            try:
                async with http.ws_connect(url, heartbeat=20, max_msg_size=64 * 1024 ** 2) as ws:
                    if lost is not None:
                        self.w(stream, {"type": "journal.gap", "away_s": round(now() - lost, 1), "source": url})
                    lost = None
                    yield ws
            except (aiohttp.ClientError, asyncio.TimeoutError, OSError):
                pass
            if lost is None:
                lost = now()
            await self._sleep(2.0)

    async def _sleep(self, s: float) -> None:
        try:
            await asyncio.wait_for(self.stop.wait(), timeout=s)
        except asyncio.TimeoutError:
            pass

    def _copy_modes(self, rev: str) -> None:
        try:
            src = smconfig.path("room", "modes.json")
            dst = self.cdir / f"modes-{time.strftime('%H%M%S')}-{rev}.json"
            shutil.copyfile(src, dst)
            self.w("room", {"type": "journal.config", "revision": rev, "file": f"config/{dst.name}"})
        except Exception as e:                                         # noqa: BLE001
            self.w("room", {"type": "journal.config", "revision": rev, "error": str(e)})

    def _disk(self) -> None:
        try:
            free = shutil.disk_usage(self.out).free
        except OSError:
            return
        ok = free >= MIN_FREE
        if ok != self.heavy_ok:
            self.heavy_ok = ok
            self.w("session", {"type": "journal.disk", "free_gb": round(free / 1024 ** 3, 1),
                               "heavy": "resumed" if ok else "paused (the bus and the lights)"})

    async def flusher(self) -> None:
        while not self.stop.is_set():
            await self._sleep(FLUSH_S)
            for s in list(self.streams.values()):
                if s.f is not None and now() - s.opened >= ROTATE_S:
                    s.close()                                          # a quiet stream still rotates
                s.flush()
            if _GZ:
                await asyncio.get_running_loop().run_in_executor(None, gzip_pending)

    async def run(self) -> None:
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, self.stop.set)
        for p in self.jdir.glob("*.*.jsonl"):           # left open by a journal that died: closed now
            _gzip_later(p)
        try:
            old = json.loads((self.jdir / "manifest.json").read_text())
            self.started, self.runs = float(old.get("started") or self.started), int(old.get("runs") or 0) + 1
            self.snap = old.get("config")
        except (OSError, ValueError, TypeError):
            self.snap = None
        if self.snap is None:                           # the config as it was at the session's start: once
            self.snap = await loop.run_in_executor(None, self.snapshot)
        self.w("session", {"type": "journal.start", "id": self.id, "pid": os.getpid()})
        self.write_manifest()
        async with aiohttp.ClientSession() as http:
            tasks = [asyncio.create_task(c) for c in (
                self.show_bus(http), self.room_events(http), self.stream_events(http), self.lights(http),
                self.polls(http), self.tails(), self.flusher())]
            await self.stop.wait()
            for t in tasks:
                t.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
        self.w("session", {"type": "journal.stop", "id": self.id})
        for s in self.streams.values():
            s.close()
        gzip_pending()
        self.write_manifest(final=True)


def _flatten_status(st: dict) -> dict:
    """The room's status as {key: value} for the parts worth following: the mode, the config revision, every
    subsystem member's believed value (Sonos now_playing included), the screens."""
    out: dict = {}
    m = st.get("mode") or {}
    for k in ("current", "target", "via", "default"):
        out[f"mode.{k}"] = m.get(k)
    out["config.revision"] = (st.get("config") or {}).get("revision")
    out["config.error"] = (st.get("config") or {}).get("error")
    if "screens" in st:
        out["screens"] = _quiet(st["screens"])
    for sub, v in (st.get("subsystems") or {}).items():
        if not isinstance(v, dict):
            continue
        b = v.get("believed")
        if isinstance(b, dict):
            for mem, val in b.items():
                out[f"{sub}.{mem}"] = val
        if v.get("available") is False:
            out[f"{sub}.available"] = False
    return out


def _steady(key: str, v: Any) -> Any:
    """A value as compared for a change. A playing track's position moves every poll: the track, its state and the
    position at those changes are kept (from which every moment's position follows), not each tick of it."""
    if key.endswith(".now_playing") and isinstance(v, dict):
        return {k: x for k, x in v.items() if k != "position"}
    return v


NOISY = {"kiosk_state", "heap_mb", "long_tasks", "age_s", "last_ok_age_s", "desired_expires_in_s", "since_age_s",
         "since_s", "held_s"}


def _quiet(o: Any) -> Any:
    """Without the readings that change every poll (a kiosk's heap, ages): they'd make every status a change."""
    if isinstance(o, dict):
        return {k: _quiet(v) for k, v in o.items() if k not in NOISY}
    if isinstance(o, list):
        return [_quiet(v) for v in o]
    return o


def _karaoke_now(o: Any) -> Any:
    """The player and its queue as they change (the player's pos_s at ``at`` is an anchor: it moves only on a play,
    seek or song; the reply's own ``now`` is dropped)."""
    if not isinstance(o, dict):
        return o
    return {k: v for k, v in o.items() if k != "now"}


def _session_view(o: Any) -> Any:
    if not isinstance(o, dict):
        return o
    box = o.get("box") or {}
    return {"recording": o.get("recording"), "id": o.get("id"), "synced": o.get("synced"),
            "box": {k: box.get(k) for k in ("id", "notes", "rec_audio", "err")}}


def _clocks(o: Any) -> Any:
    """Each input stream's clock (skew, the remote time map, offsets): to line the box's audio up later."""
    if not isinstance(o, dict):
        return o
    return {"t_mono_s": time.monotonic(), "streams": {k: (v or {}).get("clock") for k, v in
                                                     (o.get("streams") or {}).items()}}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--id", required=True)
    ap.add_argument("--dir", required=True, type=pathlib.Path)
    a = ap.parse_args(argv)
    j = Journal(a.id, a.dir)
    readme = REPO / "docs" / "SESSION_RECORDING.md"
    if readme.exists():
        shutil.copyfile(readme, a.dir / "README.md")
    (j.jdir / "journal.pid").write_text(str(os.getpid()))
    try:
        asyncio.run(j.run())
    finally:
        (j.jdir / "journal.pid").unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    import smconfig.devices
    smconfig.devices.real("show_service")          # started by the live service (smconfig/devices.py)
    sys.exit(main())
