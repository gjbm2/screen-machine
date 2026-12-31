"""4K60 plan change 5: the degradation controller (degrade.py, shared plumbing) and what it drives: the scene-rate
floor (layers.py), the fps step (renderer.py frame ids / fMP4 durations / NVENC Reconfigure), the SPS pin
(bitstream.py), the session's reporting.  No GPU.  The ladder is the scene rate and the fps only (owner, 21 Oct:
"degrade, never refuse": no fewer-effects step)."""
from __future__ import annotations

import struct
import sys
import time
import types

import numpy as np
import pytest

from stream_service import degrade as dg
from stream_service.degrade import Controller, Ctx, window
from stream_service.encode import bitstream as bs
from stream_service.encode.fmp4 import TIMESCALE
from stream_service.layers import FrameCtx, SourceLayer
from stream_service.profiles import PROFILES, at_fps
from stream_service.renderer import Engine, EngineListener, _Rec, _Slot

from .test_nvenc import COLR, Dev, FakeCp, FakeNvc, fixture


# -- the decision logic -----------------------------------------------------------------------------------------------
def second(t0: float, fps: int, host: float, *, gpu: float = 0.0, enc: float = 1.0, held_every: int = 0,
           held_host: float = 0.5, repeats: int = 0, late: int = 0, span: float = 1.0, enc_runq: float = 0.0) -> list:
    """One window of slot records starting at t0 (newest first, as the engine hands them over); repeats and late
    slots spread evenly over it."""
    n = int(round(fps * span))
    rep = {int(k * n / repeats) for k in range(repeats)} if repeats else set()
    lat = {int(k * n / late) + 1 for k in range(late)} if late else set()
    out = []
    for i in range(n):
        t = t0 + i / fps
        slip = 2000.0 / fps if i in lat else 0.0
        if i in rep:
            out.append(_Rec(i, True, slip, t_start=t, write_ms=enc, enc_runq_ms=enc_runq))
            continue
        held = bool(held_every) and i % held_every != 0
        h = held_host if held else host
        out.append(_Rec(i, False, slip, h, t_start=t, cpu_ms=h * 0.8, runq_ms=0.0, blocked_ms=h * 0.2,
                        render_ms=(h + gpu) if gpu else h * 0.5, write_ms=enc, held=held, enc_runq_ms=enc_runq))
    return out[::-1]


class Run:
    """Drives a Controller one decision a second, as the engine does."""

    def __init__(self, fps: int = 60, **ctx):
        self.c = Controller(fps, wall=lambda: 1_700_000_000.0)
        self.fps = fps
        self.t = 100.0
        self.ctx = Ctx(**{"has_fx": True, "can_fps": True, **ctx})
        self.changes: list = []
        self.c.decide([], self.ctx, self.t, 1000.0 / fps)          # the first open tick: a second from here

    @property
    def out_fps(self) -> int:
        return self.c.out_fps

    def tick(self, host: float, **kw) -> object:
        """One second at this per-slot host cost (and the scene-rate floor's held slots when it is on)."""
        if "scene_rate" in self.c.steps:
            kw.setdefault("held_every", 2)
        recs = second(self.t, self.out_fps, host, **kw)
        self.t += 1.0
        ch = self.c.decide(recs, self.ctx, self.t, 1000.0 / self.out_fps)
        if ch is not None:
            self.changes.append((round(self.t - 100.0), ch.step, ch.on, ch.why))
        return ch


def test_window_means_per_slot():
    w = window(second(0.0, 60, 10.0, gpu=4.0, enc=3.0, repeats=6, late=6, held_every=2), 1000 / 60)
    assert w.slots == 60 and w.repeats == 6 and w.rendered == 54 and w.late == 6
    assert w.enc_ms == pytest.approx(3.0)
    assert w.drawn_host_ms == pytest.approx(10.0) and w.host_ms < 10.0       # held slots are cheap
    assert w.drawn_gpu_ms == pytest.approx(14.0)                              # the span past the host's submit
    w2 = window(second(0.0, 60, 10.0), 1000 / 60)                             # span inside the host: not GPU work
    assert w2.gpu_ms == 0.0 and w2.load(1000 / 60)["host"] == pytest.approx(0.6)


