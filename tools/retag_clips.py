"""Mark the clips already made with the colours they were encoded in (8 Dec).

The ease (routes/clip_ease.py, stream_service/batch_jobs/ease.py) encodes BT.601, and until 8 Dec it didn't say so in
the file. A browser takes an unmarked HD or 4K video for BT.709, so each clip's colours were a little off against its
still (reds towards orange, greens duller): the change of colour the owner saw as a transition began. This writes the
mark into every eased clip that lacks it. Nothing is re-encoded (the frames stay bit for bit the same); a file's time
is kept, so no page takes it for a new picture.

    python tools/retag_clips.py [--dry] [folder ...]      (default: the deployment's output folder)
"""
import json
import os
import subprocess
import sys
from pathlib import Path

MARK = "colour_primaries=1:transfer_characteristics=1:matrix_coefficients=6:video_full_range_flag=0"


def facts(path):
    """(codec, colour space, eased) of a video file, or None."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=codec_name,color_space:format_tags=comment", "-of", "json", str(path)],
                       capture_output=True, text=True, timeout=60)
    try:
        d = json.loads(r.stdout)
        s = d["streams"][0]
        comment = (d.get("format", {}).get("tags") or {}).get("comment") or ""
        try:
            clip = json.loads(comment).get("clip") or {}
            eased = bool(clip.get("eased")) and not clip.get("posted")     # a posted video is copied, not eased here
        except ValueError:
            eased = False
        return s.get("codec_name"), s.get("color_space") or "unknown", eased
    except (ValueError, KeyError, IndexError):
        return None


def retag(path):
    """Write the BT.601 mark into `path` in place (a copy beside it, then swapped in); True if it was done."""
    f = facts(path)
    if not f or f[0] not in ("hevc", "h264") or f[1] != "unknown" or not f[2]:
        return False
    st = path.stat()
    tmp = path.with_name(f".{path.name}.retag.mp4")
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(path), "-map", "0", "-map_metadata", "0", "-c", "copy",
                        "-bsf:v", f"{f[0]}_metadata={MARK}", *(["-tag:v", "hvc1"] if f[0] == "hevc" else []),
                        "-movflags", "+faststart", str(tmp)], check=True, capture_output=True, timeout=600)
        if path.stat().st_mtime_ns != st.st_mtime_ns:        # changed while it was copied: leave it for the next run
            return False
        os.chmod(tmp, st.st_mode & 0o777)
        os.utime(tmp, ns=(st.st_atime_ns, st.st_mtime_ns))
        os.replace(tmp, path)
        return True
    finally:
        if tmp.exists():
            tmp.unlink()


def main(argv):
    dry = "--dry" in argv
    roots = [Path(a) for a in argv if not a.startswith("--")]
    if not roots:
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        import routes.bucketer as bucketer
        roots = [Path(bucketer.BASE_OUTPUT)]
    seen, done, kinds = set(), 0, {}
    for root in roots:
        for p in sorted(root.rglob("*.mp4")):
            real = p.resolve()
            if real in seen or p.name.startswith("."):
                continue
            seen.add(real)
            f = facts(p)
            if not f:
                continue
            kinds[f] = kinds.get(f, 0) + 1
            if not dry and retag(real):
                done += 1
    for (codec, space, eased), n in sorted(kinds.items(), key=lambda kv: -kv[1]):
        print(f"{n:5d}  {codec}  {space}  {'eased' if eased else 'not eased'}")
    print(f"{done} marked" if not dry else "dry run: nothing changed")


if __name__ == "__main__":
    main(sys.argv[1:])
