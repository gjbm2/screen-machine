"""A screen clip's eased play, rendered on the GPU: the batch job for routes/clip_ease.py (owner, 23 Nov: "if we _are_
doing it locally it should be local GPU enabled"; on the CPU a 4K frame took ~0.2 s to lay onto the still and as long
again to encode, 1-5 minutes a clip).

The app keeps the ease itself (the curve, the pace, the rests): it sends each output frame's place in the source,
``frames`` = [[x, wgt], ...] (x a fractional source frame, wgt how far that frame has faded into frame 0). Here each
frame is the blend of the two source frames around x, laid onto the full-size still the clip was made from (the same
picture as routes/clip_ease._OnTheStill: the still plus the clip's change since its first frame, upscaled, and where
the clip really moves the upscaled clip itself) or, without a still, the frame at its own size. It is converted to NV12
(BT.601 limited range, as ffmpeg's rgb24 -> yuv420p gives the CPU's clips) and encoded by the GPU's NVENC without
leaving it; ffmpeg only puts the HEVC stream in the MP4, and marks it BT.601 (COLOUR, below).

A frame may name a third number, [x, wgt, y]: it fades into source frame y instead of frame 0 (a loop's join: its last
frames fade into its first ones, routes/clip_ease.py loop_frames; y only ever goes up).

args: {src, still (or null), dst, fps, frames, k, gains}: gains (or null), a transition's levelling: how far each source
frame is turned down or up (_level_curve) so the clip's light runs straight from its first frame's to its last's
(routes/clip_ease.py level_gains, where they are measured). k, the clip's size over the size the mask and the motion were
tuned on (clip_ease.mask_scale: 2 for a clip upscaled to 2688x1536), so both mean what they did. Writes dst (via a temp file beside it, so a job cut short
leaves no partial file) and dst + ".json" {"motion": mean |frame - frame 0| over the clip, on 8x8 blocks}.
"""
from __future__ import annotations

import json
import os
import subprocess

import numpy as np

POOL_BYTES = 1_536 * 2**20     # the job's CuPy pool (one 4K job: ~0.3 GB)
# NVENC HEVC at 25 Mbit/s (owner, 30 Nov): the H.264 clips ran ~65 Mbit/s, and two TVs changing at once asked the
# kiosk's ~135 Mbit/s link for more than it has, so they stalled mid-clip; the live stream (HEVC, 40 Mbit/s each)
# plays smoothly over the same link. Measured on a 30 Nov transition: 46.3 dB luma against the H.264 file (worst
# frame 42.4), SSIM 0.995, 40% of the size. (Was H.264 at 40 Mbit/s with qmax 19, as x264 crf 17.)
CODEC = "hevc"
# The stream says which colours it is in (owner, 8 Dec: "the colour grading changes subtly but noticeably whenever
# each transition begins"): a browser takes an unmarked HD or 4K video for BT.709, so these BT.601 clips showed reds
# towards orange and greens duller than the still under them (measured in Chromium on a chart: up to 20/255 out
# unmarked, 2/255 marked). BT.601 matrix, BT.709 primaries and transfer, limited range. Also in routes/clip_ease.py;
# tools/retag_clips.py marks the clips made before this.
COLOUR = "colour_primaries=1:transfer_characteristics=1:matrix_coefficients=6:video_full_range_flag=0"
ENC = {"preset": "P5", "tuning_info": "high_quality", "rc": "vbr", "bitrate": "25000000", "maxbitrate": "50000000",
       "vbvbufsize": "50000000", "aq": "8"}
LOW, HIGH = 3.0, 12.0          # as clip_ease._OnTheStill: change (0-255, smoothed) below which the still shows, above
                               # which the clip does

