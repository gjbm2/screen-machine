"""Screens subsystem: the AV_PROGRAMME §3.3 handshakes against a fake page and stream_service."""

from __future__ import annotations

import asyncio
import base64
import json
import time

import pytest

from .conftest import LIVE, Harness
from .fakes import FakePage, PNG_SIG


def msgs(page, *types):
    return [(t, d) for t, d in page.received if not types or t in types]


async def test_full_entry_and_exit(harness: Harness):
    h = harness
    page = await h.page()
    assert page.welcome["policy"] == {"live_enabled": True, "mask_push": True, "timed_reload": True}
    assert page.welcome["live"] is None and page.welcome["screen"] == "devtest"

    await h.go_live(page)
    await page.wait_for("unfreeze")
    c = h.screen()
    sid = c.session["id"]
    # Entry, in order: freeze -> (ack) -> live.attach -> (ack visible) -> go -> unfreeze.
    order = [t for t, _ in msgs(page, "freeze", "live.attach", "unfreeze")]
    assert order == ["freeze", "live.attach", "unfreeze"]
    freeze = page.of("freeze")[0]
    assert freeze["reason"] == "enter"
    assert page.of("unfreeze")[0]["fid"] == freeze["fid"]
    attach = page.of("live.attach")[0]
    assert attach["session"] == sid and attach["url"].startswith("ws://") and attach["fps"] == 30
    # The anchor is the snapshot of exactly the state the page acked, in the live render's shape (no art file
    # here, so viewport None: the display's own size, never the window's).
    assert h.snap.calls[0] == ("devtest", {**page.state, "viewport": {"w": None, "h": None}})
    post = h.stream.calls_of("POST", "/api/sessions")[0][2]
    assert base64.b64decode(post["anchor"]["png_b64"]).startswith(PNG_SIG)
    assert post["screen"] == "devtest" and post["gpu"] == 0 and post["profile"] == "h264-720p30"
    assert post["scene"] == "fractal-zoom" and post["transitions"] == {"in": "xfade", "out": "xfade"}
    assert post["ttl_s"] == 120 and post["idempotency_key"].startswith("devtest-")
    assert h.stream.calls_of("POST", f"/api/sessions/{sid}/go")
    await h.wait_phase("live")                    # after the fake's "in done" event
    assert c.anchor_png.startswith(PNG_SIG)

    # Exit.
    n = len(page.received)
    page.state = {**page.state, "base_url": "/output/devtest.jpg?v=2"}
    st, body = await h.api("PUT", "/api/v1/screens/devtest", {"desired": "art"})
    assert st == 202 and body["desired"] == "art"
    await h.wait(lambda: c.session is None and c.phase == "idle", 3.0, "exit done")
    await page.wait_for("unfreeze", after=n)
    after = page.received[n:]
    assert [t for t, _ in after if t in ("freeze", "live.leave", "unfreeze")] == ["freeze", "live.leave", "unfreeze"]
    assert [d for t, d in after if t == "freeze"][0]["reason"] == "exit"
    assert [d for t, d in after if t == "live.leave"][0] == {"session": sid, "hold_pts": 12.5}
    exit_call = h.stream.calls_of("POST", f"/api/sessions/{sid}/exit")[0][2]
    assert base64.b64decode(exit_call["target"]["png_b64"]).startswith(PNG_SIG)
    assert h.snap.calls[-1][1]["base_url"] == "/output/devtest.jpg?v=2"
    assert h.stream.calls_of("DELETE", f"/api/sessions/{sid}")
    assert c.layer == "art" and page.layer == "art" and page.frozen is None
    assert c.target_png.startswith(PNG_SIG) and c.last_error is None
    assert "live.abort" not in page.types()


# ---------------------------------------------------------------------------
# Entry timeouts and failures: each aborts cleanly and leaves the screen in art
# ---------------------------------------------------------------------------

def creates(h: Harness) -> list:
    return [c for c in h.stream.calls if c[0] == "POST" and c[1] == "/api/sessions"]


async def assert_clean_entry_abort(h: Harness, page, *, attached: bool, session_created: bool):
    c = h.screen()
    assert c.layer == "art" and c.session is None and c.frozen_fid is None
    freezes = page.of("freeze")
    assert freezes, "a freeze was sent"
    unfreeze = await page.wait_for("unfreeze")
    assert unfreeze["fid"] == freezes[0]["fid"]
    if attached:
        await page.wait_for("live.abort")
    else:
        assert not page.of("live.abort")
    assert bool(creates(h)) == session_created
    if session_created and h.stream.create_status == 201:
        assert h.stream.calls_of("DELETE", "/api/sessions/")
        assert not h.stream.sessions, "no session left behind"


async def put_live(h: Harness, desired=None):
    st, _ = await h.api("PUT", "/api/v1/screens/devtest", {"desired": desired or LIVE})
    assert st == 202


async def wait_retry(h: Harness):
    """A failed go-live: the screen is back in art with a retry scheduled (never parked, S1)."""
    c = h.screen()
    await h.wait(lambda: c.phase == "idle" and c.detail.startswith("retry in") and c.last_error, 3,
                 f"a retry scheduled (now {c.phase} {c.detail})")


@pytest.mark.parametrize("how", ["slow", "never"])
async def test_a_page_slow_to_freeze_still_goes_live_unmatched(make_harness, how):
    """Owner, 23 Oct ("if the mode doesn't change after x seconds then it MUST JUST CHANGE"): the entry waits at most
    entry_freeze_wait_s for ack frozen, then goes on without the page's ArtState: from the last anchor still, else
    black, an unmatched cut. The page is unfrozen when it goes live, as usual."""
    h = await make_harness(timeouts={"freeze_ack_s": 5.0, "entry_freeze_wait_s": 0.3, "backoff_s": [30.0]})
    page = await h.page()
    if how == "slow":
        page.frozen_delay = 3.0                     # the page takes 3 s to freeze
    else:
        page.ack_frozen = False
    t0 = time.monotonic()
    await h.go_live(page)
    assert 0.25 < time.monotonic() - t0 < 1.5
    c = h.screen()
    body = next(iter(h.stream.sessions.values()))["body"]
    assert body["anchor"] == {"rgb": [0, 0, 0]} and not h.snap.calls      # no earlier still: black
    assert "did not confirm its freeze" in c.unmatched and c.last_error is None
    freeze = page.of("freeze")[0]
    await page.wait_for("unfreeze", lambda d: d["fid"] == freeze["fid"])
    assert len(page.of("freeze")) == 1


@pytest.mark.parametrize("how", ["slow", "error", "deaf"])
async def test_a_slow_or_failed_entry_still_goes_live_unmatched(make_harness, how):
    """Degrade, never refuse (owner, 23 Oct: "why even if PC is loaded it should prevent mode changes?"): no still in
    time (slow, failed, or a call that swallows its cancel) -> the screen goes live anyway, from the last anchor still
    or black, with an unmatched cut and a word for the page."""
    h = await make_harness(timeouts={"backoff_s": [30.0]})
    page = await h.page()
    if how == "slow":
        h.snap.delay = 1.0
    elif how == "error":
        h.snap.fail = "page crashed"
    else:
        h.snap.deaf = asyncio.Event()
    t0 = time.monotonic()
    await h.go_live(page)
    assert time.monotonic() - t0 < 3.0
    c = h.screen()
    body = next(iter(h.stream.sessions.values()))["body"]
    assert body["anchor"] == {"rgb": [0, 0, 0]}                                # no earlier still: black
    assert c.unmatched and "without a matched cut" in c.unmatched
    if h.snap.deaf is not None:
        h.snap.deaf.set()


async def test_entry_session_ready_timeout(make_harness):
    h = await make_harness(timeouts={"backoff_s": [30.0]})
    h.stream.emit_ready = False
    page = await h.page()
    await put_live(h)
    await wait_retry(h)
    await assert_clean_entry_abort(h, page, attached=False, session_created=True)
    assert "session.ready" in h.screen().last_error


async def test_entry_create_session_error(make_harness):
    h = await make_harness(timeouts={"backoff_s": [30.0]})
    h.stream.create_status = 500
    page = await h.page()
    await put_live(h)
    await wait_retry(h)
    await assert_clean_entry_abort(h, page, attached=False, session_created=True)
    assert "create session" in h.screen().last_error


async def test_entry_live_visible_timeout(make_harness):
    h = await make_harness(timeouts={"backoff_s": [30.0]})
    page = await h.page()
    page.ack_live = False
    await put_live(h)
    await wait_retry(h)
    await assert_clean_entry_abort(h, page, attached=True, session_created=True)
    assert not h.stream.calls_of("POST", "/api/sessions/s-0001/go")
    assert "live_visible" in h.screen().last_error


async def test_entry_page_live_failed(make_harness):
    h = await make_harness(timeouts={"backoff_s": [30.0]})
    page = await h.page()
    page.live_failed = True
    t0 = time.monotonic()
    await put_live(h)
    await wait_retry(h)
    assert time.monotonic() - t0 < 0.4, "live_failed aborts at once, not at the timeout"
    await assert_clean_entry_abort(h, page, attached=True, session_created=True)
    assert "live_failed" in h.screen().last_error


