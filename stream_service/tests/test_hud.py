"""The live diagnostics panel (hud.py; docs/LIVE_DIAGNOSTICS.md): the text model and codes, the atlas and layout,
the API (create / PATCH / GET / summary), suppression and the draw's gates and self-timing (fake engine; the
kernel itself runs in the GPU tests)."""
from __future__ import annotations

import time
import zlib
from types import SimpleNamespace

import numpy as np

from stream_service import hud as H

from .test_cue import AUTO, live
from .test_sessions import AUTH, client  # noqa: F401 (fixture)


def test_encode_codes_and_tones():
    g, t = H.encode(["ab · c→d", "x" * 80], [1])
    grid = np.frombuffer(g, np.uint8).reshape(H.ROWS, H.COLS)
    assert bytes((grid[0, :8] + H.FIRST).tolist()).decode() == "ab . c>d"
    assert grid[1].max() == ord("x") - H.FIRST and len(t) == H.ROWS and t[1] == 1 and t[0] == 0
    assert grid.max() < H.NGLYPH


def test_atlas_and_layout():
    atlas, cw, ch = H.bake_atlas(36)
    assert atlas.shape == (H.NGLYPH, ch, cw) and ch == 36 and atlas[ord("M") - H.FIRST].max() > 200
    assert atlas[0].max() == 0                                       # a space is empty
    x0, y0, pw, ph, pad = H.layout(3840, 2160, cw, ch)
    assert (x0, y0) == (64, 64) and pw % 32 == 0 and ph % 32 == 0 and pw * ph < 0.12 * 3840 * 2160
    assert H.layout(1080, 1920, cw, ch)[2] <= 1080 - 128              # portrait: clamped


class _Ev:
    def __init__(self):
        self.done = True

    def record(self, *_):
        pass


