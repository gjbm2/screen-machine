import json
import random

import pytest

from aquarium.service import hub as H
from aquarium.service import protocol as P


class Source:
    """An engine's encoder: key frames only when asked, every other frame on top of the one before."""

    def __init__(self, hub, view):
        self.hub, self.view, self.seq, self.epoch, self.key = hub, view, 0, 1, True

    def connect(self):
        self.seq, self.key = 0, True
        self.hub.source_up(self.view.index, {"w": 4, "h": 2, "fps": 60})

    def frame(self):
        au, flags, seq = b"frame", P.KEY if self.key else 0, self.seq
        self.key, self.seq = False, seq + 1             # (before the hub: it may ask for the next one)
        self.hub.frame(self.view.index, P.Header(P.VIDEO, flags, len(au), seq, 0.0, self.view.index, self.epoch), au)


class Decoder:
    """What a viewer must be able to rely on."""

    def __init__(self, viewer):
        self.viewer, self.live, self.last, self.shown = viewer, None, None, 0

    def take(self, n=10 ** 9):
        while self.viewer.queue and n:
            item, n = self.viewer.queue.popleft(), n - 1
            if isinstance(item, str):
                msg = json.loads(item)
                if msg["state"] == "live":
                    assert self.live is None or msg["epoch"] >= self.live["epoch"]
                    self.live = msg
                self.last = None
                continue
            self.viewer.frames -= 1
            h = P.unpack_header(item[:P.HEADER_BYTES])
            assert item[P.HEADER_BYTES:] == b"frame" and h.epoch == self.live["epoch"]
            if not h.flags & P.KEY:
                assert self.last is not None and self.last == h.seq - 1, "a frame without the one before it"
            elif self.last is None and self.shown:
                assert h.flags & P.DISCONTINUITY
            self.last, self.shown = h.seq, self.shown + 1


@pytest.fixture
def rig():
    now, asked = [0.0], []
    hub = H.Hub(asked.append, lambda: now[0])
    view, viewer = hub.join("vj")
    src = Source(hub, view)
    src.connect()
    return hub, view, viewer, src, now, asked


def test_live_message_then_key_then_every_frame(rig):
    hub, view, viewer, src, now, asked = rig
    for _ in range(5):
        src.frame()
    assert json.loads(viewer.queue[0]) == {"state": "live", "epoch": 1, "w": 4, "h": 2, "fps": 60, "codec": "hevc", "pixfmt": "nv12"}
    d = Decoder(viewer)
    d.take()
    assert d.shown == 5 and not asked


def test_a_late_viewer_waits_for_one_key_that_serves_both(rig):
    hub, view, viewer, src, now, asked = rig
    src.frame()
    now[0] = 5.0
    _, late = hub.join("vj")
    _, later = hub.join("vj")
    assert asked == [view]                          # one request for the two of them
    src.frame()
    assert not late.queue
    src.key = True
    src.frame()
    assert late.frames == later.frames == 1 and viewer.frames == 3
    assert not P.unpack_header(viewer.queue[-1][:32]).flags & P.DISCONTINUITY


def test_a_key_that_never_comes_is_asked_for_again(rig):
    hub, view, viewer, src, now, asked = rig
    src.key = False
    for i in range(180):
        now[0] = i / 60
        src.frame()
    assert len(asked) == 2 and not viewer.queue     # at 1 s and 2 s


def test_a_slow_viewer_drops_to_the_next_key_and_the_other_does_not_notice(rig):
    hub, view, slow, src, now, asked = rig
    _, fast = hub.join("vj")
    df, ds = Decoder(fast), Decoder(slow)
    for i in range(H.MAX_QUEUE + 1):
        now[0] = 10 + i / 60
        src.frame()
        df.take()
    assert slow.frames == 0 and slow.waiting and slow.dropped == H.MAX_QUEUE + 1 and asked
    src.key = True
    src.frame()
    ds.take()
    df.take()
    assert ds.shown == 1 and df.shown == H.MAX_QUEUE + 2


def test_epoch_rises_across_engines(rig):
    hub, view, viewer, src, now, asked = rig
    src.frame()
    hub.tell_all({"state": "starting", "why": "crash"})
    src.connect()
    src.frame()
    states = [json.loads(x) for x in viewer.queue if isinstance(x, str)]
    assert [(s["state"], s.get("epoch")) for s in states] == [("live", 1), ("starting", None), ("live", 2)]


