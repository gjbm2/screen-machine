"""How far apart two recordings of the same sound are (docs/KARAOKE.md "Lights follow the song": the loopback's
calibration check, tools/karaoke/evals/loopback_check.py).

    lag(ref, heard, sr) -> (seconds, score)
    peak(sum of curve(ref_i, heard_i, sr)) -> (seconds, score)   # several windows with one delay, added up

``heard`` has the sound ``ref`` has, ``seconds`` later (+) or earlier (-): the peak of their generalised
cross-correlation (GCC-PHAT: each frequency counts the same, so a song's own beat, which repeats, gives one sharp
peak at the true delay instead of one a bar), over the band a room mic and a small speaker share. ``score``: that
peak over the spread of the correlation elsewhere in the search window; under SURE the two don't share a sound that
can be timed (too quiet in the room, or another sound altogether).
"""
from __future__ import annotations

from typing import Optional

import numpy as np

BAND_HZ = (150.0, 3500.0)        # where both a room mic and a TV's speakers have the music
SURE = 8.0                       # a peak this many spreads over the rest is the delay
GUARD_S = 0.005                  # the peak's own skirt, left out of the spread


def curve(ref: np.ndarray, heard: np.ndarray, sr: int, max_lag_s: float = 1.0) -> Optional[np.ndarray]:
    """The GCC-PHAT correlation of ``heard`` against ``ref`` at lags -max_lag_s .. +max_lag_s (one per sample), or
    None with too little to compare. Curves of windows with the same delay add up (``peak``): a delay too quiet to
    time in one window stands out of their sum."""
    n = min(len(ref), len(heard))
    lmax = int(round(max_lag_s * sr))
    if n < 4 * max(lmax, 1) or sr <= 0:
        return None
    x = np.asarray(ref[:n], np.float64)
    y = np.asarray(heard[:n], np.float64)
    x = x - x.mean()
    y = y - y.mean()
    if not x.any() or not y.any():
        return None
    nfft = 1 << int(np.ceil(np.log2(2 * n)))
    r = np.fft.rfft(y, nfft) * np.conj(np.fft.rfft(x, nfft))
    mag = np.abs(r)
    f = np.fft.rfftfreq(nfft, 1.0 / sr)
    keep = (f >= BAND_HZ[0]) & (f <= min(BAND_HZ[1], 0.45 * sr)) & (mag > 0.0)
    w = np.zeros_like(r)
    w[keep] = r[keep] / mag[keep]
    cc = np.fft.irfft(w, nfft)
    return np.concatenate([cc[-lmax:], cc[:lmax + 1]])            # lags -lmax .. +lmax


def peak(win: np.ndarray, sr: int) -> tuple[float, float]:
    """(the delay in s, the score) of a correlation curve from ``curve`` (or a sum of them)."""
    lmax = (len(win) - 1) // 2
    k = int(np.argmax(np.abs(win)))
    guard = max(1, int(round(GUARD_S * sr)))
    rest = np.concatenate([win[:max(0, k - guard)], win[k + guard + 1:]])
    spread = float(np.sqrt(np.mean(rest ** 2))) if len(rest) else 0.0
    score = float(abs(win[k]) / spread) if spread > 0.0 else 0.0
    return (k - lmax) / sr, score


def lag(ref: np.ndarray, heard: np.ndarray, sr: int, max_lag_s: float = 1.0) -> tuple[float, float]:
    """(how much later ``heard`` has ``ref``'s sound in s, the score). (0.0, 0.0) with too little to compare."""
    win = curve(ref, heard, sr, max_lag_s)
    return (0.0, 0.0) if win is None else peak(win, sr)
