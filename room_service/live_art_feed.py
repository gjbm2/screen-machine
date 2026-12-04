"""Live art feed: each live-enabled screen's art as the TV's art page shows it, light mask included, every second.

The renderer's `live_art` scene polls GET /api/v1/screens/{id}/art (live_art.py), which serves `LiveArtFeed.lookup`.
Owner (15 Oct): Live Art follows the TV's art every second (a new publish, or a playing clip, must show up) and
carries the light mask the room had in Normal, frozen for the show. The renderer never masks and the live video on
the TV is unmasked, so the mask is baked in here and the effects go on top of it unmasked. Checking costs three
HEADs; work happens only on a change:

* **Pick** (every 1.0 s, on a fixed monotonic grid): HEAD /output/<id>.jpg|.JPG|.mp4 on Flask and choose exactly
  as the TV page does (useFilePolling.ts): the newest Last-Modified wins, ties mp4 > JPG > jpg. The identity is
  (ext, Flask's ETag, else Last-Modified + Content-Length), so a same-second republish is caught. A failed HEAD
  keeps the last frame.
* **Still**: ONE capture in this feed's own headless Chrome (not the cut snapshotter's: its own browser, contexts,
  pages and lock), launched through a wrapper that runs it at `nice -n 15`: the art-only page renders the still
  with the screen's mask and the TV's flags (nomask/nocolour off, fit), then CDP Page.captureScreenshot as JPEG.
  Viewport = the size the screen's live session renders at (ScreenController._render_size), else the display
  size, else 3840x2160.
* **Clip**: no frames here (owner, 29 Nov: "we should be using GPUs for that sort of thing"; a 4K clip's JPEG
  frames cost 90-190 s of ~1.5 cores a publish). The route serves a descriptor instead (`ClipDesc.body`): the mp4's
  path on disk, its duration / fps / frame count / Y'CbCr matrix (one ffprobe of the local file per publish, light:
  no lock, never held back by a cut), the cycle's start as a wall-clock epoch and the mask as per-channel gains. The
  renderer's live_art decodes the clip on its own GPU and plays the TV page's slow-motion loop (ClipCycle.ts, ported
  in the shared `clip_cycle` module that both sides import) from that start. The cycle clock lives here (not in the
  renderer, whose director rebuilds the scene every dwell): it starts when the clip is first seen, and an entry
  cut's anchor (ctl._shot, read only) for the same clip moves it so that the cycle is at the anchor's clip_t when
  the renderer first fetches after the cut (or PIN_MAX_S after the anchor). An exit's snapshot never moves it (the
  stream is still on the glass then). A mask-only change of a clip is applied at once under the same rules as a
  still's (below): it costs nothing.
* **CPU**: one still capture at a time across all screens, and none while any screen is in a cut (a handshake or
  a cut phase): a new capture waits for the next tick, and one already running when a cut starts is cancelled and
  redone after it. A failure keeps the last frame and retries with a backoff (1 s, doubling, at most 30 s) per art
  and size (a moving mask never resets it).
* **Mask**: the screen's pushed mask (what room pushes to the TV page: `MaskPusher.pushed`), quantised (`mask_key`:
  brightness and warm_alpha to 0.005, warm_hex exact) and part of each frame's identity and ETag. The page draws
  it as a black layer at opacity 1 - brightness under a warm_hex layer (mix-blend-mode: multiply) at opacity
  warm_alpha (MaskController.ts, MaskLayers.tsx, art/styles.ts), composited in sRGB, so per channel
  out = in * brightness * (1 - warm_alpha + warm_alpha * W). An art change is worked with the mask current then.
  A mask-only change is worked only when the value is the one the show keeps: the screen is live or heading live
  (desired live), or the mask is held (sensor_mask: suspended, the live modes' first step, or a sensor hold); in
  Normal (sensor following) it waits for the next art change. A held value is latched: the first one seen is kept
  until the hold ends (owner: the Normal value, fixed for the show), so it is picked up at the next tick and the
  frame is usually ready before the cut (~2 s after the suspend); a following one is redone at most every
  MASK_FOLLOW_REDO_S. With nothing pushed (a room restart mid-show: nothing is pushed while suspended, and the
  page follows Flask's /mask by itself), the value is what the page last reported drawing, else Flask's last
  fetched one, latched the same way.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import math
import re
import shlex
import shutil
import time
from dataclasses import dataclass, field
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import parse_qs, urlsplit

import aiohttp

from clip_cycle import ClipTimeline

from .snapshot import origin_of, safe_art_state
from .util import describe_exc, fit_pixels, spawn

if TYPE_CHECKING:
    from .config import RoomConfig

log = logging.getLogger("room_service.live_art_feed")

TICK_S = 1.0
HEAD_TIMEOUT_S = 2.0
EXTS = ("jpg", "JPG", "mp4")
NEUTRAL_MASK = {"brightness": 1.0, "warm_hex": "#FFFFFF", "warm_alpha": 0.0}
TV_FLAGS = {"nomask": False, "nocolour": False, "fit": "fit"}   # what the TVs' pages run with (their hello flags)
MASK_STEPS = 200             # brightness and warm_alpha are quantised to 1 / 200 = 0.005
MASK_FOLLOW_REDO_S = 30.0    # a mask-only redo while the mask still follows the sensor (live, not suspended)
DEFAULT_VIEWPORT = (3840, 2160)
PIN_MAX_S = 30.0             # a cut's anchor waits this long for the renderer's first fetch before the cycle runs
RETRY_MAX_S = 30.0
CHROME_NICE = 15
FFMPEG_NICE = 19
PROBE_TIMEOUT_S = 20.0
JPEG_QUALITY = 90
STILL_TIMEOUT_S = 45.0       # page (re)load + render + capture, niced
RENDER_TIMEOUT_S = 15.0
CAPTURE_TIMEOUT_S = 10.0
PAGE_RECYCLE_AFTER = 200     # captures per page before it is rebuilt (bounds Chrome's image cache)

# ---------------------------------------------------------------------------------------------------------------
# The art pick (useFilePolling.ts)
# ---------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Art:
    sid: str
    ext: str
    ident: str      # changes whenever the file does
    lm_ms: int      # Last-Modified in ms: the TV page's ?t= cache-buster

    @property
    def kind(self) -> str:
        return "video" if self.ext == "mp4" else "image"

    @property
    def base_url(self) -> str:
        return f"/output/{self.sid}.{self.ext}?t={self.lm_ms}"


UNKNOWN = object()   # a HEAD failed: keep what we had


def _lm_ms(h: dict) -> int:
    try:
        return int(parsedate_to_datetime(h.get("lm")).timestamp() * 1000) if h.get("lm") else 0
    except (TypeError, ValueError, IndexError):
        return 0


def ident_of(ext: str, h: dict) -> str:
    return f"{ext}|{h['etag']}" if h.get("etag") else f"{ext}|{_lm_ms(h)}:{h.get('len')}"


def choose_art(sid: str, heads: dict[str, tuple[int, dict] | None]) -> Any:
    """The TV page's pick from HEAD results {ext: (status, {lm, etag, len}) | None (failed)}:
    an Art, None (no art), or UNKNOWN (a HEAD failed)."""
    if any(heads.get(x) is None for x in EXTS):
        return UNKNOWN
    hs = {x: (heads[x][1] if heads[x][0] == 200 else {}) for x in EXTS}
    jpg, JPG, mp4 = (_lm_ms(hs[x]) for x in EXTS)
    # useFilePolling: max(jpg, JPG) > mp4 ? (jpg > JPG ? "jpg" : "JPG") : "mp4"
    ext = ("jpg" if jpg > JPG else "JPG") if max(jpg, JPG) > mp4 else "mp4"
    latest = max(jpg, JPG, mp4)
    if latest <= 0:
        return None
    return Art(sid, ext, ident_of(ext, hs[ext]), latest)


def path_t(url: Any) -> tuple[str, str] | None:
    """(path, ?t=) of an /output URL: how a cut's anchor state names the same clip as a pick."""
    if not isinstance(url, str):
        return None
    p = urlsplit(url)
    return p.path, (parse_qs(p.query).get("t") or [""])[0]


