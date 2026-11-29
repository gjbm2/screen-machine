"""A screen's art clip, decoded and composited on the renderer's GPU (owner, 29 Nov: "we should be using GPUs for that
sort of thing"): the live_art scene's clip half.

room_service serves a clip as a descriptor (live_art_feed.ClipDesc: the mp4's path, duration, fps, frames, matrix,
the TV loop's cycle start as a wall-clock epoch and the mask gains). One ``ClipPlayer`` per (GPU, screen, output
size), shared by every live_art instance showing that screen (the director rebuilds the scene every dwell, and two
instances overlap in a transition: they show the same clip at the same wall-clock position, so they share one
decoder, its frames and its thread; a player outlives its last reader by GRACE_S, so a dwell's rebuild reuses it).

* **The decode thread** (one per player, on the player's GPU, its own low-priority stream): PyNvVideoCodec's
  SimpleDecoder (NVDEC, device memory, frame-by-index: forward steps decode on, a step back seeks to the keyframe)
  feeds ``clip_nv12_rgba``, which converts NV12 to RGBA with the clip's matrix (``yuv_coeffs``: BT.709 for HD unless
  tagged, as Chrome) and letterboxes it to the output size (bilinear, centred, black bars) into one of N_SLOTS
  device frames. It plans from the shared ``clip_cycle`` timeline: the distinct frames the next LEAD_S will show
  (``plan_ahead``), decoded in order into slots no reader holds (``choose_victim``). Frame 0 is decoded first and
  kept (the cross-fade at each cycle's end and the restart show it). It synchronises its own stream after each
  frame (never the render thread's) and only then marks the slot ready. A new clip is published to readers only
  once its frame 0 and the frame due now are ready, so a switch never shows the wrong frame.
* **Readers** (``ClipReader``, the render thread): ``pick`` takes, under the player's Python lock, the ready slot
  with the greatest index at or before the frame the TV shows now (``best_slot``; frame 0 is always one) and the
  first-frame weight, and holds it (and frame 0). No CUDA call. ``commit`` (after the tick's kernels) releases the
  slots the tick stopped using: one event recorded on the render stream per released slot, which the decode thread
  makes its stream wait on (a GPU-side wait) before it overwrites that slot. So a steady frame is ONE kernel (the
  live_art composite) and a frame change adds one or two event records.
* **Failures degrade**: an open or decode error is logged once per streak, the decoder is dropped and retried after
  RETRY_S; readers keep showing the frames they hold. A hung decoder blocks only its own thread.
* The decode thread holds the GIL only between NVDEC calls (measured: p99 render-loop gap ~1.4 ms beside a 4K
  decode). This module is in ``_lib``: plug-in hot-loads do not reload it (a change needs a renderer restart).
"""
from __future__ import annotations

import atexit
import logging
import math
import os
import threading
import time
from typing import Any, Optional

from clip_cycle import ClipTimeline

log = logging.getLogger("stream_service.plugins.clip_player")

N_SLOTS = 6                 # device frames per player: frame 0, the frame on screen, MAX_AHEAD ahead, one spare
LEAD_S = 0.25               # decode the frames the next LEAD_S will show
PLAN_STEP_S = 1.0 / 60      # ... sampled at this step
MAX_AHEAD = 3               # at most this many frames ahead of the one on screen
IDLE_WAIT_S = 0.012         # nothing to decode: look again after this
GRACE_S = 20.0              # a player with no reader keeps its decoder this long (a dwell's rebuild reuses it)
RETRY_S = 5.0               # after an open / decode error
PUBLISH_WAIT_S = 3.0        # a new clip is published once its first frames are ready, or after this regardless

