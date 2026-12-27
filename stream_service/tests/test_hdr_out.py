"""The renderer's own HDR picture (hdr_out.py): SDR's light stays SDR's, what is bright gets more, panels are laid in it."""
import types

import numpy as np
import pytest

from stream_service.profiles import PROFILES, at_fps

W, H = 640, 360


# -- without a card
def test_a_profile_in_hdr():
    p = PROFILES["hevc-2160p60"]
    q = p.in_hdr()
    assert q.hdr and q.colr() == (9, 16, 9, False) and q.bitrate == "30M" and q.in_hdr() is q and not p.hdr
    assert at_fps(q, 30).hdr and at_fps(at_fps(q, 30), 60) == q
    assert PROFILES["h264-720p30"].in_hdr() is PROFILES["h264-720p30"]
    assert PROFILES["hevc-1080p30"].in_hdr().bitrate == "10M" and q.with_trc("bt709").colr() == (9, 16, 9, False)


def test_the_curves_leave_the_middle_alone():
    from stream_service.hdr_out import curves
    c = curves()
    assert not c["none"][0].any()
    for name in ("lift", "film"):
        k = c[name][0]
        assert not k[:180].any() and k[255] > 0.9 and (np.diff(k) >= -1e-6).all(), name


def test_between_two_scenes_the_curve_is_there_before_the_end():
    from stream_service import renderer as r
    a, b = (r.SourceLayer(types.SimpleNamespace(hdr=h), 0.0) for h in ("lift", "none"))
    curves = {"none": (np.zeros(256), 1.0, 0.0), "lift": (np.ones(256), 1.0, 1.0)}
    lay = r.TransitionLayer(a, b, types.SimpleNamespace(duration_s=1.0), 0, kind="out", tid=1, notify=lambda *_: None)
    at = [r.hdr_curve(lay, types.SimpleNamespace(n=n, fps=60), curves)[0][255] for n in (0, 21, 50, 60)]
    assert at[0] == 1.0 and at[1] == pytest.approx(0.51) and at[2:] == [0.0, 0.0]
    lay.a = r.StillLayer(None, lambda _: None)
    assert r.hdr_curve(lay, types.SimpleNamespace(n=0, fps=60), curves)[0][255] == 0.0


def test_behind_a_cover_only_what_is_seen_counts():
    from stream_service import renderer as r
    from stream_service.layers import Black
    scene, art = (r.SourceLayer(types.SimpleNamespace(hdr=h), 0.0) for h in ("film", "none"))
    away = r.BlackoutLayer(scene, 0, 1.0, r.Cover(art, types.SimpleNamespace(duration_s=1.0)))
    assert r.shown(away) is scene
    away.moving = True
    assert r.shown(away) is None                    # (per pixel then: fc.through)
    away.cover = Black()
    assert r.shown(away) is scene
    away.dark = True
    assert r.shown(away) is None
    assert r.Engine._under(away, scene) and not r.Engine._under(away, art) and not r.Engine._under(scene, None)


# -- on the card (SM_GPU_TESTS=1)
@pytest.fixture(scope="module")
def ctx():
    pytest.importorskip("cupy")
    from stream_service.gpu import RenderContext
    try:
        c = RenderContext(0, W, H, 60, prealloc_buffers=0)
    except Exception as e:
        pytest.skip(f"no card: {e}")
    with c.device, c.stream:
        yield c