def test_steps_down_in_order_once_a_second_and_says_why():
    r = Run()                                                                 # effects on the bus: never trimmed
    assert r.tick(40.0) is not None and r.c.steps == ["scene_rate"]          # 40 ms in a 16.7 ms slot: host
    assert r.c.state()["text"] == "scene 30 fps: computer busy" and not r.c.state()["fx_trim"]
    assert r.tick(40.0) is None and r.tick(40.0) is None                     # (20 ms a slot with the floor) ...
    assert r.tick(40.0).step == "fps" and r.out_fps == 30                    # ... held FPS_DOWN_S: the fps step
    st = r.c.state()
    assert st["level"] == 2 and st["step"] == "fps" and st["why"] == "computer busy" and st["out_fps"] == 30
    assert st["text"] == "60 -> 30 fps + scene 15 fps: computer busy" and st["since"].endswith("Z")
    assert [c[1] for c in r.changes] == ["scene_rate", "fps"] and [c[0] for c in r.changes] == [1, 4]
    assert r.tick(30.0) is None and not r.c.state()["floor"]                  # 15 ms in 33 ms: holds
    assert r.tick(80.0) is None and r.c.state()["floor"]                      # nothing left: it stays, says so


def test_a_change_waits_a_whole_second_and_a_spike_in_one_half_is_not_held():
    r = Run()
    r.tick(25.0)
    half = second(r.t, 60, 25.0, span=0.5)
    assert r.c.decide(half, r.ctx, r.t + 0.5, 1000 / 60) is None             # not a whole second since the change
    r.t += 1.0
    spike = second(r.t, 60, 25.0, span=0.5) + second(r.t + 0.5, 60, 5.0, span=0.5)
    assert r.c.decide(spike, r.ctx, r.t + 1.0, 1000 / 60) is None and r.c.steps == ["scene_rate"]


def test_frozen_across_entry_and_exit():
    r = Run(frozen=True)
    for _ in range(5):
        assert r.tick(40.0) is None
    r.ctx.frozen = False
    assert r.tick(40.0) is None                                               # opened: a second from here
    assert r.tick(40.0).step == "scene_rate"
    r.ctx.frozen = True                                                       # the exit: nothing moves
    assert all(r.tick(1.0) is None for _ in range(40)) and r.c.steps == ["scene_rate"]


def test_skips_steps_that_cannot_help_the_busy_stage():
    r = Run(has_fx=False)                                                     # bus or no bus: the scene first
    assert r.tick(25.0).step == "scene_rate"
    r = Run(own_div=2)                                                        # GPU-bound, scene already at 1/2
    assert r.tick(1.0, gpu=20.0) is None and r.tick(1.0, gpu=20.0) is None   # (a transition's seconds, 1.26x)
    ch = r.tick(1.0, gpu=20.0)
    assert ch.step == "fps" and ch.stage == "gpu" and r.changes[-1][3] == "gpu"
    assert r.tick(1.0, gpu=40.0) is None and r.c.state()["floor"]            # 41 ms in 33 ms: nothing left
    r = Run()                                                                 # the encoder: only fps helps
    ch = r.tick(2.0, enc=20.0)                                                # (at once: no waiting on it)
    assert ch.step == "fps" and ch.stage == "enc" and r.c.state()["why"] == "encoder busy"
    r = Run(can_fps=False)                                                    # ... and not on the ffmpeg path
    assert r.tick(2.0, enc=20.0) is None and r.c.state()["floor"] and r.c.steps == []


def test_a_stream_with_frames_in_hand_waits_before_the_fps_step():
    """23 Dec, the aquarium: one second of a shared card's encoder took it 60 -> 30 fps with no frame late."""
    r = Run()
    r.c.patience_s = 4.0
    assert [r.tick(2.0, enc=20.0) for _ in range(3)] == [None] * 3 and r.out_fps == 60
    assert r.tick(2.0, enc=5.0) is None                                       # it passed: the wait starts again
    assert [r.tick(2.0, enc=20.0) for _ in range(3)] == [None] * 3
    assert r.tick(2.0, enc=20.0).step == "fps" and r.c.state()["why"] == "encoder busy"


