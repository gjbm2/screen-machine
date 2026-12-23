"""A log fire's sound: real fires, recorded, mixed live to the fire on the screen (owner, 21 Dec: "the sound effects
are SHIT -- they sound nothing like a house fire"; "a synthesised sfx is fine ONLY IF it's actually GOOD"; "do some
research and ensure that it is ACTUALLY GOOD"; "if we use a looping sample (a) it needs to fit for the acoustics of
the room & fire type selected and (b) it needs to modulate (within appropriate parameters) for the scale of the fire
shown").

**Why recordings, not a synth.** Fire is one of the hardest sounds to synthesise: in listening tests of synthesised
environmental sound the crackle's artefacts are what listeners pick out (Moffat & Reiss, "Perceptual Evaluation of
Synthesized Sound Effects", ACM TAP 2018; "Sound texture synthesis using RI spectrograms", 2019: "the artefacts
caused by the re-synthesis of these crackings are easily perceived"). The rule-made fire this replaces measured 0.33
crackles a second with 56 % of its energy below 150 Hz: a rumble with the odd pop. Real hearth fires measure 4-15
crackles a second with their energy in 150 Hz-5 kHz (docs/PC22_LOG_FIRE.md, "The sound", has the measurements).

**The recordings** (LAYERS; BBC Sound Effects, chosen from eight of its fire recordings by measurement):
  * ``crackle``: 07059050 "Open fire burning", a domestic open grate. Level steady (10 s blocks within 1.5 dB), 15
    crackles a second, centroid 2.5 kHz, nothing but the fire. Kept as five stems that sum back to the recording:
    the rumble (< 250 Hz), the body (250 Hz-2 kHz) and the hiss (> 2 kHz), each with its pops lifted out, and the pops
    (over 250 Hz) in two stems, one in POP_KEEP of them and the rest (pop_masks; owner, 22 Dec: "FAR FAR FAR too much
    crackling").
  * ``roar``: 07046142 "Roaring wood fire - close perspective": the flames' roar (91 % of it below 1 kHz), from its
    settled middle, its boom under 150 Hz 10 dB down; kept as two stems split at 1.2 kHz: the gentle roar, and its own
    crackles (ROAR_HI_DB down). Always there, growing with the fire (owner, 22 Dec: "NOT ENOUGH gentle roaring").
Each is fetched once from the BBC, trimmed, its mains hum (50 Hz, ~7 dB in the open fire) notched, set to
LEVEL_DBFS, and kept as FLAC under the render cache (cache_dir()/ambience/) with its crackle-free cut points;
``python -m smsound.fire`` makes them (prepare()).

**Never a loop.** Each layer plays passages of 3-12 s from anywhere in its recording, one after another, joined by a
50 ms equal-power crossfade at a moment between crackles (no crackle from 10 ms before the join to its end), so
no pop is ever cut and no join can be heard. A passage never starts within REUSE_GAP_S of the last few passages'
source, and each sits at its own level within +-1 dB. The order is fixed by SEED for the whole PLAY_S.

**The fire on the screen** (a FireState, read every block of BLOCK frames and ramped across it, so nothing steps):
  * ``size`` (the scene's fire_size x its live power) and the fireplace's fuel make the fire's heat h (heat(); 1 = the
    brick hearth at its default size): the level (15 log10 h dB), the rumble under 250 Hz (25 log10 h dB more: a small
    fire's goes first), the crackles (10 log10 h dB) and the roar (ROAR_GAIN x h^0.8). The Victorian grate at its default
    size is h 0.55: -4 dB, its rumble -10 dB, its roar 0.6x the hearth's; the great hall's is 2.4.
  * ``sparks`` 0..1 (the scene's Sparks, default 0.4): the pops kept, -4..+4 dB, and how many of the rest are heard
    (DENSE_DB: -40, -30, -10 dB at 0, 0.4, 1). At the default the hearth pops ~1.5 times a second over 14 dB above
    its level (the recording: 7).
  * ``flare`` 0..1 (a log going on, the pile settling): +2.5 dB on the hiss, pops and roar, and more of the pops.
  * ``style`` (the scene's fireplace): the room the fire is in (STYLES). Each is a stereo reverb made for it (two
    decorrelated noise tails, low frequencies dying slower than high, with a few early reflections), and the
    fireplace's own colour (a chimney's boom, a grate's small fire). The small rooms add little: the drawing room the
    sound plays in is a small room already, so a parlour's reverb on top would only muddy it. The palace's drawing room
    and the great hall add their tails; the bonfire is outdoors, dry.
The reverb is a uniformly partitioned convolution (BLOCK frames a partition), so a 4 s hall costs ~1 ms a block.

The sound belongs to a fire scene on a screen: room_service's screen control makes one per session showing the fire
(room_service/scene_sound.py) and plays it as one long WAV (/audio/scene/<session>.wav; room_service/audio_files.py),
made as it is sent, a couple of seconds ahead of real time: nothing is rendered ahead and nothing is stored. Where it
is heard is the app's output choice (room_service/adapters/ambience.py; docs/SOUND.md).
"""
from __future__ import annotations

