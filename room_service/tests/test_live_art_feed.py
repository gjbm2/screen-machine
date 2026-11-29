"""live_art_feed.py + the art route: the ClipCycle port (clip_cycle, shared with the renderer), the TV's art pick, the
feed's change-only work (a still's capture skipped during a cut), the light mask (the TV's, quantised; a mask-only
change redone only for the show's value), a clip's descriptor (the renderer plays it on its GPU) and the
GET /api/v1/screens/{id}/art contract. Fakes for Chrome and ffprobe; a fake Flask over real HTTP for the HEADs."""

from __future__ import annotations

import asyncio
import json
import time
from email.utils import formatdate
from types import SimpleNamespace

import pytest
from aiohttp import ClientSession, web
from aiohttp.test_utils import TestClient, TestServer

import clip_cycle as cc
from room_service import live_art, live_art_feed as laf
from room_service.config import RoomConfig
from room_service.mask import MaskPusher, MaskValue

D = 10.0
CRUISE = D / 0.6 - (1.5 * 0.065 + 2.5 * (0.6 + 0.065) / 2) - 2.5      # ClipCycle's playUntil, by hand: 13.2379
T_HOLD = 1.5 + 2.5 + CRUISE + 2.5                                       # 19.7379
T_XFADE = T_HOLD + 4.0
CYCLE = T_XFADE + 8.0 + 2.0                                              # 33.7379


# -- the ClipCycle port -----------------------------------------------------------------------------------------

def test_timeline_matches_clipcycle_by_hand():
    tl = cc.ClipTimeline(D)
    assert tl.cruise_s == pytest.approx(13.2379167, abs=1e-6)
    assert (tl.t_hold, tl.t_crossfade, tl.cycle) == pytest.approx((T_HOLD, T_XFADE, CYCLE))
    hand = {
        0.0: 0.0,
        1.0: 0.065,                                                   # primer: 0.065x
        1.5: 0.0975,                                                  # end of primer
        2.75: 0.0975 + 0.065 * 1.25 + 0.535 * 2.5 * (2 * 0.5 ** 3 / 3),   # mid ease-in: 0.290208
        4.0: 0.0975 + 2.5 * 0.3325,                                   # ease-in done: 0.92875
        10.0: 0.92875 + 0.6 * 6,                                      # cruise at 0.6x: 4.52875
        4.0 + CRUISE + 1.25: 0.92875 + 0.6 * CRUISE + 0.75 - 0.535 * 2.5 / 12,   # mid ease-out: 9.510042
        T_HOLD: D - 0.29725,                                          # where the clip stops: 9.70275
        T_HOLD + 3.9: D - 0.29725,                                    # held on that frame
        T_XFADE + 5: D - 0.29725,                                     # the video stays there under the fade
    }
    for t, m in hand.items():
        assert tl.media_time(t) == pytest.approx(m, abs=1e-6), t
    assert tl.media_time(CYCLE + 1.0) == pytest.approx(0.065)        # wraps: the next cycle
    assert tl.first_frame_weight(T_XFADE - 0.01) == 0.0
    assert tl.first_frame_weight(T_XFADE + 4.0) == pytest.approx(0.5, abs=1e-6)          # symmetric easing
    assert tl.first_frame_weight(T_XFADE + 8 * 0.3390625) == pytest.approx(0.15625, abs=1e-6)   # bezier s=0.25
    assert tl.first_frame_weight(T_XFADE + 8.5) == 1.0               # restart delay: the first frame
    assert tl.phase_of(0.0) == 0.0
    assert tl.phase_of(0.065) == pytest.approx(1.0, abs=1e-6)
    assert tl.phase_of(4.52875) == pytest.approx(10.0, abs=1e-6)
    assert tl.phase_of(99.0) == pytest.approx(T_HOLD, abs=1e-6)       # past the stop: the hold's start


def test_short_clip_has_no_cruise_and_stops_at_its_end():
    tl = cc.ClipTimeline(1.0)
    assert tl.cruise_s == 0.0 and tl.cycle == pytest.approx(20.5)
    assert tl.media_time(6.4) == 1.0 and tl.media_time(10) == 1.0


def test_sample_is_the_frame_the_tv_shows():
    tl = cc.ClipTimeline(D)
    assert tl.sample(0.0, 24.0, 240) == (0, 0.0)
    assert tl.sample(10.0, 24.0, 240) == (108, 0.0)                    # floor(4.52875 * 24)
    assert tl.sample(T_HOLD + 1, 24.0, 240) == (232, 0.0)             # holdFinal: floor(9.70275 * 24)
    i, w = tl.sample(T_XFADE + 4.0, 24.0, 240)
    assert i == 232 and w == pytest.approx(0.5, abs=1e-6)             # the held frame under the fade
    assert tl.sample(T_XFADE + 8.5, 24.0, 240) == (0, 1.0)           # restart delay: the first frame itself
    assert tl.sample(CYCLE + 10.0, 24.0, 240) == (108, 0.0)            # the next cycle
    assert cc.frame_index(99.0, 24.0, 240) == 239 and cc.frame_index(-1.0, 24.0, 240) == 0


# -- the TV's art pick ------------------------------------------------------------------------------------------

def h(lm: float | None, etag: str | None = None, length: str = "10") -> tuple[int, dict]:
    if lm is None:
        return 404, {}
    return 200, {"lm": formatdate(lm, usegmt=True), "etag": etag, "len": length}