def test_an_encoder_waiting_for_a_cpu_is_the_computer_busy():
    """21 Oct: both TVs went 60 -> 30 fps "encoder busy" with NVENC 29-46% busy; the encode thread was in the run
    queue.  At least half its time runnable-not-running: the same step, the why is the host's."""
    w = window(second(0.0, 60, 2.0, enc=20.0, enc_runq=12.0), 1000 / 60)
    assert w.enc_runq_ms == pytest.approx(12.0) and w.enc_runq == pytest.approx(0.6)
    r = Run()
    ch = r.tick(2.0, enc=20.0, enc_runq=12.0)
    st = r.c.state()
    assert ch.step == "fps" and ch.why == "host" and st["why"] == "computer busy"
    assert st["text"] == "60 -> 30 fps: computer busy" and st["load"]["enc_runq"] == pytest.approx(0.6)
    r = Run()
    ch = r.tick(2.0, enc=20.0, enc_runq=8.0)                                  # 40%: the encoder itself
    assert ch.step == "fps" and ch.why == "enc" and r.c.state()["why"] == "encoder busy"
    assert r.c.state()["load"]["enc_runq"] == pytest.approx(0.4)
    r = Run()
    ch = r.tick(40.0, enc=20.0, enc_runq=19.0)                                # the host is the busiest: as before
    assert ch.step == "scene_rate" and ch.why == "host"
    assert window([_Rec(0, False, 0.0, 1.0, write_ms=5.0)], 16.7).enc_runq == 0.0    # unreadable: 0
    r = Run(nvenc_busy=0.4)                                                   # NVENC itself 40% busy: not it
    ch = r.tick(2.0, enc=20.0, enc_runq=8.0)
    assert ch.why == "host" and r.c.state()["load"]["nvenc"] == pytest.approx(0.4)
    r = Run(nvenc_busy=0.95)                                                  # NVENC flat out: the encoder
    assert r.tick(2.0, enc=20.0, enc_runq=8.0).why == "enc"


def test_repeats_and_late_slots_count_as_overload():
    r = Run()
    assert r.tick(5.0, repeats=24).step == "scene_rate"                       # 12 of 30 slots per half
    r = Run()
    assert r.tick(5.0, repeats=8) is None                                     # 52 new frames of 60: far better than 30
    r = Run()
    assert r.tick(5.0, late=20).step == "scene_rate"                          # a third of the slots late
    r = Run()
    assert r.tick(5.0) is None and r.c.steps == []


def test_a_busy_pc_holding_up_a_few_slots_is_not_the_scenes_cost():
    """24 Dec: the bonfire (12-13 ms of a 16.7 ms frame) on a PC at 100 % CPU: one slot in ten took 50-200 ms, the
    mean read as an overload, and the scene was cut to 15 fps, which cures no stall."""
    def stalled(t0, host, gpu, every, ms):
        recs = second(t0, 60, host, gpu=gpu)
        for r in recs[::every]:
            r.host_ms, r.render_ms = ms, ms + 5.0
        return recs
    r = Run()
    for _ in range(20):
        r.t += 1.0
        assert r.c.decide(stalled(r.t - 1.0, 6.0, 7.0, 10, 120.0), r.ctx, r.t, 1000.0 / 60) is None
    assert r.c.steps == [] and r.c.load["gpu"] < 0.95
    r.t += 1.0                                                                # the work itself over the frame: stepped
    assert r.c.decide(stalled(r.t - 1.0, 6.0, 12.0, 10, 120.0), r.ctx, r.t, 1000.0 / 60).step == "scene_rate"


def test_a_scene_that_has_just_halved_its_own_rate_is_not_halved_again():
    """24 Dec: another program took a third of the P4000 for a moment; the fire went to every 2nd frame and, 0.2 s
    later, the stream to 30 fps on the second before: 15 new frames a second."""
    r = Run()
    r.ctx.own_div = 2
    assert r.tick(20.0) is None                                               # that second was at the old rate
    assert r.tick(20.0, held_every=2) is None and r.c.steps == []             # it fits now
    for _ in range(6):                                                        # and if it does not, it steps as ever
        r.tick(40.0)
    assert r.c.steps == ["fps"]


def test_steps_up_after_5_s_each_once_the_load_is_gone():
    r = Run()
    for _ in range(4):
        r.tick(40.0)
    assert r.c.steps == ["scene_rate", "fps"]
    t_last = r.changes[-1][0]
    for _ in range(40):
        r.tick(3.0)                                                           # the load went: 3 ms a slot
    ups = [c for c in r.changes if not c[2]]
    assert [u[1] for u in ups] == ["fps", "scene_rate"] and ups[0][0] == t_last + 5 and ups[1][0] == ups[0][0] + 5
    for _ in range(12):
        r.tick(3.0)
    assert r.c.steps == [] and r.c.state()["text"] == "full rate, 60 fps" and r.c.state()["level"] == 0