async def test_entry_go_refused(make_harness):
    h = await make_harness(timeouts={"backoff_s": [30.0]})
    h.stream.go_status = 409
    page = await h.page()
    await put_live(h)
    await wait_retry(h)
    await assert_clean_entry_abort(h, page, attached=True, session_created=True)
    assert page.layer == "art", "the page was hard-cut back to art (it had shown the anchor)"


async def test_entry_failure_retries_with_backoff_and_never_parks(harness: Harness):
    """S1: failed go-lives never park the screen: it retries on the backoff (topping out, never giving up) and goes
    live by itself once the page answers. No new request needed."""
    h = harness
    page = await h.page()
    page.live_failed = True
    await put_live(h)
    c = h.screen()
    await h.wait(lambda: len(page.of("live.attach")) >= 5, 8, "five tries")
    assert c.phase != "failed" and "entry" in c.last_error
    assert "failed" not in c.snapshot_state()
    page.live_failed = False
    await h.wait(lambda: c.layer == "live" and c.phase in ("entering", "live"), 5, "live by itself")


async def test_page_gone_during_entry_aborts(harness: Harness):
    h = harness
    page = await h.page()
    page.ack_live = False
    await put_live(h)
    await h.wait_phase("attaching")
    sid = h.screen().session["id"]
    await page.close()
    await h.wait(lambda: h.stream.calls_of("DELETE", f"/api/sessions/{sid}"), 2, "session dropped")
    # Live renders whether or not a page shows it: with no page left it goes on without one (a new session).
    c = h.screen()
    await h.wait(lambda: c.layer == "live" and c.session and c.session["id"] != sid, 3, "live with no page")
    assert c.session.get("headless") and sid not in h.stream.sessions


# ---------------------------------------------------------------------------
# Exit timeouts: abort = live.abort (hard cut), DELETE, unfreeze; screen ends in art
# ---------------------------------------------------------------------------

async def exit_and_wait(h: Harness):
    st, _ = await h.api("PUT", "/api/v1/screens/devtest", {"desired": "art"})
    assert st == 202
    await h.wait(lambda: h.screen().session is None and h.screen().phase == "idle", 3, "exit settled")


async def assert_clean_exit_abort(h: Harness, page, sid: str):
    c = h.screen()
    assert c.layer == "art" and c.session is None and c.frozen_fid is None
    await page.wait_for("live.abort", lambda d: d["session"] == sid)
    assert h.stream.calls_of("DELETE", f"/api/sessions/{sid}")
    exit_freeze = [d for d in page.of("freeze") if d["reason"] == "exit"][0]
    await page.wait_for("unfreeze", lambda d: d["fid"] == exit_freeze["fid"])
    assert page.layer == "art"


async def test_exit_timeout_no_frozen_ack(harness: Harness):
    h = harness
    page = await h.go_live()
    sid = h.screen().session["id"]
    page.ack_frozen = False
    await exit_and_wait(h)
    await assert_clean_exit_abort(h, page, sid)
    assert "ack frozen" in h.screen().last_error
    assert not h.stream.calls_of("POST", f"/api/sessions/{sid}/exit")


async def test_exit_timeout_no_held(harness: Harness):
    h = harness
    h.stream.emit_held = False
    page = await h.go_live()
    sid = h.screen().session["id"]
    t0 = time.monotonic()
    await exit_and_wait(h)
    assert time.monotonic() - t0 >= 0.45          # out transition (0.1 s) + held_extra (0.4 s)
    await assert_clean_exit_abort(h, page, sid)
    assert "session.held" in h.screen().last_error and not page.of("live.leave")


async def test_exit_timeout_no_art_visible(harness: Harness):
    h = harness
    page = await h.go_live()
    sid = h.screen().session["id"]
    page.ack_art = False
    await exit_and_wait(h)
    assert page.of("live.leave")
    await assert_clean_exit_abort(h, page, sid)
    assert "art_visible" in h.screen().last_error


async def test_exit_when_page_already_in_art(harness: Harness):
    h = harness
    h.stream.held_delay = 0.3
    page = await h.go_live()
    sid = h.screen().session["id"]
    await h.api("PUT", "/api/v1/screens/devtest", {"desired": "art"})
    await h.wait_phase("exiting")
    # The page stalls while the out transition runs: the exit just finishes.
    page.layer, page.session = "art", None
    await page.ack(kind="art_visible", session=sid, media_time=5.0, reason="stall")
    await h.wait(lambda: h.screen().session is None and h.screen().phase == "idle", 3)
    assert h.stream.calls_of("DELETE", f"/api/sessions/{sid}") and h.screen().layer == "art"
    assert not page.of("live.leave")


# ---------------------------------------------------------------------------
# Fallbacks: stall / stream error while live -> re-entry with backoff; never parked
# ---------------------------------------------------------------------------

async def test_stall_reentry_with_backoff(harness: Harness):
    h = harness
    page = await h.go_live()
    c = h.screen()
    sid1 = c.session["id"]
    await h.wait_phase("live")
    t0 = time.monotonic()
    await page.stall()
    await h.wait(lambda: c.session is not None and c.session["id"] != sid1 and c.layer == "live"
                 and c.phase in ("entering", "live"), 3, "re-entered on a new session")
    elapsed = time.monotonic() - t0
    assert elapsed >= 0.2, f"first backoff step is 0.2 s (got {elapsed:.3f})"
    assert h.stream.calls_of("DELETE", f"/api/sessions/{sid1}")
    assert page.of("freeze")[-1]["reason"] == "reanchor"
    assert "live.abort" not in page.types(), "the page cut itself; no abort needed"
    assert c.last_error is None and len(c.fallbacks) == 1

    # The second fallback waits for the second backoff step.
    sid2 = c.session["id"]
    await h.wait_phase("live")
    t0 = time.monotonic()
    await page.stall()
    await h.wait(lambda: c.session is not None and c.session["id"] != sid2 and c.layer == "live", 3)
    assert time.monotonic() - t0 >= 0.4


async def test_fallbacks_follow_the_backoff_and_never_park(harness: Harness):
    """S2, degrade, never refuse (owner): every fallback re-enters on the backoff (its last step repeats). No limit,
    no slow mode, never parked."""
    h = harness
    page = await h.go_live()
    c = h.screen()
    for i in range(5):
        await h.wait(lambda: c.layer == "live" and c.phase in ("entering", "live"), 4, f"live #{i}")
        sid = c.session["id"]
        await page.stall()
        await h.wait(lambda: c.session is None or c.session["id"] != sid, 2)
    await h.wait(lambda: c.layer == "live" and c.phase in ("entering", "live"), 4, "live again after 5 fallbacks")
    assert len(c.fallbacks) == 5 and c.phase != "failed"


async def test_a_renderer_restart_is_not_a_fallback(harness: Harness):
    """A deploy ends every session with "service shutdown": not counted, no backoff, straight back."""
    h = harness
    await h.go_live()
    c = h.screen()
    await h.wait(lambda: c.layer == "live", 4, "live")
    before = len(c.fallbacks)
    await c._handle_fallback("stream session.ended: service shutdown")
    assert len(c.fallbacks) == before and c.phase == "idle" and "restarting" in (c.detail or "")
    await h.wait(lambda: c.layer == "live", 5, "back live")


async def test_stream_error_while_live(harness: Harness):
    h = harness
    page = await h.go_live()
    c = h.screen()
    await h.wait_phase("live")
    sid = c.session["id"]
    h.stream.fail_session(sid)
    await page.wait_for("live.abort", lambda d: d["session"] == sid)
    await h.wait(lambda: c.session is not None and c.session["id"] != sid and c.layer == "live", 3)
    assert h.stream.calls_of("DELETE", f"/api/sessions/{sid}")
    assert page.of("freeze")[-1]["reason"] == "reanchor"


async def test_stream_service_lost_waits_then_recovers(harness: Harness):
    h = harness
    page = await h.go_live()
    c = h.screen()
    await h.wait_phase("live")
    assert c.session is not None
    port = h.stream.server.port
    await h.stream.stop()                     # stream_service dies
    await h.wait(lambda: not h.svc.stream.reachable, 3)
    await page.stall()                        # the page notices no frames
    await h.wait(lambda: c.session is None, 2)
    await asyncio.sleep(0.5)
    assert c.phase == "idle" and "stream_service" in c.detail
    # It comes back on the same port; live returns by itself.
    from .fakes import FakeStreamService
    from .conftest import STREAM_TOKEN
    h.stream = FakeStreamService(STREAM_TOKEN)
    await h.stream.start(port=port)
    await h.wait(lambda: c.layer == "live" and c.session is not None and c.session["id"] in h.stream.sessions,
                 10, "live again after stream_service restart")


# ---------------------------------------------------------------------------
# Desired changes mid-handshake
# ---------------------------------------------------------------------------

