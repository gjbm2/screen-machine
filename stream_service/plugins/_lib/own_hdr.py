"""A scene's own HDR (docs/AQUARIUM.md, "HDR"): for a source that draws here and has light past white (the log fire).

The scene draws its SDR picture as ever, and beside it a small map of how much more (or less) of each channel its HDR picture has (``MAP``).  From
the two this makes PQ in BT.2020, encodes it (HEVC Main10) and offers the pictures as the aquarium's feed offers its engine's: the renderer sends them
on while they are the whole picture (renderer._direct_layer, direct.py), and draws the SDR one when something lies over it.

A slot of the output is a number.  A picture carries the slot it was drawn for and is due some slots later (``delay``, from ``DELAY`` up): the encoder keeps three pictures back.
A card that cannot draw every slot draws every second, evenly; a picture then lasts two.
"""
from __future__ import annotations

import collections
import logging
import queue
import threading
import time
from typing import Any, NamedTuple, Optional

import numpy as np

from ...encode.bitstream import HEVC_SPS, annexb_nals, hevc_nal_type, hevc_sps_with_colour
from ...encode.hdr import COLR
from ...gpu import raw_module
from .cuda import launch_2d

log = logging.getLogger("stream_service.plugins.own_hdr")

WHITE, PEAK = 203.0, 1000.0         # nits: SDR's white, and the most light (as the aquarium's engine draws)
PEAK_X = PEAK / WHITE               # ... in SDR whites, for a scene's curve
DELAY, DELAY_MOST = 8, 40           # slots; more for a card that draws fewer pictures, for the encoder keeps three
AGAIN = 300                 # slots at half the rate before the whole one is tried again; twice as long each time it fails
SURFACES = 4
RISE_S = 1.5                        # from the SDR picture to the whole HDR one, when it comes on
BITRATE = 30_000_000                # a TV: two share what the house's powerline carries (sm-aquarium.env, --bitrate-hdr-mbps)

# The map's byte: log2 of HDR light over SDR light, -2 to 3, both with MAP_E added (so that black stays black); 102 is "the same".
MAP = r"""
#define MAP_E 0.002f
__device__ __forceinline__ unsigned char hdr_more(const float hdr, const float sdr) {
    return (unsigned char)fminf(fmaxf(102.5f + 51.f * log2f((hdr + MAP_E) / (sdr + MAP_E)), 0.f), 255.f);
}
"""

N_PQ = 2048