import io
import logging
import subprocess
import sys
import threading
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

import numpy as np

log = logging.getLogger("smsound.fire")

VERSION = 5
RATE = 44100
BBC_URL = "https://sound-effects-media.bbcrewind.co.uk/zip/{id}.wav.zip"
#: name -> the BBC recording, the seconds cut from its head and tail, its stems
LAYERS = {
    "crackle": {"id": "07059050", "trim_s": (3.0, 6.0), "split_hz": (250.0, 2000.0), "pops": True},   # "Open fire burning"
    "roar": {"id": "07046142", "trim_s": (50.0, 12.0), "split_hz": (1200.0,), "low_shelf": (150.0, -10.0)},  # "Roaring wood fire - close perspective"
}
HUM_HZ = (50.0, 150.0, 200.0)     # notched out
HUM_BW_HZ = 2.0                   # each notch's half width (a raised cosine, -40 dB at the centre)
LEVEL_DBFS = -30.0                # each recording's median 1 s RMS
PEAK = 0.95                       # ... and its loudest moment no higher than this

PLAY_S = 12000.0                  # the WAV's length (3 h 20 min: the longest whose size fits a signed 32-bit count)
FADE_IN_S, FADE_OUT_S = 2.0, 6.0
SEED = 1871
XFADE_S = 0.05                    # each join's crossfade
SEG_S = (3.0, 12.0)               # a passage's length
REUSE_GAP_S = 12.0                # a passage starts at least this far (in the recording) from ...
REUSE_LAST = 4                    # ... the last this many passages
GAIN_DB = 1.0                     # each passage's own level, within +- this
BLOCK = 2048                      # frames a block: the state's step and the reverb's partition

# the fire on the screen -> the mix
# The fire's heat, h: its fireplace's fuel (STYLES fuel) x the scene's fire_size x its live power, / 0.5 (so h = 1 is
# the brick hearth at its default size, burning as laid: what the recordings sound like). A small fire is not only
# quieter: its rumble goes first, it has no roar, and its crackles are smaller (owner, 21 Dec, of the Victorian grate:
# "sound vastly too large").
LEVEL_DB = 15.0                   # the whole fire: this x log10(h) dB, within LEVEL_RANGE_DB
LEVEL_RANGE_DB = (-18.0, 2.0)    # (big fires: their size is the roar, not loudness)
LOW_DB = 25.0                     # the rumble (the crackle's band under 250 Hz): this x log10(h) more, within LOW_RANGE_DB
LOW_RANGE_DB = (-24.0, 3.0)
RUMBLE_DB = -10.0                 # the rumble against the recording's (22 Dec: with the pops gone it was most of the fire)
# The roar: always there, gentle (its band under 1.2 kHz; its own crackles, over, ROAR_HI_DB down), growing with the
# heat (owner, 22 Dec: "NOT ENOUGH gentle roaring").
ROAR_GAIN = 0.4                   # the roar's level at heat 1, against the crackle's body
ROAR_EXP = 1.0                    # ... x h ** this: the roar is the fire's current size (owner, 23 Dec: "roar should be a
                                  # function of current fire size")
ROAR_EXP_SMALL = 0.25             # ... below heat 1 only this: a small fire keeps its gentle roar (it is already quieter
                                  # as a whole; owner, 23 Dec: "there's no audible roar at all for victorian?")
