"""A log fire's sound, made by rule (owner, 21 Dec: Fireside's fire should be heard through the room's Sonos).

No recording: three layers, after Farnell's fire (Designing Sound, "Fire"): the **crackle** (wood cracking: bursts of
noise 0.3-30 ms long, each ringing at its own pitch, the big ones deeper and followed by a spray of small ones; they
come in flurries, not evenly), the **hiss** (gas escaping: noise above 1 kHz under a slow, peaky envelope) and the
**roar** (the flames' air: noise below 150 Hz that swells slowly and flutters a little). Mixed quiet and dark: it is a
fire in the room, not a sound effect.

It is made once, as a loop of LOOP_N frames (6 min 20 s) whose end joins its start exactly: every filter is applied
in the frequency domain over the whole loop, so the noise is periodic, and a crackle that runs past the end carries
on at the start. Kept as raw PCM under the render cache (smsound.files.cache_dir()/ambience/), ~67 MB, made again
only when VERSION changes.

``FireLoop`` is a smsound.live_mix Source, so room_service serves it as a WAV the Sonos plays
(``/audio/ambience/log-fire.wav``; room_service/audio_files.py): the loop over and over for PLAY_S (3 h 20 min: the
longest WAV whose size still fits a signed 32-bit count), faded in at its start and out at its end.
"""
from __future__ import annotations

import logging
import subprocess
import sys
import threading
from pathlib import Path
from typing import Callable, Optional

import numpy as np

log = logging.getLogger("smsound.fire")

VERSION = 1
RATE = 44100
LOOP_N = 1 << 24                 # frames in the loop (380.4 s); a power of two for the FFTs
PLAY_S = 12000.0                 # the WAV's length: 2.117e9 bytes, under 2^31
FADE_IN_S, FADE_OUT_S = 2.0, 6.0
SEED = 1871

# the mix (linear gains on unit-RMS layers; the crackle's is its loudest pop's peak)
ROAR, HISS, CRACKLE = 0.050, 0.011, 0.50
PEAK = 0.70                      # the limiter's ceiling (the loudest pop comes to about half of it)
WIDE = 0.45                      # how much of the roar and hiss is each side's own (the rest is common: one fire)


