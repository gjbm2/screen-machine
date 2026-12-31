"""An HDR stream's own words: PQ in BT.2020, said in the fMP4 beside the video (docs/AQUARIUM.md, "HDR"). The pictures are the
aquarium engine's, HEVC Main10 as it encoded them (aquarium/unreal, SMHdr.h), or the renderer's own (hdr_out.py, nvenc.py).
"""
from __future__ import annotations

import struct

from .bitstream import HevcAnnexB, StreamConfig
from .fmp4 import box

COLR = (9, 16, 9, False)            # BT.2020, PQ, BT.2020 non-constant luminance, limited range
P3_D65 = ((13250, 34500), (7500, 3000), (34000, 16000), (15635, 16450))      # green, blue, red, white in 1/50000
PEAK = 1000                         # nits: the most the engine draws
_GAIN = b"SMAquarium.gain1"         # the engine's note on a picture drawn darker than full (SMEncoder.cpp)
_PANEL = b"SMAquarium.panel"        # ... and on one with a panel of ours written over it: its serial


def light_boxes(peak: int = PEAK) -> bytes:
    """'mdcv' and 'clli': the screen it was made for, and the most light in it (the average is not known ahead: 0)."""
    xy = b"".join(struct.pack(">HH", *p) for p in P3_D65)
    return box(b"mdcv", xy, struct.pack(">II", peak * 10000, 1)) + box(b"clli", struct.pack(">HH", peak, 0))


def config(key_au: bytes, width: int, height: int) -> tuple[HevcAnnexB, StreamConfig]:
    """What turns the engine's access units into samples, and their decoder record, from one key frame (Annex B)."""
    mux = HevcAnnexB(width, height)
    return mux, mux.on_param_sets(key_au)


def gain_of(au: bytes) -> float:
    """How bright this picture was drawn: 1 is full. The note stands before the picture itself."""
    i = au.find(_GAIN, 0, 2048)
    if i < 0 or len(au) < i + 18:
        return 1.0
    return ((au[i + 16] & 0x7F) << 7 | au[i + 17] & 0x7F) / 16383.0


def panel_of(au: bytes) -> int:
    """The serial of the panel (hud.py) the engine wrote over this picture, or -1."""
    i = au.find(_PANEL, 0, 2048)
    return -1 if i < 0 or len(au) < i + 18 else (au[i + 16] & 0x7F) << 7 | au[i + 17] & 0x7F