def test_60_is_tried_though_the_projection_says_it_will_not_fit():
    """Owner, 24 Dec: "the 30fps cap is broken. why isn't it adaptive?".  The projection is a guess: it kept a scene that
    fills its time (0.97-1.1 of a 60 fps period) at 30 for good.  Only work hopelessly over is not tried."""
    r = Run(has_fx=False, own_div=1)
    for _ in range(4):
        r.tick(40.0)
    assert r.c.steps == ["scene_rate", "fps"] and r.out_fps == 30
    t_last = r.t
    while "fps" in r.c.steps and r.t < t_last + 60:
        r.tick(35.0)                    # 17.7 ms a slot with the floor, in 33 ms (0.53) -> 1.07 at 60 fps: tried
    assert r.out_fps == 60 and r.t == t_last + 5
    r = Run(has_fx=False, own_div=1)
    for _ in range(4):
        r.tick(80.0)
    for _ in range(60):
        r.tick(56.0)                    # 28 ms a slot, 1.7 at 60 fps: could not
    assert "fps" in r.c.steps
    assert r.c.project("fps", window(second(0.0, 30, 16.2), 1000 / 30), r.ctx, 1000 / 30) == pytest.approx(0.97, 0.05)


def test_a_busy_start_does_not_hold_work_that_fits_at_30():
    """Owner, 23 Dec: "why does it stick at 30fps rather than being more ambitous".  The log fire on the P4000 took
    13.8 ms a frame: 0.83 of a 60 fps period, over the old line of 0.7, so one busy second at its start kept it at 30."""
    r = Run(has_fx=False, own_div=1)
    for _ in range(4):
        r.tick(40.0)
    assert "fps" in r.c.steps and r.out_fps == 30
    t_last = r.t
    w = window(second(0.0, 30, 13.8), 1000 / 30)
    assert r.c.project("fps", w, r.ctx, 1000 / 30) == pytest.approx(0.83, 0.02)
    while "fps" in r.c.steps and r.t < t_last + 60:
        r.tick(13.8 * 2 - 0.4)          # (tick's ms are a full-rate slot's: 13.8 a slot, as measured, with the floor)
    assert r.out_fps == 60 and r.t == t_last + 5


def test_a_try_at_60_that_fails_waits_twice_as_long_up_to_80_s():
    r = Run(has_fx=False, own_div=1)
    c = r.c
    waits = []
    for _ in range(7):
        while "fps" not in c.steps:
            r.tick(80.0)                # far too much at 60
        on = r.t
        while "fps" in c.steps:
            r.tick(3.0)                 # and nothing at 30: tried again
        waits.append(r.t - on)
    assert waits == pytest.approx([5, 10, 20, 40, 80, 80, 80], abs=1.0)


def test_scene_rate_projection_uses_the_drawn_slots():
    c = Controller(60)
    ctx = Ctx(own_div=1)
    w = window(second(0.0, 60, 14.0, held_every=2, held_host=0.5), 1000 / 60)
    assert c.project("scene_rate", w, ctx, 1000 / 60) == pytest.approx(14.0 / (1000 / 60), 0.01)
    assert c.project("scene_rate", w, Ctx(own_div=3), 1000 / 60) < 0.5      # the scene is that slow by itself


def test_a_transition_s_few_seconds_take_the_scene_rate_only_and_a_lasting_load_the_fps():
    """1 Dec: a 3 s crossfade drew two scenes; scene_rate came on, fps a second later, then held 30+ s (both TVs ~40
    fps, stalls at each step).  Now the fps step for a busy GPU or host waits FPS_DOWN_S of overload since the last
    change; a second that is not overloaded starts the wait again."""
    r = Run()
    assert r.tick(1.0, gpu=20.0).step == "scene_rate"                         # the crossfade's first second
    assert r.tick(1.0, gpu=19.0) is None and r.tick(1.0, gpu=18.0) is None   # still both scenes: rides it out
    assert r.tick(1.0, gpu=6.0) is None and r.c.steps == ["scene_rate"]     # the transition is over
    assert r.tick(1.0, gpu=20.0) is None and r.tick(1.0, gpu=20.0) is None   # overloaded again: the wait restarts
    assert r.c.steps == ["scene_rate"]
    assert r.tick(1.0, gpu=20.0).step == "fps" and r.c.steps == ["scene_rate", "fps"]
    assert dg.FPS_DOWN_S == 3.0
    r = Run()                                                                 # a heavy overload: at once
    assert r.tick(1.0, gpu=80.0).step == "scene_rate"
    ch = r.tick(1.0, gpu=80.0)                                                # 40 ms a slot with the floor: 2.4x
    assert ch.step == "fps" and ch.why == "gpu" and [c[0] for c in r.changes] == [1, 2]