async def test_switch_to_art_mid_entry_aborts_promptly(harness: Harness):
    h = harness
    page = await h.page()
    page.ack_live = False                      # entry parks in "attaching"
    await put_live(h)
    await h.wait_phase("attaching")
    t0 = time.monotonic()
    st, _ = await h.api("PUT", "/api/v1/screens/devtest", {"desired": "art"})
    await h.wait(lambda: h.screen().session is None and h.screen().phase == "idle", 2)
    assert time.monotonic() - t0 < 0.3, "aborted promptly, not at the 0.4 s timeout"
    c = h.screen()
    assert c.layer == "art" and c.frozen_fid is None and c.last_error is None
    await page.wait_for("live.abort")
    await page.wait_for("unfreeze")
    assert not h.stream.calls_of("POST", "/api/sessions/s-0001/go") and not h.stream.sessions
    assert not [d for d in page.of("freeze") if d["reason"] == "exit"], "no exit handshake needed"
    await asyncio.sleep(0.5)
    assert len(page.of("freeze")) == 1, "and no retry"


async def test_switch_to_art_mid_freeze(harness: Harness):
    h = harness
    page = await h.page()
    page.frozen_delay = 0.2
    await put_live(h)
    await h.wait_phase("freezing")
    await h.api("PUT", "/api/v1/screens/devtest", {"desired": "art"})
    await h.wait(lambda: h.screen().phase == "idle" and h.screen().frozen_fid is None, 2)
    assert not creates(h)
    await page.wait_for("unfreeze")


async def test_live_requested_mid_exit_is_queued(harness: Harness):
    h = harness
    h.stream.held_delay = 0.2
    page = await h.go_live()
    c = h.screen()
    sid1 = c.session["id"]
    await h.api("PUT", "/api/v1/screens/devtest", {"desired": "art"})
    await h.wait_phase("exiting")
    await put_live(h)                          # changes its mind during the exit
    await h.wait(lambda: c.session is not None and c.session["id"] != sid1 and c.layer == "live", 3)
    # The exit ran to completion first (leave, DELETE) and then a fresh entry.
    assert page.of("live.leave") and h.stream.calls_of("DELETE", f"/api/sessions/{sid1}")
    reasons = [d["reason"] for d in page.of("freeze")]
    assert reasons == ["enter", "exit", "enter"]


async def test_scene_change_while_live_patches_in_stream(harness: Harness):
    h = harness
    await h.go_live()
    c = h.screen()
    sid = c.session["id"]
    other = {"live": {**LIVE["live"], "scene": "other-scene"}}
    await put_live(h, other)
    await h.wait(lambda: h.stream.calls_of("PATCH", f"/api/sessions/{sid}"), 2)
    body = h.stream.calls_of("PATCH", f"/api/sessions/{sid}")[0][2]
    assert body == {"scene": "other-scene", "transition": "xfade"}
    assert c.session["id"] == sid and len(creates(h)) == 1
    # A profile change can't be patched: exit + entry on a new session.
    await put_live(h, {"live": {**other["live"], "profile": "hevc-2160p60"}})
    await h.wait(lambda: c.session is not None and c.session["id"] != sid and c.layer == "live", 3)
    assert creates(h)[-1][2]["profile"] == "hevc-2160p60"


async def test_patch_live_api(harness: Harness):
    h = harness
    st, body = await h.api("PATCH", "/api/v1/screens/devtest/live", {"params": {"zoom_rate": 0.5}})
    assert st == 409 and body["error"] == "not_live"
    await h.go_live()
    sid = h.screen().session["id"]
    st, body = await h.api("PATCH", "/api/v1/screens/devtest/live", {"params": {"zoom_rate": 0.5}})
    assert st == 200, body
    assert h.stream.calls_of("PATCH", f"/api/sessions/{sid}")[-1][2] == {"params": {"zoom_rate": 0.5}}
    assert h.screen().desired["live"]["params"] == {"zoom_rate": 0.5}
    st, body = await h.api("PATCH", "/api/v1/screens/devtest/live", {"bogus": 1})
    assert st == 400
    await asyncio.sleep(0.2)
    assert len(creates(h)) == 1, "no reconcile churn after a PATCH"


# ---------------------------------------------------------------------------
# Pages: reconnects, reloads, roles
# ---------------------------------------------------------------------------

async def test_page_reload_while_live_joins_the_running_session(harness: Harness):
    # Show continuity (owner, 14 Oct): a reload must not restart the show. The new page load joins the running
    # session (attach in the welcome), with no re-entry, no new session and no freeze.
    h = harness
    page = await h.go_live()
    c = h.screen()
    sid = c.session["id"]
    await page.close()
    page2 = await h.page()                     # a new page_load_id: it loaded in art
    assert page2.welcome["live"]["session"] == sid and page2.welcome["live"]["attach"]
    await page2.kiosk_state(layer="live", session=sid)
    await asyncio.sleep(0.3)
    assert c.session["id"] == sid and c.layer == "live" and not c._headless()
    assert len(creates(h)) == 1 and not h.stream.calls_of("DELETE", f"/api/sessions/{sid}")
    assert not page2.of("freeze")
    assert len(c.fallbacks) == 0, "a reload is not counted as a fallback"


async def test_reentry_carries_the_look_over(harness: Harness):
    # Show continuity: a fallback re-creates the session; the new one starts from the old one's look.
    h = harness
    page = await h.go_live()
    c = h.screen()
    sid1 = c.session["id"]
    await h.wait_phase("live")
    h.stream.sessions[sid1].update(
        direction={"energy": 0.9}, current_scene="warp-kaleido",
        auto={"enabled": True, "pool": "all", "armed": True, "fx": {"enabled": True, "max": 2, "armed": False}},
        fx={"stack": [{"id": "fx-1", "preset": "bloom-soft", "level": 0.4, "origin": "manual"},
                      {"id": "fx-2", "effect": "chroma", "origin": "auto"}]})
    await page.stall()
    await h.wait(lambda: c.session is not None and c.session["id"] != sid1, 3, "re-entered on a new session")
    body = creates(h)[-1][2]
    assert body["direction"] == {"energy": 0.9} and body["scene"] == "warp-kaleido"
    assert body["auto"] == {"enabled": True, "pool": "all", "fx": {"enabled": True, "max": 2}}
    await h.wait(lambda: h.stream.calls_of("PUT", f"/api/sessions/{c.session['id']}/fx"), 3, "fx carried")
    assert h.stream.calls_of("PUT", f"/api/sessions/{c.session['id']}/fx")[0][2] == {
        "stack": [{"preset": "bloom-soft", "level": 0.4}], "fade_s": 0}


async def test_page_socket_blip_keeps_live(harness: Harness):
    h = harness
    page = await h.go_live()
    c = h.screen()
    sid = c.session["id"]
    await h.wait_phase("live")
    await page.close()
    page2 = await h.page(page_load_id=page.page_load_id)   # same page, new socket
    assert page2.welcome["live"]["session"] == sid
    # No attach in welcome.live: a page still playing doesn't need it, and one that isn't
    # must not cut into the running scene (see the next test).
    assert page2.welcome["live"]["attach"] is None
    await page2.kiosk_state(layer="live", session=sid)
    await asyncio.sleep(0.3)
    assert c.session["id"] == sid and c.layer == "live" and c.phase == "live"
    assert len(creates(h)) == 1 and not page2.of("freeze")


async def test_socket_blip_after_a_lost_stall_ack_reenters_with_a_matched_cut(harness: Harness):
    """The page fell back to art while its socket was down (its art_visible ack was lost) and
    reconnects as the same page. welcome must not make it attach the running session (that
    would be an unmatched cut into mid-scene); its kiosk.state says art, and re-entry runs
    through the full freeze -> anchor handshake."""
    h = harness
    page = await h.go_live()
    c = h.screen()
    sid = c.session["id"]
    await h.wait_phase("live")
    await page.close()
    page2 = FakePage(h.url, page_load_id=page.page_load_id)   # same page_load_id, but in art now
    await page2.connect()
    h.pages.append(page2)
    await page2.wait_for("welcome")
    assert page2.welcome_attached is None and page2.layer == "art", "welcome made the page attach"
    await page2.kiosk_state(layer="art")
    freeze = await page2.wait_for("freeze", timeout=3)
    assert freeze["reason"] == "reanchor"
    attach = await page2.wait_for("live.attach", timeout=3)
    assert attach["session"] != sid
    await h.wait(lambda: c.layer == "live" and c.session and c.session["id"] == attach["session"], 3,
                 "re-entered on a new session")
    assert sid not in h.stream.sessions


async def test_page_gone_too_long_keeps_rendering(make_harness):
    h = await make_harness(timeouts={"adopt_wait_s": 0.5})
    page = await h.go_live()
    c = h.screen()
    sid = c.session["id"]
    await page.close()
    await h.wait(lambda: c._headless(), 3, "session runs on without the page")
    assert not h.stream.calls_of("DELETE", f"/api/sessions/{sid}") and c.layer == "live"
    # A page that comes later joins the running session: attach in the welcome, no new session.
    n = len(creates(h))
    page2 = await h.page()
    assert page2.welcome["live"]["session"] == sid and page2.welcome["live"]["attach"]["url"]
    await page2.kiosk_state()
    await h.wait(lambda: not c._headless(), 2, "joined")
    assert len(creates(h)) == n and not page2.of("freeze") and c.session["id"] == sid


