"""A scene's own HDR video sent on (direct.py, encode/hdr.py, media.py and the engine's part of it). No GPU, no service, no engine."""
from __future__ import annotations

import base64
import json
import struct
import zlib
from collections import deque
from types import SimpleNamespace

import numpy as np
import pytest

from aquarium.service import protocol
from stream_service import renderer as R
from stream_service.direct import Direct
from stream_service.encode import hdr
from stream_service.encode.bitstream import StreamConfig
from stream_service.encode.fmp4 import init_segment
from stream_service.media import MediaClient, MediaHub
from stream_service.plugins._lib import aquarium_feed as af
from stream_service.plugins._lib import aquarium_hdr

from .test_fmp4 import boxes, find

HDR = af.Format(1, 2560, 1440, 60.0, True)


def pics(first, last, keys=(), run=1, fmt=HDR):
    return [af.Packet(n, n in keys, fmt, b"\0" * protocol.HEADER_BYTES + b"au%d" % n, run) for n in range(first, last + 1)]


# -- which pictures, and when --------------------------------------------------------------------------------------------

def test_it_begins_at_a_key_frame_that_is_due_and_leaves_nothing_out():
    d, q = Direct(1500), deque(pics(1, 30, keys=(1, 20)))
    assert not d.begin(q, 10, 100) and q[0].no == 20            # the old key frame is too far back, the new one not due
    assert not d.begin(q, 18, 101) and d.begin(q, 19, 102)
    got = d.slot(q, 20, 102) + d.slot(q, 21, 103)
    assert [(s.packet.no, s.start, s.ticks) for s in got] == [(20, 102 * 1500, 1500), (21, 103 * 1500, 1500)]


def test_no_time_is_lost_or_covered_twice_whatever_the_playout_does():
    rng = np.random.default_rng(3)
    d, q = Direct(1500), deque(pics(1, 400, keys=(1,)))
    assert d.begin(q, 0, 50)
    shown, n, out = 0, 50, []
    while shown < 390:
        step = int(rng.integers(1, 3))
        shown += int(rng.integers(0, 4))
        out += d.slot(q, shown, n, step)
        n += step
    assert [s.packet.no for s in out] == list(range(1, out[-1].packet.no + 1))
    assert out[0].start == 50 * 1500 and all(a.start + a.ticks == b.start and b.ticks > 0 for a, b in zip(out, out[1:]))
    assert d.end() * 1500 == out[-1].start + out[-1].ticks and not d.on


def test_a_gap_is_carried_over_and_another_stream_ends_the_run():
    d, q = Direct(1500), deque(pics(1, 5, keys=(1,)) + pics(9, 12, keys=(9,), run=2))
    d.begin(q, 0, 0)
    assert len(d.slot(q, 5, 0)) == 5 and d.whole(q)
    assert d.slot(q, 8, 1) == []                                # the last picture stays up: nothing is sent
    got = d.slot(q, 9, 2)                                       # and the key frame covers the time since
    assert [(s.packet.no, s.start, s.ticks) for s in got] == [(9, 1 * 1500, 2 * 1500)] and d.on
    q = deque(pics(13, 14, keys=(13,), run=3, fmt=HDR._replace(epoch=2)))
    assert not d.whole(q)


# -- the words -----------------------------------------------------------------------------------------------------------

def test_the_boxes_say_pq_bt2020_and_how_bright():
    cfg = StreamConfig("hevc", "hev1", "hvcC", b"\x01" * 23, "hev1.2.4.L153.B0", 2560, 1440, [])
    at = ["moov", "trak", "mdia", "minf", "stbl", "stsd", "hev1"]
    init = init_segment(cfg, colr=hdr.COLR, more=hdr.light_boxes(1000))
    a, _ = find(init, at + ["colr"])
    assert struct.unpack(">HHHB", init[a + 4:a + 11]) == (9, 16, 9, 0)
    a, b = find(init, at + ["mdcv"])
    assert b - a == 24 and struct.unpack(">II", init[a + 16:b]) == (10_000_000, 1)
    a, b = find(init, at + ["clli"])
    assert struct.unpack(">HH", init[a:b]) == (1000, 0)
    assert init_segment(cfg, colr=(1, 13, 1, False)) == init_segment(cfg, colr=(1, 13, 1, False), more=b"")
    assert [k for k, _, _ in boxes(init)] == ["ftyp", "moov"]


