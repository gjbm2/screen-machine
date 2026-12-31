"""The aquarium's video, received and decoded on the renderer's GPU, for the ``aquarium`` scene (docs/AQUARIUM.md).

One ``AquariumFeed`` per (GPU, screen, exhibit) in this process, shared by every instance of the scene (a cut rebuilds
the scene, and two instances overlap in a transition). Its connection is what asks the service for the engine, so it
outlives its last reader by GRACE_S.

* **aq-net** reads the service's WebSocket: state lines, then one HEVC access unit a message, into a bounded queue. It
  never drops one P-frame: a full queue is dropped whole, up to the next key frame, which it asks for.
* **aq-decode** feeds every access unit to NVDEC and copies the picture (NV12, at the engine's size) into one of
  N_SLOTS device frames. Same rules as ``clip_player``: it waits on readers' release events on the GPU, synchronises
  only its own stream, and never overwrites a slot a reader holds.
* **HDR**: asked for (``hdr``), the pictures come in PQ and BT.2020 at 10 bits, if the service has an engine that draws them. The
  decoder makes the SDR picture of each (aquarium_hdr.py), so everything that draws from here is none the wiser, and
  ``tap`` holds the access units themselves for a renderer that sends them on as they are (stream_service/direct.py).
* **Readers** (``Reader``, the render thread) hold the slots a tick draws and release them after its kernels.
  ``Playout`` picks which.

It also keeps the poster: this screen's last good frame, as a JPEG in the service's state directory, written from a
thread of its own.
"""
from __future__ import annotations

import asyncio
import atexit
import base64
import json
import logging
import math
import os
import pathlib
import sys
import threading
import time
import urllib.parse
import zlib
from collections import deque
from typing import Any, Callable, NamedTuple, Optional

import numpy as np

import smconfig
from aquarium.service import protocol
from stream_service import taste
from stream_service.encode import hdr as hdr_words
from stream_service.plugins._lib import aquarium_hdr

log = logging.getLogger("stream_service.plugins.aquarium_feed")

HDR_LINES = 1440            # an HDR stream may come larger than it was drawn, for the TV; its SDR copy, for effects and cuts, is no larger than this
N_SLOTS = 22                # the picture on screen, the poster's, one being written, and those waiting (5.5 MB each)
GRACE_S = 20.0
SAME_ASK_S = 3.0            # a scene built again this soon after its last reader left is not a new wish for it
RETRY_S = 2.0               # between connection attempts
CONNECT_S = 5.0
QUEUE_MAX = 30              # access units waiting for the decoder
TAP_MAX = 240               # access units kept for a renderer that sends them on: 4 s
IDR_EVERY_S = 0.5           # ask for a key frame at most this often
POSTER_FIRST_S, POSTER_EVERY_S = 10.0, 600.0
POSTER_MIN_LUMA, POSTER_MIN_STD = 24.0, 6.0   # a black or blank picture never becomes the poster

DELAY = 9                   # frames behind the newest: 0.15 s in hand, so that a hiccup before us is never seen
DEPTH_LOW, DEPTH_HIGH = 5, 12
WATCH_LOW_S, WATCH_HIGH_S = 1.0, 0.1
DEPTH_LOST = 15             # further behind than this: jump back to DELAY
EXTRA_MAX, EXTRA_S = 2, 30.0    # a feed that keeps running dry may wait this much deeper, until even this long
START_FRAMES = 10
STEADY_GAP_S, STEADY_S = 0.1, 1.0    # pictures are "going" once they have come this long without a longer gap than that

_SRC = r"""
// rows of w bytes, 16 to a thread
extern "C" __global__
void aq_copy(const unsigned char* __restrict__ src, const int sp, unsigned char* __restrict__ dst, const int dp,
             const int w, const int h)
{
    const int x = (blockIdx.x * blockDim.x + threadIdx.x) * 16, y = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= w || y >= h) return;
    const int n = min(16, w - x);
    for (int i = 0; i < n; ++i) dst[y * dp + x + i] = src[y * sp + x + i];
}
"""


# ---------------------------------------------------------------------------------------------------------------------
# Playout: which frame is due (no GPU, no clock of its own)
# ---------------------------------------------------------------------------------------------------------------------

