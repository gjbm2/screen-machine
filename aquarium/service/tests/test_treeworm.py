"""Christmas tree worms: where they sit, what sends them in, how they come out, and the shape the shader makes of it."""
import json
import math
import shutil

import numpy as np
import pytest

from aquarium.service import config
from aquarium.service import protocol as P
from aquarium.service.views import windows
from aquarium.service.world.terrain import Terrain
from aquarium.service.world.treeworm import CAPACITY, ID, Grid, Reef, Treeworms
from aquarium.service.world.window import Windows

DT = 1 / 60
NOBODY = np.zeros((0, 3)), np.zeros(0), np.zeros(0), np.zeros(0), np.zeros(0), np.zeros(0), np.zeros(0, bool)


def fish(at, yaw=0.0, length=0.35, speed=0.4, menace=0.0, calm=False):
    return (np.array([at], float), np.array([yaw]), np.zeros(1), np.array([length]), np.array([speed]), np.array([menace]), np.array([calm]))


@pytest.fixture(scope="module")
def made_up(tmp_path_factory):
    """Three boulders and a staghorn on flat sand."""
    y = np.arange(-1.5, 1.6, 0.1)[None, :, None] + 1.2
    folder, terrain, objects = tmp_path_factory.mktemp("reef"), Terrain(y + np.zeros((60, 1, 60)), [-3.0, -1.5, -5.5], 0.1, []), []
    for x, z, name, scale in ((-0.7, -2.45, "massive_2", 1.0), (0.2, -2.6, "brain_3", 1.2), (0.9, -3.0, "encrusting_4", 1.0), (-0.36, -2.3, "staghorn_1", 0.4)):
        objects.append(dict(role="coral", kind=name.split("_")[0], asset=f"corals/{name}.glb", at=[x, -1.2, z], up=[0, 1, 0], radius=0.19 * scale, height=0.2 * scale,
                            unreal=dict(rotator_deg=dict(roll=0, pitch=0, yaw=40), scale=scale, location_cm=[0, 0, 0])))
    (folder / "reef.json").write_text(json.dumps({"features": [], "objects": objects}))
    return folder, terrain, Windows()


@pytest.fixture(scope="module", params=["made up", "built"])
def place(request, made_up):
    if request.param == "made up":
        return made_up
    scene = config.built_scene()
    if not (scene / "reef.json").exists():
        pytest.skip("no built scene here")
    v = windows()
    return scene, None, Windows([v["devtest-l"], v["devtest-r"]])


@pytest.fixture(scope="module")
def many(place):
    scene, terrain, w = place
    return place, Treeworms.load(scene, 3, 0.0, w, terrain)


def quiet(made_up, seed=3):
    scene, terrain, w = made_up
    t = Treeworms.load(scene, seed, 0.0, w, terrain)
    t.hid[:], t.goal[:], t.due[:], t.nerve[:] = t.rest, t.rest, np.inf, 1.0
    t.plan = [[] for _ in range(t.n)]
    return t


def run(t, seconds, who=NOBODY, night=0.0):
    out = []
    for k in range(round(seconds / DT)):
        if k % 2:
            t.look(*who)
        t.step(DT, night)
        out.append(t.hid.copy())
    return np.array(out)


def test_they_sit_on_the_corals_own_surface_and_not_in_anything(many):
    (scene, terrain, w), t = many
    reef = Reef(scene)
    assert 12 <= t.n <= CAPACITY and len(set(t.host)) >= 3 and all(reef.corals[h]["kind"] in ("massive", "brain", "encrusting") for h in t.host)
    top = t.foot + t.up * t.H[:, None]
    for i in range(t.n):
        p, way, _ = reef.skin(t.host[i])
        assert np.linalg.norm(p - t.foot[i], axis=1).min() < 1e-6                           # on the skin itself
        near = np.argsort(np.linalg.norm(p - top[i], axis=1))[:8]
        assert np.einsum("ij,ij->i", top[i] - p[near], way[near]).mean() > 0.3 * t.H[i]        # and out of it
        crown = t.foot[i] + 0.75 * t.H[i] * t.up[i]
        assert np.linalg.norm(p - crown, axis=1).min() > 0.6 * t.H[i]                      # with room for its feathers
        assert reef.clear(t.host[i], top[i][None], 0.0)[0]
    assert w.sees(t.foot, 0.02).all() and (t.foot[:, 2] < -0.5).all()
    apart = np.linalg.norm(t.foot[:, None] - t.foot, axis=-1) + np.eye(t.n)
    assert (apart > 0.6 * (t.H[:, None] + t.H)).all()                                      # none in another
    assert len(set(t.form)) >= 5


