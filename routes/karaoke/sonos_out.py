"""Karaoke on a Sonos room (docs/KARAOKE.md; owner, 26 Nov: "output to e.g. north-screen or living-room (video) and
living room sonos audio"). Rebuilt 28 Nov after a live test failed (the video started before the Sonos, then jumped
back; Pause and the Voice switch did nothing): the Sonos is driven directly and the song's clock waits for it.

When the karaoke sound is ``sonos:<zone>`` (settings.output):

* **The mix**: one file per (song, guide level, child mode): the backing track with the lead vocal at the guide level
  and child mode's mutes, from the song's start, with PAD_S of silence before it, as 16-bit FLAC (Sonos's documented
  FLAC, exact seeks) ``<key>.flac`` in the render cache show_service serves to the Sonos (smsound.files: through
  room_service's LAN door, Range/206). Made once on the mixer thread, never while someone waits for a button: the
  song on, then its other guide levels, then the next songs to come (MIX_AHEAD), so a play, a resume, a seek or the
  Voice switch is a Seek in a file that is already there.
* **The transport** (SonosTransport): UPnP AVTransport straight to the zone's player (:1400 SOAP, on one kept-alive
  connection: a new urllib request per call measured a median 959 ms while playing, the kept one 52 ms): SetAVTransportURI
  with DIDL metadata (only when the file changes), Seek REL_TIME to a whole second, Play, Pause; every command is
  checked by reading the transport state back and sent again (UPnP refuses a command while TRANSITIONING, error 701);
  a pause that won't take is a Stop. Volume stays room_service's (the karaoke mode sets it).
* **The clock** (Store.hold / anchor): when the player plays (a start, a resume, a seek, the Voice switch, unmute),
  its clock stands still at the whole second the Sonos is sent to (the lyrics and the video wait) until the Sonos
  plays it. While the room is still switching into the mode the Play waits too (at most MODE_WAIT_S): the song never
  starts behind a half-made switch. Then the clock is anchored to the Sonos: when it first reads PLAYING, and again
  from its RelTime's second edges (whole seconds, polled at FAST_HZ: each edge brackets when the file started; the
  brackets are intersected) whenever that moves the song by more than REANCHOR_S. The room hears RelTime
  ``heard_ms`` later (smsound.latency, the output's ``rel_heard_ms``; HEARD_MS_DEFAULT until measured: tools/karaoke/
  evals/sonos_e2e.py measures it with the room mic).
* **Following the Sonos**: paused or stopped from elsewhere (the Sonos app, its buttons), or playing something else,
  for FOREIGN_S: the karaoke player pauses (``by`` "sonos") and says why; it never fights the room.
* **Preloading**: a Sonos takes a new file in whole before it plays it (28 Nov: 2-3 s for 25 MB with the room quiet,
  6-22 s while a song's scenes stream to both TVs). So while the room is in karaoke with nothing on and the Sonos idle,
  the next song's mix is loaded and its silent pad played until the position moves, then paused: Play is then a seek
  in a file the Sonos already has (~1.3 s). Never while the Sonos plays anything; only in a karaoke mode.
* **Background music** (owner, 27-28 Nov; the TV page plays it when the sound is a screen's): in a karaoke mode with
  nothing on and no song to come, the song just sung, then the recent ones at random, as a quiet mix (BG_LEVEL, with
  its vocal, faded in), one after another; a song to come is preloaded instead. Never over something else the Sonos
  plays; paused or replaced from elsewhere, it is left alone until the next song.
* Paused, stopped, muted or another output: the Sonos is paused (checked). A Sonos that won't start in START_S: the
  clock runs on without it and the error says so.

Only where the deployment has Sonos (its ``sonos`` capability and room/sonos.json); elsewhere sonos outputs are refused
(Store.settings). Its log: logs/karaoke_sonos.log.
"""
from __future__ import annotations

import hashlib
import http.client
import json
import logging
import logging.handlers
import math
import random
import subprocess
import threading
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Callable, Optional
from xml.sax.saxutils import escape

import smconfig

from .store import Store, song_dir

log = logging.getLogger("karaoke.sonos")

POLL_S = 0.05                  # the driver's loop: a button is acted on within this
FAST_HZ = 10.0                 # transport reads while a play is being anchored (FAST_S after it starts)
SLOW_HZ = 2.0                  # ... and after
FAST_S = 8.0
PAD_S = 10.0                   # silence before every mix: any start (the lead-in, a change's gap) is a seek into it
SR = 48000
MIX_VERSION = 3
MIX_AHEAD = 2                  # songs to come whose mixes are made ahead
START_S = 30.0                 # our file not moving this long after the Play: the clock runs without it (a Sonos on
                               # Wi-Fi took 22 s to take a new file in while both TVs streamed, 28 Nov)
PLAY_RETRY_S = 2.5             # ... the Play is sent again this often meanwhile
MODE_WAIT_S = 30.0             # the Play waits at most this long for the room's switch into the mode
REANCHOR_S = 0.04              # the Sonos's edges move the song by more than this: anchored again
EDGES_KEPT = 8
EDGE_MAX_S = 0.35              # the file's start known to within this: anchored (and read slowly after FAST_S)
NEW_FILE_LEAD_S = 2.0          # a change while the song runs: a new file is heard about this long after its Play
SAME_FILE_LEAD_S = 1.0         # ... and a seek in the file it has (an unmute)
LOOSE_S = 1.0                  # ... and this long after the position first moved, anchored however loosely it's known
HEARD_MS_DEFAULT = 70.0        # RelTime -> heard in the room (a radio stream measured 66 ms on 26 Oct)
PRELOAD_S = 30.0               # a preload's Play is paused once the position moves, or after this
FOREIGN_S = 1.5                # the Sonos paused/stopped/elsewhere this long, by someone else: the player pauses
SETTLE_S = 2.0                 # a command's effect is read back within this
SONOS_PREFIX = "sonos:"
PLAYING = ("PLAYING", "TRANSITIONING")
UPNP_PORT = 1400
UPNP_TIMEOUT_S = 3.0
LOAD_TIMEOUT_S = 10.0          # the Sonos reads the file's head before it answers SetAVTransportURI
MIX_LIBRARY = 12               # ... and the songs a person is likely to play next (the recent ones)
BG_LEVEL = 0.18                # the background music's level in its mix (the TV page's BG_LEVEL), with the vocal
BG_FADE_IN_S = 4.0             # ... faded in over this, from the end of its pad
BG_END_S = 3.0                 # our background file this near its end and the Sonos not playing: it ended
AVT = ("/MediaRenderer/AVTransport/Control", "urn:schemas-upnp-org:service:AVTransport:1")
LOG_FILE = smconfig.REPO_ROOT / "logs" / "karaoke_sonos.log"
FFMPEG = ["ffmpeg", "-v", "error", "-y", "-threads", "2"]
# The render cache, the Sonos's address for a file in it, and the Sonos zones: the app's (smsound).
from smsound.files import audio_url, cache_dir, lan_host  # noqa: E402,F401