# ---------------------------------------------------------------------------------------------------------------
# The light mask, as the page draws it (MaskController.ts, MaskLayers.tsx, art/styles.ts)
# ---------------------------------------------------------------------------------------------------------------

_HEX6 = re.compile(r"#[0-9A-Fa-f]{6}")


def _unit(v: Any, fallback: float) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return fallback
    return min(1.0, max(0.0, f)) if math.isfinite(f) else fallback


def mask_key(m: Any) -> tuple[int, str, int]:
    """A mask as the page would take it (normaliseMask: clamped to 0-1; a bad colour is neutral here), quantised so
    sensor noise never churns: (brightness, warm_hex, warm_alpha), the two levels in steps of 1 / MASK_STEPS and the
    colour exact. No value (nothing pushed yet) is neutral."""
    m = m if isinstance(m, dict) else {}
    hexv = m.get("warm_hex")
    hexv = hexv.upper() if isinstance(hexv, str) and _HEX6.fullmatch(hexv) else "#FFFFFF"
    return (int(round(_unit(m.get("brightness"), 1.0) * MASK_STEPS)), hexv,
            int(round(_unit(m.get("warm_alpha"), 0.0) * MASK_STEPS)))


def mask_of(key: tuple[int, str, int]) -> dict:
    return {"brightness": key[0] / MASK_STEPS, "warm_hex": key[1], "warm_alpha": key[2] / MASK_STEPS}


def mask_tag(key: tuple[int, str, int]) -> str:
    """A short id of a quantised mask, for ETags and the status: m<brightness>/<hex>/<alpha> in 1/200 steps."""
    return f"m{key[0]:03d}{key[1][1:]}{key[2]:03d}"


def mask_factors(m: dict) -> tuple[float, float, float]:
    """The page's mask as a gain per sRGB channel. Over the art: the brightness layer (black, opacity 1 - b) leaves
    x = in * b; the warm layer (warm_hex W, mix-blend-mode multiply, opacity a, on the opaque art stack) composites
    x * W at a over x, i.e. x * (1 - a) + a * x * W. So out = in * b * (1 - a + a * W), W per channel in 0..1. The
    order of the two layers does not matter (both multiply); the TVs run without nomask/nocolour."""
    b = _unit(m.get("brightness"), 1.0)
    a = _unit(m.get("warm_alpha"), 0.0)
    hexv = m.get("warm_hex")
    hexv = hexv if isinstance(hexv, str) and _HEX6.fullmatch(hexv) else "#FFFFFF"
    return tuple(b * (1 - a + a * int(hexv[i:i + 2], 16) / 255) for i in (1, 3, 5))   # type: ignore[return-value]