ROAR_MAX = 8.0                    # ... at most (it stopped at 2: a hearth at full size, the great hall as laid)
ROAR_HI_DB = -15.0
SPARKS_DB = (-4.0, 4.0)           # the crackle band at sparks 0 and 1 (0 dB at the scene's default 0.4)
SPARKS_DEFAULT = 0.4
CRACK_DB = -6.0                   # the hiss (the band over 2 kHz, its pops taken out) against the recording's (owner,
                                  # 21 Dec, listening on devtest: "bit too crackly for the fire depicted"; 22 Dec: "FAR FAR
                                  # FAR too much crackling")
# The pops. The open fire pops ~9 times a second at 20 dB over its own level; a settled house fire pops a few times a
# second over a soft hiss (owner, 22 Dec: "too much crackle for a house fire"). So each pop (over 250 Hz: its thump
# stays in the rumble) is lifted out of the recording into a stem of its own: one in POP_KEEP of them, at random, plays
# at POP_DB; the rest play DENSE_DB lower, set by the scene's Sparks (0, its default, 1) and lifted by a flare.
POP_OVER = 6.0                    # a pop: the band over 1 kHz above this x its local (301 ms) median energy ...
POP_HOLD_MS = (2, 15)             # ... and this long before and after
POP_KEEP = 0.1
POP_DB = -6.0
DENSE_DB = (-40.0, -30.0, -10.0)
FLARE_DENSE_DB = 8.0
CRACK_SIZE_DB = 10.0              # ... and this x log10(h): a smaller fire's crackles are smaller
FLARE_DB = 2.5
OUT_DB = 2.0                      # the whole fire: headroom for a full fire with Sparks up (its pops stand ~30 dB over
                                  # its average)
LIMIT = 0.7                       # above this the output is bent smoothly towards 1.0

#: The fireplaces (log_fire.FIREPLACES) and the rooms they are in. rt60_s: the room's reverberation time; wet: its tail
#: against the fire (linear); pre_ms: before the first reflection; bright: the high band's decay against the mid's
#: (stone and marble keep their highs longer); body_db / roar: the fireplace's own colour (a deep stone chimney booms,
#: a small grate holds a small fire). Unknown styles are "hearth".
#: fuel: the fire it holds against the brick hearth's, from log_fire's lays (21 Dec: each lay's bark area, the surface
#: that burns; the bonfire's lay is drawn 1.25x: hearth 0.572 m2, Victorian 0.312, palace 0.654, bonfire 0.705 x 1.56,
#: great hall 1.374). roar: the roar layer's share at full (the bonfire's: "should roar (a bit) more", owner, 21 Dec:
#: ~0.45 at its default size, from 0.27).
STYLES = {
    "hearth": {"fuel": 1.0, "rt60_s": 0.5, "wet": 0.10, "pre_ms": 6.0, "bright": 0.5, "body_db": 0.0, "roar": 1.0},
    "victorian": {"fuel": 0.55, "rt60_s": 0.45, "wet": 0.08, "pre_ms": 5.0, "bright": 0.5, "body_db": -2.0, "roar": 1.0},
    "palace": {"fuel": 1.14, "rt60_s": 1.4, "wet": 0.20, "pre_ms": 14.0, "bright": 0.65, "body_db": 0.0, "roar": 1.0},
    "great_hall": {"fuel": 2.4, "rt60_s": 2.8, "wet": 0.32, "pre_ms": 28.0, "bright": 0.7, "body_db": 2.0, "roar": 1.0},
    "bonfire": {"fuel": 1.92, "rt60_s": 0.0, "wet": 0.0, "pre_ms": 0.0, "bright": 0.5, "body_db": -1.0, "roar": 1.0},
}
DEFAULT_STYLE = "hearth"


@dataclass
class FireState:
    style: str = DEFAULT_STYLE
    size: float = 0.5
    sparks: float = SPARKS_DEFAULT
    flare: float = 0.0
    flames: Optional[float] = None    # the flames as they are now, x the brick hearth burning well as laid at its
                                      # default size (the scene's own measure): when given, it IS the heat


# ---- the recordings, made ready once

def layer_path(name: str) -> Path:
    from .files import cache_dir
    return cache_dir() / "ambience" / f"fire-{name}-{LAYERS[name]['id']}-v{VERSION}.flac"


def cuts_path_for(flac: Path) -> Path:
    return flac.with_suffix(".cuts.npy")


def _gain_curve(f: np.ndarray) -> np.ndarray:
    g = np.ones(len(f))
    for hz in HUM_HZ:
        d = np.abs(f - hz) / HUM_BW_HZ
        near = d < 1.0
        g[near] = np.minimum(g[near], 0.01 + 0.99 * (0.5 - 0.5 * np.cos(np.pi * d[near])))
    return g