class SonosFault(Exception):
    def __init__(self, action: str, code: Optional[str], text: str = "") -> None:
        super().__init__(f"{action}: UPnP error {code or '?'} {text}".strip())
        self.action, self.code = action, code


def sonos_zones() -> dict[str, str]:
    """{zone: its room's name} of the deployment's Sonos zones (smsound.outputs.sonos_zones); {} without Sonos."""
    from smsound.outputs import sonos_zones as zones
    return {z: v["room"] for z, v in zones().items()}


def zone_ip(zone: str) -> Optional[str]:
    from smsound.outputs import sonos_zones as zones
    return (zones().get(zone) or {}).get("ip")


def hms(s: float) -> str:
    s = max(0, int(s))
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}"


def rel_s(text: Any) -> Optional[int]:
    parts = str(text or "").split(":")
    try:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(float(parts[2])) if len(parts) == 3 else None
    except ValueError:
        return None


def same_uri(a: Any, b: Any) -> bool:
    return bool(a) and bool(b) and str(a).split("?")[0].rstrip("/") == str(b).split("?")[0].rstrip("/")


class SonosTransport:
    """UPnP AVTransport on one Sonos player (module docstring, The transport)."""

    def __init__(self, ip: str, port: int = UPNP_PORT, clock: Callable[[], float] = time.monotonic) -> None:
        self.ip, self.port, self.clock = ip, int(port), clock
        self._conn: Optional[http.client.HTTPConnection] = None
        self._lock = threading.Lock()                    # one kept connection (a new one per call: ~1 s from WSL)

    def call(self, action: str, args: tuple = ()) -> dict:
        path, urn = AVT
        body = "".join(f"<{k}>{escape(str(v))}</{k}>" for k, v in (("InstanceID", 0),) + tuple(args))
        env = (f'<?xml version="1.0" encoding="utf-8"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"'
               f' s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body><u:{action} xmlns:u="{urn}">'
               f'{body}</u:{action}></s:Body></s:Envelope>')
        hdr = {"Content-Type": 'text/xml; charset="utf-8"', "SOAPACTION": f'"{urn}#{action}"'}
        timeout = LOAD_TIMEOUT_S if action == "SetAVTransportURI" else UPNP_TIMEOUT_S
        t0 = time.monotonic()
        with self._lock:
            for attempt in (0, 1):                       # a kept connection the Sonos dropped: once more, afresh
                try:
                    if self._conn is None:
                        self._conn = http.client.HTTPConnection(self.ip, self.port, timeout=timeout)
                    self._conn.timeout = timeout
                    if self._conn.sock is not None:
                        self._conn.sock.settimeout(timeout)
                    self._conn.request("POST", path, env.encode(), hdr)
                    r = self._conn.getresponse()
                    status, raw = r.status, r.read()
                    if r.will_close:
                        self._conn.close()
                    break
                except (http.client.HTTPException, OSError):
                    self._conn.close()
                    self._conn = None
                    if attempt or time.monotonic() - t0 > timeout:
                        raise
        if action not in ("GetTransportInfo", "GetPositionInfo"):
            log.info("upnp %s %.0f ms", action, (time.monotonic() - t0) * 1000)
        if status != 200:                                # a SOAP fault: 500 with <errorCode>
            code = None
            try:
                el = ET.fromstring(raw).find(".//{urn:schemas-upnp-org:control-1-0}errorCode")
                code = el.text if el is not None else None
            except ET.ParseError:
                pass
            raise SonosFault(action, code, f"(HTTP {status})")
        root = ET.fromstring(raw)
        resp = root.find(".//{%s}%sResponse" % (urn, action))
        return {} if resp is None else {c.tag.split("}")[-1]: (c.text or "") for c in resp}

    def read(self) -> tuple[str, str, Optional[int], float, float]:
        """(state, TrackURI, RelTime s, t before the position read, t after it); raises when unreadable."""
        state = self.call("GetTransportInfo").get("CurrentTransportState", "")
        t1 = self.clock()
        pi = self.call("GetPositionInfo")
        return state, pi.get("TrackURI", ""), rel_s(pi.get("RelTime")), t1, self.clock()

    def load(self, uri: str, title: str) -> None:
        didl = ('<DIDL-Lite xmlns:dc="http://purl.org/dc/elements/1.1/" '
                'xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/" '
                'xmlns:r="urn:schemas-rinconnetworks-com:metadata-1-0/" '
                'xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/">'
                f'<item id="R:0/0/0" parentID="R:0/0" restricted="true"><dc:title>{escape(title)}</dc:title>'
                '<upnp:class>object.item.audioItem.musicTrack</upnp:class>'
                f'<res protocolInfo="http-get:*:audio/flac:*">{escape(uri)}</res></item></DIDL-Lite>')
        self.call("SetAVTransportURI", (("CurrentURI", uri), ("CurrentURIMetaData", didl)))

    def seek(self, s: float) -> None:
        self.call("Seek", (("Unit", "REL_TIME"), ("Target", hms(s))))

    def play(self) -> None:
        self.call("Play", (("Speed", 1),))

    def pause(self) -> None:
        self.call("Pause")

    def stop(self) -> None:
        self.call("Stop")