# ---------------------------------------------------------------------------------------------------------------
# Frames
# ---------------------------------------------------------------------------------------------------------------

@dataclass
class StillFrame:
    ident: str
    vp: tuple[int, int]
    jpeg: bytes
    etag: str


@dataclass
class ClipDesc:
    """A clip for the renderer to play itself (its probe; the mask is the one the frame identity chose)."""
    ident: str
    key: tuple[str, str] | None      # path_t of the clip (matches a cut anchor's base_url)
    path: str                        # the mp4 on disk (the renderer runs on this machine)
    timeline: ClipTimeline
    fps: float
    nb_frames: int
    width: int
    height: int
    matrix: str                      # bt709 | bt601: the Y'CbCr matrix Chrome uses for it
    full_range: bool
    mk: tuple[int, str, int]

    def body(self, cycle_t0: float) -> tuple[bytes, str]:
        """(the JSON descriptor, its ETag): cycle_t0 = the wall-clock epoch (s) of the current cycle's start."""
        d = {"kind": "clip", "ident": self.ident, "path": self.path, "duration": self.timeline.duration,
             "fps": self.fps, "nb_frames": self.nb_frames, "width": self.width, "height": self.height,
             "matrix": self.matrix, "full_range": self.full_range, "cycle_t0": round(cycle_t0, 3),
             "cycle_s": self.timeline.cycle, "mask": [round(f, 6) for f in mask_factors(mask_of(self.mk))],
             "mask_tag": mask_tag(self.mk)}
        raw = json.dumps(d, sort_keys=True, separators=(",", ":")).encode()
        return raw, f"c{mask_tag(self.mk)}-{hashlib.sha1(raw).hexdigest()[:16]}"


@dataclass
class Served:
    status: str                      # ok | warming | no_art | off
    detail: str = ""
    kind: str | None = None          # still | clip
    etag: str | None = None
    body: bytes | None = None


@dataclass
class _Screen:
    sid: str
    ctl: Any
    art: Any = None                  # Art | None
    known: bool = False              # a pick has completed (art None then means "no art")
    committed: Any = None            # StillFrame | ClipDesc
    have: Any = None                 # (ident, vp, mask_key) of `committed` (vp None for a clip)
    committed_at: float = -math.inf  # loop time of the last commit
    job: asyncio.Task | None = None
    job_key: Any = None
    clocks: dict[str, float] = field(default_factory=dict)   # clip ident -> loop time of its cycle's start
    anchor: dict | None = None       # an entry's anchor, applied at the next lookup: {key, clip_t, seen_at}
    shot_seen: Any = None
    hs_prev: str | None = None       # ctl._handshake at the last tick (an entry's start re-arms the anchor)
    latch: Any = None                # while the mask is held: (source rank, mask_key, suspended) of the value kept
    fails: int = 0
    fail_key: Any = None             # the want of the last failure (the backoff is per art and size: want[:2])
    retry_at: float = 0.0
    last_error: str | None = None
    skips: int = 0
    vp: tuple[int, int] | None = None   # the viewport of the current art (art_viewport; None for a clip)


_UNSET = object()


def _cut_phases() -> frozenset[str]:
    from .screens import PHASES       # lazily: screens imports live_art, which imports this module
    return frozenset(PHASES) - {"idle", "live", "failed"}


async def art_viewport(ctl: Any, art: Any) -> tuple[int, int]:
    """The art's own shape at the live profile's pixel count, read from the /output/ file (ctl._art_shape_of, cached by
    mtime): exactly the size the screens give the session at an entry, so a frame captured before the cut already
    matches the session and nothing is re-captured or letterboxed twice. Falls back to viewport_for (the configured
    display size until an entry has set the screen's art shape)."""
    shape_of = getattr(ctl, "_art_shape_of", None)
    prof = (getattr(ctl, "session", None) or {}).get("profile") or getattr(ctl.cfg, "profile", None)
    try:
        shape = await shape_of({"base_url": art.base_url}) if shape_of is not None else None
        cat = ctl.mgr.stream.cached_catalog() or {}
        p = (cat.get("profiles") or {}).get(prof) or {}
        pw, ph = p.get("w"), p.get("h")
        if shape and isinstance(pw, int) and isinstance(ph, int) and pw > 0 and ph > 0:
            size = fit_pixels(shape[0], shape[1], pw * ph)
            return size["width"], size["height"]
    except Exception as e:                  # an unreadable file or no catalog yet: the screens' own sizing
        log.debug("live art %s: art shape unknown (%s)", getattr(ctl, "id", "?"), describe_exc(e))
    return viewport_for(ctl)


def viewport_for(ctl: Any) -> tuple[int, int]:
    """The size the screen's live session renders at (the glass's shape at the profile's pixel count), as the
    screens compute it for POST /api/sessions; else the display's size; else 3840x2160."""
    prof = (getattr(ctl, "session", None) or {}).get("profile") or getattr(ctl.cfg, "profile", None)
    try:
        size = ctl._render_size(prof) or {}
    except Exception:
        size = {}
    w, h = size.get("width"), size.get("height")
    if isinstance(w, int) and isinstance(h, int) and w > 0 and h > 0:
        return w, h
    return DEFAULT_VIEWPORT