def test_choose_art_like_use_file_polling():
    pick = lambda **kw: laf.choose_art("s", {"jpg": kw.get("jpg", h(None)), "JPG": kw.get("JPG", h(None)),
                                             "mp4": kw.get("mp4", h(None))})
    assert pick() is None
    assert pick(jpg=h(100), mp4=h(50)).ext == "jpg"
    assert pick(jpg=h(100), mp4=h(100)).ext == "mp4"                  # ties: mp4 first
    assert pick(jpg=h(100), JPG=h(100)).ext == "JPG"                  # then JPG
    a = pick(jpg=h(100, '"e1"'))
    assert a.base_url == "/output/s.jpg?t=100000" and a.kind == "image" and a.ident == 'jpg|"e1"'
    assert pick(jpg=h(100, '"e2"')).ident != a.ident                  # same second, new file: new identity
    assert pick(jpg=h(100, None, "10")).ident != pick(jpg=h(100, None, "11")).ident   # no ETag: LM + length
    assert laf.choose_art("s", {"jpg": None, "JPG": h(None), "mp4": h(None)}) is laf.UNKNOWN   # a HEAD failed


# -- the feed ---------------------------------------------------------------------------------------------------

class FakeFlask:
    def __init__(self) -> None:
        self.files: dict[str, dict] = {}
        self.heads = 0

    async def head(self, request: web.Request) -> web.Response:
        self.heads += 1
        f = self.files.get(request.match_info["name"])
        if f is None:
            return web.Response(status=404)
        return web.Response(status=200, headers={"Last-Modified": formatdate(f["lm"], usegmt=True),
                                                 "ETag": f["etag"]})


class FakeCapturer:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict, tuple]] = []
        self.delay = 0.0
        self.fail = False

    async def capture(self, sid, state, vp):
        self.calls.append((sid, state, vp))
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.fail:
            raise RuntimeError("page crashed")
        return b"\xff\xd8 still %d" % len(self.calls)

    async def close(self):
        pass


class FakeProber:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.delay = 0.0
        self.fail = False

    async def probe(self, path):
        self.calls.append(path)
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.fail:
            raise RuntimeError("ffprobe rc=1: moov atom not found")
        return {"duration": D, "fps": 24.0, "nb_frames": 240, "width": 1280, "height": 720, "matrix": "bt709",
                "full_range": False}


class FakeCtl:
    def __init__(self, sid: str, live: bool = True) -> None:
        self.id = sid
        self.cfg = SimpleNamespace(live_enabled=live, profile="hevc-2160p60")
        self.phase, self._handshake, self._shot, self.session = "idle", None, None, None
        self.layer, self.desired, self.kiosk_state = "art", "art", None

    def _render_size(self, profile):
        return {"width": 640, "height": 360}


class FakeScreens:
    def __init__(self, *ctls: FakeCtl) -> None:
        self.controllers = {c.id: c for c in ctls}

    def get(self, sid):
        return self.controllers.get(sid)


class FakeMask:
    """svc.mask as MaskPusher / MaskArbiter: `pushed` (what the pages show), `latest` (last fetched from Flask),
    status(sid) = the pushed value else the last fetched, the room-wide sensor_mask suspension and the screen's
    sensor hold."""

    def __init__(self) -> None:
        self.pushed: dict[str, dict] = {}
        self.latest: dict[str, dict] = {}
        self.suspended = False
        self.held: set[str] = set()

    def status(self, sid):
        v = self.pushed.get(sid) or self.latest.get(sid) or {"brightness": None, "warm_hex": None, "warm_alpha": None}
        return {**v, "suspended": self.suspended, "held": sid in self.held}


DIM = {"brightness": 0.4, "warm_hex": "#FFC871", "warm_alpha": 0.1}


@pytest.fixture
async def rig(tmp_path):
    flask = FakeFlask()
    fapp = web.Application()
    fapp.router.add_route("HEAD", "/output/{name}", flask.head)
    fsrv = TestServer(fapp, host="127.0.0.1")
    await fsrv.start_server()
    cfg = RoomConfig()
    cfg.flask_url = str(fsrv.make_url("")).rstrip("/")
    cfg.art_page_base = "http://127.0.0.1:5000"
    cfg.state_dir = tmp_path
    http = ClientSession()
    svc = SimpleNamespace(cfg=cfg, http=http, screens=FakeScreens(FakeCtl("devtest"), FakeCtl("north-screen"),
                                                                   FakeCtl("plain", live=False)), mask=FakeMask())
    cfg.output_dir = tmp_path / "output"
    cap, probe = FakeCapturer(), FakeProber()
    feed = laf.LiveArtFeed(svc, capturer=cap, prober=probe, tick_s=0.02)
    yield SimpleNamespace(flask=flask, svc=svc, feed=feed, cap=cap, probe=probe, cfg=cfg, mask=svc.mask)
    await feed.close()
    await http.close()
    await fsrv.close()


async def until(pred, timeout=3.0, what="condition"):
    t0 = time.monotonic()
    while not pred():
        if time.monotonic() - t0 > timeout:
            raise AssertionError(f"timed out waiting for {what}")
        await asyncio.sleep(0.01)