def test_a_pictures_brightness_is_read_from_its_note():
    v = round(0.4 * 16383)
    note = b"\0\0\0\1\x4e\x01\x05\x12SMAquarium.gain1" + bytes([0x80 | v >> 7, 0x80 | v & 0x7F]) + b"\x80"
    assert hdr.gain_of(note + b"\0\0\1\x02\x01slice") == pytest.approx(0.4, abs=1e-4)
    assert hdr.gain_of(b"\0\0\0\1\x02\x01slice") == 1.0


def test_the_way_back_to_sdr_is_the_engines_curve():
    light, back, top = aquarium_hdr.tables()
    assert light[0] == 0 and light[-1] == pytest.approx(10000 / 203, rel=1e-4) and 4 < top <= 1000 / 203
    x = np.linspace(-2, 2, 4001)
    sdr, opened = np.minimum(aquarium_hdr.film(x), 1), aquarium_hdr.opened(x)
    again = opened * np.interp(opened / top, np.linspace(0, 1, len(back)), back)
    assert np.abs(again - sdr).max() < 0.004
    assert np.array_equal(opened[sdr < 0.59], aquarium_hdr.film(x)[sdr < 0.59])       # below the knee nothing changes


def test_a_row_of_a_10_bit_plane_is_counted_in_bytes():
    luma = {"strides": (2560, 1, 1)}                            # what the decoder says of 2560 samples in 5120 bytes ...
    assert aquarium_hdr.row_bytes(luma, 2560) == aquarium_hdr.row_bytes({"strides": (2560, 2, 1)}, 2560) == 5120
    assert aquarium_hdr.row_bytes({"strides": (5120, 2)}, 2560) == aquarium_hdr.row_bytes({"strides": None}, 2560) == 5120      # ... and as it ought to be


# -- the feed ------------------------------------------------------------------------------------------------------------

def feed():
    f = af.AquariumFeed((0, "vj", "open-ocean"), "ws://nowhere")
    f.sent = []
    f._send = f.sent.append
    return f


def au(seq, key=False):
    return protocol.pack_header(protocol.VIDEO, 2, flags=protocol.KEY if key else 0, seq=seq) + b"au"


def test_the_feed_keeps_hdr_pictures_for_sending_on_and_numbers_each_run():
    f = feed()
    f.hear({"state": "live", "epoch": 1, "w": 64, "h": 32, "fps": 60, "pixfmt": "nv12"})
    f.take(au(0, True))
    assert not f.tap and len(f._queue) == 1                     # an SDR stream is only decoded
    f.hear({"state": "live", "epoch": 2, "w": 64, "h": 32, "fps": 60, "pixfmt": "p010", "matrix": "bt2020-pq"})
    f.take(au(0, True))
    f.take(au(1))
    f._broken = True
    f.take(au(2))
    f.take(au(3, True))
    assert [(p.no, p.au, p.fmt.hdr) for p in f.tap] == [(1, b"au", True), (2, b"au", True), (4, b"au", True)]
    runs = [p.run for p in f.tap]
    assert runs[0] == runs[1] != runs[2] and len(f._queue) == 4
    with pytest.raises(ValueError):
        f.hear({"state": "live", "epoch": 3, "w": 64, "h": 32, "pixfmt": "p010", "matrix": "bt709"})


def test_the_service_is_asked_only_when_something_changes():
    f = feed()
    f.set_gain(0.5)
    f.set_hdr(False)
    assert f.sent == []                                         # a screen without HDR says nothing new to the service
    f.set_hdr(True)
    f.set_hdr(True)
    f.set_gain(0.5)
    f.set_gain(0.5)
    f.set_hdr(False)
    assert f.sent == [{"op": "hdr", "on": True}, {"op": "gain", "at": 0.5}, {"op": "hdr", "on": False}]


@pytest.mark.parametrize("outdoor, window, asked", [(True, 1.0, False), (True, 0.0, True), (False, 1.0, True)])
def test_a_scene_with_our_edge_round_it_is_not_drawn_in_hdr(outdoor, window, asked):
    from stream_service.plugins.sources.aquarium import Aquarium
    said = []
    s = SimpleNamespace(feed=SimpleNamespace(set_hdr=said.append), outdoor=outdoor, easer=SimpleNamespace(values=lambda: {"window": window}))
    Aquarium.want_hdr(s, True)
    Aquarium.want_hdr(s, False)
    assert said == [asked, False]


# -- the players ---------------------------------------------------------------------------------------------------------

def client(hub, hdr_too=False):
    c = MediaClient(None, "test", None)
    c.hdr = hdr_too
    hub.clients[c.id] = c
    hub._announce(c)
    return c