# ---------------------------------------------------------------------------------------------------------------
# Heavy backends: our own niced Chrome, and ffmpeg
# ---------------------------------------------------------------------------------------------------------------

class ChromeArtCapturer:
    """This feed's own headless Chrome (never the snapshotter's): one context + page per screen at the art-only URL."""

    def __init__(self, cfg: "RoomConfig", work_dir: Path) -> None:
        self.cfg, self.scfg = cfg, cfg.snapshot
        self.base = cfg.art_page_base.rstrip("/")
        self.work_dir = Path(work_dir)
        self._pw: Any = None
        self._browser: Any = None
        self._starting: asyncio.Task | None = None
        self._pages: dict[str, dict] = {}

    def page_url(self, sid: str) -> str:
        return f"{self.base}/display/{sid}?artonly=1"

    def _wrapper(self) -> str:
        """A tiny launcher that execs the configured Chrome at nice 15 (Playwright needs one executable path)."""
        real = str(Path(self.scfg.executable_path).expanduser())
        nice = shutil.which("nice")
        if not nice:
            return real
        path = self.work_dir / "chrome-nice.sh"
        body = f"#!/bin/sh\nexec {shlex.quote(nice)} -n {CHROME_NICE} {shlex.quote(real)} \"$@\"\n"
        self.work_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        if not path.exists() or path.read_text() != body:
            path.write_text(body)
        path.chmod(0o700)
        return str(path)

    async def _ensure_browser(self) -> Any:
        if self._browser is not None and self._browser.is_connected():
            return self._browser
        if self._starting is None or self._starting.done():
            self._starting = asyncio.get_running_loop().create_task(self._start_browser(),
                                                                     name="live-art-chrome-start")
            self._starting.add_done_callback(lambda t: t.cancelled() or t.exception())   # retrieved: no warning
        # Shielded: a capture cancelled here (newer art, a cut, its timeout) leaves the start to finish and be
        # reused. Cancelling the start itself would orphan a Playwright driver or a Chrome nothing closes.
        return await asyncio.shield(self._starting)

    async def _start_browser(self) -> Any:
        self._pages.clear()
        from playwright.async_api import async_playwright   # lazily: tests use fakes
        if self._pw is None:
            self._pw = await async_playwright().start()
        exe = self._wrapper()
        log.info("launching the live art Chrome (%s, nice %d)", exe, CHROME_NICE)
        self._browser = await self._pw.chromium.launch(executable_path=exe, headless=True,
                                                       args=list(self.scfg.headless_args))
        return self._browser

    async def _page(self, sid: str, vp: tuple[int, int]) -> dict:
        size = {"width": vp[0], "height": vp[1]}
        rec = self._pages.get(sid)
        if rec is not None and not rec["page"].is_closed() and not rec["crashed"]:
            if rec["vp"] != vp:
                await rec["page"].set_viewport_size(size)
                rec["vp"] = vp
            return rec
        await self._drop(sid)
        browser = await self._ensure_browser()
        ctx = await browser.new_context(viewport=size, device_scale_factor=1, color_scheme="dark")
        try:
            page = await ctx.new_page()
            rec = {"ctx": ctx, "page": page, "cdp": None, "vp": vp, "uses": 0, "crashed": False}
            page.on("crash", lambda *_: rec.__setitem__("crashed", True))
            ms = self.scfg.page_load_timeout_s * 1000
            await page.goto(self.page_url(sid), wait_until="load", timeout=ms)
            await page.wait_for_function("window.__smArtReady === true", timeout=ms)
            rec["cdp"] = await ctx.new_cdp_session(page)
        except BaseException:
            try:
                await ctx.close()
            except Exception:
                pass
            raise
        self._pages[sid] = rec
        return rec

    async def _drop(self, sid: str) -> None:
        rec = self._pages.pop(sid, None)
        if rec is not None:
            try:
                await rec["ctx"].close()
            except Exception:
                pass

    async def capture(self, sid: str, state: dict, vp: tuple[int, int]) -> bytes:
        rec = await self._page(sid, vp)
        try:
            await asyncio.wait_for(rec["page"].evaluate("s => window.__smRenderArt(s)", state), RENDER_TIMEOUT_S)
            shot = await asyncio.wait_for(rec["cdp"].send("Page.captureScreenshot", {
                "format": "jpeg", "quality": JPEG_QUALITY, "optimizeForSpeed": True, "fromSurface": True,
                "captureBeyondViewport": False}), CAPTURE_TIMEOUT_S)
        except BaseException:
            await self._drop(sid)        # a render or capture that failed leaves the page in an unknown state
            raise
        rec["uses"] += 1
        if rec["uses"] >= PAGE_RECYCLE_AFTER:
            await self._drop(sid)
        return base64.b64decode(shot["data"])

    async def close(self) -> None:
        start = self._starting
        if start is not None and not start.done():
            try:                                 # let a start in flight finish, so what it launched is ours to stop
                await asyncio.wait_for(asyncio.shield(start), 3.0)
            except Exception:
                start.cancel()
        for sid in list(self._pages):
            await self._drop(sid)
        if self._browser is not None:
            try:
                await self._browser.close()
            except Exception:
                pass
            self._browser = None
        if self._pw is not None:
            try:
                await self._pw.stop()
            except Exception:
                pass
            self._pw = None


