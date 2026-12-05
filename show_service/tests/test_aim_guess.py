# space.guess_pose, taught_near and circle_at (the Lights page's Aim the spots): known answers from a pose made up
# here, the mirror image two places can't tell apart, a bad sample, and the drawing room's own taught places (PC22,
# 4 Dec; gigbar-setup-kit/drawing-room-snapshot) where three places nearly in one plane gave a mirror guess 94° off.
from __future__ import annotations

import math
import random

import pytest

from show_service import space as sp

RANGES = ((-270.0, 270.0), (-135.0, 135.0))
BAR = (4.0, 1.0, 2.4)                                   # where the room says it hangs
PLACES = [(2.5, 5.0, 0.0), (0.0, 10.0, 0.0), (0.0, 10.0, 5.0), (0.0, 0.0, 5.0), (2.9, 1.1, 1.0)]
FRESH = [(5.0, 5.0, 4.5), (0.0, 0.0, 0.0), (1.5, 5.2, 1.2)]


def _pose(at=BAR, yaw=200.0, ps=1) -> dict:
    from scipy.spatial.transform import Rotation
    rot = (Rotation.from_euler("z", math.radians(yaw)) * Rotation.from_euler("x", math.pi)).as_rotvec()
    return {"at": list(at), "rot": [float(x) for x in rot], "tilt_offset_deg": 0.0, "pan_sign": ps, "tilt_sign": 1,
            "rms_deg": 0.0, "worst_deg": 0.0, "samples": 0, "solved_at": ""}


def _teach(pose, pts, rng=None, noise=0.0):
    out = []
    for i, q in enumerate(pts):
        a = sp.aim(pose, q, current=(0.0, 0.0), pan_range=RANGES[0], tilt_range=RANGES[1])
        assert a["reachable"]
        j = (lambda: rng.gauss(0, noise)) if rng else (lambda: 0.0)
        out.append({"pan": a["pan"] + j(), "tilt": a["tilt"] + j(), "point": f"p{i}", "at": list(q), "t": ""})
    return out


def _off(pose, guess, q) -> float:
    """The angle between where the guess's aim at q puts the true light's beam and q itself."""
    a = sp.aim(guess, q, current=(0.0, 0.0), pan_range=RANGES[0], tilt_range=RANGES[1])
    return sp._angle_deg(sp.beam_dir(pose, a["pan"], a["tilt"]), sp._sub(q, tuple(pose["at"])))


@pytest.mark.parametrize("ps", [1, -1])
def test_known_pose_comes_back_and_aims_at_new_places(ps):
    truth = _pose(ps=ps)
    for pts in ([PLACES[0], PLACES[1], PLACES[3]], PLACES):
        g = sp.guess_pose(_teach(truth, pts), at=BAR)
        assert g["why"] is None and g["samples"] == len(pts)
        assert g["rms_deg"] < 0.05 and g["mirror_rms_deg"] > g["rms_deg"] + sp.GUESS_MIRROR_MARGIN_DEG
        pose = g["pose"]
        assert pose["pan_sign"] == ps and pose["tilt_offset_deg"] == 0.0 and math.dist(pose["at"], BAR) < 0.01
        for q in FRESH:
            assert _off(truth, pose, q) < 0.2


def test_a_place_off_by_a_little_still_guesses_close():
    truth = _pose()
    rng = random.Random(3)
    g = sp.guess_pose(_teach(truth, PLACES, rng, noise=0.5), at=(4.2, 0.85, 2.5))   # the map 25 cm out, aim by eye
    assert g["pose"] is not None and g["rms_deg"] < 3.0
    for q in FRESH:
        assert _off(truth, g["pose"], q) < 4.0


def test_two_places_are_never_enough_and_their_mirror_fits_as_well():
    truth = _pose()
    two = _teach(truth, PLACES[:2])
    g = sp.guess_pose(two, at=BAR)
    assert g["pose"] is None and g["why"] == "need_more" and g["samples"] == 2
    # forced to try with two: the pan turning the other way fits them just as well, so there's still no guess
    g = sp.guess_pose(two, at=BAR, min_samples=2)
    assert g["pose"] is None and g["why"] == "mirror"
    assert abs(g["mirror_rms_deg"] - g["rms_deg"]) < sp.GUESS_MIRROR_MARGIN_DEG
    assert sp.guess_pose([], at=BAR)["why"] == "need_more"


def test_three_places_in_a_plane_with_the_light_give_no_guess():
    # the dance floor, the NW floor corner and the NW ceiling corner all lie close to one plane through the light
    g = sp.guess_pose(_teach(_pose(), PLACES[:3]), at=BAR)
    assert g["pose"] is None and g["why"] == "mirror" and g["rms_deg"] < 0.05


def test_no_place_in_the_room_no_guess():
    g = sp.guess_pose(_teach(_pose(), PLACES[:3]), at=None)
    assert g["pose"] is None and g["why"] == "no_place"