def test_none_is_in_the_built_rock(many):
    (scene, terrain, _), t = many
    grid = terrain or Grid(scene)
    assert grid.distance(t.foot + t.up * (t.H[:, None] + 0.03)).min() > 0


def test_the_same_seed_gives_the_same_worms_to_the_service_and_the_world(many):
    (scene, terrain, w), t = many
    other = Treeworms.load(scene, 3, 0.8, w, terrain)
    assert (other.rows(9) == t.rows(9)).all()


def test_a_fish_over_them_sends_them_in_at_once_but_not_together(made_up):
    t = quiet(made_up)
    run(t, 1)
    k = int(np.argmax(t.company))
    over = t.eyes[k] + [0, 0.16, 0]
    h = run(t, 0.6, fish(over))
    near = np.linalg.norm(t.eyes - t.eyes[k], axis=1) < 0.05
    assert h[-1][near].min() > 0.95 and near.sum() >= 2
    begun = np.argmax(h > 0.1, axis=0)[near] * DT
    whole = [(np.argmax(h[:, i] > 0.95) - np.argmax(h[:, i] > 0.05)) * DT for i in np.flatnonzero(near)]
    assert max(whole) < 0.16 and begun.max() < 0.25 and np.ptp(begun) > 0
    far = np.linalg.norm(t.eyes - over, axis=1) > 0.9
    assert far.any() and h[-1][far].max() < 0.1


def test_neither_a_far_fish_nor_a_calm_school_nor_a_damsel_over_its_coral_does(made_up):
    t = quiet(made_up)
    k = int(np.argmax(t.company))
    aside = np.array([0.9, 0.3, 0.6])
    for who in (fish(t.eyes[k] + aside), fish(t.eyes[k] + [0, 0.25, 0], length=0.2, calm=True), fish(t.eyes[k] + [0, 0.15, 0], length=0.07, speed=0.05)):
        assert run(t, 1, who)[-1].max() < 0.1, who
    t.night = 0.0
    assert run(t, 0.5, fish(t.eyes[k] + 0.55 * t.sun, length=0.45))[-1][k] > 0.9            # its shadow, half a metre up; its body alone is too far
    t = quiet(made_up)
    run(t, 0.1, night=1.0)
    assert run(t, 0.5, fish(t.eyes[k] + 0.55 * t.sun, length=0.45), night=1.0)[-1][k] < 0.1     # no sun, no shadow


def test_they_come_out_by_degrees_each_in_its_time_and_never_jump(made_up):
    t = quiet(made_up)
    for i in range(t.n):
        t.frighten(i, 3.0)
    h = run(t, 200)
    step = np.diff(h, axis=0)
    assert step.max() < 0.45 and step.min() > -0.035                                       # in: some ticks; out: by degrees
    # it eases: no tick's change differs from the last one's by more than the quickest quintic's own
    assert np.abs(np.diff(step, axis=0)).max() < 5.8 * (DT / 0.07) ** 2 * 1.1
    back = np.array([np.argmax(h[60:, i] < 0.08) * DT for i in range(t.n)])
    assert (back > 6).all() and 20 < np.median(back) < 90 and np.ptp(back) > 25              # most in a minute or so (Pezner 2017: 3 to 100 s)
    assert h[-1].mean() < 0.25


