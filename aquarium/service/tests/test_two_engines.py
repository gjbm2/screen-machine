"""One world, an engine on each graphics card, and each screen drawn on its own (aquarium/service/engine.py).

The stand-in engine (aquarium/tools/fake_engine.py) calls over real links, twice; only the world and the processes are stand-ins too."""
import asyncio
import contextlib
import json
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from aquarium.service import __main__ as M
from aquarium.service import config, engine as E, protocol as P, supervisor as S
from aquarium.service.tests.test_service import World
from aquarium.tools import fake_engine as F

A, B = "devtest-l", "devtest-r"             # on card 0, on card 1


class Fake(F.FakeEngine):
    """Remembers what it was asked."""

    def __init__(self, *a):
        super().__init__(*a)
        self.asked = []

    def op(self, req):
        self.asked.append(req)
        return super().op(req)

    def of(self, op, key="screen"):
        return [r.get(key) for r in self.asked if r["op"] == op]


class House:
    def __init__(self, svc):
        self.svc, self.fakes, self.dead = svc, {e: [] for e in svc.engines}, set()
        self.port = svc.door.server.sockets[0].getsockname()[1]
        for e in svc.engines:
            e.proc = e.sup.proc = Proc(self, e)

    def fake(self, n):
        return self.fakes[self.svc.engines[n]][-1]

    def join(self, screen, exhibit="reef", asked=1.0, hdr=False):
        view, viewer = self.svc.hub.join(screen, exhibit, asked)
        viewer.hdr = hdr
        self.svc._choose()
        self.svc.follow()
        return viewer

    def leave(self, screen, viewer):
        self.svc.hub.leave(self.svc.hub.view(screen), viewer)
        self.svc.follow()


class Proc:
    pid, log_file = None, "x"

    def __init__(self, house, engine):
        self.house, self.engine, self.alive, self.task = house, engine, False, None

    def spawn(self):
        assert not self.alive, "two on one card"
        *_, run = self.engine._command()
        self.alive = True
        fake = Fake(SimpleNamespace(link=f"127.0.0.1:{self.house.port}", run=run, load_s=0.0, cap_fps=0.0, jitter_ms=0.0, stall_after=0.0,
                                    map=self.house.svc.exhibit.map, map_s=0.1, no_map=False, map_lost=False, map_fails=False))
        self.house.fakes[self.engine].append(fake)
        self.task = asyncio.create_task(asyncio.sleep(0.01) if self.engine in self.house.dead else fake.run())
        self.task.add_done_callback(self.ended)

    def ended(self, _):
        self.alive = False
        self.engine._exited("ended")

    def change(self): self.engine._swap()
    def quit(self): self.engine._quit()
    def terminate(self): self.task.cancel()
    kill = terminate


async def until(what, s=20.0):
    end = asyncio.get_running_loop().time() + s
    while not what():
        assert asyncio.get_running_loop().time() < end, "it never came"
        await asyncio.sleep(0.01)


def run(monkeypatch, scenario, *flags):
    monkeypatch.setattr(F, "pick_loop", lambda w, h: Path("loop_64x36.smaq"))
    monkeypatch.setattr(F, "read_loop", lambda path: [(i % 10 == 0, bytes([i]) * 16) for i in range(60)])
    monkeypatch.setattr(M, "WorldRunner", World)
    monkeypatch.setattr(M, "CHANGE_AFTER_S", 0.1)
    monkeypatch.setattr(M, "TICK_S", 0.02)
    monkeypatch.setattr(E, "SETTLE_S", 0.05)
    monkeypatch.setattr(S, "RETRY_S", (0.05,))
    monkeypatch.setattr(config, "cards", lambda: {A: 0, B: 1})
    monkeypatch.setattr(E, "CARDS_S", 0.02)
    monkeypatch.setattr(E, "ROOM_S", 0.2)
    monkeypatch.setattr(E, "AGAIN_S", 0.6)
    monkeypatch.setattr(M, "CARDS_S", 0.02)
    free = {0: 400, 1: 7000}                    # the first card is as full as it is in the house: it is never asked

    async def reading():
        return dict(free)
    monkeypatch.setattr(E, "free_memory", reading)

    async def go():
        World.made = []
        svc = M.Service(config.parse(["--port", "1", "--link-port", "1", "--engine", "fake", "--size", "3840x2160", "--size-shared", "2560x1440",
                                      *(flags or ("--adapter", "0", "--adapter", "1"))]))
        svc.door.stranger_at = -1e9
        await svc.door.start("127.0.0.1", 0)
        house, stop = House(svc), asyncio.Event()
        house.free = free
        svc.free = dict(free)                   # as main() reads it before the first viewer

        async def world():                      # sixty steps a second, of no animals
            t0 = time.monotonic()
            while True:
                if w := svc.world:
                    svc._state(w, P.pack_state([], (0.0,) * len(P.SURGE.unpack(bytes(P.SURGE.size))), seq=0, time=time.monotonic() - t0, epoch=w.epoch))
                await asyncio.sleep(1 / 60)
        tasks = [asyncio.create_task(svc.run(stop)), asyncio.create_task(world())]
        try:
            await scenario(house, svc)
        finally:
            stop.set()
            await asyncio.wait_for(tasks[0], 15)
            tasks[1].cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await tasks[1]
        assert not any(e.proc.alive for e in svc.engines)
    asyncio.run(go())