async def test_no_page_goes_live_and_a_page_joins(harness: Harness):
    h = harness
    await put_live(h)
    c = h.screen()
    await h.wait(lambda: c.layer == "live" and c.phase in ("entering", "live"), 3, "live with no page")
    sid = c.session["id"]
    assert c.session.get("headless") and len(creates(h)) == 1
    assert creates(h)[0][2]["anchor"] == {"rgb": [0, 0, 0]}      # no current art known: black
    assert h.stream.calls_of("POST", f"/api/sessions/{sid}/go")
    page = await h.page()
    assert page.welcome["live"]["session"] == sid and page.welcome["live"]["attach"]["url"]
    await page.ack(kind="live_visible", session=sid, media_time=0.0)
    await h.wait(lambda: not c._headless(), 2, "joined")
    assert not page.of("freeze") and len(creates(h)) == 1


async def test_viewers_get_mask_but_no_control(harness: Harness):
    h = harness
    viewer = await h.page(role="viewer")
    st, body = await h.api("GET", "/api/v1/status")
    assert body["screens"]["devtest"]["observed"]["page_connected"] is False
    assert body["screens"]["devtest"]["observed"]["viewers"] == 1
    await h.go_live()
    # A viewer is a subscriber (pub/sub): it is attached to the show, but gets no handshakes.
    assert not [t for t in viewer.types() if t in ("freeze", "unfreeze")]
    assert viewer.welcome["live"] is None
    await viewer.wait_for("live.attach", lambda d: d["session"] == h.screen().session["id"])
    # A viewer's acks are ignored.
    await viewer.ack(kind="art_visible", session=h.screen().session["id"], reason="stall")
    await asyncio.sleep(0.2)
    assert h.screen().layer == "live"


async def test_duplicate_glass_clients_warn_and_newest_is_driven(harness: Harness):
    h = harness
    ws_events = await h.http.ws_connect(h.url + "/api/v1/events?token=" + "r" * 64)
    p1 = await h.page()
    p2 = await h.page()
    logs = []
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline and not logs:
        msg = await ws_events.receive(timeout=2)
        d = msg.json()
        if d["type"] == "log" and "glass clients" in d["data"]["msg"]:
            logs.append(d)
    await ws_events.close()
    assert logs and logs[0]["data"]["level"] == "warning"
    await h.go_live(p2)
    assert p2.of("freeze") and not p1.of("freeze")
    st, body = await h.api("GET", "/api/v1/status")
    assert body["screens"]["devtest"]["observed"]["glass_clients"] == 2


async def test_kiosk_state_reaches_status(harness: Harness):
    h = harness
    page = await h.page(role="lab")
    await page.kiosk_state()
    await h.wait(lambda: h.screen().kiosk_state is not None, 2)
    st, body = await h.api("GET", "/api/v1/status")
    obs = body["screens"]["devtest"]["observed"]
    assert obs["page_role"] == "lab" and obs["page_connected"] is True
    assert obs["kiosk_state"]["layer"] == "art" and obs["kiosk_state"]["base_url"] == page.state["base_url"]


async def test_kiosk_state_art_while_live_is_a_fallback(harness: Harness):
    h = harness
    page = await h.go_live()
    c = h.screen()
    await h.wait_phase("live")
    sid = c.session["id"]
    await page.kiosk_state(layer="art")
    await h.wait(lambda: len(c.fallbacks) == 1, 5, "the fallback counted")   # after the old session is ended
    assert len(h.stream.calls_of("DELETE", f"/api/sessions/{sid}")) == 1
    await h.wait(lambda: c.layer == "live" and c.session is not None and c.session["id"] != sid, 5, "live again")
    assert len(c.fallbacks) == 1


async def test_a_page_back_from_a_hidden_tab_in_art_is_offered_the_running_session(harness: Harness):
    """A hidden tab stops painting video; back in view it shows art. The renderer never stopped: the page is offered
    the session again, which carries on (no DELETE, no new session, no fallback)."""
    h = harness
    page = await h.go_live()
    c = h.screen()
    await h.wait_phase("live")
    sid = c.session["id"]
    await page.send("kiosk.state", {"layer": "live", "frozen": False, "live": {"session": sid},
                                    "visibility": "visible", "visibility_changes": 0})
    await page.send("kiosk.state", {"layer": "art", "frozen": False, "live": None,
                                    "visibility": "visible", "visibility_changes": 2})
    await h.wait(lambda: any(d.get("session") == sid and d.get("rejoin") for d in page.of("live.attach")), 2,
                 "offered again")
    assert c.session["id"] == sid and not c.fallbacks
    assert not h.stream.calls_of("DELETE", f"/api/sessions/{sid}")


async def test_dead_page_socket_is_closed(harness: Harness):
    h = harness
    page = await h.page(hb_interval=100)        # never sends hb
    await h.wait(lambda: page.ws.closed, 3, "server closed the silent socket")
    assert page.ws.close_code == 4001


async def test_server_sends_hb_when_idle(harness: Harness):
    h = harness
    page = await h.page()
    hb = []
    orig = page._handle

    async def spy(t, d):
        if t == "hb":
            hb.append(time.monotonic())
        await orig(t, d)

    page._handle = spy
    await asyncio.sleep(1.0)
    assert len(hb) >= 2                         # page_hb_idle_s = 0.3 in tests


async def test_unknown_screen_and_bad_role(harness: Harness):
    h = harness
    # Unknown screen: the upgrade is accepted and closed with 4404 (a refused upgrade would
    # look like a network failure, 1006, to the page).
    ws = await h.http.ws_connect(h.url + "/v1/screen/nope?role=kiosk")
    await ws.receive(timeout=2)
    assert ws.close_code == 4404
    await ws.close()
    async with h.http.get(h.url + "/v1/screen/devtest?role=boss") as r:
        assert r.status == 400


async def test_live_disabled_screen_refused(harness: Harness):
    h = harness
    st, body = await h.api("PUT", "/api/v1/screens/north-screen", {"desired": LIVE})
    assert st == 409 and body["error"] == "live_disabled"
    page = await h.page(screen="north-screen")
    assert page.welcome["policy"] == {"live_enabled": False, "mask_push": False, "timed_reload": True}
    assert page.welcome["mask"] is None


# ---------------------------------------------------------------------------
# Restart: re-read desired state and the sessions; adopt or delete orphans
# ---------------------------------------------------------------------------

async def test_restart_adopts_live_session(harness: Harness):
    h = harness
    page = await h.go_live()
    await h.wait_phase("live")
    sid = h.screen().session["id"]
    await page.close()
    await h.restart_room()                     # room_service restarts; the session keeps running
    c = h.screen()
    assert c.desired == LIVE or c.desired["live"]["scene"] == "fractal-zoom"
    page2 = await h.page(page_load_id=page.page_load_id)   # the same page reconnects, still playing
    page2.layer, page2.session = "live", sid
    assert page2.welcome["live"]["session"] == sid
    await page2.kiosk_state()
    await h.wait(lambda: c.phase == "live" and c.session and c.session["id"] == sid, 3, "adopted")
    assert not h.stream.calls_of("DELETE", f"/api/sessions/{sid}")
    assert len(creates(h)) == 1 and not page2.of("freeze")
    # And it can still leave live normally.
    await exit_and_wait(h)
    assert page2.of("live.leave") and h.stream.calls_of("DELETE", f"/api/sessions/{sid}")


async def test_restart_deletes_orphan_when_page_shows_art(harness: Harness):
    h = harness
    page = await h.go_live()
    sid = h.screen().session["id"]
    await page.close()
    await h.restart_room()
    page2 = await h.page()                     # a reloaded page: art
    await page2.kiosk_state(layer="art")
    c = h.screen()
    await h.wait(lambda: h.stream.calls_of("DELETE", f"/api/sessions/{sid}"), 3, "orphan deleted")
    # desired is still live: a fresh entry follows.
    await h.wait(lambda: c.layer == "live" and c.session and c.session["id"] != sid, 3)


async def test_restart_no_page_drops_sessions_after_wait(harness: Harness):
    h = harness
    page = await h.go_live()
    sid = h.screen().session["id"]
    await page.close()
    await h.restart_room()
    await h.wait(lambda: h.stream.calls_of("DELETE", f"/api/sessions/{sid}"), 3, "dropped after adopt_wait_s")
    # The old session is let go. (desired is still live, so a new headless session may already be up: live renders
    # whether or not a page shows it. Asserting "no session" right after the DELETE raced that re-entry.)
    c = h.screen()
    await h.wait(lambda: c.session is None or c.session["id"] != sid, 2, "old session let go")
    assert c.session is None or c.session.get("headless")