def nits(arr) -> np.ndarray:
    """P010 -> linear BT.709, in nits (H, W, 3)."""
    a = (arr.get() >> 6).astype(np.float64)
    y, uv = (a[:W * H].reshape(H, W) - 64) / 876, (a[W * H:].reshape(H // 2, W // 2, 2) - 512) / 896
    u, v = (np.repeat(np.repeat(uv[..., k], 2, 0), 2, 1) for k in (0, 1))
    e = np.clip(np.stack([y + 1.4746 * v, y - 0.16455 * u - 0.57135 * v, y + 1.8814 * u], -1), 0, 1) ** (1 / 78.84375)
    light = 10000 * (np.maximum(e - 0.8359375, 0) / (18.8515625 - 18.6875 * e)) ** (1 / 0.1593017578125)
    return light @ np.array([[1.660491, -0.124550, -0.018151], [-0.587641, 1.132900, -0.100579], [-0.072850, -0.008349, 1.118730]])


def lin(code):
    e = np.asarray(code) / 255
    return np.where(e <= 0.04045, e / 12.92, ((e + 0.055) / 1.055) ** 2.4)


def page(code):
    """What the TV's own PC makes of the page's still (measured, 27 Dec)."""
    return (np.asarray(code) / 255) ** 2.2


def shown(ctx, rgb, curve="none", more=None, level=1.0, lay=None, frames=1, share=None):
    from stream_service.hdr_out import HdrOut
    cp = ctx.cp
    h = HdrOut(ctx)
    pic = np.zeros((H, W, 4), np.uint8)
    pic[..., :3] = rgb
    if share is not None:
        pic[..., 3] = share
    pic, out = cp.asarray(pic), cp.empty(W * H * 3 // 2, cp.uint16)
    for _ in range(frames):
        h.follow(h.curves[curve], more, 1 / 60)
        if lay is not None:
            lay(h.over(pic))
        h.draw(pic, out, level, 1 / 60, lay is not None, masked=share is not None)
    return nits(out)


@pytest.mark.gpu
@pytest.mark.parametrize("code", [(255, 255, 255), (128, 128, 128), (20, 20, 20), (0, 0, 0), (200, 40, 30), (30, 90, 220)])
def test_below_white_it_is_the_sdr_picture(ctx, code):
    got = shown(ctx, code)[40:-40, 40:-40].mean((0, 1))
    assert np.allclose(got, 203 * page(code), atol=max(0.15, 0.02 * 203 * page(code).max()))
    got = shown(ctx, code, "film")[40:-40, 40:-40].mean((0, 1))
    if max(code) < 180:
        assert np.allclose(got, 203 * lin(code), atol=max(0.15, 0.02 * 203 * lin(code).max()))


@pytest.mark.gpu
def test_under_a_painting_the_art_is_the_pages_and_the_scene_its_own(ctx):
    share = np.zeros((H, W), np.uint8)
    share[H // 2:] = 255                             # the painting has risen half way
    got = shown(ctx, (16,) * 3, "film", share=share)
    assert got[40:H // 2 - 40, 40:-40].mean() == pytest.approx(203 * page(16), rel=0.1)
    assert got[H // 2 + 40:-40, 40:-40].mean() == pytest.approx(203 * lin(16), rel=0.1)
    assert lin(16) > 2 * page(16)


@pytest.mark.gpu
def test_the_rooms_brightness_is_put_on_the_codes(ctx):
    assert shown(ctx, (200,) * 3, level=0.5)[100:200, 100:200].mean() == pytest.approx(203 * page(100), rel=0.03)


@pytest.mark.gpu
def test_a_glow_gets_more_light_and_paper_does_not(ctx):
    pic = np.zeros((H, W, 3), np.uint8)
    pic[160:200, 300:340] = 255
    assert shown(ctx, pic, "lift")[170:190, 310:330].mean() == pytest.approx(406, rel=0.03)
    assert shown(ctx, (255, 255, 255), "lift")[100:200, 100:200].mean() == pytest.approx(203, rel=0.02)


@pytest.mark.gpu
def test_the_aquariums_curve_comes_back(ctx):
    from stream_service.plugins._lib import aquarium_hdr as aq
    x = np.linspace(-3, 3, 24001)
    sdr, hdr = aq.film(x), aq.opened(x)
    for want in (0.3, 0.7, 0.85, 0.95):
        k = int(np.searchsorted(sdr, want))
        e = sdr[k]
        code = round(255 * (1.055 * e ** (1 / 2.4) - 0.055))
        assert shown(ctx, (code,) * 3, "film")[100:200, 100:200].mean() == pytest.approx(203 * np.interp(lin(code), sdr, hdr), rel=0.05)


@pytest.mark.gpu
def test_a_scenes_map_comes_up_and_can_be_mirrored(ctx):
    cp = ctx.cp
    m = np.full((H // 2, W // 2, 4), 102, np.uint8)
    m[:, :W // 4] = 153                              # one doubling, on the left half
    for flip in (False, True):
        more = (cp.asarray(m), W // 2, H // 2, flip)
        got = shown(ctx, (128,) * 3, "lift", more=more, frames=100)
        left, right = got[100:200, 60:200].mean(), got[100:200, -200:-60].mean()
        assert (right if flip else left) == pytest.approx(2 * 203 * lin(128), rel=0.03)
        assert (left if flip else right) == pytest.approx(203 * lin(128), rel=0.03)
    assert shown(ctx, (128,) * 3, "lift", more=more, frames=2)[100:200, :].mean() < 1.05 * 203 * lin(128)      # not at once


@pytest.mark.gpu
def test_the_panel_is_not_dimmed_with_the_room_and_the_band_darkens(ctx):
    from stream_service.hud import BIG, COLS, ROWS, HudDraw
    from stream_service.lyric_band import LyricBand
    hud = HudDraw(ctx.cp, ctx.kernels.k_hud_rgba, W, H, 60)
    hud.on, hud.fade = True, 1.0
    hud.set(bytes([ord("8") - 32] * (ROWS * COLS)), bytes(ROWS))
    dark = shown(ctx, (120,) * 3, level=0.2, lay=lambda f: hud.draw(f, 1.0, 0, ctx.stream), frames=3)
    assert dark.max() > 150 and dark[:2, :2].max() < 12
    band = LyricBand(W, H, rgba=True)
    pic = ctx.cp.full((H, W, 4), 120, ctx.cp.uint8)
    got = shown(ctx, (120,) * 3, lay=lambda f: band.draw(pic, f, 1.0, 1.0))
    assert got[-4:].mean() < 0.6 * got[:40].mean() and got[:40].mean() == pytest.approx(203 * lin(120), rel=0.03)


@pytest.mark.gpu
def test_under_the_painting_the_scene_has_its_light_and_the_painting_has_not(ctx):
    from stream_service.hdr_out import HdrOut
    from stream_service.plugins.transitions.false_painting import FalsePainting
    cp, out = ctx.cp, HdrOut(ctx)
    panel = FalsePainting({"edge": 0.024, "shadow": 0.0})
    panel.setup(ctx)
    a, b, f = (cp.full((H, W, 4), 240, cp.uint8) for _ in range(3))
    frame, p010 = cp.empty((H, W, 4), cp.uint8).reshape(-1), cp.empty(W * H * 3 // 2, cp.uint16)
    for laid in (False, True):
        panel.render(0.5, a, b, frame)
        if laid:
            out.over(frame)
        out.follow(out.curves["film"], None, 0.016, snap=True)
        out.draw(frame, p010, 1.0, 0.016, laid, masked=True)
        got = nits(p010)
        assert got[20:60].mean() == pytest.approx(203 * lin(240), rel=0.03)         # the painting
        assert got[-40:-10].mean() > 1.5 * 203 * lin(240)                           # the window under it
    panel.render(0.0, a, b, frame)
    assert int(frame.reshape(H, W, 4)[..., 3].max()) == 0