def says(viewer):
    return [json.loads(x) for x in viewer.queue if isinstance(x, str)]


def drain(*viewers):
    for v in viewers:
        v.queue.clear()
        v.frames = 0


def got(viewer):
    """Pictures since the last look."""
    n = viewer.frames
    drain(viewer)
    return n


def test_each_card_draws_its_own_screen_of_one_world(monkeypatch):
    async def go(h, svc):
        a, b = h.join(A), h.join(B)
        await until(lambda: a.frames and b.frames)
        one, two = h.fake(0), h.fake(1)
        assert one.of("view_open") == [A] and two.of("view_open") == [B]
        assert one.of("view_open", "w") == two.of("view_open", "w") == [3840]           # a card with one window draws it whole
        assert len(World.made) == 1
        await until(lambda: one.states > 20 and two.states > 20)
        assert one.roster_epoch == two.roster_epoch == svc.world.epoch and abs(one.world_at[0] - two.world_at[0]) < 0.2
        told = lambda e, op, key: {r[key]: r["value"] for r in e.asked if r["op"] == op}
        assert told(one, "cvar", "name") == told(two, "cvar", "name") and told(one, "set", "path") == told(two, "set", "path")
        svc.set_path("fog.g", 0.5, 0.0)
        svc._params({"op": "params", "breeze": 1.0})
        await until(lambda: all(told(e, "set", "path").get("fog.g") == 0.5 and float(told(e, "cvar", "name")["sm.Sea.Wind"]) > 7.5 for e in (one, two)))
        await asyncio.sleep(0.1)
        assert told(one, "cvar", "name") == told(two, "cvar", "name")
        st = json.loads(json.dumps(svc.status()))
        assert [e["screens"] for e in st["engines"]] == [[A], [B]] and st["engine"]["state"] == "live" and st["views"][B]["open"]
    run(monkeypatch, go)


def test_a_screen_alone_starts_only_its_own_card(monkeypatch):
    async def go(h, svc):
        b = h.join(B)
        await until(lambda: b.frames)
        assert [e.sup.state for e in svc.engines] == [S.OFF, S.LIVE] and svc.lead is svc.engines[1]
        a = h.join(A)                               # the other joins: the first one's picture goes on as it was
        live = b.live
        await until(lambda: a.frames)
        assert b.live is live and h.fake(1).of("view_open") == [B] and h.fake(1).of("view_close") == []
        h.leave(B, b)
        await until(lambda: svc.engines[1].sup.state == S.IDLE and h.fake(1).of("view_close", "view"))
        assert svc.engines[0].sup.state == S.LIVE
    run(monkeypatch, go)


def test_one_engine_that_dies_leaves_the_other_screens_picture_alone(monkeypatch):
    async def go(h, svc):
        a, b = h.join(A), h.join(B)
        await until(lambda: a.frames and b.frames)
        drain(a, b)
        live, first, before, missed, said, n = a.live, h.fake(1), a.dropped, svc.hub.view(A).missed, [], 0

        def back():                                 # somebody reads the first screen all the while, as its page does
            nonlocal n
            said.extend(says(a))
            n += got(a)
            return h.fake(1) is not first and got(b)
        svc.engines[1].proc.terminate()
        await until(back)
        assert n > 5 and a.live is live and a.dropped == before and svc.hub.view(A).missed == missed and not said
        assert len(h.fakes[svc.engines[0]]) == 1 and len(World.made) == 1
        assert h.fake(1).of("view_open") == [B]
    run(monkeypatch, go)