async def test_still_captured_once_per_publish_with_the_tvs_mask(rig):
    rig.mask.pushed["devtest"] = {"brightness": 0.5512, "warm_hex": "#ffc871", "warm_alpha": 0.1}
    rig.flask.files["devtest.jpg"] = {"lm": 1000, "etag": '"a"'}
    await rig.feed.start()
    await until(lambda: len(rig.cap.calls) == 1, what="first capture")
    await asyncio.sleep(0.2)                                           # ~10 ticks, nothing changed
    assert len(rig.cap.calls) == 1
    sid, state, vp = rig.cap.calls[0]
    assert sid == "devtest" and vp == (640, 360)
    assert state["mask"] == {"brightness": 0.55, "warm_hex": "#FFC871", "warm_alpha": 0.1}   # quantised to 0.005
    assert state["flags"] == {"nomask": False, "nocolour": False, "fit": "fit"} and state["kind"] == "image"
    assert rig.feed.status()["devtest"]["mask"] == "m110FFC871020"
    assert state["base_url"].startswith("/output/devtest.jpg?t=1000000&v=")
    first = rig.feed.lookup("devtest")
    assert first.status == "ok" and first.kind == "still" and first.body.startswith(b"\xff\xd8")
    rig.flask.files["devtest.jpg"] = {"lm": 1000, "etag": '"b"'}       # republished within the same second
    await until(lambda: len(rig.cap.calls) == 2, what="recapture")
    assert rig.cap.calls[1][1]["base_url"] != state["base_url"]       # a new URL: Chrome can't reuse the old
    await until(lambda: rig.feed.lookup("devtest").etag != first.etag, what="new frame")
    assert rig.feed.lookup("plain").status == "off"                   # not live-enabled: no feed
    assert rig.feed.lookup("north-screen").status == "no_art"         # no /output file at all


# -- the light mask ---------------------------------------------------------------------------------------------

def test_mask_key_quantises_and_mask_factors_follow_the_page():
    k = laf.mask_key({"brightness": 0.5512, "warm_hex": "#ffb070", "warm_alpha": 0.3011})
    assert k == (110, "#FFB070", 60)
    assert laf.mask_of(k) == {"brightness": 0.55, "warm_hex": "#FFB070", "warm_alpha": 0.3}
    assert laf.mask_key({"brightness": 0.5524, "warm_hex": "#FFB070", "warm_alpha": 0.3024}) == k   # noise: same
    assert laf.mask_key({"brightness": 0.5526, "warm_hex": "#FFB070", "warm_alpha": 0.3}) == (111, "#FFB070", 60)
    assert laf.mask_key({"brightness": 0.55, "warm_hex": "#FFB071", "warm_alpha": 0.3})[1] == "#FFB071"   # exact
    assert laf.mask_key(None) == laf.mask_key({"brightness": None}) == (200, "#FFFFFF", 0)   # unknown: neutral
    assert laf.mask_key({"brightness": -1, "warm_hex": "red", "warm_alpha": 1.7}) == (0, "#FFFFFF", 200)   # clamps
    assert laf.mask_tag(k) == "m110FFB070060"
    # The page: black at opacity 1 - b, then warm_hex multiplied in at opacity a: in * b * (1 - a + a * W).
    f = laf.mask_factors({"brightness": 0.55, "warm_hex": "#FFB070", "warm_alpha": 0.3})
    assert f == pytest.approx((0.55, 0.55 * (0.7 + 0.3 * 0xB0 / 255), 0.55 * (0.7 + 0.3 * 0x70 / 255)))
    assert f == pytest.approx((0.55, 0.498882, 0.457471), abs=1e-6)
    assert laf.mask_factors(laf.NEUTRAL_MASK) == (1.0, 1.0, 1.0)
    assert laf.mask_factors({"brightness": 1.0, "warm_hex": "#FFFFFF", "warm_alpha": 0.8}) == (1.0, 1.0, 1.0)


async def test_mask_sources_are_ranked_and_a_held_value_is_latched(rig):
    """A room restart mid-show: the suspension is restored, nothing is ever pushed while it lasts, and the page
    follows Flask's /mask by itself (it polls until a value is pushed on its connection), so both fallbacks move."""
    m = MaskPusher(rig.cfg, None, None, is_frozen=lambda s: False)    # the real one: status() = pushed else latest
    rig.svc.mask = m
    st = laf._Screen("devtest", rig.svc.screens.controllers["devtest"])
    assert rig.feed._mask_now(st) == (None, False)                     # nothing known yet
    m.latest["devtest"] = MaskValue(0.62, "#FFD6A0", 0.05)
    assert rig.feed._mask_now(st) == ((124, "#FFD6A0", 10), False)     # Flask's last fetched value
    st.ctl.kiosk_state = {"mask": {"brightness": 0.2, "warm_hex": "#FFC871", "warm_alpha": 0.1}}
    assert rig.feed._mask_now(st) == ((40, "#FFC871", 20), False)      # what the page draws beats the fetch
    m.set_suspended(True)
    assert m.status("devtest")["brightness"] == 0.62 and m.pushed == {}
    assert rig.feed._mask_now(st) == ((40, "#FFC871", 20), True)
    st.ctl.kiosk_state = {"mask": {"brightness": 0.3, "warm_hex": "#FFD0A0", "warm_alpha": 0.1}}
    m.latest["devtest"] = MaskValue(0.5, "#FFD6A0", 0.05)
    assert rig.feed._mask_now(st) == ((40, "#FFC871", 20), True)       # latched: the moving values are ignored
    m.pushed["devtest"] = MaskValue(**DIM)                             # a push is a better source: taken once
    assert rig.feed._mask_now(st) == ((80, "#FFC871", 20), True)
    m.pushed["devtest"] = MaskValue(**{**DIM, "brightness": 0.3})
    assert rig.feed._mask_now(st) == ((80, "#FFC871", 20), True)
    m.set_suspended(False)                                             # the hold ends: the push again
    assert rig.feed._mask_now(st) == ((60, "#FFC871", 20), False) and st.latch is None
    # Latched in an empty start (nothing known: None), then the first value seen.
    st.ctl.kiosk_state, m.latest, m.pushed = None, {}, {}
    m.set_suspended(True)
    assert rig.feed._mask_now(st) == (None, True)
    m.latest["devtest"] = MaskValue(0.62, "#FFD6A0", 0.05)
    assert rig.feed._mask_now(st) == ((124, "#FFD6A0", 10), True)
    m.latest["devtest"] = MaskValue(0.7, "#FFD6A0", 0.05)
    assert rig.feed._mask_now(st)[0] == (124, "#FFD6A0", 10)
    # A sensor hold's latch is retaken when the show's suspension starts.
    m.set_suspended(False)
    assert rig.feed._mask_now(st)[1] is False and st.latch is None
    fake = rig.svc.mask = FakeMask()
    fake.pushed["devtest"], fake.held = dict(DIM), {"devtest"}
    assert rig.feed._mask_now(st) == ((80, "#FFC871", 20), True)
    fake.pushed["devtest"] = {**DIM, "brightness": 0.3}                # (the Flask tier pushes under a sensor hold)
    assert rig.feed._mask_now(st)[0] == (80, "#FFC871", 20)
    fake.suspended = True
    assert rig.feed._mask_now(st)[0] == (60, "#FFC871", 20)