@pytest.mark.parametrize("seed", range(30))
def test_random_events_never_give_an_undecodable_frame(seed):
    rnd = random.Random(seed)
    now = [0.0]
    src = {}
    hub = H.Hub(lambda v: setattr(src[v.screen], "key", True) if rnd.random() < 0.8 else None, lambda: now[0])   # some asks are lost
    watching = []
    for s in ("a", "b"):
        src[s] = Source(hub, hub.view(s))
        src[s].connect()
    for _ in range(6000):
        now[0] += 1 / 60
        for s in src.values():
            s.frame()
        for v in watching:
            if rnd.random() < v[3]:
                v[2].take()
        e = rnd.random()
        if e < 0.004 and len(watching) < 6:
            view, viewer = hub.join(rnd.choice("ab"))
            watching.append((view, viewer, Decoder(viewer), rnd.choice([1.0, 0.3, 0.02])))
        elif e < 0.006 and watching:
            view, viewer, _, _ = watching.pop(rnd.randrange(len(watching)))
            hub.leave(view, viewer)
        elif e < 0.007:
            src[rnd.choice("ab")].connect()
        elif e < 0.008:
            s = src[rnd.choice("ab")]
            s.epoch, s.key = s.epoch + 1, True
        elif e < 0.009:
            hub.tell_all({"state": "starting", "why": "x"})
        elif e < 0.011 and watching:
            hub.want_key(rnd.choice(watching)[0])
        assert all(v[1].frames <= H.MAX_QUEUE for v in watching)
    for _ in range(300):                            # and with every viewer keeping up, all of them see it again
        now[0] += 1 / 60
        for s in src.values():
            s.frame()
        for v in watching:
            v[2].take()
    assert all(not v[1].waiting and v[2].shown for v in watching)


def test_a_test_viewer_changes_nothing_while_a_real_screen_watches():
    hub = H.Hub(lambda *a: None, lambda: 0.0)
    hub.exhibit = "reef"
    _, tool = hub.join("a", "big-tank", 5.0)
    assert hub.may_ask(tool) and hub.wanted() == "big-tank"              # alone, it may
    view, tv = hub.join("a", "reef", 1.0, real=True)
    assert hub.wanted() == "reef" and not hub.may_ask(tool) and hub.may_ask(tv)      # though the tool asked later
    _, other = hub.join("b", "big-tank", 9.0, real=True)
    assert hub.wanted() == "big-tank"                                    # another real screen may, as ever
    other.asked = tv.asked = 0.0                                         # the renderer has moved on, its lines not closed yet
    assert hub.may_ask(tool)
    hub.leave(view, tv)


HDR = {"w": 4, "h": 2, "fps": 60, "pixfmt": "p010", "matrix": "bt2020-pq"}


def test_a_view_is_hdr_only_while_everyone_who_decides_takes_it(rig):
    hub, view, viewer, src, now, asked = rig
    assert not hub.hdr(view)
    viewer.hdr = True
    _, other = hub.join("vj")
    assert not hub.hdr(view)                        # one of two
    other.hdr = True
    assert hub.hdr(view)
    hub.leave(view, other)
    _, tv = hub.join("vj", asked=5.0, real=True)
    assert not hub.hdr(view)                        # the real screen takes only SDR, whatever the others say
    tv.hdr, viewer.hdr = True, False
    assert hub.hdr(view)                            # and somebody who only looks does not take it out of HDR
    hub.leave(view, tv)
    hub.leave(view, viewer)
    assert not hub.hdr(view)


def test_a_viewer_of_sdr_never_gets_an_hdr_picture(rig):
    hub, view, viewer, src, now, asked = rig
    _, tv = hub.join("vj")
    tv.hdr = True
    src.frame()
    assert viewer.frames == tv.frames == 1          # SDR is for everyone
    src.epoch, src.seq, src.key = 2, 0, True
    hub.source_up(view.index, HDR)
    for i in range(300):
        now[0] = 10 + i / 60
        src.frame()
        Decoder(tv).take(0)
        tv.queue.clear()
        tv.frames = 0
    assert viewer.frames == 0 and [json.loads(m)["state"] for m in viewer.queue] == ["live", "starting"]
    assert not asked                                # nor is a key frame asked for on its account
    assert tv.live["pixfmt"] == "p010" and tv.live["matrix"] == "bt2020-pq"
    src.epoch, src.seq, src.key = 3, 0, True
    src.connect()
    src.frame()
    assert viewer.frames == 1 and json.loads(viewer.queue[-2])["pixfmt"] == "nv12"


def test_the_brightness_of_an_hdr_view_is_the_deciders_lowest(rig):
    hub, view, viewer, src, now, asked = rig
    assert hub.gain(view) == 1.0
    viewer.gain = 0.2
    _, tv = hub.join("vj", asked=1.0, real=True)
    tv.gain = 0.6
    assert hub.gain(view) == 0.6