def test_a_scene_in_4k_goes_back_to_the_smaller_size_on_the_card_that_cannot(monkeypatch):
    async def go(h, svc):
        a, b = h.join(A, "jellies"), h.join(B, "jellies")
        await until(lambda: a.frames and b.frames)
        assert h.fake(0).of("view_open", "w") == h.fake(1).of("view_open", "w") == [3840]        # its record's own size
        late = svc.engines[1]
        late.fit.big[late._large()] = time.time()                                                # as Fit.look does it
        await until(lambda: h.fake(1).of("view_open", "w")[-1] == 2560)
        drain(a, b)
        await until(lambda: got(a) and got(b))
        assert h.fake(0).of("view_open", "w") == [3840]
    run(monkeypatch, go, "--size", "2560x1440", "--adapter", "0", "--adapter", "1")


def test_a_card_that_cannot_start_leaves_its_screen_to_the_other(monkeypatch):
    async def go(h, svc):
        h.dead.add(svc.engines[1])
        a, b = h.join(A), h.join(B)
        await until(lambda: svc.drawn.get(B) is svc.engines[0])
        assert len(h.fakes[svc.engines[1]]) == E.OUT_AFTER
        await until(lambda: h.fake(0).of("view_open", "w")[-2:] == [2560, 2560])        # both on one card: at the shared size
        drain(a, b)
        await until(lambda: got(a) and got(b))
        await until(lambda: svc.engines[1].sup.state == S.OFF)
        assert len(h.fakes[svc.engines[1]]) == E.OUT_AFTER                               # it is not tried on and on
        h.dead.clear()
        h.leave(A, a), h.leave(B, b)                                                     # everybody leaves: it may try again
        await until(lambda: svc.engines[1].sup.failures == 0)
        b = h.join(B)
        await until(lambda: svc.drawn[B] is svc.engines[1] and b.frames)
    run(monkeypatch, go)


def test_a_card_that_starts_very_slowly_gets_its_screen_when_it_is_ready(monkeypatch):
    async def go(h, svc):
        monkeypatch.setattr(E, "SLOW_S", 0.3)
        held = asyncio.Event()
        real = Fake.run

        async def slow(self):
            if self.args.run == svc.engines[1].link.run:
                await held.wait()
            await real(self)
        monkeypatch.setattr(Fake, "run", slow)
        a, b = h.join(A), h.join(B)
        await until(lambda: svc.drawn.get(B) is svc.engines[0] and b.frames)
        assert svc.engines[1].proc.alive                    # it goes on starting
        held.set()
        await until(lambda: svc.drawn[B] is svc.engines[1] and svc.engines[1].sup.state == S.LIVE)
        drain(a, b)
        await until(lambda: got(a) and got(b))
        assert h.fake(1).of("view_open") == [B] and len(h.fakes[svc.engines[1]]) == 1
    run(monkeypatch, go)


def test_both_change_scene_and_neither_is_started_again(monkeypatch):
    async def go(h, svc):
        a, b = h.join(A), h.join(B)
        await until(lambda: a.frames and b.frames)
        c, d = h.join(A, "jellies", 5.0), h.join(B, "jellies", 5.0)
        await until(lambda: svc.exhibit.name == "jellies" and c.frames and d.frames)
        level = config.EXHIBITS["jellies"].map
        assert [f.map for f in (h.fake(0), h.fake(1))] == [level, level] and [len(x) for x in h.fakes.values()] == [1, 1]
        assert [w.stopped for w in World.made] == [True, False] and svc.engines[0].sup.changes == svc.engines[1].sup.changes == 1
    run(monkeypatch, go)


@pytest.mark.parametrize("flags", [(), ("--adapter", "0")])
def test_one_card_draws_every_screen_as_before(monkeypatch, flags):
    async def go(h, svc):
        a, b = h.join(A), h.join(B)
        await until(lambda: a.frames and b.frames and h.fake(0).of("view_open", "w")[-2:] == [2560, 2560])
        assert len(svc.engines) == 1 and svc.engines[0].name == "" and svc.engines[0].adapter == (0 if flags else None)
    run(monkeypatch, go, *(flags or ("--fps", "60")))


def test_the_house_networks_room_is_shared_before_the_second_tv_comes(monkeypatch):
    async def go(h, svc):
        a = h.join(A, hdr=True)
        await until(lambda: a.frames)
        assert h.fake(0).of("view_open", "bitrate") == [40_000_000]
        b = h.join(B, hdr=True)
        await until(lambda: b.frames)
        assert h.fake(0).of("view_open", "bitrate") == h.fake(1).of("view_open", "bitrate") == [40_000_000]
    run(monkeypatch, go)