def _hi_share(f: np.ndarray, split_hz: float) -> np.ndarray:
    """The high band's share of each frequency: 0 below 0.6 x split_hz, 1 above 1.4 x, a raised cosine between (the
    low band takes the rest, so the two sum to the original)."""
    t = np.clip((f - 0.6 * split_hz) / (0.8 * split_hz), 0.0, 1.0)
    return 0.5 - 0.5 * np.cos(np.pi * t)


def pop_masks(x: np.ndarray, seed: int = SEED) -> tuple[np.ndarray, np.ndarray]:
    """Each sample's share of the pops kept (one in POP_KEEP, at random) and of the rest: 0 between pops; in a pop,
    what is over POP_OVER x the local level (so what is left behind is the fire's own bed, with no hole in it)."""
    from numpy.lib.stride_tricks import sliding_window_view
    X = np.fft.rfft(x.astype(np.float64))
    X[np.fft.rfftfreq(len(x), 1.0 / RATE) < 1000.0] = 0
    hf = np.fft.irfft(X, len(x))
    b = RATE // 1000
    k = len(hf) // b
    e = (hf[: k * b].reshape(k, b) ** 2).mean(1) + 1e-20
    med = np.median(sliding_window_view(np.pad(e, 150, mode="edge"), 301), axis=1)[:k]
    g = np.clip(np.sqrt(POP_OVER * med / e), 0.0, 1.0)
    before, after = POP_HOLD_MS
    g = sliding_window_view(np.pad(g, (after, before), constant_values=1.0), after + before + 1).min(1)
    g = np.convolve(np.pad(g, 1, mode="edge"), np.ones(3) / 3, "valid")
    m = 1.0 - g
    m[m < 1e-3] = 0.0
    on = m > 0
    start = on & ~np.concatenate([[False], on[:-1]])
    keep = np.random.default_rng(seed).random(int(start.sum())) < POP_KEEP
    run = np.cumsum(start) - 1                                           # each sample's pop (where on)
    kept = on & keep[np.maximum(run, 0)] if keep.size else np.zeros(k, bool)
    t = (np.arange(k) + 0.5) * b
    n = np.arange(len(x))
    return (np.interp(n, t, m * kept).astype(np.float32), np.interp(n, t, m * (on & ~kept)).astype(np.float32))


def crackle_free(x: np.ndarray, before_s: float = 0.01, after_s: float = XFADE_S + 0.005, over: float = 8.0
                 ) -> np.ndarray:
    """Sample indices (5 ms apart) where a join may go: no crackle (a 1 ms burst above 2 kHz at ``over`` x its local
    median) from ``before_s`` before it to ``after_s`` after. (The open fire crackles 15 times a second: a stricter
    rule, 4x and 30 ms before, left 4 places in 171 s; this one leaves ~1,150.)"""
    X = np.fft.rfft(x.astype(np.float64))
    X[np.fft.rfftfreq(len(x), 1.0 / RATE) < 2000.0] = 0
    hf = np.fft.irfft(X, len(x))
    b = RATE // 1000
    k = len(hf) // b
    e = (hf[: k * b].reshape(k, b) ** 2).mean(1)
    from numpy.lib.stride_tricks import sliding_window_view
    med = np.median(sliding_window_view(np.pad(e, 50, mode="edge"), 101), axis=1)[:k]
    busy = e > over * med
    c = np.concatenate([[0], np.cumsum(busy)])
    lo, hi = int(before_s * 1000), int(np.ceil(after_s * 1000))
    ms = np.arange(lo, k - hi, 5)
    ok = (c[ms + hi] - c[ms - lo]) == 0
    return (ms[ok] * b).astype(np.int32)


def _fetch(url: str) -> bytes:
    return urllib.request.urlopen(url, timeout=120).read()


