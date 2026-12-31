"""The world in a process of its own, 60 ticks a second (docs/AQUARIUM.md sections 2 and 3).

    world = WorldRunner(scene_dir, seed)
    world.on_state(send)        # send(message: bytes): one complete STATE message, header and all, on the runner's thread
    world.start()
    epoch, rows = world.roster()        # protocol.pack_roster(rows, epoch=epoch); send it before the first STATE
    world.event("shark")
    world.set_night(0.6)

Slots are numbered through the whole cast: a STATE group's ``first slot`` and a ROSTER row's ``slot`` are the same
numbers, and an animal's place in its species' pool is slot - first slot. The roster depends only on species.json,
the scene, the views and the seed. A child that dies is started again (its first message says every animal has teleported).

World time is seconds since start() on CLOCK_MONOTONIC_RAW: ``world.now()``. Tick n is at n / 60 and is sent then.
"""
from __future__ import annotations

import argparse
import gc
import json
import logging
import os
import struct
import subprocess
import sys
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from importlib import import_module
from pathlib import Path

import numpy as np

from aquarium.service.world import EVENTS

HZ = 60
FRAME = struct.Struct("<IB")            # length, kind: what the child writes on its stdout
STATE, REPORT = 0, 1
MAX_CATCH_UP = 4                        # ticks run back to back; further behind than BEHIND_S, time jumps instead
BEHIND_S = 0.5
REPO = Path(__file__).resolve().parents[3]
REEF = "aquarium.service.world.sim:World"
log = logging.getLogger("aquarium.world")


def load(name: str):
    """"module:Class" -> the class."""
    module, _, cls = name.partition(":")
    return getattr(import_module(module), cls)


def raw_clock() -> float:
    return time.clock_gettime(time.CLOCK_MONOTONIC_RAW)