def heard_ms(zone: str) -> float:
    """RelTime -> heard in the room for this zone (module docstring, The clock)."""
    try:
        from smsound import latency as L
        v = L.sound(SONOS_PREFIX + zone).get("rel_heard_ms")
        return float(v) if isinstance(v, (int, float)) else HEARD_MS_DEFAULT
    except Exception:  # noqa: BLE001
        return HEARD_MS_DEFAULT


# ---- the mixes

def mix_key(sid: str, guide: float, mutes: list, level: float = 1.0) -> str:
    key: list = ["karaoke-mix", MIX_VERSION, sid, round(guide, 3), mutes, PAD_S]
    if abs(level - 1.0) > 1e-3:                          # the background music's quiet mix (full-level keys unchanged)
        key += [round(level, 3), BG_FADE_IN_S]
    return hashlib.md5(json.dumps(key).encode()).hexdigest()


def song_mutes(song: dict, child: bool) -> list:
    if not child:
        return []
    from .profanity import mark
    sung = None
    try:
        raw = json.loads((song_dir(song["id"]) / "sung.json").read_text())
        sung = raw.get("words") if isinstance(raw, dict) else raw
    except (OSError, ValueError):
        pass
    return mark(song.get("lyrics") or {"lines": []}, sung if isinstance(sung, list) else None)["mutes"]


def mix_path(sid: str, guide: float, mutes: list, folder: Optional[Path] = None, level: float = 1.0) -> Path:
    return (folder or cache_dir()) / f"{mix_key(sid, guide, mutes, level)}.flac"


def make_mix(sid: str, guide: float, mutes: list, level: float = 1.0, folder: Optional[Path] = None,
             urgent: bool = True) -> Path:
    """The song's mix (module docstring, The mix) as <folder>/<key>.flac; made once. ``level`` < 1: the background
    music's quiet mix, faded in after its pad."""
    out = mix_path(sid, guide, mutes, folder, level)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.is_file() and out.stat().st_size > 0:
        out.touch()
        return out
    d = song_dir(sid)
    inst, voc = d / "instrumental.m4a", d / "vocals.m4a"
    tmp = out.with_suffix(".part.flac")
    pad = f"adelay={int(PAD_S * 1000)}:all=1"
    if abs(level - 1.0) > 1e-3:
        pad += f",volume={level:.3f},afade=t=in:st={PAD_S:.3f}:d={BG_FADE_IN_S:.3f}"
    args = ([] if urgent else ["nice", "-n", "10"]) + FFMPEG + ["-i", str(inst)]
    if voc.is_file() and guide > 0:
        args += ["-i", str(voc)]
        vf = f"volume={guide:.3f}"
        for a, b in mutes:                               # child mode: the lead vocal silent over each word
            vf += f",volume=0:enable='between(t,{max(0.0, a):.3f},{b:.3f})'"
        fc = f"[1:a]{vf}[v];[0:a][v]amix=inputs=2:normalize=0:duration=first,{pad}[m]"
    else:
        fc = f"[0:a]{pad}[m]"
    args += ["-filter_complex", fc, "-map", "[m]", "-ar", str(SR), "-ac", "2", "-sample_fmt", "s16",
             "-c:a", "flac", "-compression_level", "5", "-f", "flac", str(tmp)]
    subprocess.run(args, check=True, timeout=300, capture_output=True)
    add_seektable(tmp)
    tmp.replace(out)
    return out


SEEK_EVERY_S = 1.0
_CRC8 = []
for _i in range(256):
    _c = _i
    for _ in range(8):
        _c = ((_c << 1) ^ 0x07) & 0xFF if _c & 0x80 else (_c << 1) & 0xFF
    _CRC8.append(_c)


def _crc8(b: bytes) -> int:
    c = 0
    for x in b:
        c = _CRC8[c ^ x]
    return c


def _frame_header(b: bytes, i: int, blocksize: int) -> Optional[int]:
    """The frame number at ``i`` if a FLAC frame header (fixed block size, CRC-8 checked) starts there."""
    if b[i] != 0xFF or b[i + 1] != 0xF8:
        return None
    bs_code, sr_code = b[i + 2] >> 4, b[i + 2] & 0x0F
    j = i + 4
    first = b[j]
    n = 0
    while first & (0x80 >> n):
        n += 1
    if n == 1 or n > 7:
        return None
    num = first & (0x7F >> n) if n else first
    for k in range(1, max(1, n)):
        if b[j + k] & 0xC0 != 0x80:
            return None
        num = (num << 6) | (b[j + k] & 0x3F)
    j += max(1, n)
    j += 1 if bs_code == 6 else 2 if bs_code == 7 else 0
    j += 1 if sr_code == 12 else 2 if sr_code in (13, 14) else 0
    if j >= len(b) or _crc8(b[i:j]) != b[j]:
        return None
    return num