def prepare_layer(name: str, flac: Optional[Path] = None, fetch: Callable[[str], bytes] = _fetch) -> Path:
    """Fetch one recording, trim it, notch its hum, set its level, split it into its stems, and keep it (FLAC, a
    channel a stem) with its cut points."""
    spec = LAYERS[name]
    flac = Path(flac) if flac is not None else layer_path(name)
    with zipfile.ZipFile(io.BytesIO(fetch(BBC_URL.format(id=spec["id"])))) as z:
        wav = z.read(next(n for n in z.namelist() if n.lower().endswith(".wav")))
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", "pipe:0", "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"],
                         input=wav, capture_output=True, check=True, timeout=120).stdout
    x = np.frombuffer(pcm, np.float32)
    a, b = spec["trim_s"]
    x = x[int(a * RATE): len(x) - int(b * RATE)]
    X = np.fft.rfft(x.astype(np.float64))
    f = np.fft.rfftfreq(len(x), 1.0 / RATE)
    X *= _gain_curve(f)
    if spec.get("low_shelf"):                    # (hz, dB): this much off below hz (the close roar's boom)
        hz, db = spec["low_shelf"]
        X *= _db(db) + (1 - _db(db)) * _hi_share(f, hz)
    full = np.fft.irfft(X, len(x))
    s = len(full) // RATE
    k = 10 ** (LEVEL_DBFS / 20) / float(np.median(np.sqrt((full[: s * RATE].reshape(s, RATE) ** 2).mean(1))))
    k = min(k, PEAK / float(np.abs(full).max()))
    # stems split at each split_hz, low to high: complementary raised-cosine shares, so they sum to the recording
    his = [_hi_share(f, hz) for hz in spec["split_hz"]]
    shares = ([1 - his[0]] + [his[i] - his[i + 1] for i in range(len(his) - 1)] + [his[-1]]) if his else [np.ones(len(f))]
    stems = np.stack([np.fft.irfft(X * sh, len(x)) for sh in shares], 1) * k
    if spec.get("pops"):                         # the pops out of the body and the hiss, into two stems of their own
        ma, mb = pop_masks(full)
        over = stems[:, 1:].sum(1)
        stems[:, 1:] *= (1.0 - ma - mb)[:, None]
        stems = np.column_stack([stems, over * ma, over * mb])
    flac.parent.mkdir(parents=True, exist_ok=True)
    tmp = flac.with_suffix(".part.flac")
    s16 = np.clip(np.rint(stems * 32767.0), -32768, 32767).astype("<i2")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(RATE), "-ac", str(stems.shape[1]),
                    "-i", "pipe:0", "-c:a", "flac", str(tmp)], input=s16.tobytes(), check=True, timeout=120)
    np.save(cuts_path_for(flac), crackle_free((full * k).astype(np.float32)))
    tmp.replace(flac)
    log.info("fire: %s ready (%.0f s, %d stem(s))", flac.name, len(x) / RATE, stems.shape[1])
    return flac


def prepare(fetch: Callable[[str], bytes] = _fetch) -> None:
    for name in LAYERS:
        if not (layer_path(name).is_file() and cuts_path_for(layer_path(name)).is_file()):
            prepare_layer(name, fetch=fetch)


_made = threading.Lock()


def n_stems(spec: dict) -> int:
    return len(spec["split_hz"]) + 1 + (2 if spec.get("pops") else 0)


def load_layer(name: str) -> tuple[np.ndarray, np.ndarray]:
    """A layer's stems (float32, frames x stems) and its cut points, made first if they aren't there (blocking: the
    first time fetches the recordings from the BBC; call it off the event loop). Made in a process of its own
    (``python -m smsound.fire``), so its whole-file FFTs' memory never stays in room_service."""
    flac = layer_path(name)
    with _made:
        if not (flac.is_file() and cuts_path_for(flac).is_file()):
            subprocess.run([sys.executable, "-m", "smsound.fire"], check=True, timeout=600,
                           cwd=Path(__file__).resolve().parent.parent)
    ch = n_stems(LAYERS[name])
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", str(flac), "-f", "s16le", "-ac", str(ch), "-ar", str(RATE),
                          "-"], capture_output=True, check=True, timeout=60).stdout
    x = np.frombuffer(pcm, "<i2").reshape(-1, ch).astype(np.float32) / 32768.0
    return x, np.load(cuts_path_for(flac))


# ---- a layer, never looping