async def test_restart_while_art_deletes_stray_sessions(harness: Harness):
    h = harness
    await h.page()
    # A session of ours the room no longer uses (a crash mid-entry), and others' sessions
    # (owner tags, DCL v3 §4.7.6): only ours is ever deleted; the others are reported.
    h.stream.sessions["s-stray"] = {"session": "s-stray", "screen": "devtest", "state": "holding"}
    h.svc.screens.own("s-stray", "devtest")
    h.stream.sessions["s-theirs"] = {"session": "s-theirs", "screen": "devtest", "state": "holding"}
    h.stream.sessions["s-alien"] = {"session": "s-alien", "screen": "nowhere", "state": "live"}
    await h.restart_room()
    page2 = await h.page()
    await page2.kiosk_state(layer="art")
    await h.wait(lambda: "s-stray" not in h.stream.sessions, 3, "our stray deleted")
    assert {"s-theirs", "s-alien"} <= set(h.stream.sessions), "other instances' sessions are left alone"
    st, s = await h.api("GET", "/api/v1/status")
    assert "s-theirs" in json.dumps(s["stream_service"].get("foreign_sessions"))


# ---------------------------------------------------------------------------
# Snapshotter readiness and prefetch
# ---------------------------------------------------------------------------

async def test_cold_snapshotter_is_waited_for_before_the_freeze(harness: Harness):
    h = harness
    h.snap.ready_delay = 1.0                   # longer than the 0.4 s snapshot budget
    page = await h.page()
    t0 = time.monotonic()
    await put_live(h)
    await asyncio.sleep(0.5)
    assert not page.of("freeze"), "nothing is frozen while the art-only page loads"
    assert h.screen().detail == "waiting for the snapshotter"
    await h.wait(lambda: h.screen().layer == "live", 3)
    assert time.monotonic() - t0 >= 1.0 and h.screen().last_error is None


async def test_a_snapshotter_that_is_not_ready_never_stops_an_entry(make_harness):
    h = await make_harness(timeouts={"backoff_s": [30.0]})
    h.snap.not_ready = "chrome missing"
    page = await h.page()
    await h.go_live(page)
    assert page.of("freeze") and h.screen().layer == "live"


async def test_kiosk_state_prefetches_new_stills(harness: Harness):
    h = harness
    page = await h.page()
    await page.kiosk_state()
    await page.kiosk_state()                   # same still: once
    page.state = {**page.state, "base_url": "/output/devtest.jpg?v=9"}
    await page.kiosk_state()
    await h.wait(lambda: len(h.snap.prefetched) == 2, 2)
    assert [s["base_url"] for _, s in h.snap.prefetched] == ["/output/devtest.jpg?v=1", "/output/devtest.jpg?v=9"]
    assert h.snap.prefetched[0][1]["flags"] == {"nomask": False, "nocolour": False, "fit": "fit"}
    north = await h.page(screen="north-screen")          # live disabled: no point
    await north.kiosk_state()
    await asyncio.sleep(0.2)
    assert all(scr == "devtest" for scr, _ in h.snap.prefetched)


async def test_restart_mid_entry_releases_freeze_and_sends_go(make_harness):
    # adopt_wait_s 3: the page must reconnect and report within it; 1 s was tight on a busy host.
    h = await make_harness(timeouts={"adopt_wait_s": 3.0})
    page = await h.page()
    page.ack_live = False                      # parks in attaching (frozen, session holding)
    await put_live(h)
    await h.wait_phase("attaching")
    sid = h.screen().session["id"]
    fid = h.screen().frozen_fid
    await h.restart_room()                     # the room goes away mid-handshake (page stays)
    assert not h.stream.calls_of("DELETE"), "the restart itself aborts nothing"
    page2 = await h.page(page_load_id=page.page_load_id)
    # The stale freeze is released only after adoption has resolved (DCL v3 §4.7.6).
    await asyncio.sleep(0.2)
    assert not page2.of("unfreeze"), "released before adoption resolved"
    # The page had cut to the anchor just before the restart: it shows the holding session.
    page2.layer, page2.session = "live", sid
    await page2.kiosk_state()
    await h.wait(lambda: h.stream.calls_of("POST", f"/api/sessions/{sid}/go"), 3, "go sent after adoption")
    c = h.screen()
    await h.wait(lambda: c.phase in ("entering", "live") and c.session["id"] == sid, 3)
    await page2.wait_for("unfreeze", lambda d: d["fid"] == fid)


async def test_one_stream_death_is_one_fallback(harness: Harness):
    h = harness
    page = await h.go_live()
    c = h.screen()
    await h.wait_phase("live")
    sid = c.session["id"]
    page.ack_art = False                       # no abort ack: the fallback waits abort_ack_s
    h.stream.emit({"type": "session.state", "session": sid, "screen": "devtest", "state": "ended"})
    await asyncio.sleep(0.05)
    h.stream.emit({"type": "session.ended", "session": sid, "screen": "devtest", "reason": "error",
                   "detail": "service shutdown"})
    h.stream.emit({"type": "session.error", "session": sid, "screen": "devtest", "detail": "late"})
    await h.wait(lambda: c.session is not None and c.session["id"] != sid and c.layer == "live", 3)
    assert len(c.fallbacks) == 1


async def test_restart_same_page_adopts_without_waiting_for_kiosk_state(make_harness):
    h = await make_harness(timeouts={"adopt_wait_s": 5.0})
    page = await h.go_live()
    await h.wait_phase("live")
    sid = h.screen().session["id"]
    await h.restart_room()
    t0 = time.monotonic()
    page2 = await h.page(page_load_id=page.page_load_id)     # no kiosk.state sent
    c = h.screen()
    await h.wait(lambda: c.phase == "live" and "adopted" in c.detail, 2, "adopted from the hello")
    assert time.monotonic() - t0 < 1.0 and c.session["id"] == sid
    assert not h.stream.calls_of("DELETE")
    # kiosk.state still overrides: the page actually shows art -> a fallback and a fresh entry.
    await page2.kiosk_state(layer="art")
    await h.wait(lambda: c.session is not None and c.session["id"] != sid and c.layer == "live", 4)


# ---------------------------------------------------------------------------
# Review fixes
# ---------------------------------------------------------------------------

async def test_patch_in_flight_does_not_undo_a_switch_to_art(harness: Harness):
    """A live PATCH takes a round trip; a PUT art meanwhile must win (it used to be
    overwritten by the PATCH's result, sending the screen straight back live)."""
    h = harness
    await h.go_live()
    c = h.screen()
    await h.wait_phase("live")
    h.stream.patch_delay = 0.3
    patch = asyncio.get_running_loop().create_task(
        h.api("PATCH", "/api/v1/screens/devtest/live", {"params": {"zoom_rate": 1.5}}))
    await asyncio.sleep(0.05)
    st, _ = await h.api("PUT", "/api/v1/screens/devtest", {"desired": "art"})
    assert st == 202
    st, _ = await patch
    assert st == 200
    assert c.desired == "art"
    await h.wait(lambda: c.session is None and c.phase == "idle", 3, "exit done")
    await asyncio.sleep(0.4)
    assert c.desired == "art" and c.layer == "art" and len(creates(h)) == 1, "came back live"


async def test_orphan_sweep_deletes_stray_sessions_but_not_ours(harness: Harness):
    h = harness
    await h.go_live()
    c = h.screen()
    sid = c.session["id"]
    h.stream.sessions["s-stray"] = {"session": "s-stray", "screen": "devtest", "state": "holding",
                                    "profile": "h264-720p30", "created_at": 0, "scene": "x"}
    h.svc.screens.own("s-stray", "devtest")         # ours, but no controller uses it (failed DELETE)
    h.stream.sessions["s-theirs"] = {"session": "s-theirs", "screen": "devtest", "state": "holding",
                                     "profile": "h264-720p30", "created_at": 0, "scene": "x"}
    h.stream.sessions["s-other"] = {"session": "s-other", "screen": "not-ours", "state": "holding",
                                    "profile": "h264-720p30", "created_at": 0, "scene": "x"}
    h.svc.screens.request_sweep(0)
    await h.wait(lambda: "s-stray" not in h.stream.sessions, 3, "stray deleted")
    assert sid in h.stream.sessions and c.session["id"] == sid and c.layer == "live"
    assert {"s-theirs", "s-other"} <= set(h.stream.sessions), "only sessions we created are swept"


async def test_slow_create_times_out_counts_and_its_late_session_is_swept(make_harness):
    """POST /api/sessions is bounded (the page is frozen meanwhile). A create that completes
    server-side after we gave up is swept rather than left on the GPU until its TTL."""
    h = await make_harness(timeouts={"create_session_s": 0.2})
    page = await h.page()
    c = h.screen()
    h.stream.create_delay = 0.6
    await put_live(h)
    await page.wait_for("unfreeze", timeout=3)
    await h.wait(lambda: c._entry_failures == 1, 2, "a timeout with stream_service up counts")
    assert c.layer == "art" and c.session is None
    h.stream.create_delay = 0.0
    await h.wait(lambda: c.layer == "live" and c.phase in ("entering", "live"), 5, "retry went live")
    await h.wait(lambda: list(h.stream.sessions) == [c.session["id"]], 3, "only the live session left")


