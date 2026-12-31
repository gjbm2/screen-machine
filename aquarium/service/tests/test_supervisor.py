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

    def change(self): self.calls.append("change")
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


# -- another scene inside the running engine (rule 9)

def changing(**kw):
    r = Rig(**{"change_s": 45, **kw}).live()
    r.wait(20, video=True)
    r.sup.change("changing to the big tank", quick=True)
    assert r.sup.state == S.CHANGING and r.proc.calls == ["spawn", "change"]
    return r


def test_quick_change_keeps_the_engine():
    r = changing()
    assert r.sup.news() == {"state": "starting", "why": "changing the scene", "eta_s": 5}
    r.sup.video()                                   # the old scene's last frames are not the new one's picture
    assert r.sup.state == S.CHANGING
    r.wait(1)
    r.sup.link_lost()
    r.wait(12)                                      # longer than LINK_GAP_S: here the link is meant to go
    assert r.sup.state == S.CHANGING and not r.sup.loaded
    r.sup.engine_loaded()
    r.wait(1)
    r.sup.video()
    assert r.sup.state == S.LIVE and r.proc.calls == ["spawn", "change"] and r.sup.starts == 1 and r.sup.failures == 0
    assert 13.9 < r.sup.swap_s < 14.1 and r.sup.changes == 1 and not r.sup.quick_off
    assert r.sup.status()["quick_changes"] == 1 and r.sup.status()["last_change_s"] == 14.0
    r.wait(S.FIRST_GAP_S - 1)                       # the new scene's materials are drawn for the first time, as after a start
    assert r.sup.state == S.LIVE
    r.wait(2)
    assert r.sup.state == S.FAILED


def test_quick_change_and_again():
    r = changing()
    for n in (1, 2, 3):
        r.sup.link_lost()
        r.wait(2)
        r.sup.engine_loaded()
        r.sup.video()
        assert r.sup.state == S.LIVE and r.sup.changes == n
        r.wait(S.STEADY_S + 1, video=True)
        r.sup.change("and back", quick=True)
        assert r.sup.state == S.CHANGING
    assert r.proc.calls == ["spawn", "change", "change", "change", "change"]
    assert r.sup.news()["eta_s"] == 2               # the next one's estimate is what the last one took


def test_quick_change_from_idle_and_nobody_waiting_for_it():
    r = Rig(change_s=45).live()
    r.sup.set_viewers(0)
    r.sup.change("changing", quick=True)
    r.sup.set_viewers(1)
    assert r.sup.state == S.CHANGING
    r.sup.set_viewers(0)                            # the one who asked has gone again
    r.sup.link_lost()
    r.wait(3)
    assert r.sup.state == S.CHANGING
    r.sup.engine_loaded()
    assert r.sup.state == S.IDLE and r.proc.calls == ["spawn", "change"]
    r.sup.set_viewers(1)
    assert r.sup.state == S.LIVE


@pytest.mark.parametrize("how", ["not asked", "no change_s", "still loading", "link lost"])
def test_the_long_way_when_the_quick_one_cannot_be(how):
    r = Rig(change_s=0 if how == "no change_s" else 45)
    if how == "still loading":
        r.sup.set_viewers(1)
        r.wait(5)
    else:
        r.live()
    if how == "link lost":
        r.sup.link_lost()
    r.sup.change("changing", quick=how != "not asked")
    assert r.sup.state == S.STOPPING and "change" not in r.proc.calls
    assert r.proc.calls[-1] == ("terminate" if how == "still loading" else "quit")
    assert r.sup.status()["quick_off"] == ("not asked for" if how == "no change_s" else None)


def test_engine_says_no_to_the_change():
    r = changing()
    r.wait(0.25)
    r.sup.change_failed("no such op 'map'")
    assert r.sup.state == S.STOPPING and r.proc.calls == ["spawn", "change", "quit"] and r.sup.why == "changing to the big tank"
    assert r.sup.news()["state"] == "starting"
    r.exit()
    assert r.sup.state == S.STARTING and r.sup.failures == 0 and not r.sup.quick_off    # a refusal is not a fault
    r.sup.change_failed("late")                     # only a change in progress can fail
    assert r.sup.state == S.STARTING


def test_no_picture_after_a_change_is_a_stop_and_start():
    r = changing()
    r.sup.link_lost()
    r.wait(44)
    assert r.sup.state == S.CHANGING
    r.wait(2)
    assert r.sup.state == S.STOPPING and r.proc.calls == ["spawn", "change", "terminate"]     # no link to ask over
    r.exit("terminated")
    assert r.sup.state == S.STARTING and r.sup.failures == 0 and r.sup.starts == 2
    assert not r.sup.quick_off and "no picture 45 s" in r.sup.status()["quick_fault"]      # once may be a cold card
    r.sup.engine_loaded()
    r.sup.video()
    r.sup.change("changing back", quick=True)
    assert r.sup.state == S.CHANGING
    r.sup.link_lost()
    r.wait(46)
    r.exit("terminated")
    assert "no picture 45 s after a change of scene, 2 times running" == r.sup.quick_off == r.sup.status()["quick_off"]
    r.sup.engine_loaded()
    r.sup.video()
    r.sup.change("and again", quick=True)           # twice running: not tried a third time
    assert r.sup.state == S.STOPPING and r.proc.calls[-1] == "quit"