def plan(n_src: int, cuts: np.ndarray, total: int, seed: int = SEED) -> tuple[np.ndarray, np.ndarray, np.ndarray,
                                                                                np.ndarray]:
    """The passages for ``total`` frames: (out_start, src_start, length, gain) arrays. Each passage plays ``length``
    frames from ``src_start`` at ``out_start`` and XFADE_S more as it hands over to the next; both ends of every join
    are crackle-free cut points."""
    rng = np.random.default_rng(seed)
    x = int(XFADE_S * RATE)
    lo, hi = int(SEG_S[0] * RATE), int(SEG_S[1] * RATE)
    cuts = np.asarray(cuts, np.int64)
    starts = cuts[cuts + lo + x < n_src]
    if len(starts) == 0:
        raise ValueError("the recording is too short for a passage")
    gap = int(REUSE_GAP_S * RATE)
    O, S, L, G = [], [], [], []
    recent: list[int] = []
    out = 0
    while out < total:
        pool = starts
        if recent:
            far = np.ones(len(starts), bool)
            for r in recent:
                far &= np.abs(starts - r) >= gap
            if far.any():
                pool = starts[far]
        s = int(pool[rng.integers(len(pool))])
        want = s + int(rng.integers(lo, hi + 1))
        ends = cuts[(cuts >= s + lo) & (cuts + x < n_src)]
        e = int(ends[np.argmin(np.abs(ends - want))]) if len(ends) else min(s + lo, n_src - x - 1)
        O.append(out)
        S.append(s)
        L.append(e - s)
        G.append(10 ** (rng.uniform(-GAIN_DB, GAIN_DB) / 20))
        out += e - s
        recent = (recent + [s])[-REUSE_LAST:]
    return (np.array(O, np.int64), np.array(S, np.int64), np.array(L, np.int64), np.array(G, np.float32))


class Layer:
    """A recording's stems, played as passages (plan()) for ``total`` frames."""

    def __init__(self, x: np.ndarray, cuts: np.ndarray, total: int, seed: int) -> None:
        self.x = np.asarray(x, np.float32).reshape(len(x), -1)
        self.O, self.S, self.L, self.G = plan(len(self.x), cuts, total, seed)

    def read(self, f0: int, n: int) -> np.ndarray:
        """Frames [f0, f0 + n): (n, stems)."""
        O, S, L, G, src = self.O, self.S, self.L, self.G, self.x
        xf = int(XFADE_S * RATE)
        acc = np.zeros((n, src.shape[1]), np.float32)
        i = max(0, int(np.searchsorted(O, f0, side="right")) - 2)
        while i < len(O) and O[i] < f0 + n:
            a, b = max(f0, int(O[i])), min(f0 + n, int(O[i] + L[i]) + xf)
            if a < b:
                t = np.arange(a - O[i], b - O[i])
                g = np.full(len(t), G[i], np.float32)
                if i > 0:
                    head = t < xf
                    g[head] *= np.sin(0.5 * np.pi * (t[head] + 0.5) / xf)
                tail = t >= L[i]
                g[tail] *= np.cos(0.5 * np.pi * (t[tail] - L[i] + 0.5) / xf)
                acc[a - f0:b - f0] += src[S[i] + t] * g[:, None]
            i += 1
        return acc


# ---- the room

def room_ir(style: str, seed: int = SEED) -> Optional[np.ndarray]:
    """The room's impulse response for a fireplace style: (2, frames), each channel of unit energy; None when dry."""
    st = STYLES.get(style) or STYLES[DEFAULT_STYLE]
    rt = float(st["rt60_s"])
    if rt <= 0 or st["wet"] <= 0:
        return None
    rng = np.random.default_rng(seed + sum(map(ord, style)))
    n = int((1.2 * rt + st["pre_ms"] / 1000) * RATE)
    pre = int(st["pre_ms"] / 1000 * RATE)
    t = np.arange(n - pre) / RATE
    f = np.fft.rfftfreq(n - pre, 1.0 / RATE)
    lo_band = 1.0 / (1.0 + (f / 400.0) ** 2)
    hi_band = 1.0 / (1.0 + (3000.0 / np.maximum(f, 1.0)) ** 2)
    mid_band = np.clip(1.0 - lo_band - hi_band, 0.0, 1.0)
    out = np.zeros((2, n), np.float32)
    for ch in range(2):
        tail = np.zeros(n - pre)
        for band, k in ((lo_band, 1.15), (mid_band, 1.0), (hi_band, st["bright"])):
            noise = np.fft.irfft(np.fft.rfft(rng.standard_normal(n - pre)) * band, n - pre)
            tail += noise * np.exp(-6.91 * t / (rt * k))
        tail *= 1.0 - np.exp(-t / 0.004)                      # the tail builds over a few ms, never a click
        er = np.zeros(n - pre)
        for _ in range(6):                                    # early reflections: the walls, the floor, the ceiling
            at = int(rng.uniform(0.002, 0.012 + 0.02 * rt) * RATE)
            er[at] += rng.choice((-1.0, 1.0)) * rng.uniform(0.3, 0.7) * np.exp(-6.91 * at / RATE / rt)
        h = tail / (np.sqrt(np.sum(tail ** 2)) + 1e-12) + er * 0.5
        out[ch, pre:] = h / (np.sqrt(np.sum(h ** 2)) + 1e-12)
    return out