_SRC = r"""
__device__ __forceinline__ float tap(const float* p, int w, int h, int c, float fx, float fy, bool q) {
    int x0 = (int)floorf(fx), y0 = (int)floorf(fy);
    float ax = fx - x0, ay = fy - y0;
    if (x0 < 0) { x0 = 0; ax = 0.f; } if (y0 < 0) { y0 = 0; ay = 0.f; }
    if (x0 >= w - 1) { x0 = w - 1; ax = 0.f; } if (y0 >= h - 1) { y0 = h - 1; ay = 0.f; }
    int x1 = min(x0 + 1, w - 1), y1 = min(y0 + 1, h - 1);
    float a = p[(y0 * w + x0) * c], b = p[(y0 * w + x1) * c], d = p[(y1 * w + x0) * c], e = p[(y1 * w + x1) * c];
    if (q) { a = rintf(a); b = rintf(b); d = rintf(d); e = rintf(e); }
    return (a + (b - a) * ax) * (1.f - ay) + (d + (e - d) * ax) * ay;
}
// One thread per 2x2 block: each pixel as _OnTheStill makes it (bilinear upscales, as OpenCV's INTER_LINEAR), then
// BT.601 limited-range Y and the block's averaged chroma.
extern "C" __global__ void compose_nv12(const float* frame, const float* diff, const float* mask,
                                        const unsigned char* still, const float* base, unsigned char* nv12,
                                        int W, int H, int w, int h, int mw, int mh, int on_still) {
    int bx = blockIdx.x * blockDim.x + threadIdx.x, by = blockIdx.y * blockDim.y + threadIdx.y;
    if (bx >= W / 2 || by >= H / 2) return;
    float sx = (float)w / W, sy = (float)h / H, cb = 0.f, cr = 0.f;
    for (int k = 0; k < 4; k++) {
        int X = bx * 2 + (k & 1), Y = by * 2 + (k >> 1);
        float rgb[3];
        if (on_still) {
            float fx = (X + .5f) * sx - .5f, fy = (Y + .5f) * sy - .5f;
            float m = tap(mask, mw, mh, 1, (X + .5f) * mw / W - .5f, (Y + .5f) * mh / H - .5f, false);
            for (int c = 0; c < 3; c++) {
                size_t i = ((size_t)Y * W + X) * 3 + c;
                float up = rintf(tap(diff + c, w, h, 3, fx, fy, true));
                rgb[c] = fminf(fmaxf(still[i] + up + rintf(m * base[i]), 0.f), 255.f);
            }
        } else {
            for (int c = 0; c < 3; c++)
                rgb[c] = floorf(fminf(fmaxf(frame[((size_t)Y * W + X) * 3 + c] + .5f, 0.f), 255.f));
        }
        float y = 16.f + 0.256788f * rgb[0] + 0.504129f * rgb[1] + 0.097906f * rgb[2];
        nv12[(size_t)Y * W + X] = (unsigned char)fminf(fmaxf(y + .5f, 0.f), 255.f);
        cb += -0.148223f * rgb[0] - 0.290993f * rgb[1] + 0.439216f * rgb[2];
        cr += 0.439216f * rgb[0] - 0.367788f * rgb[1] - 0.071427f * rgb[2];
    }
    size_t uv = (size_t)W * H + (size_t)by * W + bx * 2;
    nv12[uv] = (unsigned char)fminf(fmaxf(128.f + cb / 4.f + .5f, 0.f), 255.f);
    nv12[uv + 1] = (unsigned char)fminf(fmaxf(128.f + cr / 4.f + .5f, 0.f), 255.f);
}
"""


def _probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                          "stream=width,height,nb_read_packets", "-of", "csv=p=0", path],
                         capture_output=True, text=True, check=True).stdout.strip().split(",")
    return int(out[0]), int(out[1]), int(out[2])