def _slow(rng: np.random.Generator, n: int, fc: float, rate: float = RATE) -> np.ndarray:
    """Smooth periodic noise, unit RMS: nothing above ``fc`` Hz. Made short and stretched (it has no detail to lose)."""
    step = 1
    while step < 4096 and rate / (step * 2) > 16.0 * fc:
        step *= 2
    m = n // step
    spec = np.zeros(m // 2 + 1, np.complex64)
    k = max(2, int(fc * m * step / rate))
    k = min(k, m // 2)
    shape = 1.0 / (1.0 + (np.arange(1, k + 1) / (0.5 * k)) ** 4)
    spec[1:k + 1] = (rng.standard_normal(k) + 1j * rng.standard_normal(k)) * shape
    x = np.fft.irfft(spec, m).astype(np.float32)
    x /= float(np.sqrt(np.mean(x * x))) + 1e-12
    if step == 1:
        return x
    xp = np.arange(m + 1, dtype=np.float64) * step
    return np.interp(np.arange(n, dtype=np.float64), xp, np.append(x, x[0])).astype(np.float32)


def _shaped(rng: np.random.Generator, n: int, gain: Callable[[np.ndarray], np.ndarray]) -> np.ndarray:
    """White noise through a filter given as its gain at each frequency, unit RMS, periodic over n."""
    spec = np.fft.rfft(rng.standard_normal(n, dtype=np.float32))
    f = np.fft.rfftfreq(n, 1.0 / RATE).astype(np.float32)
    spec *= gain(f).astype(np.float32)
    x = np.fft.irfft(spec, n).astype(np.float32)
    x /= float(np.sqrt(np.mean(x * x))) + 1e-12
    return x


def _roar_gain(f: np.ndarray) -> np.ndarray:
    hp = (f / 32.0) ** 2 / (1.0 + (f / 32.0) ** 2)
    return hp / np.sqrt(1.0 + (f / 70.0) ** 2) / (1.0 + (f / 260.0) ** 2)


def _hiss_gain(f: np.ndarray) -> np.ndarray:
    hp = (f / 1500.0) ** 2 / (1.0 + (f / 1500.0) ** 2)
    return hp / (1.0 + (f / 9000.0) ** 4)


def _burst(rng: np.random.Generator, tau_s: float, fc: float, width: float) -> np.ndarray:
    """One crack: noise that dies away over ``tau_s``, ringing about ``fc`` Hz (``width``: in octaves, roughly)."""
    n = max(32, int(7.0 * tau_s * RATE))
    m = 1 << int(np.ceil(np.log2(n)))
    spec = np.fft.rfft(rng.standard_normal(m))
    f = np.fft.rfftfreq(m, 1.0 / RATE)
    f[0] = 1e-3
    spec *= np.exp(-0.5 * (np.log2(f / fc) / width) ** 2)
    x = np.fft.irfft(spec, m)[:n]
    t = np.arange(n) / RATE
    x *= np.exp(-t / tau_s) * np.minimum(1.0, (np.arange(n) + 1) / 3.0)
    return (x / (np.max(np.abs(x)) + 1e-12)).astype(np.float32)


def _add(out: np.ndarray, at: int, x: np.ndarray, pan: float, amp: float) -> None:
    """Into the stereo loop at frame ``at``, wrapping at its end. ``pan`` 0 left .. 1 right (equal power)."""
    n, L = len(x), len(out)
    gl, gr = amp * np.cos(0.5 * np.pi * pan), amp * np.sin(0.5 * np.pi * pan)
    at %= L
    first = min(n, L - at)
    out[at:at + first, 0] += gl * x[:first]
    out[at:at + first, 1] += gr * x[:first]
    if first < n:
        out[:n - first, 0] += gl * x[first:]
        out[:n - first, 1] += gr * x[first:]


def _crackle(rng: np.random.Generator, n: int) -> np.ndarray:
    """The cracks: a dense bed of ticks that comes in flurries, and now and then a pop with its spray."""
    out = np.zeros((n, 2), np.float32)
    dur = n / RATE
    busy = np.exp(0.85 * _slow(rng, n, 0.12) + 0.45 * _slow(rng, n, 1.1))      # the flurries
    busy /= float(busy.mean())
    top = float(busy.max())

    def times(rate_hz: float) -> np.ndarray:
        cand = rng.integers(0, n, int(rate_hz * top * dur))
        return cand[rng.random(len(cand)) < busy[cand] / top]

    for at in times(9.0):                                # ticks: most of them barely there
        a = float(min(1.0, 0.035 * np.exp(1.0 * rng.standard_normal())))
        big = min(1.0, a / 0.3)
        tau = (0.0003 + 0.0022 * rng.random()) * (1.0 + 2.0 * big)
        fc = float(np.exp(rng.uniform(np.log(1800.0), np.log(9500.0)))) / (1.0 + 1.5 * big)
        _add(out, int(at), _burst(rng, tau, fc, rng.uniform(0.35, 0.9)), rng.uniform(0.25, 0.75), a * 0.55)
    for at in times(0.22):                               # pops: the wood itself, deeper and longer
        a = float(0.25 + 0.75 * rng.random() ** 2)   # mostly modest; a loud one is rare
        pan = rng.uniform(0.3, 0.7)
        _add(out, int(at), _burst(rng, rng.uniform(0.006, 0.022), rng.uniform(350.0, 1300.0), 1.1), pan, a)
        _add(out, int(at), _burst(rng, rng.uniform(0.0008, 0.003), rng.uniform(2500.0, 6000.0), 0.8), pan, 0.6 * a)
        for _ in range(int(rng.integers(2, 9))):         # ... and what it throws off
            dt = int(rng.exponential(0.06) * RATE) + int(0.004 * RATE)
            _add(out, int(at) + dt, _burst(rng, rng.uniform(0.0004, 0.002), rng.uniform(3000.0, 10000.0), 0.6),
                 float(np.clip(pan + rng.uniform(-0.2, 0.2), 0.0, 1.0)), a * rng.uniform(0.05, 0.3))
    return out


def make_loop(n: int = LOOP_N, seed: int = SEED) -> np.ndarray:
    """The loop as (n, 2) float32, peak PEAK. A few seconds and a few hundred MB while it is made."""
    rng = np.random.default_rng(seed)
    out = _crackle(rng, n) * CRACKLE
    swell = 0.62 + 0.26 * _slow(rng, n, 0.35)                                   # the roar breathes together ...
    np.clip(swell, 0.2, 1.6, out=swell)
    gush = _slow(rng, n, 0.7)
    gush = np.clip(0.35 + 0.5 * gush, 0.0, None) ** 3                           # the hiss comes and goes, peaky
    flutter = 1.0 + 0.22 * _slow(rng, n, 9.0)                                   # ... and flutters
    mid = np.sqrt(1.0 - WIDE * WIDE)
    roar, hiss = _shaped(rng, n, _roar_gain), _shaped(rng, n, _hiss_gain)       # what both sides share
    for ch in (0, 1):
        out[:, ch] += ROAR * (mid * roar + WIDE * _shaped(rng, n, _roar_gain)) * swell * flutter
        side = np.clip(0.35 + 0.5 * _slow(rng, n, 0.9), 0.0, None) ** 3
        out[:, ch] += HISS * (mid * hiss + WIDE * _shaped(rng, n, _hiss_gain)) * (0.45 + 1.6 * gush + 1.2 * side)
    out /= PEAK
    np.tanh(out, out=out)                                                       # stacked pops fold over, not clip
    out *= PEAK
    return out


def to_pcm(x: np.ndarray, seed: int = SEED) -> np.ndarray:
    """16-bit with dither (the fire is quiet: without it the hiss's tail would be stepped)."""
    rng = np.random.default_rng(seed + 1)
    d = rng.random(x.shape, dtype=np.float32) - rng.random(x.shape, dtype=np.float32)
    return np.clip(np.rint(x * 32767.0 + d), -32768, 32767).astype("<i2")


# ---- the file and the source

def loop_path() -> Path:
    from .files import cache_dir
    return cache_dir() / "ambience" / f"log-fire-v{VERSION}.s16"


_made = threading.Lock()


def loop_pcm(path: Optional[Path] = None) -> np.ndarray:
    """The loop's PCM as a (LOOP_N, 2) memmap, made first if it isn't there (blocking, ~6 s: call it off the event
    loop). Made in a process of its own (``python -m smsound.fire``): it takes ~1 GB while it works, which the caller
    (room_service) should not keep."""
    p = Path(path) if path is not None else loop_path()
    with _made:
        if not (p.is_file() and p.stat().st_size == LOOP_N * 4):
            subprocess.run([sys.executable, "-m", "smsound.fire", str(p)], check=True, timeout=180,
                           cwd=Path(__file__).resolve().parent.parent)
            log.info("fire: the loop made (%s, %.0f s)", p.name, LOOP_N / RATE)
    return np.memmap(p, dtype="<i2", mode="r").reshape(-1, 2)


def write_loop(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    to_pcm(make_loop()).tofile(tmp)
    tmp.replace(path)


class FireLoop:
    """The loop, round and round, as one long WAV (a smsound.live_mix Source)."""

    rate = RATE

    def __init__(self, pcm: np.ndarray, play_s: float = PLAY_S) -> None:
        self.pcm = pcm
        self.frames = int(play_s * RATE)

    def reader(self) -> Callable[[int, int], np.ndarray]:
        pcm, L, total = self.pcm, len(self.pcm), self.frames
        fin, fout = int(FADE_IN_S * RATE), int(FADE_OUT_S * RATE)

        def read(f0: int, n: int) -> np.ndarray:
            n = max(0, min(n, total - f0))
            out = np.empty((n, 2), "<i2")
            done = 0
            while done < n:
                at = (f0 + done) % L
                take = min(n - done, L - at)
                out[done:done + take] = pcm[at:at + take]
                done += take
            if n and (f0 < fin or f0 + n > total - fout):
                i = f0 + np.arange(n, dtype=np.float64)
                g = np.minimum(np.clip(i / fin, 0.0, 1.0), np.clip((total - 1 - i) / fout, 0.0, 1.0))
                out = (out * g[:, None]).astype("<i2")
            return out
        return read


_source: Optional[FireLoop] = None


def source() -> FireLoop:
    """The one fire source (blocking the first time: it may have to make the loop)."""
    global _source
    if _source is None:
        _source = FireLoop(loop_pcm())
    return _source


if __name__ == "__main__":
    write_loop(Path(sys.argv[1]) if len(sys.argv) > 1 else loop_path())