def test_a_change_of_stream_keeps_its_place_among_the_frames():
    hub = MediaHub("s", fps=60)
    hub.set_config({"type": "config", "codec_string": "sdr"}, b"\x01sdr")
    c = client(hub, True)
    c.control.clear()
    hub.on_frame(0, True, b"f0")
    hub.on_frame(1, False, b"f1")
    hub.set_config({"type": "config", "codec_string": "hdr", "hdr": True, "follows": True}, b"\x01hdr")
    hub.on_frame(2, True, b"f2")
    assert [m if isinstance(m, bytes) else json.loads(m)["codec_string"] for m in c.media] == [b"f0", b"f1", "hdr", b"\x01hdr", b"f2"]
    assert not c.control and c.dropped == 0


def test_an_sdr_browser_gets_the_tvs_hdr_and_does_not_take_it_away():
    hub = MediaHub("s", fps=60)
    b = client(hub)
    assert not hub.takes_hdr()                                  # no HDR screen here
    a = client(hub, True)
    assert hub.takes_hdr()
    hub.set_config({"type": "config", "codec_string": "hdr", "hdr": True}, b"\x01hdr")
    late = client(hub)
    hub.on_frame(5, True, b"hdr key")
    assert hub.takes_hdr() and all(list(c.media) == [b"hdr key"] for c in (a, b, late))
    del hub.clients[a.id]
    assert not hub.takes_hdr()


def test_a_player_that_falls_behind_is_still_told_of_the_change(monkeypatch):
    hub = MediaHub("s", fps=20)
    hub.set_config({"type": "config", "codec_string": "sdr"}, b"\x01sdr")
    c = client(hub, True)
    c.control.clear()
    hub.on_frame(0, True, b"f")
    hub.set_config({"type": "config", "codec_string": "hdr", "hdr": True, "follows": True}, b"\x01hdr")
    for i in range(1, 60):
        hub.on_frame(i, i == 1, b"f")
    assert c.dropped and json.loads(c.control[0])["codec_string"] == "hdr" and c.control[1] == b"\x01hdr"


# -- the engine ----------------------------------------------------------------------------------------------------------

class Scene:
    """A scene whose own stream is on screen: a picture a slot."""
    name = "aquarium"
    modulation = None

    def __init__(self):
        self.tap, self.shown, self.ready, self.asked, self.level, self.keys = deque(), 0, True, None, None, 0

    def want_hdr(self, on): self.asked = on
    def hdr_level(self, level): self.level = level
    def direct_ready(self): return self.ready
    def direct_queue(self): return self.tap
    def direct_shown(self): return self.shown
    def direct_key(self): self.keys += 1

    def advance(self, dt):
        self.shown += 1
        return self.shown


class Encoder:
    """NVENC as it is: packets come out three frames late."""

    def __init__(self, eng):
        self.eng, self.ids, self.idrs = eng, [], []

    def holding(self):
        return any(i >= 0 for i in self.ids)

    def submit(self, surface, n, idr=False):
        self.ids.append(n)
        if idr:
            self.idrs.append(n)
        if len(self.ids) > 3:
            i = self.ids.pop(0)
            self.eng._on_frame(i, i in self.idrs, b"ours%d" % i, 0.0)


@pytest.fixture
def rig(monkeypatch):
    out = []
    listener = SimpleNamespace(on_encoder_config=lambda s, m, i: out.append(("config", m)), on_media=lambda n, k, m: out.append((n, k, m)))
    eng = R.Engine(profile=R.Profile("t", "hevc", 64, 32, 60, "1M"), gpu=0, post=lambda fn, *a: fn(*a), listener=listener)
    eng._gpu_enc = Encoder(eng)
    eng.stream_cfg = StreamConfig("hevc", "hev1", "hvcC", b"\x01" * 23, "sdr", 64, 32, [])
    eng.frames_encoded = 1
    scene = Scene()
    eng.root = R.SourceLayer(scene, 0.0)
    mux = SimpleNamespace(sample=lambda au: (au, au.startswith(b"key")))
    monkeypatch.setattr(hdr, "config", lambda au, w, h: (mux, StreamConfig("hevc", "hev1", "hvcC", b"\x01" * 23, "hdr", w, h, [])))
    slot = SimpleNamespace(surface=None, refs=1, dev=1)
    eng._last_slot = slot

    def write():
        while eng._pending:
            n, job, _, step = eng._pending.popleft()
            if isinstance(job, R._Sent):
                eng._write_sent(n, job)
                if job.slot is not None:
                    job.slot.refs -= 1
            else:
                eng._submit(n, job, step)

    def play(first, last, no):
        """Slots first..last: the scene's pictures from number ``no``, sent on where the engine does, drawn where it does not. -> the drawn ones"""
        drawn = []
        for n in range(first, last + 1):
            key = (n - first) % 20 == 0
            scene.tap.append(af.Packet(no + n - first, key, HDR, b"\0" * protocol.HEADER_BYTES + (b"key" if key else b"pic"), 1))
            fc = SimpleNamespace(n=n, t=n / 60, fps=60, step=1)
            if not eng._send_on(fc, n, 0.0, 1):
                scene.shown += 1
                drawn.append(n)
                eng._pending.append((n, slot, True, 1))
            write()
        return drawn
    return SimpleNamespace(eng=eng, scene=scene, out=out, play=play, slot=slot)


