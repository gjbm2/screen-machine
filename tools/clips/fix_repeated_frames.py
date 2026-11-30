"""Mend eased clips made by the GPU ease before 30 Nov (stream_service/batch_jobs/ease.py): NVENC sometimes read the
surface before the frame was written and sent the previous frame again, so the clip halts for a frame and then jumps
two steps. A repeated frame is put back as the mean of its neighbours (the ease's own steps are even, so that is the
missing frame to within a blend), re-encoded as the ease does (x264 crf 17, a keyframe a second, faststart) with the
file's own `clip` comment tag kept. Files with nothing repeated are left alone.

    python -m tools.clips.fix_repeated_frames [--dry-run] FILE...
"""
import json
import os
import subprocess
import sys

import numpy as np

SW, SH = 480, 270


def _probe(path):
    out = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                     "stream=width,height,r_frame_rate:format_tags=comment", "-of", "json", path],
                                    capture_output=True, text=True, check=True).stdout)
    s = out["streams"][0]
    num, _, den = s["r_frame_rate"].partition("/")
    return int(s["width"]), int(s["height"]), float(num) / float(den or 1), (out.get("format", {}).get("tags") or {}).get("comment")


def repeated(path):
    """Indices of frames that repeat the one before while the clip is moving."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"scale={SW}:{SH}", "-f", "rawvideo",
                          "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    f = np.frombuffer(raw, np.uint8)[: len(raw) // (SW * SH) * SW * SH].reshape(-1, SH, SW).astype(np.float32)
    step = np.abs(np.diff(f, axis=0)).mean(axis=(1, 2))        # step[j]: frame j -> j + 1
    out = []
    for j in range(2, len(step) - 2):
        around = float(np.median([step[j - 2], step[j - 1], step[j + 1], step[j + 2]]))
        if around > 0.3 and step[j] < 0.1 * around:
            out.append(j + 1)
    return out


def mend(path, bad):
    w, h, fps, comment = _probe(path)
    size = w * h * 3
    tmp = path + ".mend.mp4"
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           stdout=subprocess.PIPE)
    g = str(max(1, round(fps)))
    enc = subprocess.Popen(["nice", "-n", "19", "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", f"{w}x{h}", "-r", f"{fps:g}", "-i", "-", "-an", "-c:v", "libx264", "-preset",
                            "veryfast" if w > 2000 else "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-g", g,
                            "-keyint_min", g, *(["-metadata", "comment=" + comment] if comment else []),
                            "-movflags", "+faststart", tmp], stdin=subprocess.PIPE)
    bad = set(bad)
    prev = held = None
    k = 0
    while True:
        buf = dec.stdout.read(size)
        cur = np.frombuffer(buf, np.uint8).reshape(h, w, 3) if len(buf) == size else None
        if held is not None:          # frame k - 1 waited for this one
            fr = ((prev.astype(np.uint16) + cur.astype(np.uint16) + 1) // 2).astype(np.uint8) \
                if cur is not None and prev is not None else held
            enc.stdin.write(fr.tobytes())
            prev, held = fr, None
        if cur is None:
            break
        if k in bad:
            held = cur
        else:
            enc.stdin.write(cur.tobytes())
            prev = cur
        k += 1
    dec.stdout.close()
    dec.wait()
    enc.stdin.close()
    if enc.wait() != 0:
        os.remove(tmp)
        raise RuntimeError(f"could not write {tmp}")
    os.replace(tmp, path)


if __name__ == "__main__":
    args = sys.argv[1:]
    dry = "--dry-run" in args
    for p in [a for a in args if a != "--dry-run"]:
        try:
            bad = repeated(p)
        except Exception as e:
            print(f"{p}: skipped ({e})", flush=True)
            continue
        print(f"{p}: {len(bad)} repeated frames", flush=True)
        if bad and not dry:
            mend(p, bad)
            print(f"{p}: mended, now {len(repeated(p))}", flush=True)
