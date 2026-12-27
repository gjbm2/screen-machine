"""False painting: the old picture is a panel that slides up out of the way, and the new one was behind it all along."""
from __future__ import annotations

import numpy as np

from ...gpu import raw_module
from ..base import Transition

from .._cuda import HELPERS, launch_2d

# `a` is shown exactly as it is (the art with its light mask in it) and `b` exactly as it is (full brightness): the only things
# drawn are the panel's bottom edge, lit by what is behind it, and the shade it throws on that.
_SRC = HELPERS + r"""
extern "C" __global__
void false_painting(const uchar4* __restrict__ a, const uchar4* __restrict__ b, uchar4* __restrict__ out,
                    const int W, const int H, const float rise, const float lip, const float cast, const float shade)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, y = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= W || y >= H) return;
    const float edge = H - rise;                              // where the picture ends and the panel's edge begins
    const float4 behind = ld(b, x, y, W, H);
    const float under = y + 0.5f - (edge + lip);              // rows below the whole panel
    float4 c = behind;
    if (under > 0.f && cast > 0.f)
        c = mix4(behind, make_float4(0.f, 0.f, 0.f, behind.w), shade * (1.f - smooth(0.f, cast, under)));
    const float cover = fminf(1.f, fmaxf(0.f, 0.5f - under)); // the panel's lowest row, part covered
    if (cover > 0.f) {
        const float at = y + rise;                            // the picture's own row, between two of them as it moves
        const int r = (int)floorf(at);
        float4 p = mix4(ld(a, x, r, W, H), ld(a, x, r + 1, W, H), at - r);
        const float in = fminf(1.f, fmaxf(0.f, y + 0.5f - edge + 0.5f));
        if (in > 0.f) {                                       // the edge: dark wood, catching the light from below
            const float4 lit = ld(b, x, min(H - 1, (int)(edge + lip) + 2), W, H);
            const float k = 0.04f + 0.22f * smooth(0.f, lip, y + 0.5f - edge);
            p = mix4(p, make_float4(lit.x * k, lit.y * k, lit.z * k, p.w), in);
        }
        c = mix4(c, p, cover);
    }
    out[y * W + x] = pack(c);
}
"""


class FalsePainting(Transition):
    name = "false_painting"
    label = "False painting"
    description = "The picture slides up like a painting on a hidden panel, and the new one is the window behind it."
    default_duration_s = 3.0
    covers = True
    sound = "motor"
    params = {
        "edge": {"type": "number", "minimum": 0.0, "maximum": 0.05, "default": 0.012,
                 "x-ui": {"label": "Panel edge", "step": 0.001, "widget": "slider"}},
        "shadow": {"type": "number", "minimum": 0.0, "maximum": 1.0, "default": 0.6,
                   "x-ui": {"label": "Shadow behind", "step": 0.05, "widget": "slider"}},
    }

    def setup(self, ctx) -> None:
        super().setup(ctx)
        self._k = raw_module(_SRC).get_function("false_painting")

    def render(self, progress: float, a, b, out) -> None:
        w, h = self.ctx.width, self.ctx.height
        lip, cast = self.params["edge"] * h, 0.09 * h
        launch_2d(self._k, w, h,
                  (a, b, out, np.int32(w), np.int32(h), np.float32(progress * (h + lip + cast)), np.float32(lip),
                   np.float32(cast), np.float32(self.params["shadow"])))
