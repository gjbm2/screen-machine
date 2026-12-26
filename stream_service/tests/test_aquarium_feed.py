"""When the renderer says it asked for an aquarium scene (docs/AQUARIUM.md section 4): the service shows the newest."""
import pytest

from stream_service.plugins._lib import aquarium_feed as af


@pytest.fixture
def clock(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(af.time, "time", lambda: now[0])
    monkeypatch.setattr(af.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(af.AquariumFeed, "start", lambda self: None)
    monkeypatch.setattr(af, "_FEEDS", {})
    return now


def get(exhibit):
    return af.acquire(0, "tv", exhibit, "ws://x", 4, 2, 60)


def test_the_newest_wish_is_the_scene_on_screen(clock):
    reef = get("reef")
    clock[0] += 60
    jellies = get("jellies")                    # both, through a crossfade
    assert jellies._asked_at() > reef._asked_at() > 0
    af.release(reef)
    assert reef._asked_at() == 0                # kept open for a while, and no longer a wish
    clock[0] += 10
    assert get("reef") is reef and reef._asked_at() == 1070 > jellies._asked_at()


def test_a_scene_built_again_is_not_a_new_wish(clock):
    reef = get("reef")
    clock[0] += 60
    af.release(reef)
    clock[0] += 1
    assert get("reef") is reef and reef._asked_at() == 1000
    get("reef")
    af.release(reef)
    assert reef._asked_at() == 1000             # someone still uses it


def test_steady_is_a_good_second_without_a_gap(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(af.time, "monotonic", lambda: now[0])
    f = af.AquariumFeed((0, "s", "reef"), "ws://127.0.0.1:9")
    def come(t):                                     # what the decode thread does with one picture
        now[0] = t
        if t - f.arrived > af.STEADY_GAP_S:
            f.unbroken = t
        f.arrived = t
    assert not f.steady()
    for k in range(50):
        come(100 + k / 60)
    assert not f.steady()                            # under a second so far
    come(101.3)                                      # a gap: from the beginning
    for k in range(1, 63):
        come(101.3 + k / 60)
        assert f.steady() == (k >= 60)
    now[0] += 0.2
    assert not f.steady()
    f.hear({"state": "starting", "eta_s": 20})
    now[0] += 5
    assert f.left_s() == 15 and (now.__setitem__(0, now[0] + 60) or f.left_s() == 0)


def test_a_4k_hdr_stream_keeps_its_sdr_copy_at_1440_lines():
    f = lambda w, h, hdr: af.slot_size(af.Format(1, w, h, 60.0, hdr))
    assert f(3840, 2160, True) == (2560, 1440) and f(2560, 1440, True) == (2560, 1440)
    assert f(3840, 2160, False) == (3840, 2160)         # an SDR stream is drawn from its copy: all of it
