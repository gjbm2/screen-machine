"""Re-encode H.264 transition clips as HEVC at 25 Mbit/s, as the ease now makes them (owner, 30 Nov: two TVs changing at
once stalled on the ~65 Mbit/s H.264 files; stream_service/batch_jobs/ease.py). Each file is kept as it was under
BACKUP/<bucket>/ first, the clip's own tags (its `clip` comment) and its name are kept, and the new file replaces the
old only once it is whole. Files already in HEVC are left alone. NVENC on the GPU given by --gpu (the batch GPU).

    python -m tools.clips.to_hevc [--gpu 1] [--dry-run] FILE...
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

BACKUP = Path.home() / ".local/state/screen-machine/transition-h264-backup"


def probe(path: str) -> tuple[str, float]:
    out = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                     "stream=codec_name,r_frame_rate", "-of", "json", path],
                                    capture_output=True, text=True, check=True).stdout)
    s = out["streams"][0]
    num, _, den = s["r_frame_rate"].partition("/")
    return s["codec_name"], float(num) / float(den or 1)


def convert(path: str, gpu: str) -> str:
    codec, fps = probe(path)
    if codec == "hevc":
        return "already HEVC"
    p = Path(path)
    keep = BACKUP / p.parent.parent.name / p.name
    keep.parent.mkdir(parents=True, exist_ok=True)
    if not keep.exists():
        shutil.copy2(p, keep)
    tmp = p.with_name(f".{p.name}.hevc.tmp.mp4")
    g = str(max(1, round(fps)))
    subprocess.run(["nice", "-n", "10", "ffmpeg", "-v", "error", "-y", "-i", str(p), "-map", "0:v:0",
                    "-map_metadata", "0", "-c:v", "hevc_nvenc", "-gpu", gpu, "-preset", "p6", "-tune", "hq",
                    "-rc", "vbr", "-b:v", "25M", "-maxrate", "50M", "-bufsize", "50M", "-g", g, "-bf", "0",
                    "-tag:v", "hvc1", "-movflags", "+faststart", str(tmp)], check=True)
    st = p.stat()
    os.replace(tmp, p)
    os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
    return f"{st.st_size / 1e6:.0f} -> {p.stat().st_size / 1e6:.0f} MB"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--gpu", default="1")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    for f in a.files:
        try:
            print(f"{f}: {probe(f)[0] if a.dry_run else convert(f, a.gpu)}", flush=True)
        except Exception as e:
            print(f"{f}: FAILED {e}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
