"""False painting: the old picture is a panel that slides up out of the way, and the new one was behind it all along."""
from __future__ import annotations

import numpy as np

from smsound import travel

from ...gpu import raw_module
from ..base import Transition

from .._cuda import HELPERS, launch_2d

# `a` is shown as it is (the art with its light mask in it) and `b` as it is (full brightness). What is drawn between them is the
# rail along the panel's bottom edge, the shade it throws on what is behind, and the crease where the picture meets it.  The
# rail is as bright as the room is: it takes its light from the art around it, which has the room's light in it already, and
# from below off whatever the panel uncovers.
_SRC = HELPERS + r"""
extern "C" __global__
void false_painting(const uchar4* __restrict__ a, const uchar4* __restrict__ b, uchar4* __restrict__ out,
                    const int W, const int H, const float rise, const float lip, const float cast, const float shade)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, y = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= W || y >= H) return;
    const float edge = H - rise;                              // where the picture ends and the rail begins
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
        const float above = edge - (y + 0.5f);                // the crease, coming with the rail so that it never jumps in
        if (lip > 0.f && above > 0.f && above < 0.7f * lip) {
            const float q = 1.f - above / (0.7f * lip);
            p = mix4(p, make_float4(0.f, 0.f, 0.f, p.w), 0.5f * q * q * smooth(0.f, lip, rise));
        }
        const float in = lip > 0.f ? fminf(1.f, fmaxf(0.f, y + 0.5f - edge + 0.5f)) : 0.f;
        if (in > 0.f) {
            const float s = clamp01((y + 0.5f - edge) / lip); // down the rail, 0..1
            float4 room = make_float4(0.f, 0.f, 0.f, 0.f), glow = room;
            const int low = min(H - 1, max(0, (int)(edge + lip)));
            for (int i = -4; i <= 4; ++i) {                   // the light on it, soft along its length
                const int xi = x + (int)(i * 0.03f * W);
                for (int k = 0; k < 3; ++k) {
                    const float4 q = ld(a, xi, H - 1 - (int)((0.02f + 0.06f * k) * H), W, H);
                    room.x += q.x / 27.f; room.y += q.y / 27.f; room.z += q.z / 27.f;
                }
                const float4 g = ld(b, xi, low + (int)(0.03f * H), W, H);
                glow.x += g.x / 9.f; glow.y += g.y / 9.f; glow.z += g.z / 9.f;
            }
            room.x += 8.f; room.y += 8.f; room.z += 8.f;       // under black art it is still there
            const float grey = 0.3f * room.x + 0.59f * room.y + 0.11f * room.z;
            // a rounded dark bronze bar: a line of light along its shoulder, a groove, and its underside turned to the window
            const float body = 0.95f - 0.55f * s;
            const float shoulder = 1.20f * expf(-(s - 0.13f) * (s - 0.13f) / 0.0035f);
            const float groove = 1.f - 0.45f * expf(-(s - 0.36f) * (s - 0.36f) / 0.0009f);
            const float grain = 0.95f + 0.10f * vnoise(x * 0.012f, (y - edge) * 0.8f, 7u);
            const float k = (body + shoulder) * groove * grain;
            const float up = 0.03f + 0.42f * smooth(0.55f, 1.f, s) * smooth(0.55f, 1.f, s);
            const float4 bar = make_float4(
                fminf(255.f, k * (0.5f * room.x + 0.5f * grey) * 1.06f + up * glow.x),
                fminf(255.f, k * (0.5f * room.y + 0.5f * grey) * 0.97f + up * glow.y),
                fminf(255.f, k * (0.5f * room.z + 0.5f * grey) * 0.85f + up * glow.z), 255.f);
            p = mix4(p, bar, in);
        }
        c = mix4(c, p, cover);
    }
    uchar4 o = pack(c);
    o.w = (unsigned char)(255.f * (1.f - cover) + 0.5f);      // how much of the pixel is `b` (scene_alpha)
    out[y * W + x] = o;
}
"""


class FalsePainting(Transition):
    name = "false_painting"
    label = "False painting"
    description = "The picture slides up like a painting on a hidden panel, and the new one is the window behind it."
    default_duration_s = 3.0
    covers = True
    scene_alpha = True
    sound = "motor"
    params = {
        "edge": {"type": "number", "minimum": 0.0, "maximum": 0.05, "default": 0.024,
                 "x-ui": {"label": "Bottom rail", "step": 0.001, "widget": "slider"}},
        "shadow": {"type": "number", "minimum": 0.0, "maximum": 1.0, "default": 0.6,
                   "x-ui": {"label": "Shadow behind", "step": 0.05, "widget": "slider"}},
    }

    def setup(self, ctx) -> None:
        super().setup(ctx)
        self._k = raw_module(_SRC).get_function("false_painting")

    def render(self, progress: float, a, b, out) -> None:
        # ``progress`` is the time, 0 shut and 1 open whichever way it goes (the preset's easing is linear): the panel's own
        # movement, soft at the sill, is smsound/travel.py's, which its motor follows too
        w, h = self.ctx.width, self.ctx.height
        lip, cast = self.params["edge"] * h, 0.09 * h
        launch_2d(self._k, w, h,
                  (a, b, out, np.int32(w), np.int32(h), np.float32(travel.at(progress) * (h + lip + cast)), np.float32(lip),
                   np.float32(cast), np.float32(self.params["shadow"])))