def times(out):
    """[(start, ticks)] of every sample in the messages, in order."""
    got = []
    for m in out:
        if m[0] == "config":
            continue
        data, at = m[2][6:], []
        for kind, a, b in boxes(data):
            if kind == "moof":
                t, _ = find(data, ["traf", "tfdt"], a, b)
                r, _ = find(data, ["traf", "trun"], a, b)
                at.append((struct.unpack(">Q", data[t + 4:t + 12])[0], struct.unpack(">I", data[r + 12:r + 16])[0]))
        got += at
    return got


def test_a_screen_without_hdr_is_drawn_as_ever(rig):
    assert rig.play(0, 40, 1) == list(range(41))
    assert rig.scene.asked is False and rig.scene.keys == 0 and not [m for m in rig.out if m[0] == "config"]
    assert rig.eng._gpu_enc.idrs == [n for n in range(41) if n % rig.eng._gop == 0]


def test_the_scenes_stream_takes_over_and_gives_back_on_one_timeline(rig):
    eng, scene = rig.eng, rig.scene
    rig.play(0, 9, 1)
    eng.direct_ok = True
    rig.play(10, 49, 11)
    assert eng.direct.on and scene.asked and scene.keys == 1 and eng.direct_runs == 1
    scene.ready = False                                         # something is laid over it
    drawn = rig.play(50, 69, 51)
    assert drawn == list(range(50, 70)) and not eng.direct.on
    scene.ready = True
    eng.direct_ok = False
    rig.play(70, 80, 71)
    configs = [i for i, m in enumerate(rig.out) if m[0] == "config"]
    assert [rig.out[i][1]["codec_string"] for i in configs] == ["hdr", "sdr"]
    assert all(rig.out[i][1]["follows"] and rig.out[i + 1][1] for i in configs)          # each is followed by a key frame
    at = times(rig.out)
    assert at[0][0] == 0 and all(a + d == b for (a, d), (b, _) in zip(at, at[1:]))       # no hole, nothing twice
    assert rig.slot.refs == 1 and -1 not in [m[0] for m in rig.out]


def test_it_waits_for_a_key_frame_and_a_gap_begins_again(rig):
    eng, scene = rig.eng, rig.scene
    eng.direct_ok = True
    rig.play(0, 5, 1)
    assert eng.direct.on
    scene.tap.append(af.Packet(8, False, HDR, b"\0" * 32 + b"pic", 2))
    scene.shown = 7
    fc = SimpleNamespace(n=6, t=0.1, fps=60, step=1)
    assert not eng._send_on(fc, 6, 0.0, 1) and not eng.direct.on
    scene.tap.append(af.Packet(9, True, HDR, b"\0" * 32 + b"key", 3))
    scene.shown = 8                                             # (that slot was drawn)
    assert eng._send_on(fc, 7, 0.0, 1) and eng.direct_runs == 2


@pytest.mark.parametrize("over", ["effect", "panel", "dark", "exit", "layer", "ffmpeg"])
def test_anything_over_the_scene_has_it_drawn(rig, over):
    eng = rig.eng
    eng.direct_ok = True
    rig.play(0, 5, 1)
    assert eng.direct.on
    if over == "effect":
        eng.bus.chain.slots.append(object())
        eng.bus.level = eng.bus.target = 1.0
    elif over == "panel":
        eng.hud = SimpleNamespace(failed=None, on=True, fade=0.0)
    elif over == "dark":
        eng.bus.runtime = SimpleNamespace(level=0.01)
    elif over == "exit":
        eng._out_layer = object()
    elif over == "ffmpeg":
        eng._gpu_enc = None
    else:
        eng.root = R.StillLayer(None, lambda _: None)
    assert not eng._send_on(SimpleNamespace(n=6, t=0.1, fps=60, step=1), 6, 0.0, 1) and not eng.direct.on
    assert 6 in eng._starts


