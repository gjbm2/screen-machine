"""A screen clip's slow, eased play, rendered into the file (owner, 19 Nov: "the ease-in and ease-out actually
matters ... if that's not smooth enough, produce longer mp4s with the ease-in/out rendered into the mp4 and play them
at full speed").

The browser can't do it: slowing a clip with playbackRate only holds each frame longer (at 0.065x a 24 fps frame
stays up for 0.6 s), so the start and end of the old loop stepped. Here every output frame is placed on an eased
curve: the clip starts from rest, rises over `ramp_s` to a steady pace and comes back to rest over another `ramp_s`.
A position that falls between two of the worker's (already 3x interpolated) frames is a blend of the two, which for
the slow, subtle motion these clips have is a true in-between. The last `settle_s` fade into frame 0, so the clip
ends on exactly the picture it starts on, and the TV can rest on it and play again with no jump.

A catalogue entry with `loop` ({"play_s", "ramp_s", "settle_s", "rest_s": [shortest, longest]}) gets this. The clip
carries its own `clip` metadata in the file (the MP4 comment tag, as JSON {"clip": {...}}: the app's convention for an
MP4's metadata, routes/utils._extract_mp4_comment_json), so any copy of it, published or republished from a bucket,
still says how to play it. The TV page reads it from the head of the file and plays the clip at 1x, resting between
plays for a random time: the more of the picture moves, the longer the rest (owner: "30 s to 3 m depending on the
scale of the movement").
"""
import json
import math
import os
import subprocess
import sys
import tempfile

import numpy as np

FPS = 30            # an even cadence on the TVs' 60 Hz
SMALL, LARGE = 3.0, 12.0  # mean change against frame 0 (0-255) of a barely moving clip and of a busy one (mist over a whole loch)


def position(t, play, ramp, ramp_out=None):
    """0..1 along the source at time t: velocity rises from 0 on a half cosine over `ramp`, holds, and falls back over
    `ramp_out` (the same as `ramp` when not given)."""
    ri = ramp
    ro = ramp if ramp_out is None else ramp_out
    if ri + ro > play:
        ri, ro = ri * play / (ri + ro), ro * play / (ri + ro)
    total = play - (ri + ro) / 2

    def ramped(x, r):  # distance covered x seconds into a ramp of r seconds, at a top speed of 1
        return x / 2 - r / (2 * math.pi) * math.sin(math.pi * x / r) if r else x

    if t <= 0:
        return 0.0
    if t >= play:
        return 1.0
    if t < ri:
        d = ramped(t, ri)
    elif t <= play - ro:
        d = ri / 2 + (t - ri)
    else:
        d = total - ramped(play - t, ro)
    return d / total


def rest_range(motion, rest_s):
    """The TV's rest between plays: from `rest_s[0]` to ~half way for a barely moving clip, up to `rest_s[1]` for a busy one."""
    lo, hi = rest_s
    k = min(1.0, max(0.0, (motion - SMALL) / (LARGE - SMALL)))
    start = lo + k * (hi - lo) / 2
    return [round(start), round(min(hi, start + (hi - lo) * (0.3 + 0.2 * k)))]


def _probe(path, rate=False):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                          "stream=width,height,nb_read_packets,r_frame_rate", "-of", "json", path],
                         capture_output=True, text=True, check=True).stdout
    s = json.loads(out)["streams"][0]
    whn = int(s["width"]), int(s["height"]), int(s["nb_read_packets"])
    if not rate:
        return whn
    num, _, den = s.get("r_frame_rate", "30/1").partition("/")
    return whn + (float(num) / float(den or 1),)


TUNED_W = 1344   # the clip width the motion (_blocks) was tuned on: the video model's


def mask_scale(w):
    """The clip's width over TUNED_W, whole (2 for a clip AI-upscaled to 2688x1536): the mask is made and the motion
    measured that much coarser, so both mean what they were tuned to."""
    return max(1, round(w / TUNED_W))


