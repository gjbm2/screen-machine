"""The aquarium scene: which picture is due (Playout), what is on screen when (Fade), the feed's numbering and drop
rules, and the scene's set-up.

No GPU, no service and no engine; the last tests draw on a GPU and are opt-in (SM_GPU_TESTS=1 [SM_TEST_GPU=0]). """
from __future__ import annotations

import math
import random
import threading
import time
from types import SimpleNamespace

import numpy as np
import pytest

from aquarium.service import protocol
from stream_service.plugins._lib import aquarium_feed as af
from stream_service.plugins.sources import aquarium as aq

from .conftest import GPU


# -- Playout ---------------------------------------------------------------------------------------------------------

def play(numbers_at, seconds: float, render_fps: float = 60.0, ring: int = af.N_SLOTS - 2):
    """Run a Playout over a feed: ``numbers_at`` = [(arrival time, number)], a ring of the newest pictures. ->
    (playout, [(t, shown)])."""
    p, out, have, i = af.Playout(60.0), [], [], 0
    feed = sorted(numbers_at)
    for k in range(int(seconds * render_fps)):
        t = k / render_fps
        while i < len(feed) and feed[i][0] <= t:
            have = sorted(have + [feed[i][1]])[-ring:]
            i += 1
        out.append((t, p.tick(1.0 / render_fps, have)))
    return p, out


def feed_of(fps: float, seconds: float, jitter: float = 0.0, seed: int = 1, first: int = 0, start: float = 0.0):
    """Pictures drawn at ``fps`` and numbered on the 60 Hz grid, arriving up to ``jitter`` late, in order."""
    rng, out, last = random.Random(seed), [], 0.0
    for k in range(int(seconds * fps)):
        last = max(last, start + k / fps + 0.004 + rng.uniform(0.0, jitter))
        out.append((last, first + int(k * 60.0 / fps + 1e-6)))
    return out


def never_back(shown) -> bool:
    s = [n for _, n in shown if n is not None]
    return all(b >= a for a, b in zip(s, s[1:]))


def test_a_steady_feed_shows_every_picture_once_a_little_behind():
    p, out = play(feed_of(60, 5), 5)
    s = [n for _, n in out if n is not None]
    assert s == list(range(s[0], s[0] + len(s))) and len(s) > 285
    assert p.repeats == p.skips == p.jumps == 0 and p.depth in (af.DELAY, af.DELAY + 1)


@pytest.mark.parametrize("fps", [60, 59.9, 60.1, 45, 30])
def test_ten_ms_of_jitter_settles_to_even_motion(fps):
    p, out = play(feed_of(fps, 30, 0.010), 30)
    assert never_back(out) and p.jumps == 0
    late = [n for t, n in out if t > 5]
    held = sum(a == b for a, b in zip(late, late[1:])) / len(late)
    assert held < 1 - min(fps, 60) / 60 + 0.02                       # nothing held that the feed did not leave out
    assert max(b - a for a, b in zip(late, late[1:])) <= math.ceil(60 / fps) + 1
    assert (late[-1] - late[0]) / 60 == pytest.approx(25, abs=0.15)  # real time


def test_stalls_shorter_than_the_queue_are_never_seen():
    """75 ms stalls, about one a second."""
    def stalling(seconds):
        rng, out, free = random.Random(4), [], 0.0
        for t, n in feed_of(60, seconds):
            free = max(free, t) + (0.075 if rng.random() < 1 / 60 else 0.004)
            out.append((free, n))
        return out
    p, out = play(stalling(60), 60, ring=af.N_SLOTS - 3)
    late = [n for t, n in out if t > 2]
    assert never_back(out) and p.jumps == 0
    assert sum(a == b for a, b in zip(late, late[1:])) <= 6


def test_a_30_fps_session_takes_every_other_picture():
    p, out = play(feed_of(60, 5), 5, render_fps=30)
    s = [n for t, n in out if t > 1]
    assert {b - a for a, b in zip(s, s[1:])} == {2} and p.repeats == 0


def test_a_renderer_that_cannot_keep_up_skips_evenly():
    """Its own time runs slow (55 frames a second, each called 1/60): one picture skipped at a time, never a jump."""
    p, feed, have, shown = af.Playout(60.0), feed_of(60, 20, 0.005), [], []
    for k in range(55 * 20):
        have = [n for t, n in feed if t <= k / 55][-(af.N_SLOTS - 2):]
        shown.append(p.tick(1 / 60, have))
    s = [n for n in shown if n is not None]
    assert max(b - a for a, b in zip(s, s[1:])) == 2 and p.jumps == 0
    assert feed[-1][1] - s[-1] <= af.DEPTH_HIGH + 2