async def _run(name: str, cmd: list[str], timeout_s: float) -> bytes:
    proc = await asyncio.create_subprocess_exec(*cmd, stdin=asyncio.subprocess.DEVNULL,
                                                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    try:
        out, err = await asyncio.wait_for(proc.communicate(), timeout_s)
    except BaseException:                # a timeout or a cancel (new art): never leave it running
        try:
            proc.kill()
        except ProcessLookupError:
            pass
        await proc.wait()
        raise
    if proc.returncode != 0:
        raise RuntimeError(f"{name} rc={proc.returncode}: {err.decode(errors='replace')[-200:].strip()}")
    return out


class FfmpegProbe:
    """One niced ffprobe of a clip on disk: what the renderer needs to play it."""

    def __init__(self, ffmpeg: str = "ffmpeg") -> None:
        p = Path(ffmpeg)
        self.ffprobe = str(p.with_name("ffprobe")) if p.parent != Path(".") else "ffprobe"

    def _nice(self) -> list[str]:
        nice = shutil.which("nice")
        return [nice, "-n", str(FFMPEG_NICE)] if nice else []

    async def probe(self, path: str) -> dict:
        out = await _run("ffprobe", [*self._nice(), self.ffprobe, "-v", "error", "-select_streams", "v:0",
                                     "-show_entries", "stream=avg_frame_rate,r_frame_rate,nb_frames,duration,width,"
                                     "height,pix_fmt,color_space,color_range:format=duration", "-of", "json", path],
                         PROBE_TIMEOUT_S)
        info = json.loads(out or b"{}")
        st = (info.get("streams") or [{}])[0]
        fmt = info.get("format") or {}

        def num(v: Any) -> float:
            try:
                if isinstance(v, str) and "/" in v:
                    a, b = v.split("/", 1)
                    return float(a) / float(b) if float(b) else 0.0
                return float(v)
            except (TypeError, ValueError):
                return 0.0

        dur = num(fmt.get("duration")) or num(st.get("duration"))     # <video>.duration is the container's
        fps = num(st.get("avg_frame_rate")) or num(st.get("r_frame_rate"))
        nb = int(num(st.get("nb_frames"))) or int(dur * fps)
        w, h = int(num(st.get("width"))), int(num(st.get("height")))
        if dur <= 0 or fps <= 0 or nb <= 0 or w <= 0 or h <= 0:
            raise RuntimeError(f"ffprobe: no usable video stream (duration {dur}, fps {fps}, frames {nb}, {w}x{h})")
        return {"duration": dur, "fps": fps, "nb_frames": nb, "width": w, "height": h,
                **clip_matrix(st.get("color_space"), st.get("color_range"), st.get("pix_fmt"), h)}


def clip_matrix(color_space: Any, color_range: Any, pix_fmt: Any, height: int) -> dict:
    """The Y'CbCr matrix and range Chrome decodes a clip with: its tags, else its guess for an untagged clip (BT.601
    below 720 lines, else BT.709; limited range unless tagged full or a yuvj format)."""
    cs = str(color_space or "unknown").lower()
    if cs in ("bt709",):
        matrix = "bt709"
    elif cs in ("smpte170m", "bt470bg", "bt601", "fcc", "smpte240m"):
        matrix = "bt601"
    elif cs.startswith("bt2020"):
        matrix = "bt2020"
    else:
        matrix = "bt601" if 0 < height < 720 else "bt709"
    full = str(color_range or "").lower() in ("pc", "jpeg") or str(pix_fmt or "").startswith("yuvj")
    return {"matrix": matrix, "full_range": full}


# ---------------------------------------------------------------------------------------------------------------
# The feed
# ---------------------------------------------------------------------------------------------------------------

class LiveArtFeed:
    def __init__(self, svc: Any, *, capturer: Any = None, prober: Any = None, work_dir: Path | None = None,
                 http: aiohttp.ClientSession | None = None, tick_s: float = TICK_S) -> None:
        self.svc = svc
        self.cfg = svc.cfg
        self.work_dir = Path(work_dir) if work_dir else Path(self.cfg.state_dir).expanduser() / "live_art"
        self.capturer = capturer if capturer is not None else ChromeArtCapturer(self.cfg, self.work_dir)
        self.prober = prober if prober is not None else FfmpegProbe(self.cfg.snapshot.ffmpeg)
        self._http = http
        self.flask = self.cfg.flask_url.rstrip("/")
        self.output_dir = Path(getattr(self.cfg, "output_dir", "output")).expanduser()
        self.origins = {origin_of(self.cfg.art_page_base), origin_of(self.cfg.flask_url)}
        self.tick_s = tick_s
        self.cut_phases = _cut_phases()
        self._heavy = asyncio.Lock()               # one still capture at a time, all screens
        self.screens: dict[str, _Screen] = {}
        self._tasks: list[asyncio.Task] = []
        self._wall_off: float | None = None        # time.time() - loop.time(), fixed: a clip's cycle_t0 never jitters
        self.captures = self.probes = 0

    @property
    def http(self) -> aiohttp.ClientSession:
        return self._http or self.svc.http

    @staticmethod
    def _now() -> float:
        return asyncio.get_running_loop().time()

    def _wall(self, loop_t: float) -> float:
        """A loop time as a wall-clock epoch (one offset for the feed's life)."""
        if self._wall_off is None:
            self._wall_off = time.time() - self._now()
        return loop_t + self._wall_off

    # -- lifecycle ------------------------------------------------------------------------------------------
    async def start(self) -> None:
        for sid, ctl in self.svc.screens.controllers.items():
            if getattr(ctl.cfg, "live_enabled", False):
                self.screens[sid] = _Screen(sid, ctl)
        self._wall(self._now())
        frames = self.work_dir / "frames"          # (the CPU clip frames of older versions)
        await asyncio.get_running_loop().run_in_executor(None, lambda: shutil.rmtree(frames, ignore_errors=True))
        for st in self.screens.values():
            self._tasks.append(spawn(self._loop(st), f"live-art-{st.sid}"))
        log.info("live art feed: %s", ", ".join(self.screens) or "no live-enabled screens")

    async def close(self) -> None:
        tasks = [*self._tasks, *(st.job for st in self.screens.values() if st.job)]
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        self._tasks = []
        close = getattr(self.capturer, "close", None)
        if close is not None:
            try:
                await asyncio.wait_for(close(), 5.0)
            except Exception as e:
                log.warning("live art Chrome did not close cleanly: %s", describe_exc(e))

    def status(self) -> dict:
        return {sid: {"art": st.art.base_url if st.art else None, "kind": st.art.kind if st.art else None,
                      "frame": type(st.committed).__name__ if st.committed else None,
                      "current": (st.have is not None and st.have[:2] == (st.art.ident, st.vp))
                      if st.art else None,
                      "mask": mask_tag(st.have[2]) if st.have else None,
                      "skips": st.skips, "error": st.last_error}
                for sid, st in self.screens.items()} | {"captures": self.captures, "probes": self.probes}

    # -- the 1 s tick ---------------------------------------------------------------------------------------
    async def _loop(self, st: _Screen) -> None:
        next_at = self._now()
        quiet = False
        while True:
            try:
                await self._tick(st)
                quiet = False
            except asyncio.CancelledError:
                raise
            except Exception as e:
                if not quiet:
                    log.warning("live art %s: tick failed: %s", st.sid, describe_exc(e))
                quiet = True
            next_at += self.tick_s
            now = self._now()
            if next_at < now:                      # missed ticks (a slow HEAD) are skipped; the grid is kept
                next_at += math.ceil((now - next_at) / self.tick_s) * self.tick_s
            await asyncio.sleep(next_at - now)

    def cut_busy(self) -> bool:
        """Any screen in a cut (a handshake, or a cut phase): the cut's snapshot owns the CPU."""
        for c in self.svc.screens.controllers.values():
            if getattr(c, "_handshake", None) is not None or getattr(c, "phase", "idle") in self.cut_phases:
                return True
        return False

    async def _head(self, sid: str, ext: str) -> tuple[int, dict] | None:
        try:
            async with self.http.head(f"{self.flask}/output/{sid}.{ext}", allow_redirects=False,
                                      timeout=aiohttp.ClientTimeout(total=HEAD_TIMEOUT_S)) as r:
                return r.status, {"lm": r.headers.get("Last-Modified"), "etag": r.headers.get("ETag"),
                                  "len": r.headers.get("Content-Length")}
        except asyncio.CancelledError:
            raise
        except Exception:
            return None

    async def pick(self, sid: str) -> Any:
        res = await asyncio.gather(*(self._head(sid, x) for x in EXTS))
        return choose_art(sid, dict(zip(EXTS, res)))

    def _mask_now(self, st: _Screen) -> tuple[tuple[int, str, int] | None, bool]:
        """(the screen's mask as a mask_key, whether it is held: sensor_mask suspended, a sensor hold or a hold
        tier). The best value known, ranked: the pushed one (what the TV page shows; nothing is pushed while
        suspended, so it is the Normal value then), else what the page last reported drawing, else the value last
        fetched from Flask (status()). The last two move: after a room restart mid-show nothing is pushed (the
        suspension is restored) and the page follows Flask's /mask by itself. So a held value is latched: the
        first one seen is kept until the hold ends (or a suspension starts), replaced only by a better-ranked
        source, so a moving fallback never churns the work. The mask key is None if no value is known or the
        mask cannot be read: nothing is redone for it."""
        m = getattr(self.svc, "mask", None)
        s: dict = {}
        if m is not None:
            try:
                s = m.status(st.sid) or {}
            except Exception:
                return None, False
        susp = bool(s.get("suspended"))
        held = susp or s.get("held") is True or s.get("tier") == "hold"
        pushed = getattr(m, "pushed", None)
        p = pushed.get(st.sid) if isinstance(pushed, dict) else None
        fixed = s.get("fixed") is not None             # a level the mode set (sensor_mask: <0-100>): the page shows
        if fixed and callable(getattr(m, "shown", None)):   # that brightness, not the pushed one
            p = m.shown(st.sid) or p
        ks = getattr(st.ctl, "kiosk_state", None)
        ks = ks.get("mask") if isinstance(ks, dict) else None
        if p is not None:
            cur = (3 if fixed else 2, mask_key(p.as_dict() if hasattr(p, "as_dict") else p))
        elif isinstance(ks, dict) and ks.get("brightness") is not None:
            cur = (1, mask_key(ks))
        elif s.get("brightness") is not None:
            cur = (0 if isinstance(pushed, dict) else 2, mask_key(s))   # no `pushed` map: status() is the push
        else:
            cur = None
        if not held:
            st.latch = None
            return (cur[1] if cur else None), False
        if st.latch is not None and susp and not st.latch[2]:
            st.latch = None                        # a sensor hold turned into the show's suspension: take it now
        if st.latch is not None and ((st.latch[0] == 3) != fixed or (fixed and cur is not None and cur[1] != st.latch[1])):
            st.latch = None                        # the mode's own level came, went or changed: take what shows now
        if cur is not None and (st.latch is None or cur[0] > st.latch[0]):
            st.latch = (cur[0], cur[1], susp)
        return (st.latch[1] if st.latch else None), True

    @staticmethod
    def _show_bound(ctl: Any) -> bool:
        """Live, or heading live (desired live): the frame's mask is the one the show keeps."""
        return getattr(ctl, "layer", "art") == "live" or getattr(ctl, "desired", "art") != "art"

    def _note_anchor(self, st: _Screen, now: float) -> None:
        """A new entry anchor (ctl._shot, read only) for a clip: the next lookup of that clip starts from it."""
        shot = getattr(st.ctl, "_shot", None)
        if shot is st.shot_seen:
            return
        st.shot_seen = shot
        if not shot:
            return
        if getattr(st.ctl, "layer", "art") == "live" and getattr(st.ctl, "_handshake", None) != "entry":
            # An exit's snapshot (taken while the stream is still on the glass; the renderer converges to it by
            # itself): re-anchoring on it would rewind the live art under the stream. Entries snapshot on art.
            return
        try:
            s = json.loads(shot[0])
            clip_t = float(s.get("clip_t") or 0.0)
        except (TypeError, ValueError, AttributeError):
            return
        if isinstance(s, dict) and s.get("kind") == "video" and math.isfinite(clip_t):
            st.anchor = {"key": path_t(s.get("base_url")), "clip_t": max(0.0, clip_t), "seen_at": now}

    async def _tick(self, st: _Screen) -> None:
        now = self._now()
        hs = getattr(st.ctl, "_handshake", None)
        if hs == "entry" and st.hs_prev != "entry":
            st.shot_seen = _UNSET                  # an entry began: its anchor counts even if it reuses the last shot
        st.hs_prev = hs
        self._note_anchor(st, now)
        running = st.job is not None and not st.job.done()
        if running and st.job_key[1] is not None and self.cut_busy():
            st.job.cancel()                        # a cut began mid-capture (checked before the HEADs: Flask may lag)
            st.skips += 1
            return
        art = await self.pick(st.sid)
        if art is not UNKNOWN:
            st.art, st.known = art, True
        art = st.art
        if art is None:
            return
        clip = art.kind == "video"
        if clip and art.ident not in st.clocks:
            st.clocks[art.ident] = now             # the TV starts its cycle when it sees the new clip
            for k in list(st.clocks)[:-4]:
                del st.clocks[k]
        st.vp = None if clip else await art_viewport(st.ctl, art)   # the renderer letterboxes a clip itself
        base = (art.ident, st.vp)
        mk, held = self._mask_now(st)
        running = st.job is not None and not st.job.done()
        if running and st.job_key[:2] == base and (mk is None or not held):
            mk = st.job_key[2]                     # a mask-only change drops a job only for a held (final) value
        elif (st.have is not None and st.have[:2] == base
              and (mk is None or not (held or self._show_bound(st.ctl)))):
            mk = st.have[2]                        # Normal (sensor following): a mask-only change waits for new art
        elif mk is None:
            mk = mask_key(None)
        want = (*base, mk)
        replaced = False
        if running:
            if not clip and self.cut_busy():
                st.job.cancel()                    # a cut began during the HEADs: the cut owns the CPU; redone after
                st.skips += 1
                return
            if st.job_key == want:
                return
            st.job.cancel()                        # newer art, a new size or a held mask: drop the stale job
            replaced = True
        if st.have == want:
            return
        if (not held and st.have is not None and st.have[:2] == base
                and now - st.committed_at < MASK_FOLLOW_REDO_S):
            return                                 # live on a following mask: a mask-only redo now and then
        if clip and isinstance(st.committed, ClipDesc) and st.have is not None and st.have[:2] == base:
            st.committed.mk, st.have, st.committed_at = mk, want, now   # a clip's mask is a number: no work
            log.info("live art %s: clip mask %s", st.sid, mask_tag(mk))
            return
        if st.fail_key is None or want[:2] != st.fail_key[:2]:
            st.retry_at = 0.0                      # new art or size; a moving mask keeps the backoff
        if now < st.retry_at:
            return
        if not clip:
            if self.cut_busy():
                st.skips += 1
                return
            if self._heavy.locked() and not replaced:   # (the lock may be held by the job just dropped)
                st.skips += 1
                return
        st.job_key = want
        st.job = spawn(self._work(st, art, want), f"live-art-work-{st.sid}")

    async def _work(self, st: _Screen, art: Art, want: tuple) -> None:
        if art.kind == "video":
            await self._do(st, art, want)          # a probe: light, so no lock and no wait for a cut
            return
        async with self._heavy:
            if self.cut_busy():                    # a cut started while we waited for the lock
                st.skips += 1
                return
            await self._do(st, art, want)

    async def _do(self, st: _Screen, art: Art, want: tuple) -> None:
        t0 = time.monotonic()
        what = "probe" if art.kind == "video" else "capture"
        try:
            if art.kind == "video":
                frame: Any = await self._describe(st, art, want[2])
            else:
                frame = await asyncio.wait_for(self._capture(st, art, want[1], want[2]), STILL_TIMEOUT_S)
            # Changed while we worked (a half-written publish, say)? Discard; the next tick has the new art.
            h = await self._head(st.sid, art.ext)
            if h is None or h[0] != 200 or ident_of(art.ext, h[1]) != art.ident:
                log.info("live art %s: %s changed during the %s; retrying", st.sid, art.base_url, what)
                return
        except asyncio.CancelledError:             # newer art, a new size or a cut
            raise
        except Exception as e:
            st.fails = st.fails + 1 if st.fail_key is not None and st.fail_key[:2] == want[:2] else 1
            st.fail_key = want
            st.retry_at = self._now() + min(RETRY_MAX_S, 2.0 ** (st.fails - 1))
            if st.fails == 1 or st.fails % 10 == 0:
                log.warning("live art %s: %s of %s failed (%d): %s", st.sid, what, art.base_url, st.fails,
                            describe_exc(e))
            st.last_error = describe_exc(e)
            return
        st.committed, st.have, st.fails, st.last_error = frame, want, 0, None
        st.committed_at = self._now()
        if isinstance(frame, ClipDesc):
            log.info("live art %s: clip %s (%dx%d, %.1f s at %g fps, %s), mask %s, in %.0f ms", st.sid,
                     art.base_url, frame.width, frame.height, frame.timeline.duration, frame.fps, frame.matrix,
                     mask_tag(want[2]), (time.monotonic() - t0) * 1000)
        else:
            log.info("live art %s: captured %s at %dx%d, mask %s, in %.0f ms", st.sid, art.base_url, *want[1],
                     mask_tag(want[2]), (time.monotonic() - t0) * 1000)

    async def _capture(self, st: _Screen, art: Art, vp: tuple[int, int], mk: tuple[int, str, int]) -> StillFrame:
        v = hashlib.sha1(art.ident.encode()).hexdigest()[:10]     # a same-second republish is a new URL
        state = safe_art_state({"base_url": f"{art.base_url}&v={v}", "kind": "image", "clip_t": None,
                                "mask": mask_of(mk), "flags": dict(TV_FLAGS),
                                "viewport": {"w": vp[0], "h": vp[1]}}, self.origins)
        jpeg = await self.capturer.capture(st.sid, state, vp)
        if not jpeg or not jpeg.startswith(b"\xff\xd8"):
            raise RuntimeError("the capture returned no JPEG")
        self.captures += 1
        return StillFrame(art.ident, vp, jpeg, f"s{mask_tag(mk)}-{hashlib.sha1(jpeg).hexdigest()[:16]}")

    async def _describe(self, st: _Screen, art: Art, mk: tuple[int, str, int]) -> ClipDesc:
        path = str((self.output_dir / f"{st.sid}.{art.ext}").resolve())
        info = await self.prober.probe(path)
        self.probes += 1
        return ClipDesc(art.ident, path_t(art.base_url), path, ClipTimeline(info["duration"]), float(info["fps"]),
                        int(info["nb_frames"]), int(info["width"]), int(info["height"]), info["matrix"],
                        bool(info["full_range"]), mk)

    # -- serving --------------------------------------------------------------------------------------------
    def lookup(self, sid: str, now: float | None = None) -> Served:
        """The frame to serve now (a request: it also starts a pending cut anchor's cycle)."""
        st = self.screens.get(sid)
        if st is None:
            return Served("off", "live art is off for this screen (not live-enabled)")
        now = self._now() if now is None else now
        self._note_anchor(st, now)
        c = st.committed
        if c is None:
            if st.known and st.art is None:
                return Served("no_art", f"no /output/{sid}.jpg|.JPG|.mp4 on Flask")
            return Served("warming", st.last_error or "the first frame for this art is being prepared")
        if isinstance(c, StillFrame):
            return Served("ok", kind="still", etag=c.etag, body=c.jpeg)
        clock0 = st.clocks.setdefault(c.ident, now)
        a = st.anchor
        if a is not None and a["key"] == c.key:
            # A cut's anchor: the cycle is at the anchor's clip position from this request (the renderer's first
            # fetch after the cut), or from PIN_MAX_S after the anchor if nothing fetched.
            clock0 = min(now, a["seen_at"] + PIN_MAX_S) - c.timeline.phase_of(a["clip_t"])
            st.clocks[c.ident] = clock0
            st.anchor = None
        body, etag = c.body(self._wall(clock0))
        return Served("ok", kind="clip", etag=etag, body=body)

def feed_off_reason(svc: Any) -> str | None:
    """Why this service runs no feed (it drives a real Chrome and ffmpeg, like the snapshotter), or None."""
    if not svc.cfg.snapshot.enabled:
        return "snapshots are off (snapshot.enabled: false)"
    if getattr(svc, "_snapshotter_override", None) is not None:
        return "a test snapshotter is installed"
    return None