def test_a_failed_step_up_doubles_its_wait_and_a_settled_one_resets():
    r = Run(has_fx=False, can_fps=False)
    r.tick(25.0)
    assert r.c.steps == ["scene_rate"]
    for _ in range(10):
        r.tick(3.0)
    assert r.c.steps == []                                                   # off after 5 s
    r.tick(25.0)                                                             # back on at once: failed
    assert r.c.steps == ["scene_rate"] and r.c.mult["scene_rate"] == 2 and r.c.failed_ups == 1
    on_at = r.t
    while r.c.steps:
        r.tick(3.0)
    assert r.t - on_at == pytest.approx(10.0)                                # the wait doubled
    for _ in range(int(dg.SETTLE_S) + 1):
        r.tick(3.0)
    r.tick(25.0)
    assert r.c.mult["scene_rate"] == 1                                       # it had stayed off: from 1x again
    assert r.c.state()["up_wait_s"]["scene_rate"] == 5.0


def test_drop_and_the_off_state():
    r = Run()
    for _ in range(4):
        r.tick(40.0)
    ch = r.c.drop("fps", r.t)
    assert ch.step == "fps" and not ch.on and r.out_fps == 60 and r.c.steps == ["scene_rate"]
    assert r.c.drop("fps", r.t) is None
    off = dg.off_state(60)
    assert off["mode"] == "off" and off["level"] == 0 and off["out_fps"] == 60 and not off["fx_trim"]
    assert dg.text(["scene_rate"], "gpu", 60) == "scene 30 fps: GPU busy" and dg.text(["fps"], "host", 60) == \
        "60 -> 30 fps: computer busy"
    assert dg.STEPS == ("scene_rate", "fps")


# -- the scene-rate floor and the fps step in the layer tree ----------------------------------------------------------
class Src:
    name = "scene"

    def __init__(self):
        self.rendered = []

    def render(self, t, dt, out):
        self.rendered.append(round(t, 4))
        out[...] = len(self.rendered)


class Pool:
    def acquire(self):
        return np.zeros((2, 2, 4), np.uint8)

    def release(self, b):
        pass


def test_rate_floor_draws_every_2nd_slot_and_counts_output_slots_with_a_step():
    src = Src()
    lay = SourceLayer(src, 0.0)
    fc = FrameCtx(0, 60, Pool())
    out = np.zeros((2, 2, 4), np.uint8)
    fc.rate_floor = 2
    for n in range(8):
        fc.n = n
        lay.render(fc, out)
    assert len(src.rendered) == 4 and lay.div_now == 2 and lay.rate_div == 1   # the scene's own divider untouched
    fc.step = 2                                                                # 30 fps output, ids +2
    for n in range(8, 24, 2):
        fc.n = n
        lay.render(fc, out)
    assert src.rendered[4:] == [round(n / 60, 4) for n in (10, 14, 18, 22)]   # every 2nd slot, on the 60 Hz grid
    fc.rate_floor = 1
    fc.n = 24
    lay.render(fc, out)
    assert src.rendered[-1] == round(24 / 60, 4) and lay.hold is None


# -- the engine's fps step: frame ids, fMP4 durations, Reconfigure ----------------------------------------------------
class Capture(EngineListener):
    def __init__(self):
        self.media, self.degrade = [], []

    def on_encoder_config(self, cfg, config_msg, init_msg):
        self.config = config_msg

    def on_media(self, frame_id, key, msg):
        self.media.append((frame_id, key, msg))

    def on_degrade(self, info):
        self.degrade.append(info)