def test_a_gap_holds_the_picture_then_goes_on_from_now():
    feed = [(t, n) for t, n in feed_of(60, 6) if not 2.0 < t < 3.0]
    p, out = play(feed, 6)
    during = {n for t, n in out if 2.2 < t < 2.99}
    assert len(during) == 1 and never_back(out) and p.jumps == 1
    assert out[-1][1] >= 6 * 60 - af.DELAY - 4


def test_after_a_reset_only_newer_pictures_and_enough_of_them():
    p, out = play(feed_of(60, 2), 2)
    last = p.shown
    p.reset()
    assert p.tick(1 / 60, [last - 1, last]) is None
    new = [last + k for k in range(af.START_FRAMES + 1)]
    assert p.tick(1 / 60, new[:-1]) is None
    assert p.tick(1 / 60, new) == last + 1


def test_random_feeds_never_go_back_and_stay_near_the_newest():
    for seed in range(150):
        rng = random.Random(seed)
        feed, t, n = [], 0.0, 0
        while t < 12.0:                              # stretches of any rate, jitter, hitches and gaps
            fps, long = rng.choice([60, 59.9, 45, 30, 17]), rng.uniform(0.2, 2.5)
            part = feed_of(fps, long, rng.uniform(0, 0.02), seed, first=n, start=t)
            feed += part
            gap = rng.choice([0.0, 0.0, 0.1, 0.3, 2.0])
            t, n = t + long + gap, int((t + long + gap) * 60)
        p, out = play(feed, 12, render_fps=rng.choice([60, 30, 50]))
        assert never_back(out), seed
        for at, shown in out:
            waiting = [n for t, n in feed if t <= at and (shown is None or n > shown)]
            assert len(waiting) <= af.DEPTH_LOST + af.EXTRA_MAX + 1, (seed, at)


# -- Fade ------------------------------------------------------------------------------------------------------------

DT = 1 / 60


def run(f: aq.Fade, seconds: float, age, picture=True):
    taken = 0
    for k in range(round(seconds / DT)):
        taken += f.tick(DT, age(k * DT) if callable(age) else age, picture)
    return taken


def test_loading_to_live_to_held_and_back_to_loading():
    f = aq.Fade()
    run(f, 5, math.inf, False)
    assert (f.state, f.mix, f.light) == ("loading", 0.0, 1.0)
    run(f, 1, 0.01)
    assert f.state == "live" and f.mix == pytest.approx(0.5, abs=0.02)
    run(f, 1.1, 0.01)
    assert f.mix == 1.0
    assert run(f, 2.7, lambda t: t) == 0 and (f.state, f.mix) == ("holding", 1.0)
    assert run(f, 0.8, lambda t: 2.7 + t) == 0 and f.state == "lost" and 0.5 < f.mix < 1.0       # sinking, not cut
    run(f, 1.5, 9.0)
    assert (f.state, f.mix) == ("loading", 0.0)
    run(f, 2.1, 0.01)
    assert (f.state, f.mix) == ("live", 1.0)


def test_it_fades_up_only_when_the_pictures_are_really_going():
    f = aq.Fade()
    for _ in range(round((aq.UNEVEN_S - 0.1) / DT)):
        f.tick(DT, 0.01, True, steady=False)
    assert (f.state, f.mix) == ("loading", 0.0)                       # the first pictures, stuttering
    f.tick(DT, 0.01, True, steady=True)
    assert f.state == "live"
    f = aq.Fade()                                                    # never even, on a busy PC: shown all the same, later
    for _ in range(round((aq.UNEVEN_S + 0.1) / DT)):
        f.tick(DT, 0.01, True, steady=False)
    assert f.state == "live"


def test_behind_a_cover_it_neither_fades_in_nor_waits_long_for_even_pictures():
    f = aq.Fade()
    f.tick(DT, 0.01, True, steady=True, covered=True)
    assert (f.state, f.mix) == ("live", 1.0)
    f = aq.Fade()
    for _ in range(round((aq.UNEVEN_COVERED_S + 0.1) / DT)):
        f.tick(DT, 0.01, True, steady=False, covered=True)
    assert (f.state, f.mix) == ("live", 1.0)