async def test_mode_sets_page_timed_reload_policy(make_harness, tmp_path):
    (tmp_path / "modes.yaml").write_text("""
default: gallery
modes:
  gallery:
    state:
      screens.devtest: art
      page.devtest.timed_reload: true
  live-test:
    state:
      screens.devtest: {live: {scene: fractal-zoom, transitions: {in: xfade, out: xfade}, profile: h264-720p30}}
      page.devtest.timed_reload: false
transitions:
  - {from: "*", to: "*", steps: [rest]}
""")
    h = await make_harness()
    page = await h.page()
    assert page.welcome["policy"]["timed_reload"] is True

    async def report_policy_when_sent() -> None:
        n = 0
        while True:
            if len(page.policy_seen) > n:
                n = len(page.policy_seen)
                await page.kiosk_state()          # the page reports the policy it applied
            await asyncio.sleep(0.02)

    reporter = asyncio.get_running_loop().create_task(report_policy_when_sent())
    try:
        st, body = await h.api("PUT", "/api/v1/mode", {"mode": "live-test"})
        assert st == 202
        await h.wait(lambda: h.svc.coordinator.s["mode"]["current"] == "live-test", 5, "live-test")
        tr = h.svc.coordinator.s["last_transition"]
        step = [s for s in tr["steps"] if s["subsystem"] == "page.devtest.timed_reload"][0]
        assert step["status"] == "ok", step
        assert page.policy_seen[-1] == {"live_enabled": True, "mask_push": True, "timed_reload": False}
        st, s = await h.api("GET", "/api/v1/status")
        assert s["screens"]["devtest"]["policy"]["timed_reload"] is False
        assert s["screens"]["devtest"]["policy"]["timed_reload_applied"] is False
        assert s["subsystems"]["page"]["members"]["devtest.timed_reload"]["believed"] is False
        late = await h.page(role="viewer")
        assert late.welcome["policy"]["timed_reload"] is False      # welcome carries the value
        # Survives a restart.
        reporter.cancel()
        await h.restart_room()
        again = await h.page()
        assert again.welcome["policy"]["timed_reload"] is False
    finally:
        reporter.cancel()


async def test_a_slow_page_report_holds_no_screens_entry(make_harness, tmp_path):
    """20 Oct: the policy went to north, south and devtest one after another, each waiting for the page's next
    kiosk.state (every 5 s), and only then did the screens start: 9 s lost. Now every page is told at once, the screens
    step starts at once (each page gets its policy before its own freeze), and the reports are proved behind it."""
    live = {"live": {"scene": "fractal-zoom", "transitions": {"in": "xfade", "out": "xfade"}, "profile": "h264-720p30"}}
    (tmp_path / "modes.yaml").write_text(f"""
default: gallery
modes:
  gallery:
    state:
      screens.devtest: art
      screens.north-screen: art
      page.devtest.timed_reload: true
      page.north-screen.timed_reload: true
  live-test:
    state:
      screens.devtest: {json.dumps(live)}
      screens.north-screen: {json.dumps(live)}
      page.devtest.timed_reload: false
      page.north-screen.timed_reload: false
transitions:
  - {{from: "*", to: "*", steps: [page, screens, rest]}}
""")
    on = {"gpu": 0, "live_enabled": True, "mask_push": True}
    h = await make_harness(timeouts={"policy_ack_s": 5.0},
                           screens={"devtest": on, "north-screen": on,
                                    "south-screen": {"gpu": 1, "live_enabled": False, "mask_push": False}})
    dev, north = await h.page(), await h.page("north-screen")
    await h.wait(lambda: h.svc.coordinator.s["mode"]["current"] == "gallery", 3, "gallery")
    for p in (dev, north):
        await p.kiosk_state()                    # they report a policy: the adapter waits for the next report
    await h.wait(lambda: all(h.screen(s).kiosk_state for s in ("devtest", "north-screen")), 2, "reports in")
    north_reported = asyncio.Event()

    async def report(page, delay, done=None) -> None:
        await page.wait_for("policy", lambda d: d.get("timed_reload") is False, timeout=5)
        await asyncio.sleep(delay)
        await page.kiosk_state()
        if done:
            done.set()
    loop = asyncio.get_running_loop()
    reporters = [loop.create_task(report(dev, 0.0)), loop.create_task(report(north, 2.5, north_reported))]
    try:
        st, _ = await h.api("PUT", "/api/v1/mode", {"mode": "live-test"})
        assert st == 202
        await dev.wait_for("freeze", timeout=2.0)
        await north.wait_for("freeze", timeout=2.0)
        assert not north_reported.is_set()       # both entries started while north's report was still due
        for p in (dev, north):                   # each page had its policy before its own freeze
            types = p.types()
            assert types.index("policy") < types.index("freeze"), types
        await h.wait(lambda: h.svc.coordinator.s["mode"]["current"] == "live-test", 8, "live-test")
        tr = h.svc.coordinator.s["last_transition"]
        assert north_reported.is_set() and tr["status"] == "ok", tr
        assert {r["status"] for r in tr["steps"] if r["subsystem"].startswith("page.")} == {"ok"}
    finally:
        for t in reporters:
            t.cancel()


async def test_warm_hint_at_entry_start(harness: Harness):
    """POST /api/workers/warm goes as the entry starts, not awaited: the screen's render worker cold-starts during the
    freeze and the snapshot, not after the session create."""
    h = harness
    page = await h.page()
    page.frozen_delay = 0.3
    st, _ = await h.api("PUT", "/api/v1/screens/devtest", {"desired": LIVE})
    assert st == 202
    await page.wait_for("freeze", timeout=2)
    await h.wait(lambda: h.stream.warms, 0.25, "warm hint")
    assert h.stream.warms[0][1] == {"screen": "devtest", "gpu": 0}
    assert not h.stream.calls_of("POST", "/api/sessions")      # still frozen: no session yet
    await h.wait(lambda: h.screen().layer == "live", 3, "live")


async def test_a_failed_warm_hint_never_holds_the_entry(harness: Harness):
    h = harness
    h.stream.warm_status = 500
    await h.go_live()
    assert h.screen().phase in ("entering", "live") and h.stream.warms


REEF = {"live": {"scene": "the-reef", "transitions": {"out": "xfade"}, "profile": "h264-720p30"}}


async def test_a_scene_that_loads_first_does_so_behind_the_art(harness: Harness):
    """The page keeps its art, not frozen, with the loading sign; then the usual entry, opening with the scene's own
    entrance."""
    h = harness
    page = await h.page()
    h.stream.ahead = {"ready": False, "done": 0.4, "left_s": 9.0}
    await h.api("PUT", "/api/v1/screens/devtest", {"desired": REEF})
    sign = await page.wait_for("art.loading", timeout=2)
    assert sign["label"] == "Loading the reef" and sign["left_s"] == 14.0      # with the 5 s from loaded to moving
    assert 0.25 < sign["done"] < 0.27                                          # 0.4 of the 9 s that are loading
    await asyncio.sleep(0.7)
    assert h.screen().phase == "loading" and h.screen().layer == "art" and h.screen().frozen_fid is None
    assert not h.stream.calls_of("POST", "/api/sessions") and len([w for w in h.stream.warms if "scene" in w[1]]) >= 2
    assert h.stream.warms[0][1]["scene"] == "the-reef" and h.stream.warms[0][1]["profile"] == "h264-720p30"
    h.stream.ahead = {"ready": True}
    await h.wait(lambda: h.screen().layer == "live", 3, "live")
    body = h.stream.calls_of("POST", "/api/sessions")[0][2]
    assert body["transitions"] == {"in": "rise", "out": "xfade"}
    assert h.screen().desired == REEF                  # what was asked for is not rewritten
    # the sign stays through the freeze, the still and the start (owner, 27 Dec), until the painting begins to move
    signs = [d for t, d in page.received if t == "art.loading"]
    assert signs and all(s["label"] == "Loading the reef" for s in signs)
    done = [s["done"] for s in signs]                  # loaded: the ring fills over the rest of the wait, and never goes back
    assert done == sorted(done) and signs[-1]["done"] == 1.0 and signs[-1]["over_s"] > 5.0
    await h.wait(lambda: h.screen().phase == "entering", 2, "entering")
    sid = h.screen().session["id"]
    h.stream.emit({"type": "session.panel", "session": sid, "screen": "devtest", "way": "up", "pts": 1.5, "seconds": 3.0})
    end = await page.wait_for("art.loading", timeout=1, pred=lambda d: d["label"] is None)
    assert end == {"label": None, "session": sid, "pts": 1.5}
    assert h.screen()._enter_s < 5.0                   # learned from this one