def trun(msg: bytes) -> tuple[int, int]:
    """(tfdt, sample duration) of one media message."""
    frag = msg[6:]
    i = frag.index(b"tfdt")
    tfdt = struct.unpack(">Q", frag[i + 8:i + 16])[0]
    j = frag.index(b"trun")
    dur = struct.unpack(">I", frag[j + 16:j + 20])[0]
    return tfdt, dur


class ReconfNvc(FakeNvc):
    """FakeNvc plus Reconfigure (the probe on the P4000: GetEncodeReconfigureParams, Reconfigure -> True), and packet
    timestamps that are the encoder's own input count, as PyNvVideoCodec 2.2.3's are (whatever inputTimeStamp says)."""

    def __init__(self, seq, pkts):
        super().__init__(seq, pkts)
        self.reconf, outer = [], self
        create = self.CreateEncoder

        def create2(*a, **kw):
            e = create(*a, **kw)
            encode, count = e.Encode, iter(range(10**9))

            def counted(frame, pp):
                out = encode(frame, pp)
                return [{**x, "timestamp": next(count)} for x in out]
            e.Encode = counted

            def params():
                return types.SimpleNamespace(frameRateNum=int(e.kw["fps"]), frameRateDen=1)

            def reconfigure(rp):
                outer.reconf.append((len(e.queue), rp.frameRateNum))
                return True
            e.GetEncodeReconfigureParams, e.Reconfigure = params, reconfigure
            return e
        self.CreateEncoder = create2