class Playout:
    """Frames by number, DELAY behind the newest, for a source and a renderer on two clocks. Numbers are on the source's
    rate grid, so one that is missing was never drawn: the frame before it stays up. The frames waiting are watched and
    corrected one at a time: slowly when there are too few, soon when there are too many (a renderer that cannot keep
    up then skips one here and there, not several at once). Too few again and again (a busy GPU decodes unevenly) lets
    more wait: nothing in the tank answers to people, so late is better than uneven."""

    def __init__(self, fps: float = 60.0) -> None:
        self.fps = float(fps)
        self.shown: Optional[int] = None
        self.repeats = self.skips = self.jumps = 0
        self.depth = self.extra = 0
        self.even = 0.0                  # seconds since there were too few
        self.reset()

    def reset(self) -> None:
        """Start again, with frames newer than any shown."""
        self.floor = -1 if self.shown is None else self.shown
        self.cur: Optional[int] = None
        self.carry = 0.0
        self._watch()

    def _watch(self) -> None:
        self.low, self.watched, self.high_for = math.inf, 0.0, 0.0

    def tick(self, dt: float, ready) -> Optional[int]:
        """The number to show after ``dt`` more seconds, from the ``ready`` numbers; None until there are enough to
        start. It never goes back."""
        ready = [n for n in ready if n > self.floor]
        if self.cur is None and len(ready) < START_FRAMES or not ready:
            return None if self.cur is None else self.shown
        newest = max(ready)
        step = max(0.0, dt) * self.fps + self.carry
        n = math.floor(step + 0.5)
        self.carry = step - n
        if self.cur is None:
            self.cur = newest - DELAY
        elif not -DEPTH_LOST <= newest - (self.cur + n) <= DEPTH_LOST + self.extra:
            self.cur = newest - DELAY - self.extra
            self.jumps += 1
            self._watch()
        else:
            self.cur = min(self.cur + n, newest)
            depth, dt = newest - self.cur, max(0.0, dt)
            self.low, self.watched = min(self.low, depth), self.watched + dt
            self.high_for = self.high_for + dt if depth > DEPTH_HIGH + self.extra else 0.0
            self.even += dt
            if self.even >= EXTRA_S and self.extra:
                self.extra, self.even = self.extra - 1, 0.0
            if self.high_for >= WATCH_HIGH_S:
                self.cur += 1
                self.skips += 1
                self._watch()
            elif self.watched >= WATCH_LOW_S:
                if self.low < DEPTH_LOW:
                    self.cur -= 1
                    self.extra, self.even = min(EXTRA_MAX, self.extra + (self.even < EXTRA_S)), 0.0
                self._watch()
        self.depth = newest - self.cur
        due = max((m for m in ready if m <= self.cur), default=min(ready))
        if self.shown is None or due > self.shown:
            self.shown = due
        elif n > 0:
            self.repeats += 1
        return self.shown


# ---------------------------------------------------------------------------------------------------------------------
# The poster file
# ---------------------------------------------------------------------------------------------------------------------

def poster_path(exhibit: str, screen: str) -> pathlib.Path:
    return taste.STATE_DIR / "aquarium" / f"{exhibit}-{urllib.parse.quote(screen, safe='')}.jpg"


def newest_poster(exhibit: str) -> Optional[pathlib.Path]:
    """Any screen's poster of the exhibit (for a picture of the scene that belongs to no screen)."""
    files = sorted((taste.STATE_DIR / "aquarium").glob(f"{exhibit}-*.jpg"), key=lambda p: p.stat().st_mtime)
    return files[-1] if files else None