_SRC = r"""
extern "C" __global__
void clip_nv12_rgba(const unsigned char* __restrict__ Y, const unsigned char* __restrict__ UV, const int py,
                    const int puv, const int w, const int h, uchar4* __restrict__ out, const int W, const int H,
                    const int ox, const int oy, const int dw, const int dh, const float ky, const float yoff,
                    const float rv, const float gu, const float gv, const float bu)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, y = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= W || y >= H) return;
    if (x < ox || x >= ox + dw || y < oy || y >= oy + dh) { out[y * W + x] = make_uchar4(0, 0, 0, 255); return; }
    // the source position of this pixel's centre (bilinear; 1:1 lands on the source pixels exactly)
    const float sx = fminf(fmaxf((x - ox + 0.5f) * w / dw - 0.5f, 0.f), w - 1.f);
    const float sy = fminf(fmaxf((y - oy + 0.5f) * h / dh - 0.5f, 0.f), h - 1.f);
    int x0 = (int)sx, y0 = (int)sy;
    const int x1 = min(x0 + 1, w - 1), y1 = min(y0 + 1, h - 1);
    const float tx = sx - x0, ty = sy - y0;
    const float l = (1.f - ty) * ((1.f - tx) * Y[y0 * py + x0] + tx * Y[y0 * py + x1])
                  + ty * ((1.f - tx) * Y[y1 * py + x0] + tx * Y[y1 * py + x1]);
    // 4:2:0 chroma: co-sited horizontally with the even luma columns, centred between the rows (H.264's default)
    const int cw = (w + 1) / 2, ch = (h + 1) / 2;
    const float cx = fminf(fmaxf(sx * 0.5f, 0.f), cw - 1.f), cy = fminf(fmaxf((sy + 0.5f) * 0.5f - 0.5f, 0.f), ch - 1.f);
    const int u0 = (int)cx, v0 = (int)cy, u1 = min(u0 + 1, cw - 1), v1 = min(v0 + 1, ch - 1);
    const float cu = cx - u0, cv = cy - v0;
    const unsigned char* r0 = UV + v0 * puv;
    const unsigned char* r1 = UV + v1 * puv;
    const float U = (1.f - cv) * ((1.f - cu) * r0[2 * u0] + cu * r0[2 * u1]) + cv * ((1.f - cu) * r1[2 * u0] + cu * r1[2 * u1]) - 128.f;
    const float V = (1.f - cv) * ((1.f - cu) * r0[2 * u0 + 1] + cu * r0[2 * u1 + 1])
                  + cv * ((1.f - cu) * r1[2 * u0 + 1] + cu * r1[2 * u1 + 1]) - 128.f;
    const float yl = ky * (l - yoff);
    const float r = yl + rv * V, g = yl + gu * U + gv * V, b = yl + bu * U;
    out[y * W + x] = make_uchar4((unsigned char)fminf(fmaxf(r + 0.5f, 0.f), 255.f),
                                 (unsigned char)fminf(fmaxf(g + 0.5f, 0.f), 255.f),
                                 (unsigned char)fminf(fmaxf(b + 0.5f, 0.f), 255.f), 255);
}
"""

_MATRICES = {"bt709": (0.2126, 0.0722), "bt601": (0.299, 0.114), "bt2020": (0.2627, 0.0593)}


def yuv_coeffs(matrix: str, full_range: bool) -> tuple[float, float, float, float, float, float]:
    """(ky, yoff, rv, gu, gv, bu): R = ky (Y - yoff) + rv V', G = ky (Y - yoff) + gu U' + gv V', B = ... + bu U' with
    U', V' = the chroma - 128; limited (studio) range unless ``full_range``."""
    kr, kb = _MATRICES.get(matrix, _MATRICES["bt709"])
    kg = 1.0 - kr - kb
    c = 1.0 if full_range else 255.0 / 224.0
    return ((1.0 if full_range else 255.0 / 219.0), (0.0 if full_range else 16.0), 2 * (1 - kr) * c,
            -2 * kb * (1 - kb) / kg * c, -2 * kr * (1 - kr) / kg * c, 2 * (1 - kb) * c)


def letterbox(w: int, h: int, W: int, H: int) -> tuple[int, int, int, int]:
    """(ox, oy, dw, dh): a w x h picture fitted inside W x H (contain), centred, its size even (as the CPU path's
    force_divisible_by=2)."""
    s = min(W / w, H / h)
    dw = min(W, max(2, int(round(w * s / 2)) * 2))
    dh = min(H, max(2, int(round(h * s / 2)) * 2))
    return (W - dw) // 2, (H - dh) // 2, dw, dh