def test_fps_step_keeps_ids_on_the_grid_doubles_durations_and_reconfigures(monkeypatch):
    meta, seq, pkts = fixture()
    pkts = [(i, 3 if i % 60 == 0 else 1, pkts[i % len(pkts)][2]) for i in range(80)]
    nvc = ReconfNvc(seq, pkts)
    monkeypatch.setitem(sys.modules, "PyNvVideoCodec", nvc)
    lis = Capture()
    e = Engine(profile=PROFILES["hevc-2160p60"], gpu=0, post=lambda fn, *a: fn(*a), listener=lis, name="s-t")
    e.w, e.h = meta["w"], meta["h"]
    e.ctx = types.SimpleNamespace(cp=FakeCp(), stream=types.SimpleNamespace(ptr=1))
    gpu = e._gpu_enc = e.pipeline = e._make_gpu_encoder()
    assert gpu.opts["level"] == "5.1" and gpu.opts["tier"] == "main" and gpu.opts["vbvbufsize"] == "40000000"
    slot = _Slot(0, None, None, dev=Dev(np.zeros(8, np.uint8)), surface=object())
    ids = list(range(0, 10)) + list(range(10, 30, 2)) + list(range(30, 40))   # 60 fps, 30 fps from id 10, 60 from 30
    for n in ids:
        step = 2 if 10 <= n < 30 else 1
        if step != 1:
            e._steps[n] = step
        e._submit(n, slot, step)
    assert nvc.reconf == [(3, 30), (3, 60)] and gpu.reconfigures == 2 and e.reconfigure_ms is not None
    got = [(fid, *trun(m)) for fid, _, m in lis.media]
    assert [g[0] for g in got] == ids[:len(got)]
    for (f0, t0, d0), (f1, t1, _) in zip(got, got[1:]):
        assert t0 == f0 * (TIMESCALE // 60) and t0 + d0 == t1              # contiguous on the 60 Hz grid
    assert {d for f, _, d in got if 10 <= f < 30} == {3000} and {d for f, _, d in got if f < 10} == {1500}
    assert [n for n in range(0, 61, 2) if e._idr_due(n)] == [0, 60]          # the GOP grid still lands at step 2


def test_boundary_applies_the_fps_step_on_an_even_id_and_drops_it_on_a_fallback():
    lis = Capture()
    e = Engine(profile=PROFILES["hevc-2160p60"], gpu=0, post=lambda fn, *a: fn(*a), listener=lis, name="s-t")
    e.degrade = Controller(60)
    e.ctx = types.SimpleNamespace(fps=60)
    fc = FrameCtx(0, 60, Pool())
    e._step_want = 2
    e._degrade_boundary(fc, 7)
    assert e.step == 1                                                        # odd id: not yet
    e._dg_next = 1e18
    e._degrade_boundary(fc, 8)
    assert e.step == 2 and fc.step == 2 and e.ctx.fps == 30 and e.summary()["out_fps"] == 30
    e.degrade.steps = ["fps"]
    e._fps_lost = "NVENC failed"
    e._degrade_boundary(fc, 10)
    assert e.step == 1 and e.degrade.steps == [] and lis.degrade[-1]["out_fps"] == 60


def test_the_fps_step_for_a_busy_gpu_or_the_room_keeps_the_stream_and_repeats_planned_slots():
    """1 Dec: each NVENC Reconfigure moved the hold-back 54 -> 100 ms and back and the TV pages stalled or jumped.
    A busy GPU or host, or the room's floor: the picture renders every 2nd frame id at an unchanged stream (no
    Reconfigure, 60 fps out, the media backlog at 60); only an encoder that cannot keep up gets the real step."""
    lis = Capture()
    e = Engine(profile=PROFILES["hevc-2160p60"], gpu=0, post=lambda fn, *a: fn(*a), listener=lis, name="s-t")
    e.degrade = Controller(60)
    e.degrade.frozen = False
    e.ctx = types.SimpleNamespace(fps=60)
    e._gpu_enc = object()                                                     # the GPU-encode path: the fps step can
    fc = FrameCtx(0, 60, Pool())
    e._dg_next = 1e18
    e.set_room_degrade(["fps"], "in step with north-screen (GPU busy)")
    e._degrade_boundary(fc, 7)                                                # any id: the stream does not change
    assert e._half and e.step == 1 and fc.step == 2 and e.ctx.fps == 30 and e.summary()["out_fps"] == 60
    st = lis.degrade[-1]
    assert st["out_fps"] == 60 and st["fps_mode"] == "repeat" and st["text"].startswith("60 -> 30 fps")
    e.set_room_degrade([], None)
    e._degrade_boundary(fc, 9)
    assert not e._half and e.step == 1 and fc.step == 1 and e.ctx.fps == 60
    e.degrade.steps = ["fps"]                                                 # its own step, the GPU busy
    e._fps_real = False
    e._apply_steps(fc, 11)
    assert e._half and e.step == 1 and fc.step == 2 and e.degrade_state()["out_fps"] == 60
    e._fps_real = True                                                        # NVENC itself behind: the real step
    e._apply_steps(fc, 13)
    assert not e._half and e._step_want == 2 and e.step == 1                  # odd id: lands on the next even one
    e._apply_steps(fc, 14)
    assert e.step == 2 and fc.step == 2 and e.degrade_state()["fps_mode"] == "encoder"
    assert e.degrade_state()["out_fps"] == 30
    # planned repeats are neither load nor overload for the controller
    for n in range(20, 26):
        e._keep(_Rec(n, n % 2 == 1, 0.0, None if n % 2 else 2.0, t_start=1000.0 + n / 60, planned=n % 2 == 1))
    got = e._records_since(1000.0)
    assert [r.n for r in got] == [24, 22, 20]
    e._half, e._last_slot, e._last_drawn_n = True, object(), 30               # the render loop's slot choice
    assert e._planned_repeat(31, 2) and not e._planned_repeat(32, 2)        # every 2nd id renders
    assert not e._planned_repeat(33, 2)                                     # 32 went out late (a repeat): 33 renders
    e._half = False
    assert not e._planned_repeat(31, 2)


def test_engine_reports_degrade_and_the_off_switch():
    e = Engine(profile=PROFILES["hevc-2160p30"], gpu=0, post=lambda fn, *a: fn(*a), listener=Capture())
    s = e.summary()
    assert s["degrade"]["mode"] == "on" and s["out_fps"] == 30 and s["fps_steps"] == 0
    e.degrade_mode = "off"
    assert e.summary()["degrade"]["mode"] == "off"


# -- the SPS pin and the level -----------------------------------------------------------------------------------------
def _retime(sps: bytes, time_scale: int) -> bytes:
    rbsp = bytearray(bs.unescape_rbsp(sps[2:]))
    pos: dict = {}
    bs._hevc_sps(bs.BitReader(bytes(rbsp)), bs._hvcc_rec(), pos)
    t = pos["timing"] + 32
    for i in range(32):
        bit = (time_scale >> (31 - i)) & 1
        p = t + i
        rbsp[p >> 3] = (rbsp[p >> 3] & ~(1 << (7 - (p & 7)))) | (bit << (7 - (p & 7)))
    return sps[:2] + bs.escape_rbsp(bytes(rbsp))


def test_an_inband_sps_that_differs_only_in_timing_is_sent_as_the_records():
    meta, seq, pkts = fixture()
    nals = bs.annexb_nals(seq)
    sps = next(n for n in nals if bs.hevc_nal_type(n) == bs.HEVC_SPS)
    other = _retime(sps, 12345)
    assert other != sps and bs.hevc_sps_same_but_timing(sps, other)
    lvl = bytearray(sps)
    lvl[3] ^= 0x20                                                            # the tier flag: a real change
    assert not bs.hevc_sps_same_but_timing(sps, bytes(lvl))
    mux = bs.HevcAnnexB(meta["w"], meta["h"], COLR)
    mux.on_param_sets(seq)
    pinned = mux._pin
    idr = bs.annexb_nals(pkts[0][2])
    assert any(bs.hevc_nal_type(n) == bs.HEVC_SPS for n in idr)
    for repl, want_pinned in ((other, True), (bytes(lvl), False)):
        au = b"".join(b"\x00\x00\x00\x01" + (repl if bs.hevc_nal_type(n) == bs.HEVC_SPS else n) for n in idr)
        sample, _ = mux.sample(au)
        got = [n for n in bs.split_length_prefixed(sample) if bs.hevc_nal_type(n) == bs.HEVC_SPS][0]
        assert (got == pinned) is want_pinned
    assert mux.pinned_sps == 1


def test_the_60p_profile_holds_level_5_1_main_tier_on_both_paths():
    p = PROFILES["hevc-2160p60"]
    assert (p.bitrate, p.vbv_s, p.level) == ("40M", 1.0, "5.1")
    args = p.encoder_args()
    assert args[args.index("-bufsize") + 1] == "40000000" and args[args.index("-level") + 1] == "5.1" \
        and args[args.index("-tier") + 1] == "main"
    assert "-bufsize" not in PROFILES["hevc-2160p30"].encoder_args()        # 30p unchanged
    q = at_fps(PROFILES["hevc-2160p30"].with_trc("bt709"), 60)
    assert q.name == "hevc-2160p60" and q.color_trc == "bt709" and at_fps(q, 30).name == "hevc-2160p30"


# -- the session: session.degrade, /api/sessions, the panel's line, the media backlog ---------------------------------
from .test_sessions import AUTH, MANAGER, client, create  # noqa: E402,F401 (fixture)


async def test_the_session_reports_a_step_and_never_trims_the_effects(client, monkeypatch):  # noqa: F811
    monkeypatch.setattr(client.app[MANAGER].switches, "fps", lambda screen: 60)   # not the shipped file's rate
    _, s = await create(client, profile="hevc-2160p60")
    assert s.profile.fps == 60
    s.engine.root = None                                                     # (the fake engine has no layer tree)
    c = Controller(60, wall=lambda: 1_700_000_000.0)
    c.steps, c.why, c.since = ["scene_rate"], "gpu", 1_700_000_000.0
    s.on_degrade(c.state())
    ev = [e for e in s.mgr.events.history if e["type"] == "session.degrade"][-1]
    assert ev["session"] == s.id and ev["level"] == 1 and ev["step"] == "scene_rate" and ev["why"] == "GPU busy"
    assert ev["text"] == "scene 30 fps: GPU busy" and ev["since"] == "2023-11-14T22:13:20.000Z"
    assert not hasattr(s.fx_director, "trim_max")                            # the effects are never trimmed
    summ = (await (await client.get(f"/api/sessions/{s.id}", headers=AUTH)).json())
    assert summ["degrade"]["level"] == 1 and summ["degrade"]["text"] == "scene 30 fps: GPU busy"
    body = await (await client.get(f"/api/sessions/{s.id}/hud", headers=AUTH)).json()
    i = body["lines"].index("scene 30 fps: GPU busy")
    assert i in body["warn"]
    c.steps = ["scene_rate", "fps"]
    s.on_degrade(c.state())
    assert s.media.fps == 30 and s.degrade["out_fps"] == 30
    from stream_service.hud import build_lines
    lines, warn = build_lines(s, time.monotonic())
    assert lines[lines.index("60 -> 30 fps + scene 15 fps: GPU busy")]
    c.steps = []
    s.on_degrade(c.state())
    lines, _ = build_lines(s, time.monotonic())
    assert s.media.fps == 60 and not any("busy" in x for x in lines)