def nv12_to_rgb(nv12: np.ndarray, w: int, h: int, pitch: int) -> np.ndarray:
    """BT.709 limited NV12 (rows of ``pitch`` bytes) -> (h, w, 3) uint8. Nearest chroma: a poster is seen through
    moving water."""
    a = nv12.reshape(-1, pitch)
    y = (a[:h, :w].astype(np.float32) - 16.0) * (255.0 / 219.0)
    uv = (a[h:h + h // 2, :w].reshape(h // 2, w // 2, 2).astype(np.float32) - 128.0) * (255.0 / 224.0)
    uv = uv.repeat(2, 0).repeat(2, 1)
    u, v = uv[..., 0], uv[..., 1]
    rgb = np.stack([y + 1.5748 * v, y - 0.1873 * u - 0.4681 * v, y + 1.8556 * u], -1)
    return np.clip(rgb + 0.5, 0, 255).astype(np.uint8)


def rgb_to_nv12(rgb: np.ndarray) -> np.ndarray:
    """(h, w, 3) uint8, even sizes -> NV12 (h * 3 / 2, w), BT.709 limited, chroma on the even columns."""
    f = rgb.astype(np.float32)
    h, w = f.shape[:2]
    luma = f @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    uv = np.stack([(f[..., 2] - luma) / 1.8556, (f[..., 0] - luma) / 1.5748], -1)
    uv = 0.5 * (uv[0::2] + uv[1::2])
    left = np.concatenate([uv[:, :1], uv[:, 1:-1:2]], 1)
    uv = 0.5 * uv[:, 0::2] + 0.25 * (left + uv[:, 1::2])
    out = np.empty((h * 3 // 2, w), np.uint8)
    out[:h] = np.clip(luma * (219.0 / 255.0) + 16.5, 16, 235)
    out[h:] = np.clip(uv * (224.0 / 255.0) + 128.5, 16, 240).reshape(h // 2, w)
    return out


def save_poster(path: pathlib.Path, nv12: np.ndarray, w: int, h: int, pitch: int) -> bool:
    """Write it whole or not at all; False for a picture too dark or too flat to stand for the tank."""
    from PIL import Image
    y = nv12.reshape(-1, pitch)[:h:8, :w:8]
    if y.mean() < POSTER_MIN_LUMA or y.std() < POSTER_MIN_STD:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    Image.fromarray(nv12_to_rgb(nv12, w, h, pitch)).save(tmp, "JPEG", quality=93, subsampling=0)
    os.replace(tmp, path)
    return True


def load_poster(path: Optional[pathlib.Path]) -> Optional[np.ndarray]:
    """The poster as NV12 (h * 3 / 2, w), or None."""
    from PIL import Image
    if path is None:
        return None
    try:
        with Image.open(path) as im:
            rgb = np.asarray(im.convert("RGB"))
    except FileNotFoundError:
        return None
    except Exception as e:
        log.warning("aquarium poster %s: %s", path, e)
        return None
    return rgb_to_nv12(rgb[:rgb.shape[0] & ~1, :rgb.shape[1] & ~1])


# ---------------------------------------------------------------------------------------------------------------------
# The feed
# ---------------------------------------------------------------------------------------------------------------------

def service_url() -> Optional[str]:
    """The aquarium service's address ($SM_AQUARIUM_URL overrides the deployment's), or None where it is not switched
    on."""
    own = os.environ.get("SM_AQUARIUM_URL")
    if own:
        return own.rstrip("/")
    try:
        return smconfig.url("aquarium", "ws") if smconfig.enabled("aquarium") else None
    except (KeyError, smconfig.DeploymentError):
        return None


class Format(NamedTuple):
    epoch: int
    w: int
    h: int
    fps: float
    hdr: bool = False


class Packet(NamedTuple):
    no: int
    key: bool
    fmt: Format
    data: bytes          # the header and the access unit
    run: int = 0         # a new number after every gap: within one, each picture follows the one before

    @property
    def au(self) -> bytes:
        return self.data[protocol.HEADER_BYTES:]


class Slot:
    """One device frame: NV12, rows of ``pitch`` bytes, the chroma right after ``h`` rows of luma."""
    __slots__ = ("n", "arr", "w", "h", "pitch", "no", "ready", "holders", "waits")

    def __init__(self, n: int, arr: Any, w: int, h: int, pitch: int) -> None:
        self.n, self.arr, self.w, self.h, self.pitch = n, arr, w, h, pitch
        self.no, self.ready = -1, False
        self.holders: set[int] = set()
        self.waits: list = []


def free_slot(slots) -> Optional[Slot]:
    """A slot to decode into: nobody holds it, an empty one first, else the oldest picture."""
    return min((s for s in slots if not s.holders), key=lambda s: s.no if s.ready else -1, default=None)


_FEEDS: dict = globals().get("_FEEDS", {})
_LOCK: threading.Lock = globals().get("_LOCK") or threading.Lock()


def _rendering() -> bool:
    """Is this the renderer's own process? A test or a tool that runs the scene only looks: the service lets it change nothing while a
    real screen is watching."""
    return getattr(getattr(sys.modules.get("__main__"), "__spec__", None), "name", "") == "stream_service.worker"


def acquire(gpu: int, screen: str, exhibit: str, url: str, width: int, height: int, fps: float) -> "AquariumFeed":
    key = (int(gpu), screen, exhibit)
    with _LOCK:
        f = _FEEDS.get(key)
        if f is None or f.stopping:
            query = urllib.parse.urlencode({"screen": screen, "w": width, "h": height, "fps": round(fps),
                                            "exhibit": exhibit, "real": int(_rendering())})
            f = _FEEDS[key] = AquariumFeed(key, f"{url}/v1/view?{query}")
            f.start()
        elif f.refs == 0:
            f.ask(f.asked if f.idle_since is not None and time.monotonic() - f.idle_since < SAME_ASK_S else time.time())
        f.refs += 1
        f.idle_since = None
        return f


def release(f: "AquariumFeed") -> None:
    with _LOCK:
        f.refs = max(0, f.refs - 1)
        if f.refs == 0:
            f.idle_since = time.monotonic()
            f.ask(None)


def _stop_all() -> None:
    """At exit: a daemon thread killed inside the decoder aborts the process."""
    with _LOCK:
        feeds = list(_FEEDS.values())
    for f in feeds:
        f.stop()
    for f in feeds:
        f.join(2.0)


if not globals().get("_ATEXIT"):
    atexit.register(_stop_all)
    _ATEXIT = True


class AquariumFeed:
    def __init__(self, key: tuple, url: str) -> None:
        self.key, self.url = key, url
        self.gpu, self.screen, self.exhibit = key
        self.asked = time.time()                     # when this scene was asked for: the service shows the newest one
        self.in_use = True
        self.refs = 0
        self.idle_since: Optional[float] = None
        self.stopping = False
        self.lock = threading.Lock()                 # slots
        self.slots: list[Slot] = []
        self.arrived = -math.inf                     # when the newest picture was ready (monotonic)
        self.newest = -1                             # its number
        self.engine, self.why = "off", "connecting"  # what the service says
        self.card: Optional[int] = None              # the graphics card that draws the pictures, when it says so
        self.eta_s: Optional[float] = None
        self.eta_at = 0.0                            # when it said so (monotonic)
        self.unbroken = math.inf                     # since when pictures have come without a gap
        self.fmt: Optional[Format] = None
        self.fps = 0.0                               # decoded, over the last second
        self.decode_ms = 0.0
        self.lost = 0                                # access units not decoded, pictures with no free slot
        self.params: dict = {}
        self.hdr, self.gain = False, 1.0             # HDR pictures are asked for; how bright they are to be drawn
        self.panel: Optional[dict] = None            # the text the engine is to write over them
        self._panel_no = 0
        self.panel_from: Optional[int] = None        # ... and the first of the pictures, up to the newest, that have it
        self.tap: deque[Packet] = deque(maxlen=TAP_MAX)      # HDR: the access units (they also go to the decoder)
        self._run = 0
        self._queue: deque[Packet] = deque()
        self._wake = threading.Event()
        self._base: Optional[int] = None             # the picture number of the service's frame 0; None: a new stream
        self._last_no = -1
        self._broken = True
        self._idr_at = -math.inf
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._ws: Any = None
        self._stop_net: Optional[asyncio.Event] = None
        self._sends: set = set()
        self._said: Optional[str] = None
        self._threads = [threading.Thread(target=t, name=f"{n}-{self.screen}", daemon=True)
                         for n, t in (("aq-net", self._net), ("aq-decode", self._decode))]

    def start(self) -> None:
        for t in self._threads:
            t.start()

    def stop(self) -> None:
        self.stopping = True
        self._wake.set()
        self._call(lambda: self._stop_net.set() if self._stop_net else None)

    def join(self, timeout: float) -> None:
        for t in self._threads:
            t.join(timeout)

    def set_params(self, **params) -> None:
        """What the viewer asks of the exhibit (sent now, and again on every new connection)."""
        if any(self.params.get(k) != v for k, v in params.items()):
            self.params = {**self.params, **params}
            self._send({"op": "params", **self.params})

    def set_hdr(self, on: bool) -> None:
        """HDR pictures from now on, or no longer: the service opens the view again."""
        if on != self.hdr:
            self.hdr = on
            self._send({"op": "hdr", "on": on})

    def set_gain(self, gain: float) -> None:
        """How bright an HDR picture is to be drawn (it is taken back for the SDR one)."""
        gain = round(min(1.0, max(0.05, gain)), 4)
        if self.hdr and gain != self.gain:
            self.gain = gain
            self._send({"op": "gain", "at": gain})

    def set_panel(self, make: Optional[Callable[[], tuple]]) -> int:
        """Text for the engine to write over the HDR pictures: ``make`` -> (x, y, a uint8 picture of 0-127 of ink and 128 more for a warning; hud.py),
        called on this thread's own; None: none any more. -> the serial that its pictures will bear (encode.hdr.panel_of)."""
        self._panel_no = n = (self._panel_no + 1) & 0x3FFF

        def go():
            msg = {"op": "panel"}
            if make is not None:
                try:
                    x, y, ink = make()
                    msg.update(x=x, y=y, w=ink.shape[1], h=ink.shape[0], serial=n, data=base64.b64encode(zlib.compress(ink.tobytes(), 1)).decode())
                except Exception:
                    log.exception("aquarium %s: the panel could not be drawn", self.screen)
            self.panel = msg if "data" in msg else None
            self._send(msg)
        self._call(go)
        return n

    def ask(self, at: Optional[float]) -> None:
        """This scene is wanted (since ``at``), or (None) nobody here uses it: the service may show another."""
        self.in_use = at is not None
        if at is not None:
            self.asked = at
        self._send({"op": "asked", "at": self._asked_at()})

    def _asked_at(self) -> float:
        return round(self.asked, 3) if self.in_use else 0.0

    def steady(self) -> bool:
        """The pictures are really going: a good second of them, one after another, up to now."""
        return time.monotonic() - self.arrived < STEADY_GAP_S and self.arrived - self.unbroken >= STEADY_S

    def left_s(self) -> Optional[float]:
        """How long the service thinks it will still be; None: it has not said."""
        return None if self.eta_s is None else max(0.0, self.eta_s - (time.monotonic() - self.eta_at))

    def status(self) -> dict:
        return {"engine": self.engine, "why": self.why, "eta_s": self.eta_s, "card": self.card, "fps": round(self.fps, 1),
                "decode_ms": round(self.decode_ms, 2), "lost": self.lost}

    # -- aq-net --------------------------------------------------------------------------------------------------------
    def _call(self, fn) -> None:
        loop = self._loop
        if loop is not None:
            try:
                loop.call_soon_threadsafe(fn)
            except RuntimeError:                     # the loop has just closed
                pass

    def _send(self, msg: dict) -> None:
        def go():
            if self._ws is not None and not self._ws.closed:
                t = asyncio.ensure_future(self._put(self._ws, msg))
                self._sends.add(t)
                t.add_done_callback(self._sends.discard)
        self._call(go)

    @staticmethod
    async def _put(ws, msg: dict) -> None:
        try:
            await ws.send_json(msg)
        except Exception:                            # the read side sees the same failure and reconnects
            pass

    def _ask_key(self) -> None:
        now = time.monotonic()
        if now - self._idr_at >= IDR_EVERY_S:
            self._idr_at = now
            self._send({"op": "idr"})

    def _net(self) -> None:
        try:
            asyncio.run(self._net_main())
        except Exception:
            log.exception("aquarium %s: the network thread failed", self.screen)
        finally:
            self._loop = None
            self.engine, self.why = "off", "stopped"

    async def _net_main(self) -> None:
        import aiohttp
        self._loop, self._stop_net = asyncio.get_running_loop(), asyncio.Event()
        async with aiohttp.ClientSession() as http:
            while not self.stopping:
                why = "the aquarium service closed the connection"
                try:
                    async with asyncio.timeout(CONNECT_S):
                        ws = await http.ws_connect(f"{self.url}&asked={self._asked_at()}", heartbeat=15.0,
                                                   max_msg_size=protocol.MAX_PAYLOAD + protocol.HEADER_BYTES)
                    self._ws, self._base, self._broken = ws, None, True
                    self._say("connected")
                    await self._put(ws, {"op": "asked", "at": self._asked_at()})      # (it may have changed on the way)
                    if self.params:
                        await self._put(ws, {"op": "params", **self.params})
                    if self.hdr:
                        await self._put(ws, {"op": "gain", "at": self.gain})
                        if self.panel:
                            await self._put(ws, self.panel)
                        await self._put(ws, {"op": "hdr", "on": True})
                    stop = asyncio.ensure_future(self._stop_net.wait())
                    read = asyncio.ensure_future(self._read(ws, aiohttp.WSMsgType))
                    try:
                        await asyncio.wait({stop, read}, return_when=asyncio.FIRST_COMPLETED)
                        if read.done():
                            read.result()
                    finally:
                        stop.cancel()
                        read.cancel()
                        await ws.close()
                except Exception as e:               # nobody there, or not our protocol: the same, try again
                    why = f"no aquarium service: {type(e).__name__}: {e}"[:200]
                self._ws = None
                self.engine, self.why, self.eta_s = "off", why, None
                self._say(why)
                if not self.stopping:
                    try:
                        await asyncio.wait_for(self._stop_net.wait(), RETRY_S)
                    except TimeoutError:
                        pass

    def _say(self, what: str) -> None:
        if what != self._said:
            log.info("aquarium %s: %s", self.screen, what)
        self._said = what

    async def _read(self, ws, kinds) -> None:
        async for msg in ws:
            if msg.type == kinds.BINARY:
                self.take(msg.data)
            elif msg.type == kinds.TEXT:
                self.hear(json.loads(msg.data))

    def hear(self, m: dict) -> None:
        """A state line."""
        state = str(m.get("state") or "off")
        if state == "live":
            hdr = (m.get("pixfmt"), m.get("matrix")) == ("p010", "bt2020-pq")
            fmt = Format(int(m["epoch"]), int(m["w"]), int(m["h"]), float(m.get("fps") or 60), hdr)
            if m.get("codec", "hevc") != "hevc" or not (hdr or m.get("pixfmt", "nv12") == "nv12") or fmt.w < 16 or fmt.h < 16:
                raise ValueError(f"cannot decode {m}")
            if fmt != self.fmt:
                self.fmt, self._base, self._broken = fmt, None, True
        self.engine, self.why, self.eta_s = state, str(m.get("why") or ""), m.get("eta_s")
        self.card = m.get("card") if state == "live" else None
        self.eta_at = time.monotonic()
        self._say(f"engine {state}" + (f" ({self.why})" if self.why else ""))

    def take(self, data: bytes) -> None:
        """One access unit, onto the decoder's queue."""
        h = protocol.unpack_header(data[:protocol.HEADER_BYTES])
        if h.type != protocol.VIDEO or h.size != len(data) - protocol.HEADER_BYTES:
            raise protocol.ProtocolError(f"a message of type {h.type}, {len(data)} bytes, said {h.size}")
        if self.fmt is None:
            return
        if self._base is None or self._base + h.seq <= self._last_no:  # a new stream: numbers go on from the last one's
            self._base = self._last_no + 1 - h.seq
        self._last_no = no = self._base + h.seq
        key = bool(h.flags & protocol.KEY)
        if len(self._queue) >= QUEUE_MAX:
            self.lost += len(self._queue)
            self._queue.clear()
            self._broken = True
        if h.flags & protocol.DISCONTINUITY:
            self._broken = True
        if self._broken and not key:
            self.lost += 1
            self._ask_key()
            return
        self._run += self._broken
        packet = Packet(no, key, self.fmt, data, self._run)
        self._queue.append(packet)
        if self.fmt.hdr:
            self.tap.append(packet)
            if hdr_words.panel_of(data[protocol.HEADER_BYTES:][:2048]) < 0:
                self.panel_from = None
            elif self.panel_from is None:
                self.panel_from = no
        elif self.tap:
            self.tap.clear()
        self._broken = False
        self._wake.set()

    # -- aq-decode -----------------------------------------------------------------------------------------------------
    def _decode(self) -> None:
        try:
            import cupy as cp
            with cp.cuda.Device(self.gpu):
                self._decode_main(cp)
        except Exception:
            log.exception("aquarium %s: the decode thread failed", self.screen)
        finally:
            self.stop()
            with _LOCK:
                if _FEEDS.get(self.key) is self:
                    del _FEEDS[self.key]
            with self.lock:
                self.slots = []
            log.info("aquarium %s on GPU %d: feed closed", self.screen, self.gpu)

    def _idle(self) -> bool:
        with _LOCK:
            if self.refs == 0 and self.idle_since is not None and time.monotonic() - self.idle_since > GRACE_S:
                self.stopping = True
        return self.stopping

    def _decode_main(self, cp) -> None:
        from stream_service.gpu import RENDER_PRIORITY, priority_stream
        stream = priority_stream(cp, RENDER_PRIORITY)     # a 0.1 ms copy a picture, and a late one shows
        dec: Optional[_Decoder] = None
        old: list[Slot] = []                         # the last size's frames, kept until the readers have moved on
        since, count = time.monotonic(), 0
        poster_at: Optional[float] = None
        kept = False
        while not self._idle():
            now = time.monotonic()
            if now - since >= 1.0:
                self.fps, since, count = count / (now - since), now, 0
            if not self._queue:
                self._wake.wait(0.2)
                self._wake.clear()
                continue
            try:
                p = self._queue.popleft()
            except IndexError:
                continue
            if dec is None and not p.key:
                self.lost += 1
                self._ask_key()
                continue
            try:
                if dec is None or dec.fmt != p.fmt:
                    if not self.slots or (self.slots[0].w, self.slots[0].h) != slot_size(p.fmt):
                        old, slots = self.slots, _new_slots(cp, p.fmt)
                        with self.lock:
                            self.slots = slots
                    dec = _Decoder(cp, self.gpu, stream, p.fmt)
                    poster_at = now + POSTER_FIRST_S if poster_at is None else poster_at
                    log.info("aquarium %s: decoding %dx%d at %g fps%s", self.screen, *p.fmt[1:4], ", HDR" if p.fmt.hdr else "")
                t = time.perf_counter()
                with self.lock:
                    slot = free_slot(self.slots)
                    if slot is not None:
                        slot.ready = False
                        waits, slot.waits = slot.waits, []
                if slot is not None:
                    for ev in waits:                 # the readers' last kernels on it
                        stream.wait_event(ev)
                if not dec.into(p, slot):            # every access unit is decoded, wanted or not
                    self.lost += 1
                    continue
                self.decode_ms += 0.05 * ((time.perf_counter() - t) * 1000 - self.decode_ms)
                if slot is None:
                    self.lost += 1
                    continue
                with self.lock:
                    slot.no, slot.ready = p.no, True
                    now_in = time.monotonic()
                    if now_in - self.arrived > STEADY_GAP_S:
                        self.unbroken = now_in
                    self.newest, self.arrived = p.no, now_in
                count += 1
                if old and not any(s.holders for s in old) and all(ev.done for s in old for ev in s.waits):
                    old = []
                if poster_at is not None and now >= poster_at:
                    poster_at = now + POSTER_EVERY_S
                    self._keep_poster(slot, slot.arr.get(stream=stream))
                    kept = True
            except Exception as e:                   # a damaged stream or a decoder error: start again at a key frame
                log.warning("aquarium %s: decoding: %s: %s", self.screen, type(e).__name__, str(e)[:300])
                dec = None
                self.lost += 1
                self._ask_key()
                self._wake.wait(0.05)
        last = max((s for s in self.slots if s.ready), key=lambda s: s.no, default=None)
        if kept and last is not None:                # the next showing opens where this one left off
            save_poster(poster_path(self.exhibit, self.screen), last.arr.get(stream=stream), last.w, last.h, last.pitch)

    def _keep_poster(self, slot: Slot, nv12: np.ndarray) -> None:
        path, shape = poster_path(self.exhibit, self.screen), (slot.w, slot.h, slot.pitch)

        def run() -> None:
            try:
                os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 19)     # (this thread only)
                save_poster(path, nv12, *shape)
            except Exception:
                log.exception("aquarium %s: saving the poster failed", self.screen)
        threading.Thread(target=run, name=f"aq-poster-{self.screen}", daemon=True).start()


def slot_size(fmt: Format) -> tuple[int, int]:
    """What the pictures are kept at: the stream's own size, but for an HDR one of more than HDR_LINES."""
    if not fmt.hdr or fmt.h <= HDR_LINES:
        return fmt.w, fmt.h
    return round(fmt.w * HDR_LINES / fmt.h / 2) * 2, HDR_LINES


def _new_slots(cp, fmt: Format) -> list[Slot]:
    w, h = slot_size(fmt)
    pitch = (w + 15) // 16 * 16
    return [Slot(n, cp.empty((h * 3 // 2, pitch), cp.uint8), w, h, pitch) for n in range(N_SLOTS)]


class _Decoder:
    """NVDEC on raw access units: one picture out for each one in (no B-frames, ENDOFPICTURE on every packet)."""

    def __init__(self, cp, gpu: int, stream: Any, fmt: Format) -> None:
        import PyNvVideoCodec as nvc
        from stream_service.gpu import raw_module
        self.cp, self.nvc, self.stream, self.fmt = cp, nvc, stream, fmt
        self.copy = raw_module(_SRC).get_function("aq_copy")
        self.to_sdr = aquarium_hdr.ToSdr(cp) if fmt.hdr else None
        self.done = cp.cuda.Event(block=False, disable_timing=True)
        self.dec = nvc.CreateDecoder(gpuid=gpu, codec=nvc.cudaVideoCodec.HEVC,
                                     cudacontext=int(cp.cuda.driver.ctxGetCurrent()), cudastream=int(stream.ptr),
                                     usedevicememory=True, maxwidth=fmt.w, maxheight=fmt.h,
                                     outputColorType=nvc.OutputColorType.NATIVE,
                                     latency=nvc.DisplayDecodeLatencyType.LOW)

    def into(self, packet: Packet, slot: Optional[Slot]) -> bool:
        """Decode one access unit, and copy its picture into ``slot`` if there is one. False: no picture came out."""
        cp = self.cp
        bits = np.frombuffer(packet.data, np.uint8, offset=protocol.HEADER_BYTES)   # (keeps the bytes over Decode)
        p = self.nvc.PacketData()
        p.bsl_data, p.bsl, p.pts = bits.ctypes.data, bits.size, packet.no
        p.decode_flag = int(self.nvc.VideoPacketFlag.ENDOFPICTURE.value)
        frames = self.dec.Decode(p)
        if not frames:
            return False
        if slot is None:
            return True
        self.done.record(cp.cuda.Stream.ptds)        # the planes are valid on the per-thread default stream
        self.stream.wait_event(self.done)
        if self.to_sdr is not None:
            self.to_sdr(frames[-1].cuda(), self.fmt.w, self.fmt.h, slot, hdr_words.gain_of(packet.data), self.stream)
            self.stream.synchronize()
            return True
        at = slot.arr.data.ptr
        for plane, rows, dst in zip(frames[-1].cuda(), (slot.h, slot.h // 2), (at, at + slot.h * slot.pitch)):
            a = plane.__cuda_array_interface__
            if a["shape"][0] < rows:
                raise ValueError(f"a plane of {a['shape'][0]} rows, not {rows}")
            src, pitch = a["data"][0], (a.get("strides") or [slot.w])[0]
            self.copy(((slot.w + 511) // 512, (rows + 7) // 8, 1), (32, 8, 1),
                      (cp.uint64(src), cp.int32(pitch), cp.uint64(dst), cp.int32(slot.pitch), cp.int32(slot.w),
                       cp.int32(rows)), stream=self.stream)
        self.stream.synchronize()                    # this thread only
        return True


class Reader:
    """One scene instance's hold on the feed's slots (render thread). ``events``: one CUDA event per slot, made on its
    device."""

    def __init__(self, feed: AquariumFeed, events: list) -> None:
        self.feed, self.events, self.id = feed, events, id(self)
        self.held: dict[int, Slot] = {}              # by id(slot)
        self.stream: Any = None

    def ready(self) -> dict[int, Slot]:
        """The pictures there are now, by number."""
        with self.feed.lock:
            return {s.no: s for s in self.feed.slots if s.ready}

    def hold(self, slot: Slot, no: int) -> bool:
        """Keep ``slot`` for this tick's kernels; False if it has been overwritten since ``ready``."""
        with self.feed.lock:
            if id(slot) not in self.held:
                if not slot.ready or slot.no != no:
                    return False
                slot.holders.add(self.id)
                self.held[id(slot)] = slot
        return True

    def commit(self, stream: Any, keep) -> None:
        """After the tick's kernels (on ``stream``): let go of every slot not in ``keep``."""
        self.stream = stream
        kept = {id(s) for s in keep if s is not None}
        for k in [k for k in self.held if k not in kept]:
            slot = self.held.pop(k)
            ev = self.events[slot.n]
            ev.record(stream)
            with self.feed.lock:
                slot.waits.append(ev)
                slot.holders.discard(self.id)

    def close(self) -> None:
        try:
            if self.held and self.stream is not None:
                self.commit(self.stream, ())
        finally:
            with self.feed.lock:
                for s in self.held.values():
                    s.holders.discard(self.id)
            self.held = {}
            release(self.feed)