def test_a_bad_sample_shows_as_the_worst():
    truth = _pose()
    s = _teach(truth, PLACES)
    s[2] = dict(s[2], pan=s[2]["pan"] + 25.0)            # pointed at the wrong place
    g = sp.guess_pose(s, at=BAR)
    assert g["pose"] is not None and g["worst_index"] == 2
    assert g["errors_deg"][2] == max(g["errors_deg"]) and g["worst_deg"] > 8.0
    assert g["errors_deg"][2] > 2 * sorted(g["errors_deg"])[-2]
    clean = sp.guess_pose(s[:2] + s[3:], at=BAR)          # without it: back on the truth
    assert clean["rms_deg"] < 0.05


# The drawing room's bar A spot 2 (PC22, 4 Dec): its taught places, and its bar's place.
A_SPOT2_AT = [4.9204, 0.6868, 2.37]
A_SPOT2 = [{"point": "dance-floor", "pan": -78.7, "tilt": 95.2, "at": [2.5, 5.0, 0.0]},
           {"point": "nw-floor", "pan": -81.9, "tilt": 104.9, "at": [0.0, 10.0, 0.0]},
           {"point": "nw-ceiling", "pan": -83.1, "tilt": 127.1, "at": [0.0, 10.0, 5.0]},
           {"point": "sw-ceiling", "pan": -149.5, "tilt": 135.0, "at": [0.0, 0.0, 5.0]}]
# Bar B spot 2: five places; the kit's csolve.py guessed these (and the owner checked them by eye).
B_SPOT2_AT = [4.0796, 9.6868, 2.37]
B_SPOT2 = [{"point": "dance-floor", "pan": 81.6, "tilt": -69.3, "at": [2.5, 5.0, 0.0]},
           {"point": "piano-lid", "pan": 71.3, "tilt": -91.6, "at": [2.88, 1.12, 1.0]},
           {"point": "nw-floor", "pan": 148.6, "tilt": -66.8, "at": [0.0, 10.0, 0.0]},
           {"point": "nw-ceiling", "pan": 156.1, "tilt": -128.2, "at": [0.0, 10.0, 5.0]},
           {"point": "sw-ceiling", "pan": 84.8, "tilt": -112.2, "at": [0.0, 0.0, 5.0]}]


def test_the_drawing_room_three_in_a_plane_give_no_guess():
    # dance floor, NW floor, NW ceiling: nearly one plane through the light. Unrefused, the best fit put sw-ceiling
    # 94° off; the mirror fits within 0.2° of it, so there's no guess.
    g = sp.guess_pose(A_SPOT2[:3], at=A_SPOT2_AT)
    assert g["pose"] is None and g["why"] == "mirror"
    g = sp.guess_pose(A_SPOT2, at=A_SPOT2_AT)                # the fourth place settles it
    assert g["pose"] is not None and g["rms_deg"] < 10


def test_the_drawing_room_guesses_match_the_kit():
    g = sp.guess_pose(B_SPOT2, at=B_SPOT2_AT)
    assert g["pose"] is not None and g["rms_deg"] == pytest.approx(3.17, abs=0.05)
    cur = (B_SPOT2[0]["pan"], B_SPOT2[0]["tilt"])
    for q, (pan, tilt) in (([0.0, 0.0, 0.0], (84.0, -85.5)), ([5.0, 5.0, 4.5], (45.9, -118.8))):
        a = sp.aim(g["pose"], q, current=cur, pan_range=RANGES[0], tilt_range=RANGES[1])
        assert a["reachable"] and a["pan"] == pytest.approx(pan, abs=0.5) and a["tilt"] == pytest.approx(tilt, abs=0.5)


def test_taught_near_takes_the_branch_of_the_nearest_place():
    truth = _pose()
    s = _teach(truth, PLACES)
    s[0] = dict(s[0], pan=s[0]["pan"] + 360.0) if s[0]["pan"] < -90 else dict(s[0], pan=s[0]["pan"] - 360.0)
    near = sp.taught_near(truth, s, (2.6, 5.1, 0.0))        # next to the first place
    assert near == (s[0]["pan"], s[0]["tilt"])
    assert sp.taught_near(truth, s, (0.1, 9.9, 4.9)) == (s[2]["pan"], s[2]["tilt"])
    assert sp.taught_near(truth, [], (0, 0, 0)) is None


def test_circle_at():
    c = (2.5, 5.0, 0.0)
    assert sp.circle_at(c, 1.2, 0.0, 8.0) == pytest.approx((3.7, 5.0, 0.0))
    assert sp.circle_at(c, 1.2, 2.0, 8.0) == pytest.approx((2.5, 6.2, 0.0))         # a quarter lap: north
    assert sp.circle_at(c, 1.2, 0.0, 8.0, 0.25) == pytest.approx(sp.circle_at(c, 1.2, 2.0, 8.0))
    assert sp.circle_at(c, 1.2, 8.0, 8.0) == pytest.approx(sp.circle_at(c, 1.2, 0.0, 8.0))