def _blocks(f, k=1):
    """(8k)x(8k) block means (as clip_ease._blocks): the picture as the eye takes it in, without the grain."""
    b = 8 * k
    h, w = f.shape[0] // b * b, f.shape[1] // b * b
    return f[:h, :w].reshape(h // b, b, w // b, b, 3).mean(axis=(1, 3), dtype=np.float32)


def _level_curve(c):
    """What each 0-255 value becomes for a frame turned by c (as routes/clip_ease.py level_curve: the same curve).
    Down (c < 1): c times it. Up: c times it in the dark, bending over to keep white at white."""
    x = np.arange(256, dtype=np.float64) / 255.0
    y = x * c if c <= 1 else 1.0 - (1.0 - x) ** c
    return (y * 255.0).astype(np.float32)


def _still(path, first):
    """The still at most 3840 wide, even-sized (uint8), and the clip's first frame upscaled to it (bicubic, float)."""
    from PIL import Image
    im = Image.open(path).convert("RGB")
    if im.width > 3840:
        im = im.resize((3840, round(im.height * 3840 / im.width)), Image.LANCZOS)
    W, H = im.width // 2 * 2, im.height // 2 * 2
    s = np.asarray(im)[:H, :W]
    up = np.asarray(Image.fromarray(first).resize((W, H), Image.BICUBIC), np.float32)
    return s, up - s


def run(args: dict, progress) -> None:
    import cupy as cp
    import PyNvVideoCodec as nvc
    from cupyx.scipy import ndimage
    from stream_service.batch_run import pace
    from stream_service.encode.nvenc import Surface

    cp.get_default_memory_pool().set_limit(size=POOL_BYTES)
    src, dst, fps, frames, k_ = args["src"], args["dst"], float(args["fps"]), args["frames"], int(args.get("k") or 1)
    gains = args.get("gains") or None
    # tone (or null): a still's clip's tone match, (256, 3) (routes/clip_ease.py tone_map), applied before the gains
    tone = np.asarray(args["tone"], np.float32) if args.get("tone") else None
    w, h, n = _probe(src)
    mw, mh = w // k_, h // k_           # the mask's size: the scale it was tuned on
    def decoder():
        return subprocess.Popen(["ffmpeg", "-v", "error", "-threads", "4", "-i", src, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                stdout=subprocess.PIPE)

    dec, head = decoder(), None         # head: a second read of the clip, for the frames a loop fades into
    cache, read, motion, ref = {}, -1, 0.0, None

    def frame(i):  # positions never go back: keep the frames in use (and frame 0)
        nonlocal read, motion, ref
        i = min(i, n - 1)
        while read < i:
            buf = dec.stdout.read(w * h * 3)
            if len(buf) < w * h * 3:            # fewer frames than the container said: hold the last one
                return cache[read]
            read += 1
            f = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            cache[read] = f
            small = _blocks(f, k_)
            if read:
                motion = max(motion, float(np.abs(small - ref).mean()))
            else:
                ref = small
            for k in [k for k in cache if 0 < k < read - 1]:
                del cache[k]
        return cache[i]

    head_at, head_f = -1, None

    def head_frame(y):
        nonlocal head, head_at, head_f
        head = head or decoder()
        while head_at < y:
            buf = head.stdout.read(w * h * 3)
            if len(buf) < w * h * 3:
                break
            head_at, head_f = head_at + 1, np.frombuffer(buf, np.uint8).reshape(h, w, 3)
        return cp.asarray(head_f).astype(cp.float32)

    on_gpu = {}

    def gpu(i):  # each source frame goes up once, as bytes, and is made float on the GPU
        i = min(i, n - 1)
        if i not in on_gpu:
            c = float(gains[min(i, len(gains) - 1)]) if gains else 1.0
            f8 = cp.asarray(frame(i))
            if tone is not None:
                t = np.interp(tone, np.arange(256), _level_curve(c)).astype(np.float32)
                on_gpu[i] = cp.asarray(t)[f8, cp.arange(3)]
            else:
                on_gpu[i] = f8.astype(cp.float32) if c == 1 else cp.asarray(_level_curve(c))[f8]
            for k in [k for k in on_gpu if k < i - 1]:
                del on_gpu[k]
        return on_gpu[i]

    tmp_es, tmp = dst + ".part.hevc", dst + ".part.mp4"
    try:
        first8 = frame(0)
        # what the end settles back to: frame 0 as levelled (a still's clip turns frame 0 too: clip_ease level_to)
        first = gpu(0).copy()
        still = base = None
        if args.get("still"):
            s, b = _still(args["still"], first8)
            still, base = cp.asarray(s), cp.asarray(b)
        W, H = (still.shape[1], still.shape[0]) if still is not None else (w, h)
        kernel = cp.RawKernel(_SRC, "compose_nv12")
        nv12 = cp.empty((H * 3 // 2, W), cp.uint8)
        gop = str(max(1, round(fps)))   # a keyframe a second: the publisher's re-encode for quick stills has nothing to do
        enc = nvc.CreateEncoder(W, H, "NV12", False, cudacontext=int(cp.cuda.driver.ctxGetCurrent()),
                                cudastream=int(cp.cuda.get_current_stream().ptr), gpu_id="0", codec=CODEC,
                                fps=f"{fps:g}", gop=gop, idrperiod=gop, bf="0", repeatspspps="1", **ENC)
        surface = Surface(nv12, W, H)
        grid = ((W // 2 + 15) // 16, (H // 2 + 15) // 16)
        with open(tmp_es, "wb") as out:
            def write(packets):
                for p in packets:
                    out.write(bytes(p["data"]) if isinstance(p, dict) else bytes(p))

            for k, (x, wgt, *into) in enumerate(frames):
                i = int(x)
                frac = x - i
                f = gpu(i).copy()
                if frac >= 1e-3:
                    f += (gpu(i + 1) - f) * cp.float32(frac)
                if wgt:
                    f += ((head_frame(into[0]) if into else first) - f) * cp.float32(wgt)
                if still is not None:
                    d = f - first
                    ad = cp.abs(d)
                    gray = ad[..., 0] * cp.float32(0.299) + ad[..., 1] * cp.float32(0.587) + ad[..., 2] * cp.float32(0.114)
                    if k_ > 1:
                        gray = gray[: mh * k_, : mw * k_].reshape(mh, k_, mw, k_).mean(axis=(1, 3))
                    m = cp.clip((ndimage.gaussian_filter(gray, 3, mode="mirror", truncate=4.0) - LOW) / (HIGH - LOW), 0, 1)
                    mask = cp.ascontiguousarray(m * m * (3 - 2 * m), dtype=cp.float32)
                    kernel(grid, (16, 16), (f, d, mask, still, base, nv12, np.int32(W), np.int32(H), np.int32(w),
                                            np.int32(h), np.int32(mw), np.int32(mh), np.int32(1)))
                else:
                    kernel(grid, (16, 16), (f, f, f, nv12, f, nv12, np.int32(W), np.int32(H), np.int32(w),
                                            np.int32(h), np.int32(mw), np.int32(mh), np.int32(0)))
                # the frame finished before NVENC reads it: without this the encoder sometimes took the surface
                # while the kernel was still writing it and sent the last frame again (30 Nov: 50-60 repeated frames,
                # each followed by a double step, in every transition eased here: the halting the owner saw)
                cp.cuda.get_current_stream().synchronize()
                write(enc.Encode(surface))
                pace()                  # a live screen beside this one comes first
                if k % 10 == 0:
                    progress(k / len(frames))
            write(enc.EndEncode())
        frame(n - 1)                    # read on to the end, so the motion counts the whole clip
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", f"{fps:g}", "-f", CODEC, "-i", tmp_es, "-c", "copy",
                        "-bsf:v", f"{CODEC}_metadata={COLOUR}", "-tag:v", "hvc1", "-movflags", "+faststart", tmp], check=True)   # hvc1: Safari's tag
        os.replace(tmp, dst)
        with open(dst + ".json", "w") as f_:
            json.dump({"motion": motion}, f_)
        progress(1.0)
    finally:
        for d in (dec, head):
            if d:
                d.stdout.close()
                d.kill()
                d.wait()
        for p in (tmp_es, tmp):
            if os.path.exists(p):
                os.remove(p)