def plan_ahead(tl: ClipTimeline, fps: float, nb: int, t: float, lead: float = LEAD_S, step: float = PLAN_STEP_S,
               cap: int = MAX_AHEAD + 1) -> list[int]:
    """The distinct frames cycle times t .. t + lead show, in order (frame 0 included where it shows), at most
    ``cap`` of them."""
    out: list[int] = []
    k = 0
    while k * step <= lead + 1e-9 and len(out) < cap:
        i, _ = tl.sample(t + k * step, fps, nb)
        if not out or out[-1] != i:
            out.append(i)
        k += 1
    return out


class _Slot:
    __slots__ = ("n", "arr", "gen", "index", "ready", "holders", "waits")

    def __init__(self, n: int, arr: Any = None) -> None:
        self.n, self.arr = n, arr
        self.gen, self.index, self.ready = -1, -1, False
        self.holders: set[int] = set()
        self.waits: list = []          # release events to wait on before this slot is overwritten


def best_slot(slots, gen: int, idx: int) -> Optional[_Slot]:
    """The ready slot of ``gen`` with the greatest index <= idx (frame 0 is always one once published)."""
    best = None
    for s in slots:
        if s.ready and s.gen == gen and s.index <= idx and (best is None or s.index > best.index):
            best = s
    return best


def choose_victim(slots, gen: int, needed, idx_now: int) -> Optional[_Slot]:
    """A slot to decode into: held by no reader, not this clip's frame 0 nor a frame still needed. Another clip's
    (or an empty) slot first, then the oldest frame behind the one on screen, then the furthest ahead."""
    need = set(needed)
    best, best_key = None, None
    for s in slots:
        if s.holders or (s.gen == gen and s.ready and (s.index == 0 or s.index in need)):
            continue
        if s.gen != gen or not s.ready:
            key = (0, 0)
        elif s.index < idx_now:
            key = (1, s.index)
        else:
            key = (2, -s.index)
        if best_key is None or key < best_key:
            best, best_key = s, key
    return best


class _Clip:
    """What a player plays: from a descriptor, plus its cycle start on this process's monotonic clock."""
    __slots__ = ("ident", "path", "tl", "fps", "nb", "matrix", "full_range", "t0")

    def __init__(self, desc: dict, t0: float) -> None:
        self.ident, self.path = str(desc["ident"]), str(desc["path"])
        self.tl = ClipTimeline(float(desc["duration"]))
        self.fps, self.nb = float(desc["fps"]), int(desc["nb_frames"])
        if not (self.fps > 0 and self.nb > 0 and math.isfinite(self.fps)):
            raise ValueError(f"clip fps {self.fps} frames {self.nb}")
        self.matrix, self.full_range = str(desc.get("matrix") or "bt709"), bool(desc.get("full_range"))
        self.t0 = t0

    def same_file(self, other: Optional["_Clip"]) -> bool:
        return other is not None and other.ident == self.ident and other.path == self.path


def parse_desc(desc: Any) -> _Clip:
    """A room clip descriptor -> _Clip (its wall-clock cycle start on our monotonic clock). ValueError if bad."""
    if not isinstance(desc, dict) or desc.get("kind") != "clip":
        raise ValueError("not a clip descriptor")
    try:
        t0w = float(desc["cycle_t0"])
        c = _Clip(desc, t0w - time.time() + time.monotonic())
    except (KeyError, TypeError) as e:
        raise ValueError(f"clip descriptor: {type(e).__name__}: {e}") from None
    if not os.path.isabs(c.path):
        raise ValueError("clip descriptor: path is not absolute")
    return c


# Players, process-wide: (gpu, screen, W, H) -> ClipPlayer.  Kept across a reload of this module.
_PLAYERS: dict = globals().get("_PLAYERS", {})
_REG_LOCK: threading.Lock = globals().get("_REG_LOCK") or threading.Lock()


