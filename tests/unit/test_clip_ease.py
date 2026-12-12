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


def _light_path(path):
    """Each frame's light (routes.clip_ease._light) of a video file."""
    import subprocess
    import numpy as np
    from routes.clip_ease import _light, _probe
    w, h, _ = _probe(str(path))
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return [_light(f) for f in np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3).astype(np.float32)]


def test_a_frame_turned_by_one_is_as_it_is_and_up_never_clips():
    import numpy as np
    from routes.clip_ease import level_curve
    assert np.allclose(level_curve(1.0), np.arange(256))
    assert np.allclose(level_curve(0.5), np.arange(256) / 2)
    up = level_curve(2.0)
    assert up[0] == 0 and abs(up[255] - 255) < 1e-3 and np.all(np.diff(up) >= 0) and abs(up[10] / 10 - 2) < 0.1


def test_a_levelled_transition_holds_its_brightness_on_a_straight_line(tmp_path):
    """A drawn transition that dims and comes back on its way (owner, 11 Dec: "why is s screen fluctuating brightness
    now?"): levelled, its light runs straight from its first frame's to its last's, and the two ends stay as drawn."""
    import subprocess
    from routes.clip_ease import ease_file
    src, plain, level = tmp_path / "in.mp4", tmp_path / "plain.mp4", tmp_path / "level.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=160x96:r=30:d=3", "-vf",
                    "eq=brightness='-0.3*sin(PI*t/3)-0.04*t':eval=frame", "-pix_fmt", "yuv420p", "-crf", "12",
                    str(src)], check=True)
    ease_file(str(src), str(plain), 4.0, 1.0, 0)
    ease_file(str(src), str(level), 4.0, 1.0, 0, level=True)
    a, b = _light_path(plain), _light_path(level)
    grey = lambda x: x ** (1 / 2.2)

    def off_the_line(p):     # the furthest a frame's brightness is from the straight line between the ends
        lo, hi = min(grey(p[0]), grey(p[-1])), max(grey(p[0]), grey(p[-1]))
        return max(max(lo - grey(x), grey(x) - hi, 0) for x in p) / grey(p[0])
    assert off_the_line(a) > 0.15 and off_the_line(b) < 0.02
    assert abs(b[0] - a[0]) < 0.01 * a[0] and abs(b[-1] - a[-1]) < 0.02 * a[-1]