def test_a_change_that_works_forgives_the_one_that_did_not():
    r = changing()
    r.sup.link_lost()
    r.exit("exit 3")
    for _ in range(2):
        r.sup.engine_loaded()
        r.sup.video()
        assert r.sup.state == S.LIVE
        r.sup.change("changing", quick=True)
        r.sup.link_lost()
    assert r.sup.quick_fails == 0 and r.sup.changes == 1 and r.sup.state == S.CHANGING
    r.exit("exit 3")
    assert r.sup.quick_fails == 1 and not r.sup.quick_off


def test_engine_that_never_let_go_is_asked_to_quit():
    r = changing()
    r.wait(46, video=True)                          # it said yes and went on showing the old scene
    assert r.sup.state == S.STOPPING and r.proc.calls == ["spawn", "change", "quit"]


def test_link_back_but_no_picture_runs_out_too():
    r = changing()
    r.sup.link_lost()
    r.wait(3)
    r.sup.engine_loaded()
    r.wait(43)
    assert r.sup.state == S.STOPPING and r.proc.calls[-1] == "quit" and r.sup.quick_fails == 1


def test_engine_dies_while_changing():
    r = changing()
    r.sup.link_lost()
    r.wait(2)
    r.exit("exit 3")
    assert r.sup.state == S.STARTING and r.sup.failures == 0 and r.sup.retry_at == 0      # at once, with the new scene
    assert r.proc.calls == ["spawn", "change", "spawn"] and "exit 3" in r.sup.quick_fault and not r.sup.quick_off
    r.sup.engine_loaded()
    r.sup.video()
    assert r.sup.state == S.LIVE


@pytest.mark.parametrize("end", ["stop", "close", "change"])
def test_stopped_while_changing(end):
    r = changing()
    r.sup.link_lost()
    {"stop": r.sup.stop, "close": r.sup.close, "change": lambda: r.sup.change("yet another", quick=True)}[end]()
    assert r.sup.state == S.STOPPING and r.proc.calls == ["spawn", "change", "terminate"]
    r.exit()
    assert r.sup.state == (S.STARTING if end == "change" else S.OFF)


@pytest.mark.parametrize("seed", range(60))
def test_random_events(seed):
    rnd = random.Random(seed)
    r = Rig(idle_s=rnd.choice([5, 60]), start_s=30, change_s=rnd.choice([0, 10, 45]))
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
        elif e < 0.22:
            sup.change("another scene", quick=rnd.random() < 0.8)
        elif e < 0.225:
            sup.change_failed("no")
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
        assert sup.state != S.CHANGING or proc.alive and sup.change_s > 0 and not sup.quick_off
        assert "change" not in new or sup.state == S.CHANGING or "quit" in new or "terminate" in new or "spawn" in new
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


def test_a_slot_with_its_own_program_is_drawn_by_it(monkeypatch, tmp_path):
    from aquarium.service import config
    slot = tmp_path / "unreal" / "Live_a"
    (slot / config.PROGRAM).parent.mkdir(parents=True)
    level = slot / "Content" / (config.EXHIBITS[config.DEFAULT].map.removeprefix("/Game/") + ".umap")
    level.parent.mkdir(parents=True)
    level.touch()
    monkeypatch.setattr(config, "_paths", lambda: (tmp_path / "UnrealEditor-Cmd.exe", slot))
    monkeypatch.setattr(config, "_win", str)
    opts = config.parse(["--port", "1", "--link-port", "2", "--link-host", "h", "--cvar", "r.X=1"])
    assert "Unreal is not there" in config.missing(opts), "no program: it takes the editor"
    (slot / config.PROGRAM).touch()
    argv, _ = config.command(opts, "run", adapter=1)
    assert config.missing(opts) is None and argv[0].endswith("Aquarium.exe") and argv[1] == config.EXHIBITS[config.DEFAULT].map
    assert {"-SMRun=run", "-SMLink=h:2", "-graphicsadapter=1", "-dpcvars=r.X=1"} <= set(argv) and "-game" not in argv
    opts.editor = True
    argv, _ = config.command(opts, "run")
    assert argv[0].endswith("UnrealEditor-Cmd.exe") and argv[2] == config.EXHIBITS[config.DEFAULT].map and "-game" in argv