def acquire(gpu: int, screen: str, width: int, height: int) -> "ClipPlayer":
    """The player for this screen at this size on this GPU (made, and its thread started, if need be), +1 reader."""
    key = (int(gpu), str(screen), int(width), int(height))
    with _REG_LOCK:
        p = _PLAYERS.get(key)
        if p is None or p.exited:
            p = _PLAYERS[key] = ClipPlayer(key)
        p.refs += 1
        p.idle_since = None
        if p.thread is None:
            p.thread = threading.Thread(target=p.run, name=f"clip-{screen}-g{gpu}", daemon=True)
            p.thread.start()
        return p


def _stop_all() -> None:
    """At exit: stop the decode threads (a daemon thread killed inside the decoder aborts the process)."""
    with _REG_LOCK:
        players = list(_PLAYERS.values())
    for p in players:
        p.stopping = True
        p.wake.set()
    for p in players:
        if p.thread is not None:
            p.thread.join(2.0)


if not globals().get("_ATEXIT"):
    atexit.register(_stop_all)
    _ATEXIT = True


def release(p: "ClipPlayer") -> None:
    with _REG_LOCK:
        p.refs = max(0, p.refs - 1)
        if p.refs == 0:
            p.idle_since = time.monotonic()
    p.wake.set()


class ClipPlayer:
    def __init__(self, key: tuple) -> None:
        self.key = key
        self.gpu, self.screen, self.W, self.H = key
        self.lock = threading.Lock()
        self.wake = threading.Event()
        self.refs = 0
        self.idle_since: Optional[float] = None
        self.thread: Optional[threading.Thread] = None
        self.exited = False
        self.stopping = False
        self.slots: list[_Slot] = []
        self.want: Optional[_Clip] = None          # the clip asked for (set_clip)
        self.live: Optional[tuple] = None          # (gen, _Clip) readers see: its frame 0 is ready
        self.gen = 0
        self.decoded = 0
        self.decode_s = 0.0
        self.error: Optional[str] = None
        self._streak: Optional[str] = None

    # -- any thread --------------------------------------------------------------------------------------------
    def set_clip(self, clip: _Clip) -> None:
        """The clip this screen shows now (the poller, from each new descriptor): a new file is opened by the decode
        thread; the same file with a moved cycle start (a cut's anchor) only re-times it."""
        with self.lock:
            self.want = clip
            if self.live is not None and clip.same_file(self.live[1]):
                self.live = (self.live[0], clip)
        self.wake.set()

    def ready_for(self, ident: str) -> bool:
        live = self.live
        return live is not None and live[1].ident == ident

    def status(self) -> dict:
        live = self.live
        return {"clip": live[1].ident if live else None, "decoded": self.decoded, "error": self.error,
                "ms_per_frame": round(1000 * self.decode_s / self.decoded, 2) if self.decoded else None}

    # -- the decode thread -------------------------------------------------------------------------------------
    def run(self) -> None:
        try:
            import cupy as cp
            with cp.cuda.Device(self.gpu):
                self._run(cp)
        except Exception:
            log.exception("clip player %s: the decode thread failed", self.key)
        finally:
            with _REG_LOCK:
                self.exited = True
                if _PLAYERS.get(self.key) is self:
                    del _PLAYERS[self.key]
            with self.lock:
                self.live = None
                for s in self.slots:
                    s.ready, s.arr = False, None
            log.info("clip player %s/%dx%d on GPU %d closed", self.screen, self.W, self.H, self.gpu)

    def _fail(self, why: str) -> None:
        self.error = why
        if self._streak is None:
            log.warning("clip player %s: %s (keeping the last frame; retrying in %.0f s)", self.screen, why, RETRY_S)
        self._streak = why

    def _ok(self) -> None:
        if self._streak is not None:
            log.info("clip player %s: back (%s cleared)", self.screen, self._streak)
        self._streak = self.error = None

    def _run(self, cp) -> None:
        import PyNvVideoCodec as nvc
        from stream_service.gpu import LOW_PRIORITY, priority_stream, raw_module

        stream = priority_stream(cp, LOW_PRIORITY)
        ptds_ev = cp.cuda.Event(block=False, disable_timing=True)
        kern = raw_module(_SRC).get_function("clip_nv12_rgba")
        with self.lock:
            self.slots = [_Slot(n, cp.empty((self.H, self.W, 4), cp.uint8)) for n in range(N_SLOTS)]
        ctx = int(cp.cuda.driver.ctxGetCurrent())
        dec = None
        cur: Optional[_Clip] = None                # the clip `dec` decodes
        geom = coeffs = None
        nb = 0
        retry_at = 0.0
        pending: Optional[float] = None            # a new clip's open time, until it is published
        grid = ((self.W + 31) // 32, (self.H + 7) // 8, 1)

        def fill(slot: _Slot, i: int, gen: int) -> None:
            with self.lock:
                slot.ready, slot.gen, slot.index = False, gen, i
                waits, slot.waits = slot.waits, []
            for ev in waits:                       # readers' last kernels on it: a GPU-side wait
                stream.wait_event(ev)
            t = time.monotonic()
            f = dec[i]
            ptds_ev.record(cp.cuda.Stream.ptds)    # the frame's planes are valid on the per-thread default stream
            stream.wait_event(ptds_ev)
            y_cai = f.cuda()[0].__cuda_array_interface__
            uv_cai = f.cuda()[1].__cuda_array_interface__
            py = (y_cai.get("strides") or [geom[0]])[0]
            puv = (uv_cai.get("strides") or [geom[0]])[0]
            kern(grid, (32, 8, 1), (cp.uint64(y_cai["data"][0]), cp.uint64(uv_cai["data"][0]), cp.int32(py),
                                    cp.int32(puv), cp.int32(geom[0]), cp.int32(geom[1]), slot.arr, cp.int32(self.W),
                                    cp.int32(self.H), *(cp.int32(v) for v in geom[2:]),
                                    *(cp.float32(c) for c in coeffs)), stream=stream)
            stream.synchronize()                   # this thread only: the render thread never waits on it
            self.decode_s += time.monotonic() - t
            self.decoded += 1
            with self.lock:
                slot.ready = True

        while True:
            now = time.monotonic()
            with _REG_LOCK:
                if self.stopping or (self.refs == 0 and self.idle_since is not None
                                     and now - self.idle_since > GRACE_S):
                    self.exited = True
                    if _PLAYERS.get(self.key) is self:
                        del _PLAYERS[self.key]
                    return
            with self.lock:
                want = self.want
            if want is None or now < retry_at:
                self.wake.wait(0.2 if want is None else min(0.2, retry_at - now))
                self.wake.clear()
                continue
            try:
                if not want.same_file(cur):        # a new clip: open it, frame 0 first
                    dec = None
                    cur = None
                    dec = nvc.SimpleDecoder(want.path, gpu_id=self.gpu, cuda_context=ctx, cuda_stream=int(stream.ptr),
                                            use_device_memory=True, decoder_cache_size=1)
                    meta = dec.get_stream_metadata()
                    w, h = int(meta.width), int(meta.height)
                    if w <= 0 or h <= 0:
                        raise RuntimeError(f"no picture size ({w}x{h})")
                    nb = max(1, min(want.nb, len(dec)))
                    geom = (w, h, *letterbox(w, h, self.W, self.H))
                    coeffs = yuv_coeffs(want.matrix, want.full_range)
                    cur = want
                    self.gen += 1
                    pending = now
                    with self.lock:
                        v = choose_victim(self.slots, self.gen, (), 0)
                    if v is None:
                        raise RuntimeError("no free frame slot for frame 0")
                    fill(v, 0, self.gen)
                    log.info("clip player %s: %s opened (%dx%d, %d frames, %s%s) in %.0f ms", self.screen, want.path,
                             w, h, nb, want.matrix, " full range" if want.full_range else "",
                             (time.monotonic() - now) * 1000)
                clip = want                        # (its cycle start may have moved: re-read each pass)
                gen = self.gen
                t = time.monotonic() - clip.t0
                needed = [i for i in plan_ahead(clip.tl, clip.fps, nb, t) if i != 0][:MAX_AHEAD]
                idx_now, _ = clip.tl.sample(t, clip.fps, nb)
                did = False
                for i in needed:
                    with self.lock:
                        have = any(s.ready and s.gen == gen and s.index == i for s in self.slots)
                        v = None if have else choose_victim(self.slots, gen, needed, idx_now)
                    if have:
                        continue
                    if v is None:
                        break
                    fill(v, i, gen)
                    did = True
                    break                          # re-plan after each frame: the clock has moved on
                if pending is not None:            # publish once frame 0 and the frame due now are ready
                    with self.lock:
                        due = best_slot(self.slots, gen, idx_now)
                        ok = due is not None and (due.index == idx_now or idx_now - due.index <= 1)
                        if ok or time.monotonic() - pending > PUBLISH_WAIT_S:
                            self.live = (gen, clip)
                            pending = None
                elif self.live is not None and self.live[0] == gen and self.live[1] is not clip:
                    with self.lock:
                        self.live = (gen, clip)
                self._ok()
                if not did:
                    self.wake.wait(IDLE_WAIT_S)
                    self.wake.clear()
            except Exception as e:                 # a bad file, a decoder error: keep what readers hold; retry
                self._fail(f"{type(e).__name__}: {e}"[:300])
                dec, cur, pending = None, None, None
                retry_at = time.monotonic() + RETRY_S


class ClipReader:
    """One live_art instance's view of a player (render thread). ``events``: one CUDA event per slot, made in the
    instance's setup on its device."""

    def __init__(self, player: ClipPlayer, events: list, rid: int) -> None:
        self.p, self.events, self.id = player, events, rid
        self.held: set[int] = set()
        self._next: set[int] = set()
        self.stream: Any = None

    def pick(self, ident: str, now: float) -> Optional[tuple]:
        """(frame, frame 0, first-frame weight) for clip ``ident`` at monotonic ``now``, held until ``commit``; None
        if the player does not show that clip (yet)."""
        p = self.p
        with p.lock:
            live = p.live
            if live is None or live[1].ident != ident:
                return None
            gen, clip = live
            idx, w = clip.tl.sample(now - clip.t0, clip.fps, clip.nb)
            f0 = best_slot(p.slots, gen, 0)
            if f0 is None:
                return None
            a = f0 if w >= 1.0 else best_slot(p.slots, gen, idx)
            nxt = {a.n, f0.n}
            for n in nxt - self.held:
                p.slots[n].holders.add(self.id)
            self._next = nxt
            return a.arr, f0.arr, (0.0 if a is f0 else w)

    def commit(self, stream: Any) -> None:
        """After the tick's kernels (on ``stream``): release the slots this tick stopped using."""
        self.stream = stream
        gone = self.held - self._next
        if gone:
            p = self.p
            with p.lock:
                for n in gone:
                    ev = self.events[n]
                    ev.record(stream)
                    s = p.slots[n] if n < len(p.slots) else None
                    if s is not None:
                        s.holders.discard(self.id)
                        s.waits.append(ev)
            p.wake.set()
        self.held = set(self._next)

    def drop(self) -> None:
        """Stop using the player's frames: they are released at the next ``commit`` (after this tick's kernels)."""
        self._next = set()

    def close(self) -> None:
        """Release every slot (events on the last render stream used).  The player itself is released by whoever
        acquired it (live_art's poller, as it exits)."""
        self._next = set()
        if self.held and self.stream is not None:
            try:
                import cupy as cp
                with cp.cuda.Device(self.p.gpu):
                    self.commit(self.stream)
                return
            except Exception:
                log.exception("clip reader: releasing its frames failed")
        with self.p.lock:
            for s in self.p.slots:
                s.holders.discard(self.id)
        self.held = set()