def test_each_engine_is_started_on_its_card_with_a_log_of_its_own(monkeypatch, tmp_path):
    (tmp_path / "unreal" / "Live_a").mkdir(parents=True)
    monkeypatch.setattr(config, "_paths", lambda: (Path("U.exe"), tmp_path / "unreal" / "Live_a"))
    monkeypatch.setattr(config, "_win", str)
    opts = config.parse(["--port", "1", "--link-port", "1", "--link-host", "127.0.0.1", "--adapter", "0", "--adapter", "1"])
    svc = M.Service(opts)
    lines = [" ".join(e._command()[0]) for e in svc.engines]
    assert "-graphicsadapter=0" in lines[0] and "aquarium.log" in lines[0] and "-graphicsadapter=1" in lines[1] and "aquarium_1.log" in lines[1]
    assert svc.engines[0].link.run != svc.engines[1].link.run
    with pytest.raises(SystemExit):
        config.parse(["--port", "1", "--link-port", "1", "--adapter", "0", "--adapter", "0"])


@pytest.mark.parametrize("left", [E.NEED_MB + E.KEEP_MB - 1, None])
def test_a_second_engine_never_starts_on_a_card_without_room(monkeypatch, left):
    """25 Dec 2026: it did, with 500 MiB left in the end, and the PC froze."""
    async def go(h, svc):
        h.free.pop(1)
        if left is not None:
            h.free[1] = left
        svc.free = dict(h.free)
        a, b = h.join(A), h.join(B)
        await until(lambda: a.frames and b.frames)
        assert svc.drawn[B] is svc.engines[0] and not h.fakes[svc.engines[1]] and svc.engines[1].sup.starts == 0
        if left is not None:
            assert "needs" in svc.status()["engines"][1]["crowded"]
            h.free[1] = 7000                        # there is room later, and people still watch: it starts out of sight, then takes its screen
            await until(lambda: h.fakes[svc.engines[1]])
            assert svc.drawn[B] is svc.engines[0] and svc.engines[1].crowded
            await until(lambda: svc.drawn[B] is svc.engines[1])
            drain(a, b)
            await until(lambda: got(a) and got(b))
            assert not svc.engines[1].crowded and svc.engines[1].sup.starts == 1 and svc.engines[0].sup.starts == 1
    run(monkeypatch, go)


def test_a_second_engine_leaves_its_card_before_that_is_full(monkeypatch):
    async def go(h, svc):
        a, b = h.join(A), h.join(B)
        await until(lambda: a.frames and b.frames and svc.drawn[B] is svc.engines[1])
        live = a.live
        h.free[1] = E.KEEP_MB - 1
        await until(lambda: svc.engines[1].sup.state == S.OFF and not svc.engines[1].proc.alive)
        h.free[1] = 7000                            # its own memory is free again, and that is no reason to come back at once
        drain(a, b)
        await until(lambda: got(a) and got(b))
        assert svc.drawn[B] is svc.engines[0] and len(h.fakes[svc.engines[1]]) == 1 and svc.engines[0].sup.state == S.LIVE and live["state"] == "live"
        await until(lambda: svc.drawn[B] is svc.engines[1])                             # but when there has been room for a while
        drain(b)
        await until(lambda: got(b))
    run(monkeypatch, go)


def test_an_idle_second_engine_leaves_a_full_card_too(monkeypatch):
    async def go(h, svc):
        a, b = h.join(A), h.join(B)
        await until(lambda: a.frames and b.frames)
        h.leave(B, b)
        await until(lambda: svc.engines[1].sup.state == S.IDLE)
        h.free[1] = 300
        await until(lambda: not svc.engines[1].proc.alive)
        assert svc.engines[0].sup.state == S.LIVE
    run(monkeypatch, go)


def test_a_driver_that_does_not_answer_is_no_room_and_never_held_for(monkeypatch, tmp_path):
    slow = tmp_path / "nvidia-smi"
    slow.write_text("#!/bin/sh\nexec sleep 30\n")
    slow.chmod(0o755)
    monkeypatch.setattr(E.shutil, "which", lambda name: str(slow))
    t0 = time.monotonic()
    assert asyncio.run(E.free_memory()) == {} and time.monotonic() - t0 < 6
    slow.write_text("#!/bin/sh\necho '0, 7600, 8188'; echo '1, 85, 8192'\n")
    assert asyncio.run(E.free_memory()) == {0: 588, 1: 8107}