_SRC = MAP + f"#define N_PQ {N_PQ}\n" + r"""
__device__ __forceinline__ float pq(const float* __restrict__ t, const float light) {      // 1: 10000 nits, by its fourth root
    const float f = fminf(sqrtf(sqrtf(fmaxf(light, 0.f))), 1.f) * (N_PQ - 1);
    const int i = min((int)f, N_PQ - 2);
    return t[i] + (t[i + 1] - t[i]) * (f - i);
}
__device__ __forceinline__ float noise(const int x, const int y, const int f) {
    const float a = 0.06711056f * (x + 5.588238f * f) + 0.00583715f * (y + 5.588238f * f), b = 52.9829189f * (a - floorf(a));
    return b - floorf(b);
}
__device__ __forceinline__ unsigned short hold(const float code, const float n) {
    return (unsigned short)((int)fminf(fmaxf(floorf(code + n), 0.f), 1023.f) << 6);
}
__device__ __forceinline__ float dim(const float v, const float level) {        // the room's level is put on SDR's code values
    const float e = (v <= 0.0031308f ? 12.92f * v : 1.055f * __powf(v, 0.41667f) - 0.055f) * level;
    return e <= 0.04045f ? e / 12.92f : __powf((e + 0.055f) / 1.055f, 2.4f);
}
// one thread to a chroma sample: its four pixels
extern "C" __global__
void own_hdr(const uchar4* __restrict__ sdr, const uchar4* __restrict__ more, const float* __restrict__ lin, const float* __restrict__ code, unsigned short* __restrict__ out,
             const int W, const int H, const int w, const int h, const float up, const float level, const float white, const int frame)
{
    const int cx = blockIdx.x * blockDim.x + threadIdx.x, cy = blockIdx.y * blockDim.y + threadIdx.y;
    if (cx >= W / 2 || cy >= H / 2) return;
    float sr = 0.f, sg = 0.f, sb = 0.f;
    for (int j = 0; j < 2; ++j) for (int i = 0; i < 2; ++i) {
        const int x = 2 * cx + i, y = 2 * cy + j;
        const float fx = (x + 0.5f) * w / W - 0.5f, fy = (y + 0.5f) * h / H - 0.5f;
        const int x0 = (int)floorf(fx), y0 = (int)floorf(fy);
        const float tx = fx - x0, ty = fy - y0;
        const int xa = min(max(x0, 0), w - 1), xb = min(max(x0 + 1, 0), w - 1), ya = min(max(y0, 0), h - 1) * w, yb = min(max(y0 + 1, 0), h - 1) * w;
        const uchar4 a = more[ya + xa], b = more[ya + xb], c = more[yb + xa], d = more[yb + xb];
        const float wa = (1.f - tx) * (1.f - ty), wb = tx * (1.f - ty), wc = (1.f - tx) * ty, wd = tx * ty, k = up / 51.f;
        const uchar4 s = sdr[(size_t)y * W + x];
        float r = (lin[s.x] + MAP_E) * exp2f(k * (wa * a.x + wb * b.x + wc * c.x + wd * d.x - 102.f)) - MAP_E;
        float g = (lin[s.y] + MAP_E) * exp2f(k * (wa * a.y + wb * b.y + wc * c.y + wd * d.y - 102.f)) - MAP_E;
        float v = (lin[s.z] + MAP_E) * exp2f(k * (wa * a.z + wb * b.z + wc * c.z + wd * d.z - 102.f)) - MAP_E;
        r = fmaxf(r, 0.f); g = fmaxf(g, 0.f); v = fmaxf(v, 0.f);
        if (level < 0.9995f) { r = dim(r, level); g = dim(g, level); v = dim(v, level); }
        const float R = pq(code, white * (0.627403896f * r + 0.329283039f * g + 0.043313066f * v));
        const float G = pq(code, white * (0.069097289f * r + 0.919540395f * g + 0.011362316f * v));
        const float B = pq(code, white * (0.016391439f * r + 0.088013308f * g + 0.895595253f * v));
        out[(size_t)y * W + x] = hold(64.f + 876.f * (0.2627f * R + 0.6780f * G + 0.0593f * B), noise(x, y, frame & 63));
        sr += R; sg += G; sb += B;
    }
    sr *= 0.25f; sg *= 0.25f; sb *= 0.25f;
    const float Y = 0.2627f * sr + 0.6780f * sg + 0.0593f * sb;
    unsigned short* uv = out + (size_t)H * W + (size_t)cy * W + 2 * cx;
    uv[0] = hold(512.f + 896.f * (sb - Y) / 1.8814f, noise(cx + 17, cy, frame & 63));
    uv[1] = hold(512.f + 896.f * (sr - Y) / 1.4746f, noise(cx + 41, cy, frame & 63));
}
"""


class Fmt(NamedTuple):
    w: int
    h: int
    hdr: bool = True


class Packet(NamedTuple):
    no: int             # the slot it was drawn for
    key: bool
    fmt: Fmt
    au: bytes           # Annex B
    run: int


class _Plane:
    __slots__ = ("__cuda_array_interface__",)

    def __init__(self, shape: tuple, strides: tuple, ptr: int):
        self.__cuda_array_interface__ = {"shape": shape, "strides": strides, "data": (int(ptr), False), "typestr": "|u2", "version": 3}