def _blocks(f, k=1):
    """(8k)x(8k) block means: the picture as the eye takes it in, without the grain (motion is measured on this)."""
    import cv2
    b = 8 * k
    return cv2.resize(f, (f.shape[1] // b, f.shape[0] // b), interpolation=cv2.INTER_AREA).astype(np.float32)


def schedule(n, play_s, ramp_s, settle_s, fps, ramp_out_s=None):
    """Each output frame of the ease: [its place in the n-frame source (a fractional frame), how far it has faded
    into frame 0 (the last `settle_s`)]."""
    frames = []
    for k in range(int(round(play_s * fps)) + 1):
        t = k / fps
        wgt = 0.0
        if settle_s and t > play_s - settle_s:
            u = (t - (play_s - settle_s)) / settle_s
            wgt = u * u * (3 - 2 * u)
        frames.append([position(t, play_s, ramp_s, ramp_out_s) * (n - 1), wgt])
    return frames


# A drawn transition wanders in brightness on its way from one picture to the other (owner, 11 Dec: "why is s screen
# fluctuating brightness now?"). The 23:30 change on south that night gave out 67%, then 101%, then 59%, then 70% of
# its first picture's light within its 15 s, and of sixteen recent transitions most went 10-35% off the straight line
# between their ends (two dark ones flashed to three and four times it). Levelled (`level`, the transitions), each
# drawn frame is scaled so the clip's light runs in a straight line from its first frame's to its last's: what moves
# still moves, and the screen doesn't dim and surge on the way. The two end frames are left exactly as drawn.
# A still's clip (`level_to`, its still) is held at its still's light from its first frame to its last (owner, 16 Dec:
# "when the riffs play the whole screen wavers in brightness"): the TV fades from the still to the clip's own frames
# and back (ClipLayer), and the drawn frames gave out ~5-7% less light than the still and drifted as they played, so
# the whole screen dimmed as a clip came in, wavered, and brightened again as it went (measured on south's HDMI: 1.725
# at rest, 1.66-1.69 while 001359 played, back to 1.725 after).
FEW = ("-threads", "2")      # reading a clip through to measure it: a thread per core held 550 MB of 4K frames against
                             # 200, and took twice as long on a busy PC (24 Dec); several clips are measured at once
LEVEL_SIZE = (320, 180)      # measured on the picture this small: the light of the whole, not its detail
LEVEL_MIN, LEVEL_MAX = 0.2, 4.0   # a frame is turned down or up by no more than this (level_curve's c)


def level_curve(c):
    """What each 0-255 value becomes for a frame turned by c (float32 x 256). Down (c < 1): c times it. Up (c > 1):
    c times it in the dark, bending over to keep white at white, so nothing clips. c = 1: as it is.
    (Also stream_service/batch_jobs/ease.py _level_curve: the same curve.)"""
    x = np.arange(256, dtype=np.float64) / 255.0
    y = x * c if c <= 1 else 1.0 - (1.0 - x) ** c
    return (y * 255.0).astype(np.float32)


# A still's clip comes back from the video job with its shadows crushed (owner, 21 Dec: south's looping riff looked
# darker than north's still under the same mask). Frame 0 of south's 001639 against its still 001638, by the still's
# tone: 5 -> 0.8, 15 -> 7.7, 30 -> 24, 57 -> 53, 110 -> 111; the lights matched, so levelling to the still's light
# (level_gains) left the darks crushed, and at night, under the mask, the darks are most of what the TV shows. The
# ease now maps every frame through one fixed curve per channel that takes frame 0's tones onto the still's (frame 0
# is the still, drawn again), then levels as before. One curve for the whole clip, so it cannot flicker.
TONE_SIZE = (960, 540)
TONE_MAX = 48.0       # the most the match moves any value (0-255): a frame 0 that wandered from its still stays sane


def tone_map(still, src):
    """(256, 3) float32: what each 0-255 value of src becomes, per channel, so its frame 0 has the still's tones
    (matched quantiles); None if either can't be read."""
    try:
        w, h = TONE_SIZE
        pre = f"scale={w}:{h}:flags=area,"
        s, c = _small(still, pre), _small(src, pre)
        if not len(s) or not len(c):
            return None
        s, c = s[0], c[0]
    except Exception:
        return None
    x = np.arange(256, dtype=np.float64)
    q = np.linspace(0.0, 1.0, 1025)
    lut = np.empty((256, 3), np.float32)
    for ch in range(3):
        a, b = np.quantile(c[..., ch], q), np.quantile(s[..., ch], q)
        xp = np.concatenate(([-1e-3], a + q * 1e-3, [256.0]))    # strictly rising where frame 0 has ties
        fp = np.concatenate(([0.0], b, [255.0]))
        lut[:, ch] = np.clip(np.interp(x, xp, fp), x - TONE_MAX, x + TONE_MAX)
    return np.clip(np.maximum.accumulate(lut, axis=0), 0, 255)


def frame_table(c, tone=None):
    """The table a frame is mapped through: level_curve(c) alone (256,), or after `tone` (tone_map) (256, 3)."""
    curve = level_curve(c)
    return curve if tone is None else np.interp(tone, np.arange(256), curve).astype(np.float32)


def apply_table(t, f):
    """uint8 frame(s) (..., 3) through a frame_table: float32."""
    return t[f] if t.ndim == 1 else t[f, np.arange(3)]


def _light(f):
    """The light a picture gives out (0-1): the mean of its luma (0-255 rgb, any shape (..., 3)) as the screen shows
    it (gamma 2.2)."""
    y = (f[..., 0] * 0.2126 + f[..., 1] * 0.7152 + f[..., 2] * 0.0722) / 255.0
    return float(np.mean(np.clip(y, 0.0, 1.0) ** 2.2))


def _small(src, pre=""):
    """src's frames (a video, or a still: one frame) at LEVEL_SIZE, uint8 (count, h, w, 3); `pre`, filters first."""
    w, h = LEVEL_SIZE
    raw = subprocess.run(["ffmpeg", "-v", "error", *FEW, "-i", src, "-vf", f"{pre}scale={w}:{h}:flags=area", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-"], capture_output=True, timeout=180).stdout
    return np.frombuffer(raw, np.uint8)[: len(raw) // (w * h * 3) * w * h * 3].reshape(-1, h, w, 3)


# The clip's colour at half size (4:2:0, as every clip is stored) gives out less light than the same picture at full
# size where the colour changes sharply: 1.8% on south's 16 Dec still. The still's clip is aimed that much above it.
_TO_420 = ("scale=out_color_matrix=bt601:out_range=tv,format=yuv420p,"
           "scale=in_color_matrix=bt601:in_range=tv,format=rgb24,")


def still_light(path):
    """The light a still's clip is held at (level_gains to_light): the still's light (as _light, measured as
    level_gains measures a frame) over what the clip's 4:2:0 colour keeps of it; None if it can't be read."""
    try:
        f, g = _small(path), _small(path, _TO_420)
        if not len(f) or not len(g):
            return None
        a, b = _light(f[0].astype(np.float32)), _light(g[0].astype(np.float32))
        return a * min(1.05, a / b) if b > 0 else a
    except Exception:
        return None


def level_gains(src, n, to_light=None, tone=None):
    """Each of src's first n frames' c (level_curve) for a clip whose light runs straight from frame 0's to frame
    n-1's (even to the eye: a straight line in the grey that gives that light); None if it can't be measured.
    `to_light` (a still's clip: still_light of its still): every frame, the two ends too, gives out that light.
    `tone` (tone_map): the frames as mapped through it first."""
    f = _small(src)[:n]
    if len(f) < 3:
        return None
    grey = lambda light: light ** (1 / 2.2)
    if to_light:
        a = b = grey(to_light)
        ends = range(0, len(f))
    else:
        a, b = grey(_light(f[0].astype(np.float32))), grey(_light(f[-1].astype(np.float32)))
        ends = range(1, len(f) - 1)
    gains = [] if to_light else [1.0]
    for i in ends:
        want = (a + (b - a) * i / (len(f) - 1)) ** 2.2
        lo, hi = LEVEL_MIN, LEVEL_MAX            # the light rises with c: halve the range onto the c that gives `want`
        for _ in range(24):
            c = (lo + hi) / 2
            if _light(apply_table(frame_table(c, tone), f[i])) < want:
                lo = c
            else:
                hi = c
        gains.append(round((lo + hi) / 2, 4))
    if not to_light:
        gains.append(1.0)
    return gains + [1.0] * (n - len(gains))      # fewer frames than the container said: the held last one, as drawn


# The GPU makes the ease (owner, 23 Nov: "if we _are_ doing it locally it should be local GPU enabled"): the renderer's
# batch queue (stream_service/batch_jobs/ease.py, on the GPU the deployment gives batch work), ~35 ms a 4K frame against
# ~0.3 s here, one job at a time. A clip keeps its place in that queue for as long as it takes. (Until 24 Dec it gave up
# after 8 minutes behind a live screen and went to the CPU: that night seven did so within minutes of each other, ~2.5 GB
# each, the PC ran out of memory and Flask was killed.) The CPU makes one only where there is no GPU for it: none listed
# on this machine, the renderer down for RENDERER_WAIT_S, or the GPU's job failed; and only one at a time (_cpu_turn).
RENDERER_WAIT_S = 600     # a renderer that doesn't answer (a restart takes seconds) is asked again for this long
CPU_LOCK = os.path.join(tempfile.gettempdir(), "screen-machine-clip-cpu.lock")
_idle = False   # this is a process of its own (__main__): the CPU's work runs at idle priority
_cpu_lock = None


def _cpu_turn():
    """Wait until no other process is making a clip on the CPU; the turn is this process's until it exits."""
    global _cpu_lock
    import fcntl
    if _cpu_lock is None:
        f = open(CPU_LOCK, "a")
        fcntl.flock(f, fcntl.LOCK_EX)
        _cpu_lock = f


def _on_gpu(src, dst, fps, frames, progress, k=1, gains=None, tone=None):
    """The frames made on the renderer's GPU (batch_jobs/ease.py): how much of the picture moves, or None if the CPU
    must make them (no GPU batch here, the renderer down for RENDERER_WAIT_S, or the job failed)."""
    if os.environ.get("CLIP_EASE_GPU") == "0":     # off (the tests)
        return None
    import time
    import requests
    import smconfig
    url = smconfig.url("room").rstrip("/") + "/renderer/api/batch"
    args = {"src": os.path.abspath(src), "still": None, "dst": os.path.abspath(dst),
            "fps": fps, "frames": frames, "k": k, "gains": gains,
            "tone": None if tone is None else np.round(tone, 3).tolist()}
    job, silent = None, None           # silent: since when the renderer hasn't answered
    while True:
        try:
            if job is None:
                r = requests.post(url, json={"kind": "ease", "args": args}, timeout=10)
                if r.status_code == 202:
                    job, silent = r.json()["id"], None
                    continue
                if r.status_code == 400 or (r.status_code == 503 and r.json().get("error") == "no_batch_gpu"):
                    print(f"GPU ease: the renderer answered {r.status_code}; on the CPU", file=sys.stderr)
                    return None
                raise RuntimeError(f"the renderer answered {r.status_code}")
            st = requests.get(f"{url}/{job}", timeout=10)
            if st.status_code == 404:           # the renderer restarted and forgot it: ask again
                job = None
                continue
            if st.status_code != 200:
                raise RuntimeError(f"the renderer answered {st.status_code}")
            st, silent = st.json(), None
        except Exception as e:
            now = time.time()
            silent = silent or now
            if now - silent > RENDERER_WAIT_S:
                print(f"GPU ease: no renderer ({e}); on the CPU", file=sys.stderr)
                return None
            time.sleep(2)
            continue
        if st.get("state") == "done":
            with open(dst + ".json") as f:
                motion = float(json.load(f)["motion"])
            os.remove(dst + ".json")
            return motion
        if st.get("state") in ("failed", "cancelled"):
            print(f"GPU ease {st.get('state')}: {st.get('error')}; on the CPU", file=sys.stderr)
            return None
        if st.get("state") == "running" and st.get("progress") is not None:
            progress(float(st["progress"]))
        time.sleep(0.5)


# A drawn clip that can't find its way back to the picture often cuts back to it in one frame near the end (owner, 24
# Nov: a natural clip "played half ... then snapped back to still"; one frame changed by 63/255 where the rest moved
# under 17). The ease plays up to the cut and comes back to the still over at least CUT_SETTLE_S instead.
CUT_JUMP = 25.0       # a frame-to-frame change (mean |diff|, 0-255) at least this big ...
CUT_RATIO = 4.0       # ... and this many times the clip's usual change is a cut
CUT_FROM = 0.4        # looked for after this share of the clip (a model cuts back to its last frame)
CUT_SETTLE_S = 2.0


def cut_at(src):
    """The first frame of a hard cut in the later part of src (the frames before it are kept), or None."""
    w, h = 320, 180
    raw = subprocess.run(["ffmpeg", "-v", "error", *FEW, "-i", src, "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                          "-pix_fmt", "gray", "-"], capture_output=True, timeout=120).stdout
    f = np.frombuffer(raw, np.uint8)[: len(raw) // (w * h) * w * h].reshape(-1, h, w).astype(np.float32)
    if len(f) < 10:
        return None
    step = np.abs(np.diff(f, axis=0)).mean(axis=(1, 2))      # step[i]: frame i -> i + 1
    usual = float(np.median(step)) or 0.1
    for i in range(int(len(step) * CUT_FROM), len(step)):
        if step[i] >= CUT_JUMP and step[i] >= CUT_RATIO * max(usual, float(np.median(step[max(0, i - 12):i]))):
            return i + 1
    return None


def ease_file(src, dst, play_s=30.0, ramp_s=8.0, settle_s=3.0, fps=FPS, ramp_out_s=None,
              progress=lambda f: None, level=False, level_to=None):
    """Render src (any clip) into dst on the eased curve, at its own size, at `fps`; returns how much of the picture
    moves (mean |frame - frame 0|). The clip itself, never laid onto its still (owner, 24 Nov: that overlay ghosted
    outlines where things moved a little): the TV shows the still at rest and fades to the clip only while it plays
    (src/pages/DisplayPage/art/ClipLayer.tsx). On the renderer's GPU when it can (_on_gpu), else here; `progress` is
    told how far it is (0-1). `level` (a transition): its light runs straight from its first frame's to its last's
    (level_gains). `level_to` (a still's clip: the still's file): every frame gives out the still's light."""
    w, h, n = _probe(src)
    cut = cut_at(src)
    if cut:
        print(f"cut at frame {cut} of {n}: played up to it", file=sys.stderr)
        n = cut
        if settle_s:
            settle_s = max(settle_s, min(CUT_SETTLE_S, play_s / 2))
    frames_out = schedule(n, play_s, ramp_s, settle_s, fps, ramp_out_s)
    to_light = still_light(level_to) if level_to else None
    tone = tone_map(level_to, src) if level_to else None
    gains = level_gains(src, n, to_light, tone) if (level or to_light) else None
    motion = _on_gpu(src, dst, fps, frames_out, progress, mask_scale(w), gains, tone)
    if motion is not None:
        return motion
    _cpu_turn()
    if _idle:
        os.sched_setscheduler(0, os.SCHED_IDLE, os.sched_param(0))   # ffmpeg below inherits it
    size = w * h * 3
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           stdout=subprocess.PIPE)
    frames, read, motion, ref = {}, -1, 0.0, None
    first = None

    def encoder(W, H):
        return _encoder(W, H, fps, dst)

    def frame(i):  # source frames arrive in order and positions never go back: keep the two in use (and frame 0)
        nonlocal read, motion, ref
        i = min(i, n - 1)
        while read < i:
            buf = dec.stdout.read(size)
            if len(buf) < size:          # fewer frames than the container said: hold the last one
                return frames[read]
            read += 1
            f = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            c = gains[read] if gains else 1.0
            frames[read] = apply_table(frame_table(c, tone), f) if (c != 1 or tone is not None) else f
            small = _blocks(f, mask_scale(w))
            if read:
                motion = max(motion, float(np.abs(small - ref).mean()))
            else:
                ref = small
            for k in [k for k in frames if 0 < k < read - 1]:
                del frames[k]
        return frames[i]

    enc = None
    try:
        first = frame(0).astype(np.float32)
        enc = encoder(w, h)
        for k, (x, wgt) in enumerate(frames_out):
            if k % 10 == 0:
                progress(k / len(frames_out))
            i = int(x)
            a = frame(i).astype(np.float32)
            frac = x - i
            out = a if frac < 1e-3 else a + (frame(i + 1).astype(np.float32) - a) * frac
            if wgt:
                out = out + (first - out) * wgt
            enc.stdin.write(np.clip(out + 0.5, 0, 255).astype(np.uint8).tobytes())
        frame(n - 1)                     # read on to the end, so the motion counts the whole clip
    finally:
        dec.stdout.close()
        dec.wait()
        if enc:
            enc.stdin.close()
        if not enc or enc.wait() != 0:
            raise RuntimeError("ffmpeg could not write the eased clip")
    return motion


def _encoder(W, H, fps, dst):
    """x264 of raw rgb24 frames on stdin into dst."""
    return subprocess.Popen(["nice", "-n", "19", "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt",
                             "rgb24", "-s", f"{W}x{H}", "-r", f"{fps:g}", "-i", "-", "-an", "-c:v", "libx264",
                             "-preset", "veryfast" if W > 2000 else "medium", "-crf", "17", "-pix_fmt", "yuv420p",
                             # says which colours it is in (ffmpeg's rgb24 -> yuv420p is BT.601): unmarked, a browser
                             # takes HD and 4K for BT.709 and the clip's colours shift against its still (8 Dec; the
                             # GPU's clips likewise, stream_service/batch_jobs/ease.py COLOUR)
                             "-colorspace", "smpte170m", "-color_primaries", "bt709", "-color_trc", "bt709",
                             "-color_range", "tv",
                             # capped as the GPU's HEVC is (stream_service/batch_jobs/ease.py): two TVs changing
                             # at once must fit the kiosk's link (owner, 30 Nov)
                             "-maxrate", "25M", "-bufsize", "50M",
                             *(["-threads", "4"] if _idle else []),
                             # a keyframe a second: the publisher's re-encode for quick stills has nothing to do
                             "-g", str(max(1, round(fps))), "-keyint_min", str(max(1, round(fps))),
                             "-movflags", "+faststart", dst], stdin=subprocess.PIPE)


# A loop (the triage's LOOP: fire, flowing water, mist; owner, 3 Dec: "a brief cross-fade of the end into the next
# commencement"). The clip, eased at a steady speed with no rise or settle, is made to join itself: its last `fade_s`
# are blended into its first `fade_s`, and the output starts where that blend leaves off. Output frame j is source
# frame j + K; over the last K output frames, source frames n-K..n-1 fade (smoothstep) into source frames 0..K-1. So the
# file's last frame is all but source frame K-1 and its first is source frame K: the TV's <video loop> wraps with no
# jump, and the motion carries on through the join. (The video model draws its first and last frames from the same
# still, so the two ends already sit together: the fade only smooths the change of motion.)
LOOP_FADE_S = 2.0
# A loop must be a small, restrained motion (owner, 4 Dec: "has to be subtle/restrained in order to qualify"; a big drop
# of water, a flag, clouds crossing the sky were looped on 3-4 Dec). The triage judges it first; this is the measured
# check after the clip is made: past it (the motion measure, between SMALL and LARGE: a flag measured 72, clouds 64, a
# lighthouse and its surf 20, a fire pit 13; swaying buds 2-11) the clip is eased to play once instead, never discarded.
LOOP_MAX_MOTION = 8.0


def loop_fade_s(play_s):
    """The cross-fade for a loop of play_s seconds: up to LOOP_FADE_S, a fifth of a short one."""
    return round(min(LOOP_FADE_S, max(0.3, play_s * 0.2)), 2)


def loop_frames(n, kf):
    """The loop's output frames for the GPU's job: [its source frame, how far it has faded, into which source frame]."""
    out = []
    for j in range(n - kf):
        i = j - (n - 2 * kf)             # 0..K-1 over the fade
        u = (i + 1) / (kf + 1)
        out.append([j + kf, u * u * (3 - 2 * u), i] if i >= 0 else [j + kf, 0.0])
    return out


def loop_crossfade(src, dst, fade_s=LOOP_FADE_S, progress=lambda f: None):
    """Render src into dst as a seamless loop (above): returns the loop's length in seconds."""
    w, h, n, rate = _probe(src, rate=True)
    kf = max(1, min(int(round(fade_s * rate)), (n - 1) // 3))
    size = w * h * 3

    def decoder():
        return subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                stdout=subprocess.PIPE)

    def read(d):
        buf = d.stdout.read(size)
        return np.frombuffer(buf, np.uint8).reshape(h, w, 3) if len(buf) == size else None

    body, head, enc = decoder(), None, None
    out_n = n - kf
    if _on_gpu(src, dst, rate, loop_frames(n, kf), progress, mask_scale(w)) is not None:
        return round(out_n / rate, 2)
    _cpu_turn()
    if _idle:
        os.sched_setscheduler(0, os.SCHED_IDLE, os.sched_param(0))
    try:
        for _ in range(kf):              # the first K frames come back at the end, from a second decoder
            if read(body) is None:
                raise RuntimeError("the clip is shorter than its cross-fade")
        enc = _encoder(w, h, rate, dst)
        last = None
        for j in range(out_n):
            if j % 10 == 0:
                progress(j / out_n)
            f = read(body)
            if f is None:                # fewer frames than the container said: hold the last one
                f = last
            last = f
            i = j - (out_n - kf)         # 0..K-1 over the fade
            if i >= 0:
                if head is None:
                    head = decoder()
                g = read(head)
                if g is not None:
                    u = (i + 1) / (kf + 1)
                    a = u * u * (3 - 2 * u)
                    f = np.clip(f.astype(np.float32) * (1 - a) + g.astype(np.float32) * a + 0.5, 0, 255).astype(np.uint8)
            enc.stdin.write(f.tobytes())
    finally:
        for d in (body, head):
            if d:
                d.stdout.close()
                d.kill()
                d.wait()
        if enc:
            enc.stdin.close()
        if not enc or enc.wait() != 0:
            raise RuntimeError("ffmpeg could not write the loop")
    return round(out_n / rate, 2)


def _run_module(args, progress):
    """`python -m routes.clip_ease <args>` in its own process (minutes of 4K work must not sit in Flask's), at low
    priority: its last stdout line (its "progress <0-1>" lines go to `progress`)."""
    import threading
    run = subprocess.Popen(["nice", "-n", "10", sys.executable, "-m", "routes.clip_ease", *map(str, args)],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                           cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    err = []
    threading.Thread(target=lambda: err.extend(run.stderr), daemon=True).start()
    lines = []
    for line in run.stdout:
        if line.startswith("progress "):
            progress(float(line.split()[1]))
        else:
            lines.append(line)
    if run.wait() != 0:
        raise RuntimeError(f"easing the clip failed: {''.join(err).strip()[-300:]}")
    return "".join(lines).strip().splitlines()[-1]


def tag_clip(source, job_id):
    """A normal video (not a screen clip): kept as it is, with the play info the screens read (routes/clips.py: it
    can be filed with its picture). It has no ease rendered in, so the screens play it on their own eased loop, at
    real speed (owner, 20 Nov: a published video must loop with the ease; "eased" here had it play at 1x from a
    standing start and rest). (new source path, `clip` metadata)"""
    from routes.result_source import read_bytes, save_inline
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = os.path.join(tmp, "in.mp4"), os.path.join(tmp, "out.mp4")
        with open(src, "wb") as f:
            f.write(read_bytes(source))
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src],
                                   capture_output=True, text=True).stdout.strip() or 0)
        clip = {"eased": False, "pace": "natural", "play_s": round(dur, 1)}
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-c", "copy", "-metadata",
                        "comment=" + json.dumps({"clip": clip}), "-movflags", "+faststart", dst], check=True)
        with open(dst, "rb") as f:
            path = save_inline(f.read(), "clip.mp4", job_id)
    return path, clip


def _no_thp_stalls():
    """NumPy's huge-page advice off (see stream_service/gpu.py no_thp_stalls): on this host each 4K array otherwise
    stalls in memory compaction (a first 4K render here spent 4 of its 6 minutes in system time)."""
    try:
        from numpy._core.multiarray import _set_madvise_hugepage
    except ImportError:
        try:
            from numpy.core.multiarray import _set_madvise_hugepage
        except ImportError:
            return
    _set_madvise_hugepage(False)


def ease_result(source, loop, job_id, progress=lambda f: None, still=None):
    """A finished job's clip (URL or file) rendered on the eased curve: (new source path, `clip` metadata). `progress`
    is told how far the ease is (0-1). `still`: the full-size still it was made from (its light is held: ease_file)."""
    extra = [f"still={still}"] if still and os.path.isfile(still) else []
    from routes.result_source import read_bytes, save_inline
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = os.path.join(tmp, "in.mp4"), os.path.join(tmp, "out.mp4")
        with open(src, "wb") as f:
            f.write(read_bytes(source))
        play, ramp, settle = loop.get("play_s", 30), loop.get("ramp_s", 8), loop.get("settle_s", 3)
        continuous = bool(loop.get("continuous"))
        share = 0.85 if continuous else 1.0      # of the progress: the loop's cross-fade is the rest
        # in its own process: minutes of 4K work must not sit in Flask's (room_service lives there too)
        motion = float(_run_module([src, dst, play, ramp, settle, *extra], lambda f: progress(f * share)))
        clip = {"eased": True, "pace": loop.get("pace", "slow"), "play_s": play, "motion": round(motion, 2),
                "rest_s": rest_range(motion, loop.get("rest_s", [15, 55]))}
        if continuous and motion > LOOP_MAX_MOTION:
            from utils.logger import info
            info(f"[clip] too much moves to loop (motion {motion:.1f} > {LOOP_MAX_MOTION}): it plays once")
            once = {"play_s": 30, "ramp_s": 8, "settle_s": 3, **(loop.get("once") or {})}
            play = once["play_s"]
            motion = float(_run_module([src, dst, play, once["ramp_s"], once["settle_s"], *extra],
                                       lambda f: progress(share + f * (1 - share))))
            clip = {"eased": True, "pace": loop.get("pace", "slow"), "play_s": play, "motion": round(motion, 2),
                    "rest_s": rest_range(motion, loop.get("rest_s", [15, 55]))}
            continuous = False
        if continuous:
            looped = os.path.join(tmp, "loop.mp4")
            clip["play_s"] = float(_run_module(["--loop", dst, looped, loop_fade_s(play)],
                                               lambda f: progress(share + f * (1 - share))))
            clip["continuous"] = True
            dst = looped
        tagged = os.path.join(tmp, "tagged.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", dst, "-c", "copy", "-metadata",
                        "comment=" + json.dumps({"clip": clip}), "-movflags", "+faststart", tagged], check=True)
        with open(tagged, "rb") as f:
            path = save_inline(f.read(), "eased.mp4", job_id)
    return path, clip


# A video published to a screen without its ease rendered in (a normal video, an old one): the browser can't ease it
# smoothly (owner, 20 Nov: the start was janky, the end staccato, and it stopped short of the end), so the screen's copy
# gets the ease here. It plays at its own speed (a video made at real speed, `pace` natural) or at the old loop's 0.6,
# rises from rest over RAMP_IN and comes to rest over the longer RAMP_OUT, and ends on its own last frame (it doesn't
# come back to its first: the TV holds that frame, then dissolves to the first one, slowly).
RAMP_IN, RAMP_OUT = 1.5, 2.0


def clip_tag(path):
    """The `clip` play info in a video's own MP4 comment tag, or None."""
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format_tags=comment", "-of",
                              "default=nw=1:nk=1", str(path)], capture_output=True, text=True, timeout=30).stdout.strip()
        clip = json.loads(out).get("clip") if out.startswith("{") else None
        return clip if isinstance(clip, dict) else None
    except Exception:
        return None
VIDEO_REST_S = [16, 28]      # from the end of one play to the next, the hold and the dissolve included


def ease_video(src, dst):
    """Render the screen's copy of a video with its ease (see above) into dst, tagged: returns its `clip` metadata."""
    w, h, n, rate = _probe(src, rate=True)
    clip = clip_tag(src) or {}
    speed = 1.0 if clip.get("pace") == "natural" else 0.6
    # At real speed the output keeps the source's frames (the same rate, and the steady part lands on whole frames:
    # a blend of two neighbouring frames at full speed would pulse soft and sharp); slowed, 30 fps (even on 60 Hz).
    fps = min(rate, 60.0) if speed == 1.0 else float(FPS)
    content = (n - 1) / (rate * speed)               # seconds the source takes at that speed
    ri = min(RAMP_IN, content * 0.3)
    ri = round(ri * fps / 2) * 2 / fps               # half the ramp is a whole number of frames
    ro = min(RAMP_OUT, content * 0.35)
    play = content + (ri + ro) / 2
    with tempfile.TemporaryDirectory() as tmp:
        raw = os.path.join(tmp, "eased.mp4")
        ease_file(src, raw, play, ri, 0.0, fps=fps, ramp_out_s=ro)
        clip = {"eased": True, "pace": clip.get("pace") or "slow", "play_s": round(play, 2), "returns": False,
                "rest_s": VIDEO_REST_S}
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-c", "copy", "-metadata",
                        "comment=" + json.dumps({"clip": clip}), "-movflags", "+faststart", dst], check=True)
    return clip


if __name__ == "__main__":
    import smconfig.devices
    smconfig.devices.real("flask")          # started by the live service (smconfig/devices.py)
    _no_thp_stalls()
    _idle = True
    a = sys.argv[1:]
    if a[0] == "--video":
        print(json.dumps(ease_video(a[1], a[2])))
    elif a[0] == "--loop":
        print(loop_crossfade(a[1], a[2], float(a[3]), progress=lambda f: print(f"progress {f:.3f}", flush=True)))
    else:
        opts = a[5:]
        print(ease_file(a[0], a[1], float(a[2]), float(a[3]), float(a[4]), level="level" in opts,
                        level_to=next((o[6:] for o in opts if o.startswith("still=")), None),
                        progress=lambda f: print(f"progress {f:.3f}", flush=True)))
