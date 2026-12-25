"""Raw frames (grade.py) -> the MP4s, on the processor.

    aquarium/tools/builder_cpu.sh python .../encode.py hdr <out.mp4> --size 2560x1440 --fps 60 --cll 1000,300 PART.hdr.yuv [PART2.hdr.yuv ...]
    ... encode.py sdr <out.mp4> ...

HDR: HEVC Main10, hvc1, PQ / BT.2020nc / limited, with the mastering display (P3 primaries, 1000 nits) and MaxCLL, MaxFALL both in the stream (SEI) and in the
MP4's own boxes (mdcv, clli), which ffmpeg 6.1 does not write by itself. SDR: HEVC Main 8 bit, tagged as our live stream is (BT.709 primaries and matrix, sRGB curve).
"""
import argparse
import struct
import subprocess
from pathlib import Path

MASTER = ((13250, 34500), (7500, 3000), (34000, 16000), (15635, 16450), 10000000, 1)       # G, B, R, white (1/50000), most and least light (1/10000 nit): P3 D65, 1000


def boxes(cll):
    g, b, r, w, hi, lo = MASTER
    mdcv = struct.pack(">8HII", *g, *b, *r, *w, hi, lo)
    clli = struct.pack(">HH", *cll)
    return struct.pack(">I", 8 + len(mdcv)) + b"mdcv" + mdcv + struct.pack(">I", 8 + len(clli)) + b"clli" + clli


def put_boxes(file: Path, cll):
    """Into the hvc1 sample entry. The file must have its moov after its mdat, so that no place in the media moves."""
    d = bytearray(file.read_bytes())
    pos, end, path = 0, len(d), []
    for want in (b"moov", b"trak", b"mdia", b"minf", b"stbl", b"stsd", b"hvc1"):
        while pos < end:
            n, kind = struct.unpack(">I4s", d[pos:pos + 8])
            if n == 1:
                n = struct.unpack(">Q", d[pos + 8:pos + 16])[0]
            if kind == want:
                break
            pos += n
        else:
            raise SystemExit(f"no {want} in {file}")
        path.append(pos)
        end = pos + n
        pos += 16 if want == b"stsd" else 8
    new = boxes(cll)
    d[end:end] = new                                       # at the end of hvc1, after hvcC, colr
    for p in path:
        d[p:p + 4] = struct.pack(">I", struct.unpack(">I", d[p:p + 4])[0] + len(new))
    file.write_bytes(d)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=("hdr", "sdr"))
    ap.add_argument("out", type=Path)
    ap.add_argument("parts", nargs="+")
    ap.add_argument("--size", required=True)
    ap.add_argument("--fps", default="60")
    ap.add_argument("--cll", default="1000,400")
    ap.add_argument("--crf", default="16")
    ap.add_argument("--most", default="60000", help="kbit/s")
    ap.add_argument("--preset", default="fast")
    a = ap.parse_args()
    cll = tuple(round(float(v)) for v in a.cll.split(","))
    hdr = a.kind == "hdr"
    tags = ["bt2020", "smpte2084", "bt2020nc"] if hdr else ["bt709", "iec61966-2-1", "bt709"]
    g, b, r, w, hi, lo = MASTER
    own = (f":hdr10=1:hdr10-opt=1:master-display=G({g[0]},{g[1]})B({b[0]},{b[1]})R({r[0]},{r[1]})WP({w[0]},{w[1]})L({hi},{lo}):max-cll={cll[0]},{cll[1]}" if hdr else "")
    x265 = (f"log-level=warning:keyint=60:min-keyint=60:open-gop=0:bframes=3:repeat-headers=1:aud=1:colorprim={tags[0]}:transfer={tags[1]}:colormatrix={tags[2]}:range=limited:chromaloc=0"
            f":vbv-maxrate={a.most}:vbv-bufsize={a.most}:pools=1:frame-threads=1" + own)
    raw = a.out.with_suffix(".tail.mp4")
    read = subprocess.Popen(["cat", *a.parts], stdout=subprocess.PIPE)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p10le" if hdr else "yuv420p", "-s", a.size, "-r", a.fps, "-i", "-",
                    "-c:v", "libx265", "-preset", a.preset, "-profile:v", "main10" if hdr else "main", "-crf", a.crf, "-x265-params", x265, "-color_primaries", tags[0], "-color_trc", tags[1],
                    "-colorspace", tags[2], "-color_range", "tv", "-tag:v", "hvc1", "-movflags", "+write_colr", str(raw)], stdin=read.stdout, check=True)
    if hdr:
        put_boxes(raw, cll)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-c", "copy", "-tag:v", "hvc1", "-movflags", "+faststart+write_colr", str(a.out)], check=True)
    raw.unlink()
    print(a.out, a.out.stat().st_size)


if __name__ == "__main__":
    main()