async def test_restart_mid_show_moving_fallback_keeps_the_clips_first_value(rig):
    m = MaskPusher(rig.cfg, None, None, is_frozen=lambda s: False)
    m.set_suspended(True)                                              # restored from sensor_mask.json
    rig.svc.mask = m
    ctl = rig.svc.screens.controllers["devtest"]
    ctl.layer = "live"
    ctl.kiosk_state = {"mask": {"brightness": 0.4, "warm_hex": "#FFC871", "warm_alpha": 0.1}}
    m.latest["devtest"] = MaskValue(0.62, "#FFD6A0", 0.05)
    rig.probe.delay = 0.3
    rig.flask.files["devtest.mp4"] = {"lm": 2000, "etag": '"m"'}
    await rig.feed.start()
    st = rig.feed.screens["devtest"]
    t0 = time.monotonic()
    while time.monotonic() - t0 < 1.5:                                 # both fallbacks drift every 50 ms
        b = 0.4 + 0.01 * ((time.monotonic() - t0) // 0.05)
        ctl.kiosk_state = {"mask": {"brightness": b, "warm_hex": "#FFC871", "warm_alpha": 0.1}}
        m.latest["devtest"] = MaskValue(b + 0.2, "#FFD6A0", 0.05)
        await asyncio.sleep(0.05)
    assert isinstance(st.committed, laf.ClipDesc) and st.have[2] == (80, "#FFC871", 20)   # the first value
    assert len(rig.probe.calls) == 1
    s = rig.feed.lookup("devtest")
    assert s.status == "ok" and s.kind == "clip" and json.loads(s.body)["mask_tag"] == "m080FFC871020"


async def test_mask_only_change_waits_in_normal_and_is_redone_when_held(rig):
    m, calls = rig.mask, rig.cap.calls
    m.pushed["devtest"] = dict(DIM)
    rig.flask.files["devtest.jpg"] = {"lm": 1000, "etag": '"a"'}
    await rig.feed.start()
    await until(lambda: rig.feed.status()["devtest"]["mask"] == "m080FFC871020", what="first capture")
    first = rig.feed.lookup("devtest").etag
    m.pushed["devtest"] = {**DIM, "brightness": 0.3}                   # Normal: the sensor moves the mask
    await asyncio.sleep(0.2)                                           # ~10 ticks
    assert len(calls) == 1 and rig.feed.lookup("devtest").etag == first
    rig.flask.files["devtest.jpg"] = {"lm": 1001, "etag": '"b"'}       # new art: with the mask current then
    await until(lambda: len(calls) == 2, what="new art captured")
    assert calls[1][1]["mask"]["brightness"] == 0.3
    m.pushed["devtest"] = {**DIM, "brightness": 0.25}
    m.suspended = True                                                 # a live mode's first step holds the mask
    await until(lambda: len(calls) == 3, what="recapture with the held value")
    assert calls[2][1]["mask"]["brightness"] == 0.25 and calls[2][1]["base_url"] == calls[1][1]["base_url"]
    await until(lambda: rig.feed.lookup("devtest").etag.startswith("sm050FFC871020-"), what="held frame served")
    m.pushed["devtest"] = {**DIM, "brightness": 0.1}                   # held: fixed for the show
    await asyncio.sleep(0.2)
    assert len(calls) == 3
    m.suspended = False                                                # Normal again: the 0.1 waits for new art
    m.pushed["devtest"] = {**DIM, "brightness": 0.2}
    await asyncio.sleep(0.1)
    assert len(calls) == 3
    m.held.add("devtest")                                              # a sensor hold (calibration) counts too
    await until(lambda: len(calls) == 4, what="recapture for a sensor hold")
    assert calls[3][1]["mask"]["brightness"] == 0.2


async def test_show_bound_screen_redoes_a_following_mask_now_and_then(rig, monkeypatch):
    monkeypatch.setattr(laf, "MASK_FOLLOW_REDO_S", 0.4)
    m, calls, ctl = rig.mask, rig.cap.calls, rig.svc.screens.controllers["devtest"]
    m.pushed["devtest"] = dict(DIM)
    rig.flask.files["devtest.jpg"] = {"lm": 1000, "etag": '"a"'}
    await rig.feed.start()
    st = rig.feed.screens["devtest"]
    await until(lambda: st.have is not None, what="first capture")
    ctl.desired = {"live": {"scene": "live-art"}}                      # heading live, the sensor still following
    m.pushed["devtest"] = {**DIM, "brightness": 0.3}
    await asyncio.sleep(0.15)
    assert len(calls) == 1                                             # at most once per MASK_FOLLOW_REDO_S
    await until(lambda: len(calls) == 2, what="the following mask redone")
    assert calls[1][1]["mask"]["brightness"] == 0.3
    ctl.desired, ctl.layer = "art", "live"                             # live (layer) counts the same
    m.pushed["devtest"] = {**DIM, "brightness": 0.2}
    await until(lambda: len(calls) == 3, what="redone while live")


async def test_a_running_job_survives_a_following_mask_and_not_a_held_one(rig):
    m, calls = rig.mask, rig.cap.calls
    rig.cap.delay = 0.3
    m.pushed["devtest"] = dict(DIM)
    rig.flask.files["devtest.jpg"] = {"lm": 1000, "etag": '"a"'}
    await rig.feed.start()
    st = rig.feed.screens["devtest"]
    await until(lambda: len(calls) == 1, what="capture started")
    job = st.job
    m.pushed["devtest"] = {**DIM, "brightness": 0.3}                   # Normal: the job carries on
    await asyncio.sleep(0.1)
    assert st.job is job and not job.done()
    m.suspended = True                                                 # held, and not what the job renders
    await until(lambda: job.done(), what="the stale job dropped")
    assert job.cancelled()
    await until(lambda: st.have is not None, what="the held value committed")
    assert st.have[2] == (60, "#FFC871", 20) and len(calls) == 2

async def test_a_clip_is_a_descriptor_for_the_renderer(rig):
    rig.flask.files["devtest.mp4"] = {"lm": 2000, "etag": '"m"'}
    rig.mask.pushed["devtest"] = {"brightness": 0.55, "warm_hex": "#FFB070", "warm_alpha": 0.3}
    await rig.feed.start()
    st = rig.feed.screens["devtest"]
    await until(lambda: isinstance(st.committed, laf.ClipDesc), what="the clip described")   # Normal too: a probe
    assert rig.probe.calls == [str((rig.cfg.output_dir / "devtest.mp4").resolve())]           # the file on disk
    assert rig.cap.calls == [] and st.vp is None and st.have[1] is None
    s = rig.feed.lookup("devtest")
    d = json.loads(s.body)
    assert s.status == "ok" and s.kind == "clip" and s.etag.startswith("cm110FFB070060-")
    assert d["kind"] == "clip" and d["ident"] == 'mp4|"m"' and d["path"] == rig.probe.calls[0]
    assert (d["duration"], d["fps"], d["nb_frames"], d["width"], d["height"]) == (D, 24.0, 240, 1280, 720)
    assert d["matrix"] == "bt709" and d["full_range"] is False and d["cycle_s"] == pytest.approx(CYCLE)
    assert d["mask"] == pytest.approx([0.55, 0.498882, 0.457471], abs=1e-6)
    assert rig.feed.lookup("devtest").etag == s.etag                    # stable: 304s
    await asyncio.sleep(0.2)
    assert len(rig.probe.calls) == 1                                   # once per publish
    rig.flask.files["devtest.mp4"] = {"lm": 2001, "etag": '"m2"'}      # republished
    await until(lambda: st.committed.ident == 'mp4|"m2"', what="the new clip described")
    assert len(rig.probe.calls) == 2 and rig.feed.lookup("devtest").etag != s.etag


async def test_a_clips_mask_change_is_free_and_follows_the_stills_rules(rig):
    m = rig.mask
    m.pushed["devtest"] = dict(DIM)
    rig.flask.files["devtest.mp4"] = {"lm": 2000, "etag": '"m"'}
    await rig.feed.start()
    st = rig.feed.screens["devtest"]
    await until(lambda: isinstance(st.committed, laf.ClipDesc), what="the clip described")
    tag = lambda: json.loads(rig.feed.lookup("devtest").body)["mask_tag"]   # noqa: E731
    assert tag() == "m080FFC871020"
    m.pushed["devtest"] = {**DIM, "brightness": 0.3}                   # Normal: waits for new art
    await asyncio.sleep(0.15)
    assert tag() == "m080FFC871020"
    m.suspended = True                                                 # held: taken at once, without a probe
    await until(lambda: tag() == "m060FFC871020", what="the held mask")
    m.pushed["devtest"] = {**DIM, "brightness": 0.1}                   # latched for the show
    await asyncio.sleep(0.15)
    assert tag() == "m060FFC871020" and len(rig.probe.calls) == 1


async def test_a_clip_is_described_during_a_cut_and_a_failed_probe_backs_off(rig):
    other = rig.svc.screens.controllers["north-screen"]
    other.phase = "snapshot"                                           # a cut: a still would wait, a probe doesn't
    rig.probe.fail = True
    rig.flask.files["devtest.mp4"] = {"lm": 2000, "etag": '"m"'}
    await rig.feed.start()
    st = rig.feed.screens["devtest"]
    await until(lambda: st.fails >= 1, what="the probe failed")
    await asyncio.sleep(0.3)
    assert len(rig.probe.calls) == 1 and "moov" in st.last_error      # backoff (1 s)
    assert rig.feed.lookup("devtest").status == "warming"
    rig.probe.fail = False
    await until(lambda: isinstance(st.committed, laf.ClipDesc), timeout=3.0, what="retried")
    assert st.fails == 0 and len(rig.probe.calls) == 2


async def test_a_moving_mask_in_normal_keeps_the_failure_backoff(rig):
    m, calls = rig.mask, rig.cap.calls
    rig.cap.fail = True
    m.pushed["devtest"] = dict(DIM)
    rig.flask.files["devtest.jpg"] = {"lm": 1000, "etag": '"a"'}
    await rig.feed.start()
    st = rig.feed.screens["devtest"]
    t0 = time.monotonic()
    while time.monotonic() - t0 < 1.5:                                 # the sensor steps the mask every 20 ms
        m.pushed["devtest"] = {**DIM, "brightness": 0.4 + 0.01 * ((time.monotonic() - t0) // 0.02 % 50)}
        await asyncio.sleep(0.02)
    n = len(calls)
    assert 1 <= n <= 2 and st.fails == n                               # 0 s, then 1 s (then 3 s): the backoff
    rig.flask.files["devtest.jpg"] = {"lm": 1001, "etag": '"b"'}       # new art: tried at once
    await until(lambda: st.fail_key[0] == 'jpg|"b"', timeout=0.5, what="new art tried")
    assert st.fails == 1 and len(calls) == n + 1


async def test_heavy_work_waits_for_a_cut(rig):
    rig.flask.files["devtest.jpg"] = {"lm": 1000, "etag": '"a"'}
    other = rig.svc.screens.controllers["north-screen"]
    other.phase = "snapshot"                                           # another screen's cut owns the CPU
    await rig.feed.start()
    await asyncio.sleep(0.2)
    assert rig.cap.calls == [] and rig.feed.screens["devtest"].skips > 0
    assert rig.feed.lookup("devtest").status == "warming"
    other.phase, other._handshake = "live", "exit"                     # a handshake alone also counts
    await asyncio.sleep(0.1)
    assert rig.cap.calls == []
    other._handshake = None
    await until(lambda: len(rig.cap.calls) == 1, what="capture after the cut")


def _t0(feed, sid, now):
    return json.loads(feed.lookup(sid, now=now).body)["cycle_t0"]


async def test_clip_cycle_clock_and_cut_anchor(rig):
    rig.flask.files["devtest.mp4"] = {"lm": 2000, "etag": '"m"'}
    await rig.feed.start()
    st = rig.feed.screens["devtest"]
    await until(lambda: isinstance(st.committed, laf.ClipDesc), what="the clip described")
    v = st.committed
    wall = rig.feed._wall
    t0 = 5000.0
    st.clocks[v.ident] = t0
    assert _t0(rig.feed, "devtest", t0 + 10.2) == pytest.approx(wall(t0), abs=1e-3)   # the cycle's start, as epoch
    assert _t0(rig.feed, "devtest", t0 + CYCLE + 1.5) == _t0(rig.feed, "devtest", t0)  # fixed: the renderer loops
    # A cut's anchor for this clip at clip_t = 4.52875 (cycle t = 10): from the next request the cycle is there.
    key = {"base_url": "/output/devtest.mp4?t=2000000", "kind": "video", "clip_t": 4.52875,
           "mask": laf.NEUTRAL_MASK, "flags": {"nomask": False, "nocolour": False, "fit": "fit"}}
    rig.svc.screens.controllers["devtest"]._shot = (json.dumps(key, sort_keys=True), b"\x89PNG masked", 0.0)
    t1 = rig.feed._now()
    c0 = _t0(rig.feed, "devtest", t1)
    assert c0 == pytest.approx(wall(t1) - 10.0, abs=2e-3)
    assert v.timeline.media_time(wall(t1) - c0) == pytest.approx(4.52875, abs=2e-3)
    assert _t0(rig.feed, "devtest", t1 + 2.0) == c0                    # the same shot is not re-applied
    # Nothing fetched after the anchor: the cycle runs from PIN_MAX_S after it.
    rig.svc.screens.controllers["devtest"]._shot = (json.dumps({**key, "clip_t": 0.0}, sort_keys=True), b"x", 1.0)
    rig.feed._note_anchor(st, t1)
    assert _t0(rig.feed, "devtest", t1 + 100.0) == pytest.approx(wall(t1 + laf.PIN_MAX_S), abs=2e-3)


async def test_job_in_flight_is_cancelled_when_a_cut_starts(rig):
    rig.cap.delay = 0.5
    rig.flask.files["devtest.jpg"] = {"lm": 1000, "etag": '"a"'}
    await rig.feed.start()
    await until(lambda: len(rig.cap.calls) == 1, what="capture started")
    st = rig.feed.screens["devtest"]
    job = st.job
    other = rig.svc.screens.controllers["north-screen"]
    other._handshake, other.phase = "entry", "freezing"               # another screen's cut begins mid-capture
    await until(lambda: job.done(), timeout=0.4, what="the job cancelled")
    assert job.cancelled() and st.committed is None and st.fails == 0 and st.retry_at == 0.0   # no backoff
    await asyncio.sleep(0.6)                                           # past the old capture's end: nothing ran
    assert len(rig.cap.calls) == 1 and st.committed is None
    other._handshake, other.phase = None, "live"
    await until(lambda: isinstance(st.committed, laf.StillFrame), what="redone after the cut")
    assert len(rig.cap.calls) == 2


async def test_exit_never_rewinds_the_clip_and_an_entry_reanchors(rig):
    rig.flask.files["devtest.mp4"] = {"lm": 2000, "etag": '"m"'}
    ctl = rig.svc.screens.controllers["devtest"]
    await rig.feed.start()
    st = rig.feed.screens["devtest"]
    await until(lambda: isinstance(st.committed, laf.ClipDesc), what="the clip described")
    for t in rig.feed._tasks:                                          # drive the ticks by hand
        t.cancel()
    await asyncio.gather(*rig.feed._tasks, return_exceptions=True)
    wall = rig.feed._wall
    key = {"base_url": "/output/devtest.mp4?t=2000000", "kind": "video", "clip_t": 4.52875,
           "mask": laf.NEUTRAL_MASK, "flags": {"nomask": False, "nocolour": False, "fit": "fit"}}
    ctl._handshake, ctl.phase = "entry", "snapshot"                    # the entry anchors at cycle t = 10
    ctl._shot = (json.dumps(key, sort_keys=True), b"png", 0.0)
    now = rig.feed._now()
    anchored = _t0(rig.feed, "devtest", now)
    assert anchored == pytest.approx(wall(now) - 10.0, abs=2e-3)
    ctl._handshake, ctl.phase, ctl.layer = None, "live", "live"
    # The exit: the page is still held there, the stream still on the glass. The same shot (reused), then a new
    # one (the mask changed) with the same clip_t: neither moves the clock.
    ctl._handshake, ctl.phase = "exit", "freezing"
    await rig.feed._tick(st)
    assert _t0(rig.feed, "devtest", now + 17.5) == anchored
    ctl.phase = "snapshot"
    ctl._shot = (json.dumps({**key, "mask": {**laf.NEUTRAL_MASK, "brightness": 0.5}}, sort_keys=True), b"png", 1.0)
    await rig.feed._tick(st)
    assert _t0(rig.feed, "devtest", now + 18.0) == anchored
    ctl._handshake, ctl.phase, ctl.layer = None, "idle", "art"         # back on art
    await rig.feed._tick(st)
    # The next entry re-uses that last shot (an identical state): its start re-arms it as the anchor.
    ctl._handshake, ctl.phase = "entry", "snapshot"
    await rig.feed._tick(st)
    assert _t0(rig.feed, "devtest", now + 25.0) == pytest.approx(wall(now + 25.0) - 10.0, abs=2e-3)


async def test_chrome_start_survives_a_cancelled_capture(tmp_path):
    cap = laf.ChromeArtCapturer(RoomConfig(), tmp_path)
    starts, closed = [], []

    class Browser:
        def is_connected(self):
            return True

        async def close(self):
            closed.append(1)

    def fake_start(c):
        async def start():
            starts.append(1)
            await asyncio.sleep(0.1)
            c._browser = Browser()
            return c._browser
        return start

    cap._start_browser = fake_start(cap)
    t = asyncio.ensure_future(cap._ensure_browser())
    await asyncio.sleep(0.02)
    t.cancel()                                                         # the capture is cancelled mid-launch
    with pytest.raises(asyncio.CancelledError):
        await t
    assert not cap._starting.done()                                    # ... the launch is not
    b = await cap._ensure_browser()                                    # the next capture joins it
    assert starts == [1] and isinstance(b, Browser) and b is cap._browser
    cap2 = laf.ChromeArtCapturer(RoomConfig(), tmp_path)               # close() during a launch: waits, then closes
    cap2._start_browser = fake_start(cap2)
    t = asyncio.ensure_future(cap2._ensure_browser())
    await asyncio.sleep(0.02)
    t.cancel()
    await asyncio.gather(t, return_exceptions=True)
    await cap2.close()
    assert closed == [1] and cap2._browser is None and starts == [1, 1]


async def test_ffprobe_reads_the_clip_and_its_matrix(monkeypatch):
    cmds: list[list[str]] = []
    probe = {"streams": [{"avg_frame_rate": "24/1", "nb_frames": "289", "width": 2560, "height": 1440,
                          "color_space": "bt709", "pix_fmt": "yuv420p"}], "format": {"duration": "12.04"}}

    async def run(name, cmd, timeout_s):
        cmds.append(cmd)
        return json.dumps(probe).encode()

    monkeypatch.setattr(laf, "_run", run)
    pr = laf.FfmpegProbe("ffmpeg")
    info = await pr.probe("/x/output/a.mp4")
    assert cmds[-1][-1] == "/x/output/a.mp4" and "nice" in cmds[-1][0] and cmds[-1][1:3] == ["-n", "19"]
    assert info == {"duration": pytest.approx(12.04), "fps": 24.0, "nb_frames": 289, "width": 2560, "height": 1440,
                    "matrix": "bt709", "full_range": False}
    probe["streams"][0]["color_space"] = "smpte170m"
    assert (await pr.probe("u"))["matrix"] == "bt601"                              # tagged: the tag
    probe["streams"][0].pop("color_space")
    assert (await pr.probe("u"))["matrix"] == "bt709"                              # untagged HD: BT.709
    probe["streams"][0]["height"] = 480
    assert (await pr.probe("u"))["matrix"] == "bt601"                              # untagged SD: BT.601
    probe["streams"][0]["pix_fmt"] = "yuvj420p"
    assert (await pr.probe("u"))["full_range"] is True
    probe["streams"][0]["avg_frame_rate"] = "0/0"
    probe["streams"][0]["r_frame_rate"] = "0/0"
    with pytest.raises(RuntimeError):
        await pr.probe("u")


# -- the route --------------------------------------------------------------------------------------------------

async def test_art_route_contract(rig):
    app = web.Application()
    live_art.register(app, rig.svc, feed=rig.feed)
    rig.cap.delay = 0.3
    rig.svc.screens.controllers["devtest"]._shot = ('{"base_url": "/output/devtest.jpg"}', b"\x89PNG masked", 0.0)
    rig.flask.files["devtest.jpg"] = {"lm": 1000, "etag": '"a"'}
    c = TestClient(TestServer(app))
    await c.start_server()
    try:
        r = await c.get("/api/v1/screens/devtest/art")
        assert r.status == 503 and r.headers["Retry-After"] == "1" and (await r.json())["error"] == "warming"
        for _ in range(300):
            r = await c.get("/api/v1/screens/devtest/art")
            if r.status == 200:
                break
            await asyncio.sleep(0.01)
        body = await r.read()
        assert r.status == 200 and r.content_type == "image/jpeg" and body.startswith(b"\xff\xd8")
        assert b"masked" not in body                                   # never the cut's (masked) anchor
        assert r.headers["X-Art-Kind"] == "still" and r.headers["Cache-Control"] == "no-store"
        assert "X-Art-Next-S" not in r.headers
        etag = r.headers["ETag"]
        r2 = await c.get("/api/v1/screens/devtest/art", headers={"If-None-Match": etag})
        assert r2.status == 304 and r2.headers["X-Art-Kind"] == "still" and r2.headers["ETag"] == etag
        r3 = await c.get("/api/v1/screens/devtest/art.png")             # the alias
        assert r3.status == 200 and r3.headers["ETag"] == etag
        r = await c.get("/api/v1/screens/nope/art")
        assert r.status == 404 and (await r.json())["error"] == "unknown_screen"
        r = await c.get("/api/v1/screens/north-screen/art")
        assert r.status == 404 and (await r.json())["error"] == "no_art"
        rig.flask.files["devtest.mp4"] = {"lm": 2000, "etag": '"m"'}   # a newer clip
        for _ in range(300):
            r = await c.get("/api/v1/screens/devtest/art")
            if r.headers.get("X-Art-Kind") == "clip":
                break
            assert r.status == 200 and r.headers["ETag"] == etag       # the still until the clip is ready
            await asyncio.sleep(0.01)
        assert r.status == 200 and r.content_type == "application/json" and "X-Art-Next-S" not in r.headers
        d = await r.json()
        assert d["kind"] == "clip" and d["path"].endswith("/devtest.mp4") and d["nb_frames"] == 240
        r4 = await c.get("/api/v1/screens/devtest/art", headers={"If-None-Match": r.headers["ETag"]})
        assert r4.status == 304 and r4.headers["X-Art-Kind"] == "clip"
    finally:
        await c.close()


async def test_route_off_without_a_feed():
    cfg = RoomConfig()
    cfg.snapshot.enabled = False
    svc = SimpleNamespace(cfg=cfg, http=object(), screens=FakeScreens(FakeCtl("devtest")))
    app = web.Application()
    live_art.register(app, svc)
    c = TestClient(TestServer(app))
    await c.start_server()
    try:
        for _ in range(100):
            r = await c.get("/api/v1/screens/devtest/art")
            if r.status != 503:
                break
            await asyncio.sleep(0.01)
        assert r.status == 404 and "snapshots are off" in (await r.json())["detail"]
    finally:
        await c.close()


async def test_route_warming_until_room_has_built_its_screens():
    svc = SimpleNamespace(cfg=RoomConfig())                            # RoomService before start(): no screens yet
    app = web.Application()
    live_art.register(app, svc)
    c = TestClient(TestServer(app))
    await c.start_server()
    try:
        r = await c.get("/api/v1/screens/devtest/art")
        assert r.status == 503 and r.headers["Retry-After"] == "1" and (await r.json())["error"] == "warming"
        svc.screens = FakeScreens(FakeCtl("devtest"))                  # built: an unknown id is a 404 again
        r = await c.get("/api/v1/screens/nope/art")
        assert r.status == 404 and (await r.json())["error"] == "unknown_screen"
    finally:
        await c.close()


async def test_viewport_is_the_arts_own_shape_at_the_profile_budget():
    # Before any entry has set the screen's art_shape, the feed still sizes frames like the session will be sized:
    # the art's own shape (read from the file) at the profile's pixel count, not the display's configured size.
    from types import SimpleNamespace
    from room_service import live_art_feed as laf

    async def shape_of(state):
        assert state["base_url"].startswith("/output/devtest.jpg")
        return (1080, 1920)                       # a portrait art

    stream = SimpleNamespace(cached_catalog=lambda: {"profiles": {"hevc-2160p30": {"w": 3840, "h": 2160}}})
    ctl = SimpleNamespace(id="devtest", session=None, cfg=SimpleNamespace(profile="hevc-2160p30", width=3840, height=2160),
                          mgr=SimpleNamespace(stream=stream), _art_shape_of=shape_of,
                          _render_size=lambda prof: {"width": 3840, "height": 2160})
    art = SimpleNamespace(base_url="/output/devtest.jpg?t=1")
    assert await laf.art_viewport(ctl, art) == (2160, 3840)

    async def unknown(state):
        return None
    ctl._art_shape_of = unknown                   # no readable file: the screens' own sizing
    assert await laf.art_viewport(ctl, art) == (3840, 2160)