@pytest.mark.parametrize("by", ["desired", "picker", "tile"])
async def test_a_live_screen_goes_by_way_of_the_art_to_a_scene_that_loads(harness: Harness, by: str):
    """From another scene (a mode's, or picked on the Room page): back to the art, and in from there as from art, with the sign."""
    h = harness
    page = await h.go_live()
    first = h.screen().session["id"]
    h.stream.ahead = {"ready": False, "done": 0.4, "left_s": 9.0}
    if by == "desired":
        await h.api("PUT", "/api/v1/screens/devtest", {"desired": REEF})
    elif by == "picker":
        st, _ = await h.api("PATCH", "/api/v1/screens/devtest/live", {"scene": "the-reef"})
        assert st == 200
    else:
        st, _ = await h.api("POST", "/api/v1/screens/devtest/cue", {"to": "the-reef", "at": "now"})
        assert st == 202
    assert (await page.wait_for("art.loading", timeout=6))["label"] == "Loading the reef"
    assert h.screen().layer == "art" and h.screen().phase == "loading"
    assert not [b for _, p, b in h.stream.calls_of("PATCH", "/api/sessions") if "scene" in (b or {})]   # never in the stream
    assert not [p for _, p, _ in h.stream.calls_of("POST", "/api/sessions") if p.endswith("/cue")]
    h.stream.ahead = {"ready": True}
    await h.wait(lambda: h.screen().layer == "live", 5, "live")
    assert h.screen().session["id"] != first
    assert h.stream.calls_of("POST", "/api/sessions")[-1][2]["transitions"]["in"] == "rise"
    assert h.screen().desired["live"]["scene"] == "the-reef"


async def test_back_to_art_while_it_loads_takes_the_sign_away(harness: Harness):
    h = harness
    page = await h.page()
    h.stream.ahead = {"ready": False}
    await h.api("PUT", "/api/v1/screens/devtest", {"desired": REEF})
    await page.wait_for("art.loading", timeout=2)
    await h.api("PUT", "/api/v1/screens/devtest", {"desired": "art"})
    await h.wait(lambda: h.screen().phase == "idle", 1, "idle")
    await page.wait_for("art.loading", timeout=1, pred=lambda d: d["label"] is None)
    await asyncio.sleep(0.6)
    assert h.screen().phase == "idle" and not h.stream.calls_of("POST", "/api/sessions")


async def test_a_scene_that_never_loads_goes_live_anyway(harness: Harness):
    h = harness
    h.screen().t.load_in_art_s = 0.3
    h.stream.ahead = {"ready": False}
    await h.go_live(desired=REEF)
    assert "in" not in h.stream.calls_of("POST", "/api/sessions")[0][2]["transitions"]


async def test_loading_ahead_that_fails_or_an_entrance_asked_for(harness: Harness):
    h = harness
    h.stream.warm_status = 500                         # an entry like any other
    page = await h.go_live(desired=REEF)
    await h.api("PUT", "/api/v1/screens/devtest", {"desired": "art"})
    await h.wait(lambda: h.screen().layer == "art" and h.screen().session is None, 3, "art")
    h.stream.warm_status = 200
    assert body_of(h)["transitions"] == {"in": "rise", "out": "xfade"}
    await h.go_live(page, {"live": {**REEF["live"], "transitions": {"in": "xfade"}}})
    assert body_of(h)["transitions"] == {"in": "xfade", "out": "rise"}


async def test_it_closes_the_way_it_opens(harness: Harness):
    """The exit uses the scene's own way too when none was asked for: the one its session was made with."""
    h = harness
    await h.go_live(desired={"live": {"scene": "the-reef", "profile": "h264-720p30"}})
    assert body_of(h)["transitions"] == {"in": "rise", "out": "rise"} and h.screen().session["created_out"] == "rise"
    await h.api("PUT", "/api/v1/screens/devtest", {"desired": "art"})
    await h.wait(lambda: h.screen().layer == "art" and h.screen().session is None, 3, "art")
    assert "transition" not in next(c[2] for c in h.stream.calls if c[1].endswith("/exit"))


def body_of(h: Harness) -> dict:
    return [c for c in h.stream.calls if c[:2] == ("POST", "/api/sessions")][-1][2]


async def test_unfreeze_lost_with_the_socket_is_sent_on_reconnect(harness: Harness):
    """The page's socket drops mid-entry and the entry aborts: its unfreeze had nowhere to
    go. The page (still frozen) reconnects and gets it right after its welcome, rather
    than sitting frozen until its own 30 s safety timeout."""
    h = harness
    page = await h.page()
    page.ack_live = False
    st, _ = await h.api("PUT", "/api/v1/screens/devtest", {"desired": "art"})
    await put_live(h)
    await h.wait_phase("attaching")
    fid, sid = h.screen().frozen_fid, h.screen().session["id"]
    await page.close()
    await h.wait(lambda: sid not in h.stream.sessions and h.screen().frozen_fid is None, 2, "entry aborted")
    await h.api("PUT", "/api/v1/screens/devtest", {"desired": "art"})   # don't go on live without the page
    await h.wait(lambda: h.screen().session is None and h.screen()._handshake is None, 2, "back to art")
    page2 = await h.page(page_load_id=page.page_load_id)
    unf = await page2.wait_for("unfreeze", lambda d: d["fid"] == fid, timeout=2)
    assert unf["fid"] == fid
    types = page2.types()
    assert types.index("welcome") < types.index("unfreeze"), types


async def test_identical_art_state_reuses_the_snapshot(harness: Harness):
    """The snapshot is a pure function of the ArtState: an exit whose acked state is exactly
    the entry's (held mask, same still) reuses the anchor PNG instead of a 1-3 s 4K capture."""
    h = harness
    page = await h.go_live()
    c = h.screen()
    await h.wait_phase("live")
    assert len(h.snap.calls) == 1
    st, _ = await h.api("PUT", "/api/v1/screens/devtest", {"desired": "art"})
    await h.wait(lambda: c.session is None and c.phase == "idle", 3, "exit done")
    assert len(h.snap.calls) == 1, "identical state: no second capture"
    exit_call = [x for x in h.stream.calls if x[1].endswith("/exit")][0][2]
    post = h.stream.calls_of("POST", "/api/sessions")[0][2]
    assert exit_call["target"]["png_b64"] == post["anchor"]["png_b64"]
    assert "live.leave" in page.types() and "live.abort" not in page.types()
    # A different mask is a different state: captured again.
    page.state = {**page.state, "mask": {**page.state["mask"], "brightness": 0.42}}
    await h.go_live(page)
    assert len(h.snap.calls) == 2


async def test_an_exit_still_that_fails_exits_at_once_to_the_last_still_or_black(harness: Harness):
    h = harness
    page = await h.go_live()
    c = h.screen()
    await h.wait_phase("live")
    page.state = {**page.state, "base_url": "/output/devtest.jpg?v=9"}     # needs a fresh capture
    h.snap.fail_times = 1
    n_calls = len(h.snap.calls)
    st, _ = await h.api("PUT", "/api/v1/screens/devtest", {"desired": "art"})
    await h.wait(lambda: c.session is None and c.phase == "idle", 3, "exit done")
    assert len(h.snap.calls) == n_calls + 1, "one try, no retry"
    assert "live.leave" in page.types() and "live.abort" not in page.types(), "the exit went on"
    exits = [b for m, path, b in h.stream.calls if m == "POST" and path.endswith("/exit")]
    assert exits[-1]["target"] == {"rgb": [0, 0, 0]} and "without a matched cut" in c.unmatched
    # A good exit keeps its still; a later failed one exits to that still.
    await h.go_live(page)
    await h.wait_phase("live")
    page.state = {**page.state, "base_url": "/output/devtest.jpg?v=10"}
    st, _ = await h.api("PUT", "/api/v1/screens/devtest", {"desired": "art"})
    await h.wait(lambda: c.session is None and c.phase == "idle", 3, "exit done")
    assert c.target_png is not None
    good = c.target_png
    await h.go_live(page)
    await h.wait_phase("live")
    page.state = {**page.state, "base_url": "/output/devtest.jpg?v=11"}
    h.snap.fail_times = 1
    st, _ = await h.api("PUT", "/api/v1/screens/devtest", {"desired": "art"})
    await h.wait(lambda: c.session is None and c.phase == "idle", 3, "exit done")
    import base64
    exits = [b for m, path, b in h.stream.calls if m == "POST" and path.endswith("/exit")]
    assert base64.b64decode(exits[-1]["target"]["png_b64"]) == good


