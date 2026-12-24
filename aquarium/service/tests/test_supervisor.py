import random

import pytest

from aquarium.service import supervisor as S


class Proc:
    def __init__(self):
        self.alive, self.calls = False, []

    def spawn(self):
        assert not self.alive, "a second engine"
        self.alive = True
        self.calls.append("spawn")

    def quit(self): self.calls.append("quit")
    def terminate(self): self.calls.append("terminate")
    def kill(self): self.calls.append("kill")


class Rig:
    def __init__(self, **kw):
        self.now, self.lacking, self.proc = 100.0, None, Proc()
        self.sup = S.Supervisor(self.proc, lambda: self.lacking, **{"idle_s": 600, "start_s": 300, **kw}, clock=lambda: self.now)

    def wait(self, s, video=False):
        end = self.now + s
        while self.now < end:
            self.now += 0.25
            if video:
                self.sup.video()
            self.sup.tick()

    def exit(self, how="exit 0"):
        self.proc.alive = False
        self.sup.exited(how)

    def live(self):
        self.sup.set_viewers(1)
        self.wait(30)
        self.sup.engine_loaded()
        self.sup.video()
        assert self.sup.state == S.LIVE
        return self


def test_viewer_starts_it_and_idle_time_stops_it():
    r = Rig()
    r.sup.tick()
    assert r.sup.state == S.OFF and not r.proc.calls
    r.live()
    assert 29 < r.sup.load_s < 31 and r.sup.news() is None
    r.sup.set_viewers(0)
    assert r.sup.state == S.IDLE
    r.wait(599)
    r.sup.set_viewers(1)
    assert r.sup.state == S.LIVE and r.proc.calls == ["spawn"]
    r.sup.set_viewers(0)
    r.wait(601)
    assert r.sup.state == S.STOPPING and r.proc.calls == ["spawn", "quit"]
    r.exit()
    assert r.sup.state == S.OFF and not r.proc.alive


def test_stop_steps_end_inside_ctls_patience():
    r = Rig().live()
    r.sup.close()
    t = r.now
    while "kill" not in r.proc.calls:
        r.wait(0.25)
    assert r.proc.calls == ["spawn", "quit", "terminate", "kill"] and r.now - t < 9
    r.exit("killed")
    r.sup.set_viewers(3)
    r.wait(100)
    assert r.sup.state == S.OFF and r.proc.calls.count("spawn") == 1


def test_a_loading_engine_is_terminated_not_asked():
    r = Rig()
    r.sup.set_viewers(1)
    r.sup.stop()
    assert r.proc.calls == ["spawn", "terminate"]


def test_viewer_leaving_does_not_waste_a_start():
    r = Rig()
    r.sup.set_viewers(1)
    r.wait(10)
    r.sup.set_viewers(0)
    r.wait(10)
    assert r.sup.state == S.STARTING
    r.sup.engine_loaded()
    assert r.sup.state == S.IDLE


def test_warm_start_goes_idle_and_is_used_up():
    r = Rig(idle_s=60)
    r.sup.start()
    r.wait(20)
    r.sup.engine_loaded()
    assert r.sup.state == S.IDLE
    r.wait(61)
    r.exit()
    r.wait(100)
    assert r.sup.state == S.OFF and r.proc.calls.count("spawn") == 1


def test_viewer_while_stopping_gets_a_new_engine():
    r = Rig().live()
    r.sup.set_viewers(0)
    r.wait(601)
    r.sup.set_viewers(1)
    assert r.sup.state == S.STOPPING and r.sup.news()["state"] == "starting"
    r.exit()
    assert r.sup.state == S.STARTING


def test_stop_by_hand_holds_until_a_new_viewer():
    r = Rig().live()
    r.sup.stop()
    r.exit()
    r.wait(1000)
    assert r.sup.state == S.OFF and r.sup.news() == {"state": "off", "why": "stopped by hand"}
    r.sup.set_viewers(2)
    assert r.sup.state == S.STARTING


def test_crashes_back_off_and_a_good_run_clears_them():
    r = Rig()
    r.sup.set_viewers(1)
    waits = []
    for _ in range(5):
        assert r.sup.state == S.STARTING
        r.exit("exit 3")
        t = r.now
        while r.sup.state != S.STARTING:
            r.wait(0.25)
        waits.append(round(r.now - t))
    assert waits == [1, 10, 30, 60, 60]
    r.sup.engine_loaded()
    r.sup.video()
    r.wait(61, video=True)
    r.exit("exit 3")
    r.wait(1.25)
    assert r.sup.state == S.STARTING


def test_coming_and_going_does_not_shorten_the_wait():
    r = Rig()
    r.sup.set_viewers(1)
    r.exit(); r.wait(1); r.exit()                   # two failures: 10 s
    for _ in range(10):
        r.sup.set_viewers(0); r.sup.set_viewers(1)
    assert not r.proc.alive and r.sup.state == S.FAILED