def test_a_fault_in_it_goes_back_to_drawing(rig):
    eng = rig.eng
    eng.direct_ok = True
    rig.play(0, 5, 1)
    rig.scene.advance = lambda dt: 1 / 0
    assert not eng._send_on(SimpleNamespace(n=6, t=0.1, fps=60, step=1), 6, 0.0, 1)
    assert not eng.direct_ok and not eng.direct.on


# -- a panel over it, written by the scene's own engine --------------------------------------------------------------------

class Hud:
    """hud.HudDraw as far as the choice goes."""
    failed, fade, text = None, 0.0, (b"60fps", b"")

    def __init__(self, on): self.on = on
    def draw(self, *_): pass


def test_a_panel_over_the_scenes_stream_does_not_stop_it(rig):
    eng, scene, said = rig.eng, rig.scene, []
    scene.has = False
    scene.direct_panel = lambda hud, n: said.append(hud is not None) or scene.has
    eng.direct_ok = True
    rig.play(0, 39, 1)
    eng.hud = Hud(True)
    assert rig.play(40, 60, 41) == [] and set(said) == {True}      # asked for; the pictures go on until it is in them
    scene.has = True
    assert rig.play(61, 80, 62) == [] and eng.hud.fade == 1.0 and eng.direct_runs == 1
    eng.hud.on = False
    assert rig.play(81, 99, 82) == [] and said[-1] is False and eng.hud.fade == 0.0
    assert said.count(False) == 1


def test_an_engine_that_cannot_write_it_leaves_it_to_us(rig, monkeypatch):
    eng, scene, clock = rig.eng, rig.scene, [0.0]
    monkeypatch.setattr(R, "pace_clock", lambda: clock[0])
    scene.direct_panel = lambda hud, n: False
    eng.direct_ok = True
    rig.play(0, 39, 1)
    eng.hud = Hud(True)
    assert rig.play(40, 41, 41) == []
    clock[0] = 1.1
    assert rig.play(42, 80, 43) == list(range(42, 81)) and not eng.direct.on
    del scene.direct_panel
    assert rig.play(81, 82, 82) == [81, 82]


def test_the_feed_knows_which_pictures_have_the_panel():
    f = feed()
    f._call = lambda fn: fn()
    f.hear({"state": "live", "epoch": 1, "w": 64, "h": 32, "fps": 60, "pixfmt": "p010", "matrix": "bt2020-pq"})
    assert f.set_panel(lambda: (64, 32, np.full((2, 8), 5, np.uint8))) == 1
    m = f.sent[-1]
    assert (m["x"], m["y"], m["w"], m["h"], m["serial"]) == (64, 32, 8, 2, 1) and zlib.decompress(base64.b64decode(m["data"])) == b"\5" * 16 and f.panel is m
    f.take(au(0, True))
    assert f.panel_from is None
    noted = b"\0\0\0\1\x4e\1\5\x12SMAquarium.panel\x81\x82"
    assert hdr.panel_of(noted) == 130 and hdr.panel_of(b"au") == -1
    f.take(protocol.pack_header(protocol.VIDEO, len(noted), seq=1) + noted)
    f.take(protocol.pack_header(protocol.VIDEO, len(noted), seq=2) + noted)
    assert f.panel_from == f._last_no - 1
    f.set_panel(None)
    assert f.sent[-1] == {"op": "panel"} and f.panel is None
    f.take(au(3))
    assert f.panel_from is None


def test_our_stream_beside_the_scenes_own_is_quick_and_no_larger_than_the_card_can_take():
    """28 Dec: two 4K60 HDR streams through the P4000's one encoder halved the engine's rate while the painting rose."""
    from stream_service.plugins.sources.aquarium import Aquarium
    from stream_service.profiles import PROFILES
    from stream_service.renderer import gpu_encoder_args
    from stream_service.sessions import SessionManager
    p = PROFILES["hevc-2160p60"]
    small = p.in_hdr().beside("2560x1440")
    assert (small.w, small.h, small.quick) == (2560, 1440, True) and gpu_encoder_args(small)["preset"] == "P1"
    assert (p.beside().w, p.beside("3840x2160").quick) == (3840, True) and "preset" not in gpu_encoder_args(p)
    assert Aquarium.sends_own and SessionManager._beside(p, Aquarium, "x") is p, "in SDR it is drawn here all the time"
    assert SessionManager._beside(p.in_hdr(), Aquarium, "x").quick