async def test_a_new_mode_never_gets_the_old_scene_when_the_exit_is_cut_hard(harness: Harness):
    """23 Dec, "Aquarium, two windows": a screen whose window never said it was back on art was cut hard, then its new
    session was made with the scene it had before. The scene the mode names is the one that comes."""
    h, c = harness, harness.screen()
    page = await h.go_live(desired={"live": {"scene": "ink-storm", "auto": False, "profile": "h264-720p30"}})
    await h.wait_phase("live")
    first = c.session["id"]
    h.stream.sessions[first]["current_scene"] = "ink-storm"  # (the real renderer says what it is on)
    page.ack_art = False                                     # the exit runs out of time: the hard cut
    st, _ = await h.api("PUT", "/api/v1/screens/devtest",
                        {"desired": {"live": {"scene": "tunnel", "auto": False, "profile": "h264-1080p60"}}})
    assert st == 202
    await h.wait(lambda: c.session is not None and c.session["id"] != first, 8, "a new session")
    assert any(ty == "live.abort" for ty in page.types()), "it was cut hard"
    made = [b for m, path, b in h.stream.calls if m == "POST" and path == "/api/sessions"]
    assert "tunnel" in json.dumps(made[-1]["scene"]), made[-1]["scene"]


async def test_a_new_mode_does_not_carry_the_old_direction(harness: Harness):
    """2b's audit (17 Oct): a re-created session within CARRY_S carries palette and FX, but not a different mode's
    direction (the same live value, a reload or fallback, still carries it)."""
    c = harness.screen()
    old_live = {"auto": True, "direction": {"energy": 0.9, "moods": ["euphoric"]}}
    c._carry = {"at": c._now(), "look": {"direction": {"energy": 0.9, "moods": ["euphoric"]}, "palette": "ember"},
                "fx": [], "live": old_live}
    out, _, _ = await c._session_look({"auto": True})
    assert "direction" not in out and out["palette"] == "ember"
    out, _, _ = await c._session_look(old_live)
    assert out["direction"] == {"energy": 0.9, "moods": ["euphoric"]}


async def test_live_diagnostics_hud(harness: Harness):
    """docs/LIVE_DIAGNOSTICS.md: diag.<screen> -> set_hud: on the next create while in art, PATCHed while live."""
    h = harness
    c = h.screen()
    c.set_hud(True)
    st, body = await h.api("GET", "/api/v1/status")
    assert body["screens"]["devtest"]["hud"] == {"wanted": True, "applied": False, "failed": None}
    await h.go_live()
    create = [b for m, p, b in h.stream.calls if m == "POST" and p == "/api/sessions"][-1]
    assert create.get("hud") is True
    sid = c.session["id"]
    c.set_hud(False)
    await h.wait(lambda: any(m == "PATCH" and p == f"/api/sessions/{sid}" and (b or {}).get("hud") is False
                             for m, p, b in h.stream.calls), 3, "hud off PATCHed")
    st, body = await h.api("GET", "/api/v1/status")
    assert body["screens"]["devtest"]["hud"]["wanted"] is False


async def test_a_switch_to_art_always_lands_by_its_deadline(make_harness):
    """Owner, 23 Oct: "if the mode doesn't change after x seconds then it MUST JUST CHANGE, otherwise the 'off'
    switch doesn't work". A page slow to freeze (or any slow step) can't hold the exit past switch_to_art_s: the
    room hard-cuts to art, ends the session and unfreezes the page."""
    h = await make_harness(timeouts={"switch_to_art_s": 0.6, "freeze_ack_s": 5.0})
    page = await h.go_live()
    c = h.screen()
    await h.wait_phase("live")
    page.frozen_delay = 3.0                                  # the page takes 3 s to freeze
    t0 = time.monotonic()
    st, _ = await h.api("PUT", "/api/v1/screens/devtest", {"desired": "art"})
    await h.wait(lambda: c.session is None and c.phase == "idle", 2.0, "exit by the deadline")
    assert time.monotonic() - t0 < 1.5
    assert c.layer == "art" and "deadline" in c.last_error
    await h.wait(lambda: "live.abort" in page.types() and "unfreeze" in page.types()[-2:], 2.0, "page cut to art")
    await h.wait(lambda: any(m == "DELETE" for m, _, _ in h.stream.calls), 2.0, "session deleted")


# ---------------------------------------------------------------------------
# The switch deadline, art -> live (switch_to_live_s)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("slow", ["create", "ready"])
async def test_a_slow_renderer_lets_the_page_go_at_the_deadline_then_cuts_to_live(make_harness, slow):
    """Owner, 23 Oct: nothing holds the page frozen past switch_to_live_s. A renderer slow to start (its create or its
    ready): at the deadline the page is unfrozen (its art goes on) and the screen reads "going live…", in progress;
    when the session is ready the page cuts to live, unmatched, with no second freeze."""
    h = await make_harness(timeouts={"switch_to_live_s": 1.0, "create_session_s": 5.0, "session_ready_s": 5.0,
                                     "backoff_s": [30.0]})
    if slow == "create":
        h.stream.create_delay = 1.3
    else:
        h.stream.ready_delay = 1.3
    page = await h.page()
    c = h.screen()
    t0 = time.monotonic()
    await put_live(h)
    freeze = await page.wait_for("freeze")
    await page.wait_for("unfreeze", lambda d: d["fid"] == freeze["fid"], timeout=3)
    assert 0.9 < time.monotonic() - t0 < 1.6, "unfrozen at the deadline"
    assert c.layer == "art" and c.phase == "starting"
    assert c.detail == "going live… (the renderer is still starting)"
    assert page.frozen is None and not page.of("live.attach")
    status, detail = await c.wait_settled(LIVE, 0.05)        # the mode row while it is still on its way
    assert status == "unconfirmed" and detail == "going live… (the renderer is still starting)"
    await h.wait(lambda: c.layer == "live" and c.phase in ("entering", "live"), 3, "live once ready")
    assert time.monotonic() - t0 < 2.0, "inside twice the deadline"
    assert [t for t, _ in msgs(page, "freeze", "unfreeze", "live.attach")] == ["freeze", "unfreeze", "live.attach"]
    assert page.layer == "live" and c.last_error is None and "without a matched cut" in c.unmatched


@pytest.mark.parametrize("stuck", ["create", "ready", "attach"])
async def test_an_entry_not_live_by_twice_the_deadline_ends_and_is_retried(make_harness, stuck):
    """Not on glass by twice switch_to_live_s: that try ends (its session deleted, or a create cut short found by its
    key and ended; the page on art, not frozen) and live is tried again on the backoff: never given up."""
    h = await make_harness(timeouts={"switch_to_live_s": 0.4, "create_session_s": 5.0, "session_ready_s": 5.0,
                                     "live_visible_s": 5.0, "backoff_s": [30.0]})
    page = await h.page()
    if stuck == "create":
        h.stream.create_delay = 3.0
    elif stuck == "ready":
        h.stream.emit_ready = False
    else:
        page.ack_live = False
    c = h.screen()
    t0 = time.monotonic()
    await put_live(h)
    await wait_retry(h)
    assert 0.75 < time.monotonic() - t0 < 1.5
    assert "not live within 0.8 s" in c.last_error and c._entry_failures == 1
    assert c.layer == "art" and c.session is None and c.frozen_fid is None and c._handshake is None
    assert page.layer == "art" and page.frozen is None
    assert len(page.of("unfreeze")) == 1, "let go at the deadline; nothing frozen after"
    assert bool(page.of("live.abort")) == (stuck == "attach")
    await h.wait(lambda: not h.stream.sessions, 2, "no session left behind")
    assert c.desired != "art" and c._next_attempt_at > 0


async def test_a_fast_entry_is_untouched_by_its_deadline(make_harness):
    """The normal path is unchanged: live well inside switch_to_live_s, and nothing fires afterwards (the deadline is
    disarmed once the page shows live): one unfreeze, no abort, the same session, a matched cut."""
    h = await make_harness(timeouts={"switch_to_live_s": 0.5})
    page = await h.go_live()
    c = h.screen()
    sid = c.session["id"]
    await asyncio.sleep(1.2)                                   # past twice the deadline
    assert c.layer == "live" and c.phase == "live" and c.session["id"] == sid
    assert [t for t, _ in msgs(page, "freeze", "unfreeze", "live.attach")] == ["freeze", "live.attach", "unfreeze"]
    assert not page.of("live.abort") and c.last_error is None and c.unmatched is None
    assert not c.detail.startswith("going live")


async def test_switch_to_art_mid_create_aborts_promptly(make_harness):
    """A switch to art cuts an entry short whatever it is waiting on, a slow create too (owner, 23 Oct: the switch
    must just change): the page is unfrozen at once, and the session the create makes is found by its key and ended."""
    h = await make_harness(timeouts={"create_session_s": 5.0})
    h.stream.create_delay = 2.0
    page = await h.page()
    c = h.screen()
    await put_live(h)
    await h.wait(lambda: creates(h), 2, "the create sent")
    t0 = time.monotonic()
    st, _ = await h.api("PUT", "/api/v1/screens/devtest", {"desired": "art"})
    assert st == 202
    await h.wait(lambda: c._handshake is None and c.phase == "idle" and c.frozen_fid is None, 1, "entry cut short")
    assert time.monotonic() - t0 < 0.5
    assert c.layer == "art" and c.session is None and c.last_error is None
    await page.wait_for("unfreeze")
    await h.wait(lambda: not h.stream.sessions, 3, "the create's session found and ended")
    await asyncio.sleep(0.3)
    assert len(page.of("freeze")) == 1, "and no retry"