@pytest.mark.parametrize("break_it, after", [(lambda r: None, S.VIDEO_GAP_S), (lambda r: r.sup.link_lost(), S.LINK_GAP_S)])
def test_a_hung_engine_is_killed(break_it, after):
    r = Rig().live()
    r.wait(S.STEADY_S + 1, video=True)
    break_it(r)
    r.wait(after - 0.5, video=False)
    assert r.sup.state == S.LIVE
    r.wait(1)
    assert r.sup.state == S.FAILED and r.proc.calls[-1] == "kill"
    r.wait(20)
    assert r.proc.calls.count("spawn") == 1         # still alive: no second one, and killed again
    assert r.proc.calls.count("kill") >= 3
    r.exit("killed")
    assert r.sup.state == S.STARTING


def test_a_new_engine_gets_time_to_build_its_materials():
    r = Rig().live()
    r.wait(5, video=True)
    r.wait(S.FIRST_GAP_S - 1)
    assert r.sup.state == S.LIVE                    # a pause no longer than a card takes for a material it has never drawn
    r.wait(2)
    assert r.sup.state == S.FAILED                  # but not for ever
    r.exit("killed")
    r.wait(30)
    r.sup.engine_loaded()
    r.wait(S.STEADY_S + 1, video=True)
    r.sup.set_viewers(0), r.sup.set_viewers(1)      # one that has shown its picture stays on the short rule
    r.wait(S.VIDEO_GAP_S + 0.5)
    assert r.sup.state == S.FAILED


def test_a_link_that_comes_back_is_forgiven():
    r = Rig().live()
    r.sup.link_lost()
    r.wait(5, video=True)
    r.sup.engine_loaded()
    r.wait(30, video=True)
    assert r.sup.state == S.LIVE


def test_something_missing_is_said_and_looked_for_again():
    r = Rig()
    r.lacking = "the built plug-in is not there"
    r.sup.set_viewers(1)
    assert r.sup.news() == {"state": "off", "why": "the built plug-in is not there"} and not r.proc.calls
    r.wait(20)
    r.lacking = None
    r.wait(5.5)
    assert r.sup.state == S.STARTING and r.sup.failures == 0


@pytest.mark.parametrize("seed", range(60))
def test_random_events(seed):
    rnd = random.Random(seed)
    r = Rig(idle_s=rnd.choice([5, 60]), start_s=30)
    sup, proc = r.sup, r.proc
    asked_dead_at = None                            # quit, terminate or kill was asked: the process obliges some time later
    for _ in range(4000):
        n = len(proc.calls)
        dt = rnd.choice([0.0, 0.25, 0.25, 1.0])
        r.now += dt
        e = rnd.random()
        if e < 0.03:
            sup.set_viewers(rnd.choice([0, 0, 1, 2]))
        elif e < 0.035:
            sup.start()
        elif e < 0.04:
            sup.stop()
        elif e < 0.05:
            r.lacking = None if r.lacking else "x"
        elif proc.alive and e < 0.055:
            r.exit("crash")
        elif proc.alive and e < 0.2:
            sup.engine_loaded()
        elif proc.alive and e < 0.21:
            sup.link_lost()
        elif proc.alive and sup.loaded and sup.viewers and e < 0.9:
            sup.video()
        sup.tick()
        new = proc.calls[n:]
        if any(c in ("quit", "terminate", "kill") for c in new) and asked_dead_at is None:
            asked_dead_at = r.now + rnd.choice([0, 1, 7, 20])
        if "spawn" in new:
            asked_dead_at = None
            assert sup.wanted and r.lacking is None and r.now >= sup.retry_at
        if asked_dead_at is not None and r.now >= asked_dead_at:
            asked_dead_at = None
            if proc.alive:
                r.exit("asked")
        assert sup.state != S.LIVE or proc.alive and sup.viewers
        assert sup.state != S.IDLE or proc.alive and not sup.viewers
        assert sup.state != S.STARTING or proc.alive
        assert (sup.news() is None) == (sup.state == S.LIVE)

    def settle(steps):
        for _ in range(steps):
            r.now += 0.25
            if proc.alive and proc.calls[-1] in ("quit", "terminate", "kill"):
                r.exit("asked")
            elif proc.alive:
                sup.engine_loaded()
                if sup.viewers:
                    sup.video()
            sup.tick()
    r.lacking = None
    sup.set_viewers(0)
    sup.set_viewers(1)
    settle(400)
    assert sup.state == S.LIVE                      # someone watching a working engine always ends up with a picture
    sup.set_viewers(0)
    settle(400)
    assert sup.state == S.OFF and not proc.alive    # and nobody watching, with nothing running
    sup.set_viewers(1)
    settle(20)
    sup.close()
    settle(100)
    assert not proc.alive and proc.calls[-1] != "spawn"
