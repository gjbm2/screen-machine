"""The map a scene draws for an HDR screen: how much more light each pixel has than its SDR picture (stream_service/hdr_out.py puts it on).

A scene that knows its light past white writes one RGBA8 picture beside its own while ``ctx.hdr``: a byte a channel, ``hdr_more(hdr, sdr)``, both
linear with 1 at SDR white. After each render it sets ``self.hdr_more = (map, width, height, mirrored)``, at any size.
"""
from __future__ import annotations

PEAK_X = 1000.0 / 203.0     # the most a scene draws, 1 being SDR white

# The map's byte: log2 of HDR light over SDR light, -2 to 3, both with MAP_E added (so that black stays black); 102 is "the same".
MAP = r"""
#define MAP_E 0.002f
__device__ __forceinline__ unsigned char hdr_more(const float hdr, const float sdr) {
    return (unsigned char)fminf(fmaxf(102.5f + 51.f * log2f((hdr + MAP_E) / (sdr + MAP_E)), 0.f), 255.f);
}
"""