def test_pictures_that_come_back_while_it_sinks_bring_it_up_again():
    f = aq.Fade()
    f.show()
    run(f, aq.HOLD_S + 0.5, lambda t: t)
    was = f.mix
    assert f.state == "lost" and 0 < was < 1
    f.tick(DT, 0.0, True)
    assert f.state == "live" and f.mix == pytest.approx(was, abs=0.02)


def test_the_line_goes_forward_and_never_says_done_too_soon():
    for left0, real in ((21.0, 21.0), (5.0, 30.0), (60.0, 21.0), (None, 10.0)):
        b, seen = aq.Loading(), [0.0]
        for k in range(round(real / DT)):
            b.tick(DT, None if left0 is None else max(0.0, left0 - k * DT), False)
            seen.append(b.done)
        assert all(y >= x for x, y in zip(seen, seen[1:])) and seen[-1] < 0.97
        assert left0 is None or left0 > real or seen[len(seen) // 2] > 0.25
        for _ in range(120):
            b.tick(DT, None, True)
        assert b.done > 0.98 and b.alpha == 1.0
    b = aq.Loading()
    b.tick(0.5, 1.0, False)
    assert b.alpha == 0.0                                            # there at once: nothing is said


def test_the_words_are_the_scenes_own_name():
    assert aq.words("reef") == "Loading the coral reef" and aq.words("big-tank") == "Loading the big tank"
    assert aq.words("no-such-scene") == "Loading the aquarium"
    a, rows = aq.ink("Loading the coral reef", 1920)
    assert a[:rows].max() > 200 and a[rows:].max() == 0 and 150 < a.shape[1] < 420


def test_a_short_stall_comes_back_through_a_short_fade():
    f = aq.Fade()
    f.show()
    run(f, 1, lambda t: t)
    assert f.tick(DT, 0.0, True) and f.state == "live" and f.mix < 0.05 and f.light == 0.0
    run(f, 0.6, 0.0)
    assert f.mix == 1.0


def test_any_sequence_moves_smoothly():
    """What is on screen never jumps: mix moves at most a step a frame, except where the back takes over the same picture."""
    for seed in range(200):
        rng, f, age, live, even = random.Random(seed), aq.Fade(), math.inf, False, True
        for _ in range(1500):
            if rng.random() < 0.01:
                live = not live
            if rng.random() < 0.02:
                even = not even
            age, was = (0.0 if live else age + DT), f.mix
            if f.tick(DT, age, age < math.inf, even):
                assert was == pytest.approx(1.0) and f.mix <= DT / aq.FADE_BACK_S + 1e-9 and f.light == 0.0
            else:
                assert abs(f.mix - was) <= DT / aq.FADE_BACK_S + 1e-9
            assert 0 <= f.mix <= 1 and f.state in ("loading", "live", "holding", "lost")


# -- the feed --------------------------------------------------------------------------------------------------------

def au(seq: int, key: bool = False, epoch: int = 1, flags: int = 0, body: bytes = b"\0\0\1x") -> bytes:
    flags |= protocol.KEY if key else 0
    return protocol.pack_header(protocol.VIDEO, len(body), flags=flags, seq=seq, epoch=epoch) + body


def a_feed(monkeypatch):
    f = af.AquariumFeed((0, "s1", "reef"), "ws://127.0.0.1:9/v1/view")
    sent = []
    monkeypatch.setattr(f, "_send", sent.append)
    f.hear({"state": "live", "epoch": 1, "w": 2560, "h": 1440, "fps": 60, "codec": "hevc", "pixfmt": "nv12"})
    return f, sent


def test_a_stream_starts_at_a_key_frame_and_keeps_its_gaps(monkeypatch):
    f, sent = a_feed(monkeypatch)
    f.take(au(99))
    assert not f._queue and sent == [{"op": "idr"}]
    for s, k in ((100, True), (101, False), (103, False)):
        f.take(au(s, k))
    assert [p.no for p in f._queue] == [1, 2, 4]
    f.hear({"state": "live", "epoch": 2, "w": 1280, "h": 720, "fps": 60})
    f.take(au(5, epoch=2))                                           # a new size: from its key frame, numbers going on
    f.take(au(6, True, epoch=2))
    assert [p.no for p in f._queue] == [1, 2, 4, 6] and f._queue[-1].fmt.w == 1280


def test_an_engine_that_starts_again_counts_on(monkeypatch):
    f, _ = a_feed(monkeypatch)
    f.take(au(5000, True))
    f.take(au(5001))
    f.take(au(0, True))
    f.take(au(1))
    assert [p.no for p in f._queue] == [0, 1, 2, 3]


def test_a_full_queue_goes_whole_to_the_next_key_frame(monkeypatch):
    f, sent = a_feed(monkeypatch)
    f.take(au(0, True))
    for s in range(1, 60):
        f.take(au(s))
    assert not f._queue and sent[0] == {"op": "idr"}
    f.take(au(60, True))
    f.take(au(61))
    f.take(au(62, flags=protocol.DISCONTINUITY))                     # the service lost something: the same
    f.take(au(63))
    assert [p.no for p in f._queue] == [60, 61]


def test_messages_that_are_not_the_protocol_are_refused(monkeypatch):
    f, _ = a_feed(monkeypatch)
    for bad in (b"", b"x" * 40, au(1)[:-1], protocol.pack_header(protocol.STATE, 0)):
        with pytest.raises(ValueError):
            f.take(bad)
    with pytest.raises(ValueError):
        f.hear({"state": "live", "epoch": 1, "w": 2560, "h": 1440, "codec": "av1"})


def test_free_slot_takes_the_oldest_nobody_holds():
    slots = [af.Slot(n, None, 16, 16, 16) for n in range(3)]
    assert af.free_slot(slots) is slots[0]
    for s, no in zip(slots, (7, 5, 6)):
        s.no, s.ready = no, True
    slots[1].holders.add(1)
    assert af.free_slot(slots) is slots[2]
    slots[0].holders.add(1)
    slots[2].holders.add(1)
    assert af.free_slot(slots) is None


def test_the_poster_survives_the_disk_and_dark_ones_are_refused():
    rng = np.random.default_rng(3)
    small = rng.integers(40, 220, (9, 16, 3)).astype(np.float32)
    rgb = np.asarray([[small[y // 20, x // 20] for x in range(320)] for y in range(180)], np.uint8)
    nv12 = af.rgb_to_nv12(rgb)
    assert nv12.shape == (270, 320) and nv12.min() >= 16 and nv12.max() <= 240
    path = af.poster_path("reef", "s 1")
    assert af.load_poster(path) is None and af.newest_poster("reef") is None
    assert af.save_poster(path, nv12, 320, 180, 320)
    assert af.newest_poster("reef") == path
    back = af.load_poster(path)
    assert back.shape == nv12.shape and np.abs(back[:180].astype(int) - nv12[:180].astype(int)).mean() < 2.5
    black = af.rgb_to_nv12(np.zeros((180, 320, 3), np.uint8))
    assert not af.save_poster(path, black, 320, 180, 320)
    path.write_bytes(b"not a picture")
    assert af.load_poster(path) is None


# -- the scene -------------------------------------------------------------------------------------------------------

def a_context(screen=None):
    event = lambda **k: SimpleNamespace(record=lambda s: None, done=True)
    cp = SimpleNamespace(asarray=np.asarray, cuda=SimpleNamespace(Event=event, get_current_stream=lambda: None))
    return SimpleNamespace(cp=cp, width=64, height=36, fps=60, gpu=0, screen=screen,
                           kernels=SimpleNamespace(fill=lambda out, rgb: out.fill(9)))


@pytest.fixture
def drawn(monkeypatch):
    calls = []
    monkeypatch.setattr(aq, "raw_module", lambda src: SimpleNamespace(get_function=lambda n: n))
    monkeypatch.setattr(aq, "launch_2d", lambda k, w, h, args: calls.append(args))
    return calls


def test_without_a_screen_it_never_connects(monkeypatch, drawn):
    monkeypatch.setenv("SM_AQUARIUM_URL", "ws://127.0.0.1:9")
    monkeypatch.setattr(af, "acquire", lambda *a, **k: pytest.fail("connected"))
    s = aq.Aquarium()
    s.setup(a_context(), aq.Aquarium.validate({}))
    s.render(0.0, 0.0, None)
    assert s.live_state["why"] == "no screen" and len(drawn) == 1
    s.close()


def test_the_window_frame_never_holds_the_scene_up(monkeypatch, drawn):
    """24 Dec 2026: its file took 23 s, the room gives a scene 15, so the reef never came."""
    monkeypatch.setenv("SM_AQUARIUM_URL", "ws://127.0.0.1:9")
    monkeypatch.setattr(af.AquariumFeed, "_decode", lambda self: None)
    go, made = threading.Event(), []

    class Slow:
        strength = 1.0

        def __init__(self, *a):
            go.wait(20.0)
            self.shown, self.shut = [], False
            made.append(self)

        def apply(self, out, dt):
            self.shown.append(self.strength)

        def close(self):
            self.shut = True
    monkeypatch.setattr(aq, "Portal", Slow)
    s = aq.Aquarium()
    s.setup(a_context("s1"), aq.Aquarium.validate({"exhibit": "reef"}))
    s.render(0.0, 1 / 60, None)
    assert len(drawn) == 1 and s.portal is None, "ready, and drawing, without it"
    go.set()
    until = time.monotonic() + 5
    while s.portal is None and time.monotonic() < until:
        time.sleep(0.01)
    for k in range(1, 90):
        s.render(k / 60, 1 / 60, None)
    shown = made[0].shown
    assert shown[0] < 0.05 and shown == sorted(shown) and shown[-1] == pytest.approx(float(aq.Aquarium.validate({"exhibit": "reef"})["window"]))
    feed = s.feed
    s.close()
    assert made[0].shut
    feed.stop()
    feed.join(3.0)


def test_with_nothing_listening_set_up_is_quick_and_it_stays_on_loading(monkeypatch, drawn):
    monkeypatch.setenv("SM_AQUARIUM_URL", "ws://127.0.0.1:9")
    monkeypatch.setattr(af.AquariumFeed, "_decode", lambda self: None)
    s, t = aq.Aquarium(), time.monotonic()
    s.setup(a_context("s1"), aq.Aquarium.validate({}))
    assert time.monotonic() - t < 10.0, "the room gives a scene 15 s; about 1 on a quiet PC, 4.5 seen on a full one"
    for k in range(30):
        s.render(k / 60, 1 / 60, None)
    assert len(drawn) == 30 and s.fade.state == "loading" and s.back is None and not s.broken
    s._tell()
    assert s.live_state["engine"] == "off" and "no aquarium service" in s.live_state["why"]
    feed = s.feed
    s.close()
    feed.stop()
    feed.join(3.0)
    assert not any(t.is_alive() for t in feed._threads)


def test_a_failed_kernel_is_a_blue_frame_not_an_error(monkeypatch, drawn):
    s = aq.Aquarium()
    s.setup(a_context(), aq.Aquarium.validate({}))
    monkeypatch.setattr(aq, "launch_2d", lambda *a: 1 / 0)
    out = np.zeros((36, 64, 4), np.uint8)
    s.render(0.0, 0.0, out)
    assert out.min() == 9 and s.broken


@pytest.mark.gpu
def test_the_picture_comes_through_true_at_its_own_size_and_larger():
    import cupy as cp
    from stream_service.gpu import RenderContext, raw_module
    from stream_service.plugins._lib.cuda import launch_2d
    w, h = 640, 360
    yy, xx = np.mgrid[0:h, 0:w]
    rgb = np.stack([110 + 60 * np.sin(xx / 23) + 20 * np.cos(yy / 9), 120 + 60 * np.cos(yy / 31),
                    140 + 50 * np.sin((xx + yy) / 37)], -1).astype(np.uint8)
    for k in (1, 2):
        ctx = RenderContext(GPU, w * k, h * k, 60)
        with ctx.device, ctx.stream:
            src, out = cp.asarray(af.rgb_to_nv12(rgb)), ctx.new_frame()
            i, f = np.int32, np.float32
            launch_2d(raw_module(aq._SRC).get_function("aquarium_draw"), w * k, h * k,
                      (np.uint64(0), i(0), i(0), i(0), src, i(w), i(h), i(w), out, i(w * k), i(h * k),
                       f(1), f(0), f(0), f(0), f(1), f(aq.SHARPEN), f(1)))
            got = cp.asnumpy(out)[..., :3].reshape(h, k, w, k, 3).mean((1, 3))
        assert np.abs(got[4:-4, 4:-4] - rgb[4:-4, 4:-4]).mean() < 1.2


def test_a_stall_while_its_own_stream_is_sent_on_ends_without_a_crossfade():
    f = aq.Fade()
    f.show()
    f.tick(1 / 60, aq.STALE_S + 0.1, False)
    assert f.state == "holding" and f.mix == 1.0
    assert f.tick(1 / 60, 0.0, True) and f.mix < 1.0             # a crossfade ...
    f.cut()
    assert f.state == "live" and f.mix == 1.0                    # ... which only we could draw, in SDR
