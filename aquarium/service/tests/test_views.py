import json

import numpy as np
import pytest

import smconfig
from aquarium.service import views


def deployment(tmp_path, screens, space=None, fixtures=None):
    (tmp_path / "lights").mkdir()
    (tmp_path / "publish-destinations.json").write_text(json.dumps([{"id": s, "live": {}} for s in screens]))
    if space is not None:
        (tmp_path / "lights" / "space.added.yaml").write_text(json.dumps(space))
        (tmp_path / "lights" / "fixtures.yaml").write_text(json.dumps({"fixtures": fixtures or {
            f"screen.{s}": {"type": "sm-screen", "screen": s} for s in screens}}))
    return smconfig.Deployment(id="t", dir=tmp_path, manifest={})


def pane(at, normal, size=(2.0, 1.0)):
    return {"at": at, "plane": {"normal": normal, "up": [0, 0, 1], "size": list(size)}}


def frustum(w):
    e, ll, lr, ul = (np.array(w[k]) for k in ("eye", "ll", "lr", "ul"))
    r, u = lr - ll, ul - ll
    r, u = r / np.linalg.norm(r), u / np.linalg.norm(u)
    d = (e - ll) @ np.cross(r, u)
    return [round(float(v / d), 3) for v in ((ll - e) @ r, (lr - e) @ r, (ll - e) @ u, (ul - e) @ u)]


# two screens on the west wall facing east, the first the more northerly: on the viewer's right
WEST = {"appliances": {"screen.n": pane([0, 7.17, 2.11], [1, 0, 0]), "screen.s": pane([0, 3.19, 2.03], [1, 0, 0])}}


def test_no_geometry_is_a_58_degree_window():
    w = views._window(np.zeros(3), np.eye(3), 2.0, np.array([0, -views.EYE_DROP, views.EYE_BACK]) * 2)
    assert w == {"eye": [0.0, -0.3, 2.9], "ll": [-1.6, -0.9, 0.0], "lr": [1.6, -0.9, 0.0], "ul": [-1.6, 0.9, 0.0]}
    l, r, _, _ = frustum(w)
    assert np.degrees(2 * np.arctan(r)) == pytest.approx(57.8, abs=0.2) and l == -r


def test_a_screen_on_any_wall_alone_is_the_same_window(tmp_path):
    got = []
    for i, n in enumerate(([1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0])):
        (tmp_path / str(i)).mkdir()
        dep = deployment(tmp_path / str(i), ["a"], {"appliances": {"screen.a": pane([1, 2, 3], n)}})
        got.append(views.windows(dep, 1.0)["a"])
    assert all(g == got[0] for g in got) and got[0]["ll"] == [-1.6, -0.9, 0.0]


def test_two_screens_share_one_world_and_with_strength_one_eye(tmp_path):
    space = {**WEST, "points": {views.VIEWPOINT: {"at": [3.0, 5.18, 1.6]}}}
    dep = deployment(tmp_path, ["n", "s"], space)
    w = views.windows(dep, 1.0)
    assert w["n"]["eye"] == w["s"]["eye"]
    assert w["n"]["ll"][0] > w["s"]["lr"][0]                            # north is on the right
    assert frustum(w["n"])[:2] == [0.33, 0.997] and frustum(w["s"])[:2] == [-0.997, -0.33]      # app-integration.md 6
    straight = views.windows(dep, 0.0)
    for s in "ns":
        l, r, _, _ = frustum(straight[s])
        assert l == -r
        assert straight[s]["ll"] == w[s]["ll"]                          # the strength moves the eye, never the glass
    half = views.windows(dep, 0.5)
    assert np.allclose(half["n"]["eye"], (np.array(w["n"]["eye"]) + straight["n"]["eye"]) / 2, atol=1e-4)


def test_an_eye_behind_the_glass_is_moved_out(tmp_path):
    dep = deployment(tmp_path, ["n", "s"], {**WEST, "points": {views.VIEWPOINT: {"at": [-1.0, 5.0, 1.6]}}})
    assert views.windows(dep, 1.0)["n"]["eye"][2] == pytest.approx(views.NEAREST_M * views.SCALE)


def test_a_screen_the_room_does_not_place(tmp_path):
    dep = deployment(tmp_path, ["n", "s", "lab"], WEST)
    assert views.windows(dep, 1.0)["lab"]["eye"] == [0.0, -0.3, 2.9]


def test_a_lab_screen_looks_through_the_window_of_the_tv_it_stands_for(tmp_path):
    dep = deployment(tmp_path, ["n", "s", "left", "right", "other"], WEST)
    for d in (ds := json.loads((tmp_path / "publish-destinations.json").read_text())):
        d["live"] = {"left": {"fixture": "screen.s"}, "right": {"fixture": "screen.n"}}.get(d["id"], {})
    alone = {k: v for k, v in views.windows(dep).items() if k in "ns"}
    (tmp_path / "publish-destinations.json").write_text(json.dumps(ds))
    w = views.windows(dep)
    assert w["left"] == w["s"] and w["right"] == w["n"] and w["other"]["ll"] == [-1.6, -0.9, 0.0]
    assert {k: w[k] for k in "ns"} == alone                             # and the TVs' own windows stay where they were


def test_a_room_s_unplaced_screens_stand_side_by_side(tmp_path):
    dep = deployment(tmp_path, ["a", "b", "other"])
    (tmp_path / "rooms.json").write_text(json.dumps({"lab": {"screens": ["a", "b"]}, "x": {"screens": ["other"]}}))
    w = views.windows(dep, 1.0)
    assert w["a"] == w["other"] and w["a"]["eye"] == [0.0, -0.3, 2.9]                  # the first as if it were alone
    assert w["b"]["ll"][0] - w["a"]["lr"][0] == pytest.approx(views.BEZEL_M * views.SCALE) and w["b"]["eye"] == w["a"]["eye"]