def test_false_alarms_wear_off(made_up):
    t = quiet(made_up)
    k, seen = int(np.argmax(t.company)), []
    t.beside = [[] for _ in range(t.n)]
    over = fish(t.eyes[k] + [0, 0.19, 0])
    for _ in range(8):
        t.hid[:], t.goal[:], t.due[:], t.dread[:], t.moves[:] = 0, 0, np.inf, 0, False
        t.plan = [[] for _ in range(t.n)]
        seen.append((run(t, 0.5, over)[-1] > 0.2).sum())
    assert seen[-1] < 0.75 * seen[0]


def test_at_night_some_stay_in(made_up):
    t = quiet(made_up)
    run(t, 300, night=1.0)
    abed = t.later < 1.0
    assert t.hid[abed].mean() > 0.8 and t.hid[~abed].mean() < 0.3


def test_the_messages(many):
    _, t = many
    rows, ((species, first, rec),) = t.rows(200), t.groups(200)
    assert species == ID and first == 200 and len(rec) == len(rows) == t.n == len(t.who()) and rows["slot"][-1] == 199 + t.n
    q = rec["q"] / 32767
    x, y, z, s = q.T
    up = np.stack([2 * (x * z + s * y), 2 * (y * z - s * x), 1 - 2 * (x * x + y * y)], -1)
    assert np.abs(up - t.up @ P.C.T).max() < 1e-3                                          # the tube along the coral's normal
    assert t.control_list()[0]["capacity"] >= t.n and (rec["phase"] <= 32767).all()


def test_a_scene_without_boulders_has_none(tmp_path, made_up):
    _, terrain, w = made_up
    for scene in ("", tmp_path):
        t = Treeworms.load(scene, 1, 0.0, w, terrain)
        t.look(*fish([0, 0, -2]))
        t.step(DT, 0.0)
        assert t.n == 0 and t.groups(5) == [] and t.control_list() == [] and len(t.rows(0)) == 0 and t.who() == []
    (tmp_path / "reef.json").write_text(json.dumps({"features": [], "objects": [dict(role="coral", kind="massive", asset="", at=[0, -1, -2], up=[0, 1, 0], radius=.3, height=.3)]}))
    assert Treeworms.load(tmp_path, 1, 0.0, w, terrain).n == 0


@pytest.mark.skipif(not shutil.which("g++"), reason="no compiler")
def test_the_shape():
    from aquarium.tools import assets_treeworm as A
    v, f = A.names()
    crown = np.isin(v[:, 2], (A.CROWN, A.STEM))
    assert len(f) < 1100
    before = None
    for hid in np.linspace(0, 1, 41):
        for seed in (0.11, 0.53, 0.97):
            p, n, t = A.pose(v, hid, seed, 1, amp=1.0, angle=1.0)
            assert np.isfinite(p).all() and np.abs(np.linalg.norm(n, axis=1) - 1).max() < 1e-3 and (t >= 0).all() and t.max() < 1.05
            if hid == 0:
                assert 75 < p[crown, 2].max() < 125 and np.ptp(p[crown, 0]) < 220 and p[crown, 2].min() > -14
            if hid == 1:
                assert p[crown, 2].max() < -4                                              # gone, under the coral's face
                assert np.hypot(*p[crown, :2].T).max() < 21                                  # down the tube, not through its wall
                assert p[:, 2].max() < 25
        if before is not None:
            assert np.linalg.norm(p - before, axis=1).max() < 13                            # a fortieth of the way: no corner leaps
        before = p


def test_turned_agrees_with_the_reef():
    from aquarium.service.world.treeworm import turned
    scene = config.built_scene()
    if not (scene / "reef.json").exists():
        pytest.skip("no built scene here")
    objects = [o for o in json.loads((scene / "reef.json").read_text())["objects"] if o.get("kind") == "massive" and "up" in o][:50]
    assert min(turned(o["unreal"]["rotator_deg"])[:, 1] @ o["up"] for o in objects) > math.cos(math.radians(3))