class _Surface:
    """P010 on the card, as PyNvVideoCodec takes it."""

    def __init__(self, cp: Any, w: int, h: int):
        self.arr = cp.zeros(w * h * 3 // 2, cp.uint16)
        p = int(self.arr.data.ptr)
        self.planes = [_Plane((h, w, 1), (2 * w, 2, 1), p), _Plane((h // 2, w // 2, 2), (2 * w, 2, 1), p + 2 * w * h)]

    def cuda(self) -> list:
        return self.planes


def with_colour(au: bytes) -> bytes:
    """An access unit whose parameter sets say PQ and BT.2020: PyNvVideoCodec has no option for it."""
    return b"".join(b"\0\0\0\1" + (hevc_sps_with_colour(n, COLR) if hevc_nal_type(n) == HEVC_SPS else n) for n in annexb_nals(au))


class OwnHdr:
    """Render thread: ``slot()`` once an output slot, then ``send()`` with what was drawn in it.  A thread of its own encodes."""

    def __init__(self, ctx: Any, name: str = "") -> None:
        cp = ctx.cp
        self.cp, self.fmt, self.name = cp, Fmt(ctx.width, ctx.height), name
        e = np.arange(256) / 255.0
        self.lin = cp.asarray(np.where(e <= 0.04045, e / 12.92, ((e + 0.055) / 1.055) ** 2.4).astype(np.float32))
        y = np.linspace(0.0, 1.0, N_PQ) ** (4 * 0.1593017578125)
        self.code = cp.asarray((((0.8359375 + 18.8515625 * y) / (1.0 + 18.6875 * y)) ** 78.84375).astype(np.float32))
        self.kernel = raw_module(_SRC).get_function("own_hdr")
        self.sdr = cp.zeros((ctx.height, ctx.width, 4), cp.uint8)       # where a frame goes that nobody else draws
        self.free: queue.SimpleQueue = queue.SimpleQueue()
        for _ in range(SURFACES):
            self.free.put(_Surface(cp, *self.fmt[:2]))
        self.jobs: queue.SimpleQueue = queue.SimpleQueue()
        self.queue: collections.deque = collections.deque()
        self.no, self.frames, self.missed = 0, 0, 0
        self.up, self.every, self._late = 0.0, 1, collections.deque(maxlen=60)
        self._again, self._wait = 0, AGAIN
        self.failed: Optional[str] = None
        self.delay, self._due = DELAY, 0
        self._key, self._run, self._opened = True, 1, False
        self._stream = cp.cuda.Stream()                 # the encoder's: it has to outlive it
        self._dev, self._fps = cp.cuda.Device(), int(round(getattr(ctx, "fps", 60) or 60))
        self._thread = threading.Thread(target=self._encode, name=f"hdr-{name}", daemon=True)
        self._thread.start()

    # -- render thread
    def slot(self) -> bool:
        """The next slot of the output. -> is a picture to be drawn in it."""
        self.no += 1
        while len(self.queue) > 240:                    # nobody sends them on
            self.queue.popleft()
        if self.failed or self.no % self.every:
            return False
        room = not self.free.empty()
        if self._opened:                                # (while the encoder opens, about a second, nothing comes back)
            self._late.append(not room)
            self.missed += not room
        if self.every == 1 and len(self._late) == 60 and sum(self._late) > 6:
            if self.no - self._again > 20 * AGAIN:      # (it had been well for long: what is wrong now is something new)
                self._wait = AGAIN
            self.every, self._again = 2, self.no + self._wait
            self._wait = min(self._wait * 2, 20 * AGAIN)
            self._late.clear()
            log.info("%s: every second picture, the card has no time for more", self.name)
        elif self.every == 2 and self.no >= self._again and not sum(self._late):     # e.g. the scene before has faded out
            self.every = 1
            self._late.clear()
            log.info("%s: every picture again", self.name)
        return room

    def send(self, sdr: Any, more: Any, w: int, h: int, dt: float, on: bool, level: float) -> None:
        """``on``: it is what the screen shows, so its light rises to the whole of it."""
        cp = self.cp
        self.up = min(1.0, self.up + max(dt, 0.0) / RISE_S) if on else 0.0
        s = self.free.get_nowait()
        k = self.up * self.up * (3.0 - 2.0 * self.up)
        W, H = self.fmt[:2]
        launch_2d(self.kernel, W // 2, H // 2, (sdr, more, self.lin, self.code, s.arr, np.int32(W), np.int32(H), np.int32(w), np.int32(h), np.float32(k),
                                                np.float32(level), np.float32(WHITE / 10000.0), np.int32(self.frames)))
        done = cp.cuda.Event()
        done.record()
        self.frames += 1
        self.jobs.put((self.no, s, done))

    def key(self) -> None:
        self._key = True

    def shown(self) -> int:
        """The slot whose picture is due. It never goes back: where the delay has grown it waits."""
        self._due = max(self._due, self.no - self.delay)
        return self._due

    def close(self) -> None:
        self.jobs.put(None)
        self._thread.join(timeout=3.0)

    # -- its own thread
    def _encode(self) -> None:
        enc = None
        try:
            import PyNvVideoCodec as nvc
            with self._dev:
                stream = self._stream
                W, H = self.fmt[:2]
                enc = nvc.CreateEncoder(W, H, "P010", False, cudacontext=int(self.cp.cuda.driver.ctxGetCurrent()), cudastream=int(stream.ptr),
                                        gpu_id=str(self._dev.id), codec="hevc", preset="P4", tuning_info="low_latency", profile="main10", rc="vbr",
                                        fps=str(self._fps), gop="1000000", idrperiod="1000000", bf="0", bitrate=str(BITRATE), maxbitrate=str(BITRATE * 5 // 4),
                                        vbvbufsize=str(BITRATE // 8), repeatspspps="1", aq="12")
                idr = int(nvc.NV_ENC_PIC_FLAGS.FORCEIDR.value) | int(nvc.NV_ENC_PIC_FLAGS.OUTPUT_SPSPPS.value)
                held: collections.deque = collections.deque()
                while True:
                    job = self.jobs.get()
                    if job is None:
                        return
                    no, s, done = job
                    done.synchronize()
                    pp = nvc.NV_ENC_PIC_PARAMS()
                    pp.inputTimeStamp = no
                    if self._key:
                        self._key, pp.encodePicFlags = False, idr
                    held.append(no)
                    for p in enc.Encode(s, pp):
                        au = bytes(p["data"])
                        key = any(16 <= hevc_nal_type(n) <= 23 for n in annexb_nals(au))
                        of, self._opened = held.popleft(), True
                        self.delay = min(max(self.delay, self.no - of + 2), DELAY_MOST)
                        self.queue.append(Packet(of, key, self.fmt, with_colour(au) if key else au, self._run))
                    stream.synchronize()                    # (its copy of the surface)
                    self.free.put(s)
        except Exception as e:
            self.failed = f"{type(e).__name__}: {e}"
            log.exception("%s: no HDR of its own any more, SDR goes on", self.name)
        finally:
            if enc is not None:
                try:
                    with self._dev:
                        enc.EndEncode()
                        self._stream.synchronize()
                        del enc
                except Exception:
                    log.exception("%s: the HDR encoder did not close well", self.name)


class HdrSource:
    """What the renderer asks of a scene with a stream of its own (renderer._direct_layer, _send_on).  The scene calls ``hdr_drawn`` at the end of its
    ``render`` with the map, and draws one only while ``hdr_on``."""

    _hdr: Optional[OwnHdr] = None
    _hdr_level, _hdr_dt, _hdr_showing, _hdr_draws, _hdr_off_at = 1.0, 0.0, False, True, 0.0

    @property
    def hdr_on(self) -> bool:
        return self._hdr is not None and self._hdr.failed is None

    @property
    def hdr_every(self) -> int:
        """The renderer draws every slot or says otherwise (ctx.fps); of those sent on it is this many."""
        return self._hdr.every if self._hdr_showing else 1

    def want_hdr(self, on: bool) -> None:
        if on:
            self._hdr_off_at = 0.0
            if self._hdr is None:
                self._hdr = OwnHdr(self.ctx, f"{self.name} {getattr(self.ctx, 'screen', '') or ''}".strip())
        elif self._hdr is not None:
            now = time.monotonic()
            self._hdr_off_at = self._hdr_off_at or now
            if now - self._hdr_off_at > 10.0:           # (a player that reloads comes back)
                self.hdr_close()

    def hdr_level(self, level: float) -> None:
        self._hdr_level = level

    def direct_ready(self) -> bool:
        return self.hdr_on and bool(self._hdr.queue) and self.hdr_whole()

    def hdr_whole(self) -> bool:
        return True

    def direct_queue(self) -> Any:
        return self._hdr.queue

    def direct_shown(self) -> int:
        return self._hdr.shown()

    def direct_key(self) -> None:
        self._hdr.key()

    def advance(self, dt: float) -> int:
        """A slot that the renderer does not draw. -> the slot whose picture is due."""
        h = self._hdr
        self._hdr_dt += dt
        if h.slot():
            dt, self._hdr_dt = self._hdr_dt, 0.0
            self._hdr_showing = True
            try:
                self.render(0.0, dt, h.sdr)
            finally:
                self._hdr_showing = False
        return h.shown()

    def hdr_drawn(self, out: Any, more: Any, w: int, h: int, dt: float) -> None:
        o = self._hdr
        if o is None or o.failed or (not self._hdr_showing and not o.slot()):
            return
        o.send(out, more, w, h, dt, self._hdr_showing, self._hdr_level)

    def hdr_close(self) -> None:
        o, self._hdr = self._hdr, None
        if o is not None:
            o.close()