def test_draw_gates_uploads_and_self_timing():
    calls = []
    d = H.HudDraw.__new__(H.HudDraw)
    d.cp = SimpleNamespace(cuda=SimpleNamespace(runtime=SimpleNamespace(memcpyAsync=lambda *a: calls.append("up"),
                                                                         memcpyHostToDevice=1),
                                                get_elapsed_time=lambda a, b: 0.1))
    d.kernel = lambda *a: calls.append("k")
    d.w, d.h, d.fps, d.cw, d.ch = 64, 32, 30, 4, 8
    d.x0, d.y0, d.pw, d.ph, d.pad = 0, 0, 32, 16, 2
    d.d_atlas, d.n = None, H.ROWS * H.COLS + H.ROWS
    d.host = [np.zeros(d.n, np.uint8), np.zeros(d.n, np.uint8)]
    d.up_ev, d.up_live = [_Ev(), _Ev()], [False, False]
    d.t0, d.t1, d.timing = _Ev(), _Ev(), False
    d.on, d.pending, d.active, d.ready, d.fade = True, None, 0, False, 0.0
    d.failed, d.ema_ms, d.lamp, d.errors, d.last_error_log = None, None, None, 0, -1e9
    # numpy arrays stand in for device buffers: give them a .data.ptr
    class Buf(np.ndarray):
        @property
        def data(self):
            return SimpleNamespace(ptr=0)
    d.big = False
    d.d_buf = [np.zeros(d.n, np.uint8).view(Buf), np.zeros(d.n, np.uint8).view(Buf)]
    nv12 = np.zeros(64 * 32 * 3 // 2, np.uint8)
    stream = SimpleNamespace(ptr=0)
    d.draw(nv12, 1.0, 1, stream)
    assert calls == []                                               # nothing uploaded yet: no draw
    d.set(*H.encode(["hello"], []))
    d.draw(nv12, 1.0, 2, stream)
    assert calls == ["up", "k"] and d.ready
    calls.clear()
    d.draw(nv12, 0.0, 3, stream)                                     # the bus is closed: no panel on the frame
    assert calls == []
    d.cp.cuda.get_elapsed_time = lambda a, b: 9.0                    # a slow frame: reported, never acted on
    d.timing = True
    d.draw(nv12, 1.0, 4, stream)
    assert d.failed is None and d.ema_ms > 0.5 and calls == ["k"]
    d._fail("stopped after an error")                                # an error: that frame only
    calls.clear()
    d.draw(nv12, 1.0, 5, stream)
    assert d.failed is None and d.errors == 1 and calls == ["k"]


async def test_api_create_patch_get_and_switch(client):
    sid, s, eng = await live(client, auto=AUTO)
    # the fake engine has no panel: the API still answers, lines built on request
    r = await client.patch(f"/api/sessions/{sid}", json={"hud": True}, headers=AUTH)
    assert r.status == 200 and s.hud_wanted
    r = await client.get(f"/api/sessions/{sid}/hud", headers=AUTH)
    body = await r.json()
    assert r.status == 200 and set(body) == {"on", "failed", "at", "lines", "warn"} and body["lines"][0].startswith("devtest")
    assert len(body["lines"]) <= H.ROWS and all(len(H._ascii(x)) for x in body["lines"])
    assert (await client.patch(f"/api/sessions/{sid}", json={"hud": "yes"}, headers=AUTH)).status == 400
    summ = (await (await client.get(f"/api/sessions/{sid}", headers=AUTH)).json())["hud"]
    assert set(summ) == {"on", "fps", "failed", "rate_hz"} and summ["fps"] is False
    assert (await client.patch(f"/api/sessions/{sid}", json={"hud": "fps"}, headers=AUTH)).status == 200 and s.hud_wanted == "fps"
    # a fake panel: the tick drives it; switched on, it shows (nothing turns it off but the switch)
    s.engine.hud = SimpleNamespace(on=False, fade=0.0, lamp=None, failed=None, ema_ms=None, set=lambda g, t: None)
    s._hud_sync(time.monotonic())
    assert s.engine.hud.on
    s.hud_wanted = False
    s._hud_sync(time.monotonic() + 1)
    assert not s.engine.hud.on


def test_long_parts_are_cut_to_fit():
    assert H._cut("drift_speed", 9) == "drift_sp~" and H._cut("ok", 9) == "ok" and H._cut(None, 4) == "-"


async def test_a_followers_panel_keeps_updating(client):
    """18 Oct: north (following south) froze on its first text: the follower's tick returned before the panel."""
    from .test_rooms import room_pair
    (_, a, _), (_, b, _) = await room_pair(client)
    assert b.following() is not None
    got = []
    b.hud_wanted = True
    b.engine.hud = SimpleNamespace(on=False, fade=0.0, lamp=None, failed=None, ema_ms=None,
                                   set=lambda g, t: got.append(g))
    now = time.monotonic()
    for i in range(4):
        b.tick(now + i * 0.6)
    assert b.engine.hud.on and len(got) >= 3


def test_badge_names_the_card():
    said = {}
    s = SimpleNamespace(gpu=1, profile=SimpleNamespace(w=3840, h=2160),
                        engine=SimpleNamespace(window_stats=lambda _: {"content_fps": 59.9}, summary=lambda: {"scene_state": said or None}),
                        mgr=SimpleNamespace(gpu_names=lambda: [{"index": 0, "name": "NVIDIA GeForce RTX 4060"}, {"index": 1, "name": "Quadro P4000"}]))
    assert H.badge_line(s).strip() == "60fps 3840x2160 P4000" and len(H.badge_line(s)) == H.BIG_COLS
    said["card"] = 0                                                 # the aquarium's engine is on the other card
    assert H.badge_line(s).strip() == "60fps 3840x2160 RTX 4060"
    s.mgr.gpu_names = lambda: []
    assert H.badge_line(s).strip() == "60fps 3840x2160"


def test_the_panel_as_a_picture_for_a_scenes_own_engine():
    cp = SimpleNamespace(uint8=np.uint8, asarray=lambda a: a, zeros=np.zeros, cuda=SimpleNamespace(alloc_pinned_memory=lambda n: bytearray(n), Event=lambda **_: _Ev()))
    h = H.HudDraw(cp, None, 3840, 2160, 60)
    h.set(*H.encode(["60fps 3840x2160".rjust(H.BIG_COLS)], [], big=True))
    x, y, ink = h.picture(h.now(7))
    assert (x, y) == (h.bx0, h.by0) and ink.shape == (h.bph, h.bpw) and x + ink.shape[1] <= 3840 - 64 and ink.max() == 127
    assert h.now(7) == h.now(8)                                      # it is sent again only when its words change
    assert len(zlib.compress(ink.tobytes(), 1)) < 40_000
    h.lamp = lambda: 1.0
    h.set(*H.encode(["one", "two"], [1]))
    x, y, ink = h.picture(h.now(12))
    rows = ink[h.pad:h.pad + 2 * h.ch, h.pad:h.pad + H.COLS * h.cw]
    assert rows[:h.ch].max() == 127 and rows[h.ch:].max() == 255 and rows[h.ch:].min() == 128 and h.now(12) != h.now(13)
    assert (ink[h.pad:h.pad + h.ch, h.pad + (H.COLS - 1) * h.cw:h.pad + H.COLS * h.cw] == 127).all()
    assert len(zlib.compress(ink.tobytes(), 1)) < 200_000