class Reverb:
    """A uniformly partitioned convolution of a mono input with a stereo IR, BLOCK frames at a time."""

    def __init__(self, ir: np.ndarray) -> None:
        B = BLOCK
        P = -(-ir.shape[1] // B)
        h = np.zeros((2, P * B), np.float32)
        h[:, : ir.shape[1]] = ir
        self.H = np.fft.rfft(np.pad(h.reshape(2, P, B), ((0, 0), (0, 0), (0, B))), axis=2).astype(np.complex64)
        self.fdl = np.zeros((P, B + 1), np.complex64)
        self.prev = np.zeros(B, np.float32)

    def run(self, x: np.ndarray) -> np.ndarray:
        B = BLOCK
        X = np.fft.rfft(np.concatenate([self.prev, x]))
        self.prev = x.astype(np.float32)
        self.fdl = np.roll(self.fdl, 1, axis=0)
        self.fdl[0] = X
        Y = np.einsum("pf,cpf->cf", self.fdl, self.H)
        return np.fft.irfft(Y, 2 * B, axis=1)[:, B:].astype(np.float32)


# ---- the fire

def _db(v: float) -> float:
    return float(10 ** (v / 20))


def heat(s: FireState) -> float:
    """The fire's heat against the brick hearth's at its default size, burning as laid (h = 1)."""
    if s.flames is not None:              # the fire as it actually is now (owner, 23 Dec: "not with fire size setting,
        return max(0.02, float(s.flames))  # but with the actual current size of the current fire")
    st = STYLES.get(s.style) or STYLES[DEFAULT_STYLE]
    return max(0.02, float(st["fuel"]) * max(0.0, float(s.size)) / 0.5)


def mix_gains(s: FireState) -> dict:
    """What the fire on the screen asks of the mix: linear gains for the crackle's rumble (< 250 Hz), body and crackle
    band (> 2 kHz), the roar, the room's tail, and the whole."""
    st = STYLES.get(s.style) or STYLES[DEFAULT_STYLE]
    lh = float(np.log10(heat(s)))
    sparks = min(1.0, max(0.0, float(s.sparks)))
    flare = min(1.0, max(0.0, float(s.flare)))
    lo, hi = SPARKS_DB
    sp_db = (sparks - SPARKS_DEFAULT) / SPARKS_DEFAULT * -lo if sparks < SPARKS_DEFAULT else \
        (sparks - SPARKS_DEFAULT) / (1 - SPARKS_DEFAULT) * hi
    h = heat(s)
    roar = ROAR_GAIN * st["roar"] * min(ROAR_MAX, h ** (ROAR_EXP if h >= 1.0 else ROAR_EXP_SMALL))
    clip = lambda v, rng: min(rng[1], max(rng[0], v))                  # noqa: E731
    return {"low": _db(st["body_db"] + RUMBLE_DB + clip(LOW_DB * lh, LOW_RANGE_DB)), "body": _db(st["body_db"]),
            "crack": _db(CRACK_DB + CRACK_SIZE_DB * lh + FLARE_DB * flare),
            "pop": _db(POP_DB + CRACK_SIZE_DB * lh + sp_db + FLARE_DB * flare),
            "pop2": _db(POP_DB + CRACK_SIZE_DB * lh + float(np.interp(sparks, (0.0, SPARKS_DEFAULT, 1.0), DENSE_DB))
                        + FLARE_DENSE_DB * flare),
            "roar": roar * _db(st["body_db"] + FLARE_DB * flare),
            "roar_hi": roar * _db(st["body_db"] + ROAR_HI_DB + FLARE_DB * flare), "wet": float(st["wet"]),
            "all": _db(OUT_DB + clip(LEVEL_DB * lh, LEVEL_RANGE_DB))}


class FireBed:
    """The fire for PLAY_S, as one long stereo WAV (a smsound.live_mix Source), mixed to a FireState as it plays."""

    rate = RATE

    def __init__(self, layers: dict[str, tuple[np.ndarray, np.ndarray]], play_s: float = PLAY_S,
                 seed: int = SEED) -> None:
        self.frames = int(play_s * RATE)
        self.layers = {k: Layer(x, c, self.frames + BLOCK, seed + i * 7919) for i, (k, (x, c)) in
                       enumerate(layers.items())}
        self._irs: dict[str, Optional[np.ndarray]] = {}

    def ir(self, style: str) -> Optional[np.ndarray]:
        if style not in self._irs:
            self._irs[style] = room_ir(style)
        return self._irs[style]

    def reader(self, state: Callable[[], FireState] = FireState) -> Callable[[int, int], np.ndarray]:
        """``read(f0, n)`` -> (n, 2) int16. Reads are expected in order (as a stream is sent); a read anywhere else
        starts the room's tail afresh there. ``state()`` is asked once a block (it must not block)."""
        total = self.frames
        fin, fout = int(FADE_IN_S * RATE), int(FADE_OUT_S * RATE)
        crackle, roar = self.layers.get("crackle"), self.layers.get("roar")
        st = {"pos": None, "buf": np.zeros((0, 2), np.float32), "g": None, "style": None, "verb": None}

        def block(p: int) -> np.ndarray:
            s = state()
            style = s.style if s.style in STYLES else DEFAULT_STYLE
            if style != st["style"]:
                ir = self.ir(style)
                st["verb"], st["style"] = (Reverb(ir) if ir is not None else None), style
            g1 = mix_gains(s)
            g0 = st["g"] or g1
            st["g"] = g1
            ramp = (np.arange(BLOCK, dtype=np.float32) + 1) / BLOCK

            def lerp(k: str) -> np.ndarray:
                return g0[k] + (g1[k] - g0[k]) * ramp
            dry = np.zeros(BLOCK, np.float32)
            if crackle is not None:
                c = crackle.read(p, BLOCK)
                dry += c[:, 0] * lerp("low") + c[:, 1] * lerp("body") + c[:, 2] * lerp("crack")
                if c.shape[1] > 4:
                    dry += c[:, 3] * lerp("pop") + c[:, 4] * lerp("pop2")
            if roar is not None:
                r = roar.read(p, BLOCK)
                dry += r[:, 0] * lerp("roar")
                if r.shape[1] > 1:
                    dry += r[:, 1] * lerp("roar_hi")
            out = np.repeat(dry[:, None], 2, axis=1)
            if st["verb"] is not None:
                out += st["verb"].run(dry).T * lerp("wet")[:, None]
            return out * lerp("all")[:, None]

        def read(f0: int, n: int) -> np.ndarray:
            n = max(0, min(n, total - f0))
            if st["pos"] != f0:                              # a seek: start afresh here
                st["pos"], st["buf"], st["verb"], st["style"] = f0, np.zeros((0, 2), np.float32), None, None
                st["next"] = f0
            while len(st["buf"]) < n:
                st["buf"] = np.concatenate([st["buf"], block(st["next"])])
                st["next"] += BLOCK
            y, st["buf"] = st["buf"][:n], st["buf"][n:]
            st["pos"] = f0 + n
            if n and (f0 < fin or f0 + n > total - fout):
                k = f0 + np.arange(n, dtype=np.float64)
                y = y * np.minimum(np.clip(k / fin, 0.0, 1.0), np.clip((total - 1 - k) / fout, 0.0, 1.0)
                                   ).astype(np.float32)[:, None]
            a = np.abs(y)
            over = a > LIMIT
            if over.any():
                y = np.where(over, np.sign(y) * (LIMIT + (1 - LIMIT) * np.tanh((a - LIMIT) / (1 - LIMIT))), y)
            return np.clip(np.rint(y * 32767.0), -32768, 32767).astype("<i2")
        return read


_source: Optional[FireBed] = None
_source_lock = threading.Lock()


def source() -> FireBed:
    """The one fire (blocking the first time: it may have to fetch and prepare the recordings)."""
    global _source
    with _source_lock:
        if _source is None:
            _source = FireBed({k: load_layer(k) for k in LAYERS})
    return _source


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    prepare()
