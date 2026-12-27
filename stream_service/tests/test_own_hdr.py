"""A scene's own HDR stream (plugins/_lib/own_hdr.py), without a card: what is due when, and who draws."""
import collections
import queue

import pytest

from stream_service.direct import Direct
from stream_service.plugins._lib import own_hdr as o


def bare(surfaces: int = 1) -> o.OwnHdr:
    h = object.__new__(o.OwnHdr)
    h.free, h.queue = queue.SimpleQueue(), collections.deque()
    for _ in range(surfaces):
        h.free.put(object())
    h.no = h.missed = h._due = 0
    h.every, h.delay, h.failed, h._opened, h.name = 1, o.DELAY, None, True, "t"
    h._late = collections.deque(maxlen=60)
    h._again, h._wait = 0, o.AGAIN
    return h


def test_what_is_due_never_goes_back():
    h = bare()
    for _ in range(20):
        h.slot()
    assert h.shown() == 12
    h.delay = 15                                    # the card draws fewer pictures now
    assert [h.slot() and h.shown() for _ in range(9)] == [12] * 7 + [13, 14]


def test_a_card_without_the_time_draws_every_second_slot_evenly():
    h = bare(0)
    for _ in range(60):
        assert not h.slot()
    assert h.every == 2
    h.free.put(object())
    assert [h.slot() for _ in range(6)] in ([False, True] * 3, [True, False] * 3)


def test_it_goes_back_to_every_picture_and_waits_longer_each_time_it_cannot():
    h = bare(0)
    waits = []
    for _ in range(3):
        while h.every == 1:                         # busy: the scene before is still fading out
            h.slot()
        h.free.put(object())
        n = h.no
        while h.every == 2:
            h.slot()
        waits.append(h.no - n)
        h.free.get()
    assert waits == [o.AGAIN, 2 * o.AGAIN, 4 * o.AGAIN]


def test_the_encoder_opening_is_not_a_slow_card():
    h = bare(0)
    h._opened = False
    for _ in range(90):
        h.slot()
    assert h.every == 1 and h.missed == 0


def test_the_renderer_sends_them_on_with_no_gap():
    fmt, d, h = o.Fmt(3840, 2160), Direct(100), bare()
    pics = [o.Packet(n, n == 10, fmt, b"", 1) for n in range(10, 60, 2)]        # every second slot, a key frame first
    h.queue.extend(pics)
    sent, n = [], 0
    while h.no < 60:
        h.slot()
        n += 1
        if not d.on and not d.begin(h.queue, h.shown(), n):
            h.queue.extendleft(reversed(pics)) if not h.queue else None
            continue
        sent += d.slot(h.queue, h.shown(), n)
    assert len(sent) > 15 and all(a.start + a.ticks == b.start for a, b in zip(sent, sent[1:]))
    assert {s.ticks for s in sent[1:]} == {200}


class Scene(o.HdrSource):
    name = "s"

    def __init__(self):
        self.drawn = []

    def render(self, t, dt, out):
        self.drawn.append(round(dt, 3))


def test_a_slot_with_no_picture_leaves_its_time_to_the_next():
    s = Scene()
    s._hdr = bare()
    s._hdr.sdr, s._hdr.every, s._hdr._again = None, 2, 99
    for _ in range(4):
        s.advance(0.01)
    assert s.drawn == [0.02, 0.02] and not s._hdr_showing


def test_an_encoder_that_failed_leaves_the_scene_in_sdr():
    s = Scene()
    s._hdr = bare()
    s._hdr.queue.append(o.Packet(1, True, o.Fmt(2, 2), b"", 1))
    assert s.direct_ready()
    s._hdr.failed = "x"
    assert not s.hdr_on and not s.direct_ready()


@pytest.mark.parametrize("level", (0.0, 1.0))
def test_a_scene_nobody_watches_in_hdr_has_none(level):
    s = Scene()
    s.want_hdr(False)
    s.hdr_level(level)
    assert s._hdr is None and not s.direct_ready() and s.hdr_every == 1