class WorldRunner:
    def __init__(self, scene_dir: Path, seed: int, views: list[dict] | None = None, night: float = 0.0, *,
                 world: str = REEF, cast: str = "aquarium.service.world.cast:Cast",
                 events: tuple[str, ...] = EVENTS, epoch: int = 1, settings: dict | None = None):
        """scene_dir: where the reef builder's reef_sdf.npz and reef.json are (<workspace>/scene).
        views: the glass rectangles in use ({"eye", "ll", "lr", "ul"}, world metres); visitors come and go outside
        all of them. Without any, one plain window. night: 0 day .. 1 night, as set_night().
        world, cast: "module:Class" of the scene (config.Exhibit)."""
        from aquarium.service.world import saved, settled
        self.scene_dir, self.seed, self.views = Path(scene_dir), int(seed), views
        self.world, self.events = world, events
        self.cast = load(cast)(self.seed)
        # they are the reef's own; the other scenes are built in the same folder, beside its file
        # Finding out who there is takes seconds (each tree worm's place): beside the service, not before it. The child is longer about it.
        pool = ThreadPoolExecutor(1, "aquarium-settled")
        self._settled = (pool.submit(saved.small, self.scene_dir, self.seed, views) if world == REEF
                         else pool.submit(settled.nobody, self.seed))
        pool.shutdown(wait=False)
        self.night = night
        self.swell = 1.0                    # times the swell's own height, as set_swell()
        self.settings = dict(settings or {})    # the scene's own, by name, as setting()
        self.epoch = epoch                  # of its roster and of every message: the service gives each world it makes the next
        self.t0 = 0.0
        self._callbacks: list = []
        self._child: subprocess.Popen | None = None
        self._thread: threading.Thread | None = None
        self._stopping = threading.Event()
        self._lock = threading.Lock()
        self._report: dict = {}
        self._restarts, self._messages, self._last = 0, 0, 0.0

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stopping.clear()
        self.t0 = raw_clock()
        self._thread = threading.Thread(target=self._run, name="aquarium-world", daemon=True)
        self._thread.start()

    def now(self) -> float:
        return raw_clock() - self.t0

    @property
    def settled(self) -> list:
        return self._settled.result()

    def roster(self):
        from aquarium.service.world import settled
        return self.epoch, np.concatenate([self.cast.roster(), settled.rows(self.settled, self.cast.n)])

    def species(self) -> list[dict]:
        return self.cast.control_list() + [row for s in self.settled for row in s.control_list()]

    def on_state(self, callback) -> None:
        self._callbacks.append(callback)

    def event(self, name: str) -> None:
        """Ask for one now. A visitor already in the tank is not sent for twice; status() shows what is on."""
        if name not in self.events:
            raise ValueError(f"no event {name!r}: one of {', '.join(self.events)}")
        self._send({"event": name})

    def set_night(self, night: float) -> None:
        """How dark it is, 0 to 1. A child that is not up yet, or up again after a crash, starts with it."""
        self.night = night
        try:
            self._send({"night": night})
        except (RuntimeError, OSError):
            pass

    def set_swell(self, swell: float) -> None:
        """How much of the usual swell reaches the reef (service/breeze.py). A new child starts with it, like the night."""
        self.swell = swell
        try:
            self._send({"swell": swell})
        except (RuntimeError, OSError):
            pass

    def setting(self, name: str, value) -> None:
        """One of the scene's own settings (its preset's `settings`): the world's setting(name, value) gets it. A new child starts with them all."""
        self.settings[name] = value
        try:
            self._send({"setting": name, "value": value})
        except (RuntimeError, OSError):
            pass

    def status(self) -> dict:
        child = self._child
        return {"running": bool(child and child.poll() is None), "pid": child.pid if child else None,
                "animals": self.cast.n, "epoch": self.epoch, "restarts": self._restarts, "messages": self._messages,
                "age_s": round(self.now() - self._last, 3) if self._messages else None, **self._report}

    def stop(self) -> None:
        self._stopping.set()
        child = self._child
        if child:
            try:
                child.stdin.close()             # the child leaves when its stdin does
            except OSError:
                pass
            try:
                child.wait(2)
            except subprocess.TimeoutExpired:
                child.kill()
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(3)

    def _send(self, msg: dict) -> None:
        with self._lock:
            child = self._child
            if child is None or child.poll() is not None:
                raise RuntimeError("the world is not running")
            child.stdin.write(json.dumps(msg).encode() + b"\n")
            child.stdin.flush()

    def _run(self) -> None:
        while not self._stopping.is_set():
            env = {**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}
            with self._lock:                    # what is set meanwhile is in the line, or waits for the lock and is sent
                cmd = [sys.executable, "-m", "aquarium.service.world.runner", "--scene", str(self.scene_dir),
                       "--seed", str(self.seed), "--t0", repr(self.t0), "--views", json.dumps(self.views),
                       "--night", repr(self.night), "--swell", repr(self.swell), "--world", self.world,
                       "--epoch", str(self.epoch), "--settings", json.dumps(self.settings)]
                self._child = subprocess.Popen(cmd, cwd=REPO, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
            self._read(self._child.stdout)
            code = self._child.wait()
            if self._stopping.is_set():
                break
            self._restarts += 1
            log.error("the world stopped (exit %s); starting it again", code)
            self._stopping.wait(min(10.0, self._restarts))

    def _read(self, pipe) -> None:
        while True:
            head = pipe.read(FRAME.size)
            if len(head) < FRAME.size:
                return
            size, kind = FRAME.unpack(head)
            body = pipe.read(size)
            if len(body) < size:
                return
            if kind == REPORT:
                was, self._report = self._report, json.loads(body)
                here, there = getattr(self.cast, "stamp", None), self._report.get("numbers")
                if here and there and here != there and was.get("numbers") != there:       # base.Cast: both read a scene file, each its own
                    log.error("%s: the world runs on other numbers (%s) than the roster here (%s): start the service again", self.world, there, here)
                continue
            self._messages += 1
            self._last = self.now()
            for callback in self._callbacks:
                try:
                    callback(body)
                except Exception:
                    log.exception("a state callback failed")


def _percentile(sorted_ms: list[float], q: float) -> float:
    return round(sorted_ms[min(len(sorted_ms) - 1, int(q * len(sorted_ms)))], 2) if sorted_ms else 0.0


def child_main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", type=Path, required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--t0", type=float, required=True)
    ap.add_argument("--views", type=json.loads, default=None)
    ap.add_argument("--night", type=float, default=0.0)
    ap.add_argument("--world", default=REEF)
    ap.add_argument("--swell", type=float, default=1.0)
    ap.add_argument("--epoch", type=int, default=1)
    ap.add_argument("--settings", type=json.loads, default={})
    a = ap.parse_args()
    from aquarium.service.world import saved
    # whatever else prints must not land in the message stream
    out = os.fdopen(os.dup(1), "wb", buffering=0)
    os.dup2(2, 1)

    def send(kind: int, body: bytes) -> None:
        view = memoryview(FRAME.pack(len(body), kind) + body)
        while view:
            view = view[out.write(view):]

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    world = saved.world(a.world, load(a.world), a.scene, a.seed, a.views, a.night)
    if water := getattr(world, "water", None):              # a scene without the reef's sea has no swell
        water.swell = a.swell

    def setting(name: str, value) -> None:
        if take := getattr(world, "setting", None):         # a world without any ignores them all
            try:
                take(name, value)
            except (ValueError, TypeError) as e:
                log.warning("the world does not take %s = %.50r: %s", name, value, e)

    for name, value in a.settings.items():
        setting(name, value)
    asked: deque = deque()

    def listen() -> None:
        for line in sys.stdin.buffer:
            asked.append(json.loads(line))
        os._exit(0)                         # the service has gone

    threading.Thread(target=listen, daemon=True).start()
    gc.collect()
    gc.freeze()
    dt = 1.0 / HZ
    base = raw_clock() - a.t0               # world time of tick 0
    n, late, times = 0, 0, deque(maxlen=HZ * 60)
    try:
        while True:
            due = base + n * dt
            wait = due - (raw_clock() - a.t0)
            if wait > 0:
                time.sleep(wait)
            elif wait < -BEHIND_S:          # the machine slept: the animals carry on from where they were
                base -= wait
                late += 1
                continue
            elif wait < -MAX_CATCH_UP * dt:
                late += 1
            t = time.perf_counter()
            while asked:
                ask = asked.popleft()
                if "event" in ask:
                    world.event(ask["event"])
                elif "night" in ask:
                    world.set_night(ask["night"])
                elif "setting" in ask:
                    setting(ask["setting"], ask["value"])
                elif water := getattr(world, "water", None):
                    water.swell = ask["swell"]
            world.step()
            message = world.message(seq=n, time=due, epoch=a.epoch)
            times.append((time.perf_counter() - t) * 1000)
            send(STATE, message)
            n += 1
            if n % HZ == 0:
                ms = sorted(times)
                send(REPORT, json.dumps({"tick": n, "time": round(due, 2), "late": late, "p50_ms": _percentile(ms, 0.5),
                                         "p99_ms": _percentile(ms, 0.99), "max_ms": round(ms[-1], 2),
                                         **world.report()}).encode())
    except BrokenPipeError:
        pass


if __name__ == "__main__":
    import smconfig.devices
    smconfig.devices.real("aquarium")          # started by the live service (smconfig/devices.py)
    child_main()
