import numpy as np
import pytest

from aquarium.service import panes, views

from .test_views import deployment, pane


def room(tmp_path):
    # two TVs side by side on a west wall, their middles 1.6 m up; the viewer stands 3 m in front
    return deployment(tmp_path, ["a", "b"], {"points": {views.VIEWPOINT: {"at": [3.0, 2.0, 1.5]}}, "appliances": {
        "screen.a": pane([0.0, 1.0, 1.6], [1, 0, 0], (1.65, 0.93)), "screen.b": pane([0.0, 3.0, 1.6], [1, 0, 0], (1.65, 0.93))}})


def test_the_same_windows_as_the_service_gives(tmp_path):
    dep = room(tmp_path)
    p = panes.panes(scale=1.0, eye_back=2.6, eye_drop=0.1, dep=dep)
    w = views.windows(dep, 0.5, 1.0, 2.6, 0.1)
    assert sorted(p) == ["a", "b"]
    for s in p:
        for k in ("eye", "ll", "lr", "ul"):
            assert np.allclose(p[s][k], w[s][k])
        assert p[s]["width"] == pytest.approx(1.65, abs=1e-4) and p[s]["height"] == pytest.approx(1.65 * views.ASPECT, abs=1e-4)     # views.py rounds to 0.01 mm
        assert np.allclose(p[s]["mid"], (p[s]["ll"] + p[s]["lr"]) / 2 + (p[s]["ul"] - p[s]["ll"]) / 2)
        assert p[s]["eye"][2] == pytest.approx(2.6, abs=1e-4)                  # the eye stands in the room; the water is behind the glass


def test_scale_and_views_and_floor(tmp_path):
    dep = room(tmp_path)
    one, big = panes.panes(scale=1.0, dep=dep), panes.panes(scale=1.6, dep=dep)
    assert big["a"]["width"] == pytest.approx(one["a"]["width"] * 1.6, abs=1e-4)
    v = panes.as_views(one)
    assert len(v) == 2 and set(v[0]) == {"ll", "lr", "ul", "eye"} and isinstance(v[0]["ll"], list)
    assert panes.floor(scale=1.0, dep=dep) == pytest.approx(-1.6)
    assert panes.floor(scale=1.6, dep=dep) == pytest.approx(-2.56)


def test_no_placed_screen_has_no_floor(tmp_path):
    dep = deployment(tmp_path, ["a"])
    assert panes.floor(scale=1.0, dep=dep) is None
    assert panes.panes(scale=1.0, dep=dep)["a"]["width"] == pytest.approx(views.WIDTH_M)


def test_a_scene_the_service_knows(tmp_path):
    from aquarium.service import config
    dep = room(tmp_path)
    e = config.EXHIBITS["big-tank"]
    p = panes.panes("big-tank", dep=dep)
    assert np.allclose(p["a"]["eye"], views.windows(dep, 0.5, e.scale, e.eye_back, e.eye_drop)["a"]["eye"])
    with pytest.raises(KeyError):
        panes.panes("no-such-scene", dep=dep)