@pytest.mark.parametrize("name", smconfig.available())
def test_every_deployment_has_its_windows(name):
    dep = smconfig.load(name)
    got = views.windows(dep)
    assert set(got) == set(smconfig.live_screens(dep))
    for w in got.values():
        l, r, b, t = frustum(w)
        assert r - l > 0.5 and t - b > 0.3


def test_a_scene_with_an_eye_of_its_own(tmp_path):
    dep = deployment(tmp_path, ["n", "s"], space={"appliances": {"n": pane([2, 1, 2], [-1, 0, 0]), "s": pane([2, -1, 2], [-1, 0, 0])}},
                     fixtures={"n": {"type": "sm-screen", "screen": "n"}, "s": {"type": "sm-screen", "screen": "s"}})
    as_ever, own = views.windows(dep, 0.5), views.windows(dep, 0.5, scale=1.0, eye_back=2.0, eye_drop=0.2)
    for s in "ns":
        c = (np.array(own[s]["lr"]) + own[s]["ul"]) / 2
        assert own[s]["eye"][2] - c[2] == pytest.approx(2.0, abs=1e-4) and c[1] - own[s]["eye"][1] == pytest.approx(0.2, abs=1e-4)
        assert own[s]["eye"][0] * views.SCALE == pytest.approx(as_ever[s]["eye"][0], abs=1e-4)      # to the side: as the room says
        assert np.array(own[s]["ll"]) * views.SCALE == pytest.approx(as_ever[s]["ll"], abs=1e-4)


# ---- a scene whose screens look at one place from several sides (a record's `around`)

ABOUT = {"at": [0.5, 0.0, -4.5], "turn": 90.0}
ROOMS = {"den": {"screens": ["n", "s"]}, "hall": {"screens": ["x"]}}


def _parts(w):
    """(eye, the pane's middle, its right and up as they are long)"""
    e, ll, lr, ul = (np.array(w[k]) for k in ("eye", "ll", "lr", "ul"))
    return e, (lr + ul) / 2, lr - ll, ul - ll


def test_two_screens_look_at_one_place_from_two_sides(tmp_path):
    dep = deployment(tmp_path, ["n", "s", "x"], WEST)
    (tmp_path / "rooms.json").write_text(json.dumps(ROOMS))
    kw = dict(strength=0.0, scale=1.0, eye_back=1.1, eye_drop=0.3)
    flat, w, at = views.windows(dep, **kw), views.windows(dep, **kw, around=ABOUT), np.array(ABOUT["at"])
    assert list(w) == list(flat)
    ways = {}
    for s in w:
        (e0, m0, r0, u0), (e, m, r, u) = _parts(flat[s]), _parts(w[s])
        into = np.cross(u, r) / np.linalg.norm(np.cross(u, r))
        ways[s] = np.degrees(np.arctan2(into[0], -into[2]))
        assert np.allclose(at, m + into * 4.5, atol=1e-4)                                      # straight out from the pane's middle, and as far off as `at` is behind the wall
        assert np.allclose([np.linalg.norm(r), np.linalg.norm(u)], [np.linalg.norm(r0), np.linalg.norm(u0)], atol=1e-4) and abs(u[0]) + abs(u[2]) < 1e-9
        assert np.allclose([(e - m) @ v / np.linalg.norm(v) for v in (r, u, into)], [(e0 - m0) @ v / np.linalg.norm(v) for v in (r0, u0, np.cross(u0, r0))], atol=1e-4)     # the eye where it was before the glass
        assert frustum(w[s]) == pytest.approx(frustum(flat[s]), abs=2e-3)
    assert ways["s"] == pytest.approx(45, abs=0.01) and ways["n"] == pytest.approx(-45, abs=0.01)      # the viewer's left one stands to the left and looks right
    assert ways["x"] == pytest.approx(0, abs=0.01)                                             # alone in its room: straight on


def test_three_in_a_row_and_a_lab_s_two(tmp_path):
    dep = deployment(tmp_path, ["n", "s", "l", "r", "p", "q", "z"], WEST)
    ds = json.loads((tmp_path / "publish-destinations.json").read_text())
    for d in ds:
        d["live"] = {"l": {"fixture": "screen.s"}, "r": {"fixture": "screen.n"}}.get(d["id"], {})
    (tmp_path / "publish-destinations.json").write_text(json.dumps(ds))
    (tmp_path / "rooms.json").write_text(json.dumps({"den": {"screens": ["n", "s"]}, "lab": {"screens": ["r", "l"]}, "long": {"screens": ["p", "q", "z"]}}))
    w = views.windows(dep, 0.0, around=ABOUT)
    assert w["l"] == w["s"] and w["r"] == w["n"] and w["l"] != w["r"]
    way = {s: round(float(np.degrees(np.arctan2(-r[2], r[0])))) for s in w for r in [_parts(w[s])[2]]}
    assert [way[s] for s in "pqz"] == [-90, 0, 90]
    assert _parts(w["p"])[1][0] < _parts(w["q"])[1][0] < _parts(w["z"])[1][0]


@pytest.mark.parametrize("name", smconfig.available())
def test_a_scene_that_does_not_ask_for_it_keeps_its_windows(name, monkeypatch):
    from aquarium.service import config
    dep = smconfig.load(name)
    monkeypatch.setattr(views, "_around", lambda *a, **k: pytest.fail("turned"))
    for e in config.EXHIBITS.values():
        if e.around is None:
            assert views.windows(dep, 0.5, e.scale, e.eye_back, e.eye_drop, e.around) == views.windows(dep, 0.5, e.scale, e.eye_back, e.eye_drop)