def add_seektable(path: Path) -> None:
    """A SEEKTABLE (a point every SEEK_EVERY_S) in place of the PADDING ffmpeg leaves, the frames where they were:
    the Sonos seeks with one Range request instead of searching the file with a dozen (Sonos's FLAC best practices)."""
    b = path.read_bytes()
    if b[:4] != b"fLaC":
        return
    i, blocks = 4, []
    while True:
        h = b[i]
        n = int.from_bytes(b[i + 1:i + 4], "big")
        blocks.append([h & 0x7F, i, n])
        i += 4 + n
        if h & 0x80:
            break
    first_frame = i
    si = b[blocks[0][1] + 4:blocks[0][1] + 4 + 34]
    blocksize = int.from_bytes(si[0:2], "big")
    sr = int.from_bytes(si[10:13], "big") >> 4
    pad = next((bl for bl in blocks if bl[0] == 1), None)
    if pad is None or blocksize != int.from_bytes(si[2:4], "big") or any(bl[0] == 3 for bl in blocks):
        return                                           # variable block size, no room, or already there
    step = max(1, int(SEEK_EVERY_S * sr / blocksize))
    points: list[tuple[int, int]] = []
    j, want = first_frame, 0
    while j < len(b) - 16 and len(points) * 18 + 4 <= pad[2] - 4:
        j = b.find(b"\xff\xf8", j)
        if j < 0:
            break
        num = _frame_header(b, j, blocksize)
        if num is not None and num >= want:
            points.append((num * blocksize, j - first_frame))
            want = num + step
            if len(points) >= 2:                         # on to near the next point's frame (bytes per frame so far)
                per = (j - first_frame) / max(1, num)
                j = max(j + 16, first_frame + int(per * (want - 2)))
                continue
        j += 2
    if not points:
        return
    table = b"".join(s.to_bytes(8, "big") + o.to_bytes(8, "big") + blocksize.to_bytes(2, "big") for s, o in points)
    room = pad[2] - len(table) - 4                       # the rest stays padding, so the frames don't move
    last = pad is blocks[-1]
    new = bytes([3]) + len(table).to_bytes(3, "big") + table + bytes([1 | (0x80 if last else 0)]) + \
        room.to_bytes(3, "big") + b"\0" * room
    with open(path, "r+b") as f:
        f.seek(pad[1])
        f.write(new)


class _Mixer:
    """The mixer thread: wanted mixes, the most urgent first (module docstring, The mix)."""

    def __init__(self, make: Callable[..., Path]) -> None:
        self.make = make
        self.cv = threading.Condition()
        self.want: list[tuple] = []                      # (sid, guide, mutes), urgent first
        self.ready: dict[str, Path] = {}
        self.failed: dict[str, str] = {}
        self.busy: Optional[str] = None
        self.first: Optional[str] = None


    def ask(self, items: list[tuple]) -> None:
        with self.cv:
            self.want = [it for it in items if mix_key(*it) not in self.ready]
            self.first = mix_key(*items[0]) if items else None
            self.cv.notify_all()

    def get(self, sid: str, guide: float, mutes: list, level: float = 1.0) -> Optional[Path]:
        k = mix_key(sid, guide, mutes, level)
        p = self.ready.get(k)
        if p is not None and p.is_file():
            return p
        p = mix_path(sid, guide, mutes, level=level)
        if p.is_file() and p.stat().st_size > 0:
            self.ready[k] = p
            return p
        return None

    def run(self) -> None:
        while True:
            with self.cv:
                while not self.want:
                    self.cv.wait()
            self.run_once()

    def run_once(self) -> None:
        """Make the first wanted mix (the tests call this; the thread loops on it)."""
        with self.cv:
            if not self.want:
                return
            item = self.want[0]
            urgent = mix_key(*item) == self.first           # the song on (or next): never niced
        k = mix_key(*item)
        if self.get(*item) is None and k not in self.failed:
            self.busy = k
            t = time.monotonic()
            try:
                p = self.make(*item, urgent=urgent)
                self.ready[k] = p
                log.info("mix %s (song %s, guide %.2f%s) made in %.1f s", k[:8], item[0], item[1],
                         ", child" if item[2] else "", time.monotonic() - t)
            except Exception as e:  # noqa: BLE001
                self.failed[k] = str(e)
                log.exception("mix %s for %s", k[:8], item[0])
            finally:
                self.busy = None
        with self.cv:
            if self.want and self.want[0] == item:
                self.want.pop(0)


