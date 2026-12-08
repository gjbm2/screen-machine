"""The screen clip's rendered ease (routes/clip_ease.py): starts and ends at rest, never goes back."""
from routes.clip_ease import position, rest_range


def test_eases_from_rest_to_rest_and_never_goes_back():
    ts = [k / 30 for k in range(30 * 30 + 1)]
    p = [position(t, 30, 8) for t in ts]
    assert p[0] == 0 and p[-1] == 1
    assert all(b >= a for a, b in zip(p, p[1:]))
    step = [b - a for a, b in zip(p, p[1:])]
    assert step[0] < step[len(step) // 2] / 100 and step[-1] < step[len(step) // 2] / 100


def test_bigger_movements_rest_longer():
    small, big = rest_range(0.5, [30, 180]), rest_range(20, [30, 180])
    assert small[0] == 30 and small[1] < big[0] and big[1] == 180


def test_a_real_speed_video_keeps_its_frames_between_the_ramps():
    # ease_video's numbers for a 247-frame 48 fps video: the steady part lands on whole source frames at 1 a frame
    n, rate, ri, ro = 247, 48.0, 1.5, 1.75
    play = (n - 1) / rate + (ri + ro) / 2
    xs = [position(k / rate, play, ri, ro) * (n - 1) for k in range(int(round(play * rate)) + 1)]
    steady = xs[int(ri * rate) + 1:int((play - ro) * rate) - 1]
    assert all(abs(x - round(x)) < 1e-6 for x in steady)
    assert all(abs((b - a) - 1) < 1e-6 for a, b in zip(steady, steady[1:]))
    assert xs[0] == 0 and xs[-1] == n - 1


def test_a_loop_joins_itself(tmp_path):
    """loop_crossfade: the file's last frame runs into its first (a sliding gradient, so a jump would show)."""
    import subprocess
    import numpy as np
    from routes.clip_ease import loop_crossfade, _probe
    src, dst = tmp_path / "in.mp4", tmp_path / "out.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=160x96:r=30:d=4",
                    "-pix_fmt", "yuv420p", str(src)], check=True)
    secs = loop_crossfade(str(src), str(dst), 1.0)
    w, h, n = _probe(str(dst))
    assert n == 120 - 30 and abs(secs - 3.0) < 0.05
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(dst), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    f = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3).astype(np.float32)
    steps = [np.abs(b - a).mean() for a, b in zip(f, f[1:])]
    assert np.abs(f[0] - f[-1]).mean() <= max(steps) * 1.2


def test_a_clip_says_which_colours_it_is_in(tmp_path):
    """The eased file is marked BT.601 (as it is encoded): unmarked, a browser takes HD and 4K for BT.709 and the
    clip's colours shift against its still (owner, 8 Dec)."""
    import subprocess
    from routes.clip_ease import loop_crossfade
    src, dst = tmp_path / "in.mp4", tmp_path / "out.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=160x96:r=30:d=2",
                    "-pix_fmt", "yuv420p", str(src)], check=True)
    loop_crossfade(str(src), str(dst), 0.5)
    got = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=color_space,color_range", "-of", "csv=p=0", str(dst)],
                         capture_output=True, text=True, check=True).stdout.strip()
    assert got == "tv,smpte170m"