class KaraokeSonos:
    """The driver (module docstring): ``start()`` its threads."""

    def __init__(self, store: Store, *, transport_factory: Optional[Callable[[str], Any]] = None,
                 mixer: Callable[..., Path] = make_mix, url_for: Callable[[str], str] = audio_url,
                 room_switching: Optional[Callable[[], bool]] = None,
                 in_karaoke: Optional[Callable[[], bool]] = None,
                 mono: Callable[[], float] = time.monotonic, wall: Callable[[], float] = time.time,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        self.store = store
        self._sleep = sleep
        self._factory = transport_factory or (lambda zone: SonosTransport(zone_ip(zone) or "", clock=mono))
        self._mixer = _Mixer(mixer)
        self._url_for, self._mono, self._wall = url_for, mono, wall
        self._switching = room_switching or self._room_switching
        self._tp: Any = None
        self._zone: Optional[str] = None
        self._placed: Optional[tuple] = None             # the play the Sonos is on: (zone, rev, sid, guide, child)
        self._seen: Optional[tuple] = None               # ... and the last one asked for (its "change" event)
        self._play: Optional[dict] = None                # its anchoring state
        self._ours: bool = False                         # the Sonos plays our file now (so a stop pauses it)
        self._uri: Optional[str] = None                  # the URI last loaded
        self._held_since: Optional[float] = None
        self.error: Optional[str] = None
        self.events: list[dict] = []                     # recent moves, for the e2e eval (GET /karaoke/sonos)
        self._sw: tuple[float, bool] = (-1e9, False)    # (when read, the room is switching)
        self._in_karaoke = in_karaoke or self._room_in_karaoke
        self._pre: Optional[dict] = None                 # the preload (module docstring, Preloading)
        self._pre_tried = -1e9
        self._bg: Optional[dict] = None                  # the background music on the Sonos (module docstring)
        self._bg_pick: Optional[str] = None              # ... the song it plays next (its mix made ahead)
        self._bg_child = False
        self._stop = threading.Event()

    # ---- threads
    def start(self) -> None:
        _log_to_file()
        threading.Thread(target=self._mixer.run, name="karaoke-mix", daemon=True).start()
        threading.Thread(target=self._run, name="karaoke-sonos", daemon=True).start()

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self.step()
            except Exception as e:  # noqa: BLE001 - never let the driver die: say why, next time
                log.exception("karaoke sonos")
                self.error = str(e)
                self._stop.wait(0.5)
            self._stop.wait(POLL_S)

    def _note(self, ev: str, **kw: Any) -> None:
        e = {"t": round(self._wall(), 3), "ev": ev, **kw}
        self.events = (self.events + [e])[-200:]
        log.info("%s %s", ev, " ".join(f"{k}={v}" for k, v in kw.items()))

    def _transport(self, zone: str) -> Any:
        if self._tp is None or self._zone != zone:
            if self._ours and self._tp is not None:      # another zone: the old one quiet first
                self._ours = False
                self._command(self._tp, "pause", lambda s: s not in PLAYING)
            self._tp, self._zone, self._uri = self._factory(zone), zone, None
        return self._tp

    def _switching_now(self) -> bool:
        now = self._mono()
        if now - self._sw[0] >= 0.5:
            was, self._sw = self._sw[1], (now, bool(self._switching()))
            if self._sw[1] and not was:
                self._note("waiting-for-mode-switch")
        return self._sw[1]

    @staticmethod
    def _room_switching() -> bool:
        try:
            with urllib.request.urlopen(smconfig.url("room") + "/api/v1/status", timeout=2.0) as r:
                return bool(((json.loads(r.read()) or {}).get("mode") or {}).get("transition"))
        except Exception:  # noqa: BLE001 - room_service not answering: don't hold the song for it
            return False

    # ---- the loop
    def step(self) -> None:
        st = self.store
        with st.lock:
            p = dict(st.s["player"])
            settings = dict(st.s["settings"])
            song = dict(st.s["songs"].get(p.get("song_id") or "") or {})
            coming = [dict(st.s["songs"].get(e["song_id"]) or {}) for e in st.to_come()[:MIX_AHEAD]]
        out = st.output()
        if not out.startswith(SONOS_PREFIX):
            self._silence()
            return
        if (st.calibration or {}).get("state") == "running":
            self._uri = None                             # the calibration puts its own file on: ours is loaded again
        zone = out[len(SONOS_PREFIX):]
        child = bool(settings.get("child_mode"))
        guide = float(settings.get("guide") or 0.0)
        if p.get("state") == "playing":
            self._bg, self._bg_pick = None, None        # a song: its file replaces the music's; the next starts with it
        self._ask_mixes(song, coming, guide, child)
        if p.get("state") != "playing" or not song or settings.get("muted"):
            self._silence()
            stopped = p.get("state") == "stopped" and not settings.get("muted")
            # Nothing ready to come (none chosen, or still being prepared): the background music (owner, 28 Nov:
            # "... until next a song is chosen"); a ready song to come: quiet, its file preloaded so its Play is quick.
            ready = any(s.get("status") == "ready" for s in coming)
            if stopped and not ready and self._background(zone, child):
                return
            self._bg_stop()
            if stopped and coming:
                self._preload(zone, coming[0], guide, child)
            return
        want = (zone, p.get("rev"), song.get("id"), round(guide, 3), child)
        if want != self._placed:
            if want != self._seen:                       # when a change reached the driver (the e2e splits its time)
                self._seen = want
                self._note("change", rev=want[1], guide=want[3])
            self._place(zone, p, song, guide, child, want)
        else:
            self._follow(p)

    def _ask_mixes(self, song: dict, coming: list[dict], guide: float, child: bool) -> None:
        items: list[tuple] = []
        if song.get("status") == "ready":
            items.append((song["id"], guide, song_mutes(song, child)))
            from .store import GUIDE_LEVELS
            items += [(song["id"], g, song_mutes(song, child)) for g in GUIDE_LEVELS if abs(g - guide) > 1e-3]
        if self._bg_pick:                                # the background music's next song, quiet
            s = self.store.s["songs"].get(self._bg_pick) or {}
            if s.get("status") == "ready":
                items.append((self._bg_pick, 0.0 if child else 1.0, song_mutes(dict(s), child), BG_LEVEL))
        items += [(s["id"], guide, song_mutes(s, child)) for s in coming if s.get("status") == "ready"]
        try:
            for sid in self.store.background()[:MIX_LIBRARY]:
                s = self.store.s["songs"].get(sid) or {}
                if s.get("status") == "ready" and all(i[0] != sid or i[1] != guide for i in items):
                    items.append((sid, guide, song_mutes(dict(s), child)))
        except Exception:  # noqa: BLE001 - only a head start
            pass
        if [mix_key(*i) for i in items] != [mix_key(*i) for i in self._mixer.want]:
            self._mixer.ask(items)

    def _preload(self, zone: str, song: dict, guide: float, child: bool) -> None:
        """The next song's file onto the Sonos while the room waits in karaoke (module docstring, Preloading)."""
        if song.get("status") != "ready":
            return
        mix = self._mixer.get(song["id"], guide, song_mutes(song, child))
        if mix is None:
            return
        uri = self._url_for(mix.stem)
        pre, now = self._pre, self._mono()
        if pre is not None and pre["uri"] == uri:
            if pre["phase"] != "playing" or now - pre["last"] < 0.2:
                return
            pre["last"] = now
            try:
                state, u, rel, _, _ = self._tp.read()
            except Exception:  # noqa: BLE001
                return
            if not same_uri(u, uri) or state not in PLAYING:
                pre["phase"] = "gone"                    # someone else's: theirs
            elif (rel or 0) >= 1 or now - pre["t"] > PRELOAD_S:
                self._command(self._tp, "pause", lambda st: st not in PLAYING)
                pre["phase"] = "done"
                self._note("preloaded", song=song["id"], ms=round((now - pre["t"]) * 1000), rel=rel)
            return
        if now - self._pre_tried < 5.0 or not self._in_karaoke():
            return
        self._pre_tried = now
        tp = self._transport(zone)
        try:
            state, u, _, _, _ = tp.read()
            if state in PLAYING:
                return                                   # music playing: never interrupted for a head start
            tp.load(uri, f"Karaoke: {song.get('title') or 'next'}")
            self._uri = uri
            tp.seek(0)
            tp.play()                                    # the pad: silence while the Sonos takes the file in
        except Exception as e:  # noqa: BLE001 - only a head start
            self._note("preload-failed", why=str(e)[:80])
            return
        self._pre = {"uri": uri, "t": now, "last": now, "phase": "playing"}
        self._note("preload", song=song["id"], uri=mix.stem[:8])

    def _background(self, zone: str, child: bool) -> bool:
        """The music while nothing plays (owner, 27-28 Nov; the TV page's KaraokeLayer plays it when the sound is a
        screen's): the song just sung, then the recent ones at random, quiet (BG_LEVEL, with its vocal), while the
        room is in a karaoke mode and no calibration runs. True while it is the Sonos's business (playing, starting,
        its mix being made, or paused/replaced from elsewhere: left alone until a song plays); False: not wanted."""
        cal = self.store.calibration or {}
        if not self._in_karaoke() or cal.get("state") == "running":
            return False
        try:
            lst = self.store.background()
        except Exception:  # noqa: BLE001
            return False
        if not lst:
            return False
        if child != self._bg_child:                      # child mode changed: the next song's mix is another
            self._bg_child, self._bg_pick = child, None
        bg, now = self._bg, self._mono()
        if bg is not None and bg["phase"] == "theirs":
            return True
        if bg is not None and bg["phase"] == "failed":
            if now - bg["t"] < 5.0:
                return True                              # tried again in a while
            bg = self._bg = None
        tp = self._transport(zone)
        if bg is not None and bg["phase"] == "playing":
            if now - bg["last"] < 1.0:
                return True
            bg["last"] = now
            try:
                state, u, rel, _, _ = tp.read()
            except Exception:  # noqa: BLE001
                return True
            if same_uri(u, bg["uri"]) and state in PLAYING:
                bg["moved"] = True
                return True
            ended = bg.get("moved") and same_uri(u, bg["uri"]) and (
                (rel is not None and rel >= bg["dur"] - BG_END_S) or now - bg["t"] >= bg["dur"] - PAD_S - BG_END_S)
            if not ended:
                if not bg.get("moved") and now - bg["t"] < START_S:
                    return True                          # still taking the file in
                bg["phase"] = "theirs"                   # paused, or something else put on, from elsewhere: theirs
                self._note("background-theirs", song=bg["sid"], state=state)
                return True
            self._note("background-end", song=bg["sid"])
        if self._bg_pick not in lst:
            last = bg["sid"] if bg else None
            pool = [x for x in lst[1:] if x != last]
            self._bg_pick = lst[0] if (last is None or not pool) else random.choice(pool)
        sid = self._bg_pick
        with self.store.lock:
            song = dict(self.store.s["songs"].get(sid) or {})
        g, mutes = (0.0 if child else 1.0), song_mutes(song, child)
        mix = self._mixer.get(sid, g, mutes, BG_LEVEL)
        if mix is None:
            if mix_key(sid, g, mutes, BG_LEVEL) in self._mixer.failed:
                self._bg_pick = None                     # another one next time
                lst = [x for x in lst if x != sid]
                return bool(lst)
            return True                                  # the mixer is on it (_ask_mixes)
        try:
            state, u, _, _, _ = tp.read()
            if state in PLAYING and not (bg and same_uri(u, bg["uri"])):
                if bg is None:
                    self._bg = {"sid": None, "uri": None, "t": now, "last": now, "dur": 0.0, "phase": "theirs"}
                    self._note("background-skipped", why="the Sonos is playing something else")
                return True                              # music of someone's on: never interrupted
            uri = self._url_for(mix.stem)
            tp.load(uri, "Karaoke: music")
            self._uri = uri
            tp.seek(max(0, int(PAD_S) - 1))
            tp.play()
        except Exception as e:  # noqa: BLE001
            self._note("background-failed", why=str(e)[:80])
            self._bg = {"sid": None, "uri": None, "t": now, "last": now, "dur": 0.0, "phase": "failed"}
            return True
        self._bg = {"sid": sid, "uri": uri, "t": now, "last": now, "phase": "playing", "moved": False,
                    "dur": float(song.get("audio_s") or 240.0) + PAD_S}
        pool = [x for x in lst[1:] if x != sid]
        self._bg_pick = random.choice(pool) if pool else lst[0]   # the next one's mix made meanwhile
        self._note("background", song=sid, next=self._bg_pick)
        return True

    def _bg_stop(self) -> None:
        """The background music not wanted: paused if the Sonos still plays it."""
        bg, self._bg = self._bg, None
        if bg is None or not bg.get("uri") or bg["phase"] != "playing" or self._tp is None:
            return
        try:
            state, u, _, _, _ = self._tp.read()
        except Exception:  # noqa: BLE001
            return
        if same_uri(u, bg["uri"]) and state in PLAYING:
            self._command(self._tp, "pause", lambda st: st not in PLAYING)
            self._note("background-stop", song=bg["sid"])

    @staticmethod
    def _room_in_karaoke() -> bool:
        from . import room_in_karaoke
        return room_in_karaoke()

    def _silence(self) -> None:
        """Nothing of ours should sound: pause the Sonos if it plays our file (checked)."""
        if self._ours and self._tp is not None:
            self._ours = False
            self._command(self._tp, "pause", lambda s: s not in PLAYING)
        self._placed, self._play, self._held_since = None, None, None

    def _command(self, tp: Any, what: str, ok: Callable[[str], bool], tries: int = 3) -> bool:
        """Send ``what`` and read the state back until ``ok``; sent again (701 while TRANSITIONING); a pause that
        never takes ends as a Stop."""
        t0 = self._mono()
        for i in range(tries):
            try:
                getattr(tp, what)()
            except SonosFault as e:
                self._note("fault", action=what, code=e.code, attempt=i + 1)
            except Exception as e:  # noqa: BLE001
                self._note("unreachable", action=what, why=str(e)[:80], attempt=i + 1)
            end = self._mono() + SETTLE_S / tries * (i + 1)
            while self._mono() < end:
                try:
                    if ok(tp.read()[0]):
                        self._note(what, ms=round((self._mono() - t0) * 1000), attempt=i + 1)
                        return True
                except Exception:  # noqa: BLE001
                    pass
                self._sleep(0.05)
        if what == "pause":
            try:
                tp.stop()
                self._note("pause-as-stop", ms=round((self._mono() - t0) * 1000))
                return True
            except Exception as e:  # noqa: BLE001
                self._note("pause-failed", why=str(e)[:80])
        self.error = f"The Sonos didn't {what}."
        return False

    def _place(self, zone: str, p: dict, song: dict, guide: float, child: bool, want: tuple) -> None:
        """Put the Sonos where the player is: the file there, a whole-second seek, Play; the clock held meanwhile."""
        st, rev = self.store, int(p.get("rev") or 0)
        mutes = song_mutes(song, child)
        mix = self._mixer.get(song["id"], guide, mutes)
        pos = st.position()
        # A change while the song runs on (the Voice, a mute, unmute: the player's clock isn't held) doesn't hold it:
        # the Sonos starts ahead, where the song will be when its sound comes back (29 Nov: holding put the song back
        # ~3.5 s at every Voice change), and its first ticks place the lyrics as on any start.
        running = not p.get("held") and self._held_since is None and p.get("state") == "playing"
        if running:
            lead = SAME_FILE_LEAD_S if mix is not None and same_uri(self._uri, self._url_for(mix.stem)) else NEW_FILE_LEAD_S
            f0 = math.ceil(pos + PAD_S + lead)
        else:
            f0 = max(0, math.floor(pos + PAD_S))        # the whole second in the file the Sonos starts at
        s0 = f0 - PAD_S                                  # ... which is this in the song
        if not running and self._held_since is None:     # (no pause first: a Seek or a new file replaces it)
            self._held_since = self._mono()
            st.hold(rev, s0)
            self._note("hold", rev=rev, song=song["id"], at=round(s0, 2))
        if mix is None:
            k = mix_key(song["id"], guide, mutes)
            if k in self._mixer.failed:
                self.error = f"The song's sound couldn't be made: {self._mixer.failed[k][:120]}"
                self._release(rev, "mix failed")
                self._placed = want
            return                                       # the mixer is on it: held, and asked again next loop
        if self._held_since is not None and self._mono() - self._held_since < MODE_WAIT_S and self._switching_now():
            return                                       # the room is still switching into the mode: held
        tp = self._transport(zone)
        uri = self._url_for(mix.stem)
        title = str(song.get("title") or "Karaoke")
        if child:
            from .profanity import mask_text
            title = mask_text(title)
        self.error = None
        t_put = self._mono()
        try:
            if not same_uri(self._uri, uri):
                tp.load(uri, f"Karaoke: {title}")
                self._uri = uri
            try:
                tp.seek(f0)
            except SonosFault as e:                      # some players won't seek before they play: play, then seek
                self._note("seek-first-refused", code=e.code)
                tp.play()
                self._sleep(0.2)
                tp.seek(f0)
            tp.play()
        except Exception as e:  # noqa: BLE001
            self._note("place-failed", why=str(e)[:120])
            self.error = f"The Sonos didn't take the song: {e}"
            if self._held_since is not None and self._mono() - self._held_since > START_S:
                self._release(rev, "the Sonos didn't take it")
                self._placed = want
            return
        self._ours, self._placed = True, want
        self._play = {"rev": rev, "f0": f0, "t_put": t_put, "t_play": t_put, "seen": None, "prev": None,
                      "cons": [], "edges": [], "moved": None, "width": None, "t0": None, "last_read": 0.0, "foreign": None,
                      "heard_s": heard_ms(zone) / 1000.0}
        self._note("play", rev=rev, song=song["id"], uri=uri.rsplit("/", 1)[-1][:8], file_s=f0,
                   held_ms=None if self._held_since is None else round((t_put - self._held_since) * 1000))

    def _release(self, rev: int, why: str) -> None:
        """The clock runs on without the Sonos (it never started)."""
        if self.store.s["player"].get("held"):           # (a running change's clock never stopped)
            self.store.anchor(rev, self.store.s["player"]["pos_s"], self._wall())
        self._held_since = None
        self._note("released", rev=rev, why=why)

    def _anchor_t0(self, pl: dict, t0: float, why: str) -> None:
        """The file's start was at monotonic ``t0``: the song is heard at (now - t0 - pad - heard)."""
        now_m, now_w = self._mono(), self._wall()
        pos = now_m - t0 - PAD_S - pl["heard_s"]
        if pl["t0"] is not None and abs(t0 - pl["t0"]) <= REANCHOR_S:
            return
        moved = None if pl["t0"] is None else round((pl["t0"] - t0) * 1000)
        pl["t0"] = t0
        self.store.anchor(pl["rev"], pos, now_w)
        self._held_since = None
        self._note("anchor", why=why, pos=round(pos, 3), moved_ms=moved,
                   since_play_ms=round((now_m - pl["t_play"]) * 1000))

    def _follow(self, p: dict) -> None:
        """The Sonos on our play: anchor it, and notice when it leaves it."""
        pl, tp = self._play, self._tp
        if pl is None or tp is None:
            return
        now = self._mono()
        tight = pl["width"] is not None and pl["width"] <= EDGE_MAX_S
        hz = FAST_HZ if (pl["seen"] is None or not tight or now - pl["seen"] < FAST_S) else SLOW_HZ
        if now - pl["last_read"] < 1.0 / hz:
            return
        pl["last_read"] = now
        try:
            state, uri, rel, t1, t2 = tp.read()
        except Exception:  # noqa: BLE001 - unreadable now: try next time
            return
        ours = same_uri(uri, self._uri)
        if pl["seen"] is None:
            if ours and state == "PLAYING":              # PLAYING comes up to 1.5 s before the sound moves (28 Nov):
                pl["seen"] = t2                          # the clock waits for the position's first tick
                pl["prev"] = (rel, t1, t2) if rel is not None else None
            else:
                pl["t_prev"] = t2
                if now - pl["t_play"] > START_S:
                    self.error = "The Sonos didn't start the song: the lyrics run without it."
                    self._release(pl["rev"], "not playing")
                    pl["seen"] = now
                elif now - pl.get("t_retry", pl["t_play"]) > PLAY_RETRY_S and state not in PLAYING:
                    pl["t_retry"] = now
                    if not ours:                         # another file on it (a calibration's, the Sonos app's):
                        self._note("not-our-file", state=state, uri=str(uri)[-40:])
                        self._uri, self._placed = None, None   # ... ours loaded again, from where the song is
                        return
                    try:
                        tp.play()
                        self._note("play-again", state=state)
                    except Exception as e:  # noqa: BLE001
                        self._note("play-again-failed", why=str(e)[:80])
            return
        if not ours or state not in PLAYING:             # someone else moved the Sonos
            if pl["foreign"] is None:
                pl["foreign"] = now
            elif now - pl["foreign"] >= FOREIGN_S:
                why = "playing something else" if not ours else ("paused" if state == "PAUSED_PLAYBACK" else "stopped")
                dur = (self.store.s["songs"].get(p.get("song_id") or "") or {}).get("audio_s") or 0
                if why == "stopped" and dur and self.store.position() >= dur - 3:
                    return                               # the end of the song: the player ends it
                self._note("sonos-left", why=why)
                self._ours = ours and state in PLAYING
                self.error = f"The Sonos was {why} from elsewhere: karaoke paused."
                self._placed = None
                self.store.control("pause", by="sonos")
            return
        pl["foreign"] = None
        if pl["t0"] is None and now - pl["t_play"] > START_S:
            self.error = "The Sonos plays but its position doesn't move: the lyrics run without it."
            self._release(pl["rev"], "no position")
            pl["t0"] = now
        if rel is None:
            return
        # Where the file started (t0, monotonic). Tight: a tick between two quick reads, bracketed within EDGE_MAX_S,
        # the brackets intersected; what rel_heard_ms is measured with. Each read is taken when its answer came (t2):
        # the request is the slow leg, queued behind the audio on the Sonos's Wi-Fi, and the answer comes straight
        # back (29 Nov: taken at the read's middle, the lyrics ran ~100 ms early whenever the Sonos took in a file).
        # Loose, until there is a tight one: every read once the position has moved (a read of RelTime r between t1
        # and t2 puts t0 in (t1 - r - 1, t2 - r]; a tick since the last read, in (prev t1 - r, t2 - r]), anchored
        # LOOSE_S after the move and tightened as they narrow. Reads are slow (0.6-2.7 s, the RelTime jumping 2-3 s)
        # while a Sonos on Wi-Fi takes in a new file (29 Nov): the tight way alone held the lyrics up to 30 s.
        prev = pl["prev"]
        pl["prev"] = (rel, t1, t2)
        if prev is None:
            return
        if rel < prev[0] or rel - prev[0] > (t2 - prev[1]) + 1.5:   # moved by a seek, not by playing: start again
            pl["cons"], pl["edges"], pl["moved"] = [], [], None
            return
        new = []
        if rel > prev[0]:
            if pl["moved"] is None:
                pl["moved"] = t2
            new.append((prev[1] - rel, t2 - rel))
            if rel == prev[0] + 1 and t2 - prev[2] <= EDGE_MAX_S:
                edges = (pl["edges"] + [(prev[2] - rel, t2 - rel)])[-EDGES_KEPT:]
                a, b = max(e[0] for e in edges), min(e[1] for e in edges)
                if a > b:                                # they disagree (a stall): start again from this one
                    edges = edges[-1:]
                    a, b = edges[0]
                pl["edges"], pl["width"] = edges, b - a
                self._anchor_t0(pl, (a + b) / 2, f"edges{len(edges)}:{round((b - a) * 1000)}ms")
                return
        if pl["moved"] is None or pl["edges"]:          # not moving yet, or placed the tight way already
            return
        new.append((t1 - rel - 1, t2 - rel))
        cons = (pl["cons"] + new)[-2 * EDGES_KEPT:]
        a, b = max(c[0] for c in cons), min(c[1] for c in cons)
        if a > b:                                       # they disagree (a stall): start again from this read
            cons = new
            a, b = max(c[0] for c in cons), min(c[1] for c in cons)
        pl["cons"] = cons
        if now - pl["moved"] >= LOOSE_S and (pl["width"] is None or b - a < pl["width"] - 0.05):
            pl["width"] = b - a
            self._anchor_t0(pl, (a + b) / 2, f"reads{len(cons)}:{round((b - a) * 1000)}ms")

    def premix(self, sid: str) -> None:
        """The song's mixes at every guide level, now (the e2e eval's test song: a queued song has them made
        ahead)."""
        from .store import GUIDE_LEVELS
        with self.store.lock:
            song = dict(self.store.s["songs"].get(sid) or {})
            child = bool(self.store.s["settings"].get("child_mode"))
        mutes = song_mutes(song, child)
        for g in GUIDE_LEVELS:
            if self._mixer.get(sid, g, mutes) is None:
                self._mixer.ready[mix_key(sid, g, mutes)] = self._mixer.make(sid, g, mutes, urgent=True)

    # ---- for the eval and the page
    def view(self) -> dict:
        return {"error": self.error, "placed": list(self._placed) if self._placed else None, "uri": self._uri,
                "ours": self._ours, "held": self._held_since is not None, "mixing": self._mixer.busy,
                "mixes_wanted": len(self._mixer.want), "events": self.events[-60:]}


def _log_to_file() -> None:
    if any(isinstance(h, logging.handlers.RotatingFileHandler) for h in log.handlers):
        return
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        h = logging.handlers.RotatingFileHandler(LOG_FILE, maxBytes=2_000_000, backupCount=2)
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        log.addHandler(h)
        log.setLevel(logging.INFO)
    except OSError:
        pass
