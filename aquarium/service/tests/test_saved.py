"""The world that is built once and read back (world/saved.py). That the real one goes on tick for tick the same: test_small_animals.py."""
import pickle

import pytest

from aquarium.service.world import saved, settled


class Tank:
    made = 0

    def __init__(self, scene_dir, seed, views, night=0.0):
        Tank.made += 1
        self.seed, self.ticks, self.warmed = seed, 0, 0

    def warm(self):
        self.warmed += 1

    def step(self):
        self.ticks += 1

    def message(self, seq, time):
        return b""


class Cold:
    def __init__(self, *a, **k):
        Tank.made += 1


@pytest.fixture
def scene(monkeypatch, tmp_path):
    monkeypatch.setattr(saved, "KEPT", tmp_path / "kept")
    monkeypatch.setattr(Tank, "made", 0)
    (tmp_path / "scene").mkdir()
    (tmp_path / "scene" / "reef.json").write_text("one")
    return tmp_path / "scene"


def test_it_is_built_again_only_for_what_it_was_made_from(scene, monkeypatch):
    name = "aquarium.service.world.sim:World"
    get = lambda seed=1, views=None, night=0.0: saved.world(name, Tank, scene, seed, views, night)
    assert saved.lacking(name, Tank, scene, 1, None, 0.0)
    get()
    w = get()
    assert Tank.made == 1 and (w.seed, w.ticks, w.warmed) == (1, 0, 0), "read back, and not moved by the warming up"
    assert saved.lacking(name, Tank, scene, 1, None, 0.0), "the service's own list of the small ones"
    monkeypatch.setattr(settled, "load", lambda *a, **k: ["them"])
    assert saved.small(scene, 1, None) == ["them"] and not saved.lacking(name, Tank, str(scene), 1, None, 0.0)
    for k, other in enumerate(({"seed": 2}, {"views": [{"eye": [0, 0, 1]}]}, {"night": 1.0}), 2):
        get(**other)
        assert Tank.made == k
    (scene / "reef.json").write_text("another")
    get()
    assert Tank.made == 5


def test_whatever_is_wrong_with_the_file_it_is_built(scene, monkeypatch):
    name = "aquarium.service.world.sim:World"
    saved.world(name, Tank, scene, 1, None, 0.0)
    file, = saved.KEPT.iterdir()
    file.write_bytes(file.read_bytes()[:9])
    assert saved.world(name, Tank, scene, 1, None, 0.0).seed == 1 and Tank.made == 2
    assert pickle.loads(file.read_bytes()).seed == 1        # and whole again
    (scene.parent / "a file").write_text("")
    monkeypatch.setattr(saved, "KEPT", scene.parent / "a file")
    assert saved.world(name, Tank, scene, 1, None, 0.0).seed == 1 and Tank.made == 3
    assert saved.world(name, Tank, scene / "nowhere", 1, None, 0.0).seed == 1 and not saved.lacking(name, Tank, scene / "nowhere", 1, None, 0.0)


def test_a_world_that_cannot_be_warmed_is_always_built(scene):
    for _ in range(2):
        saved.world("aquarium.service.world.sim:World", Cold, scene, 1, None, 0.0)
    assert Tank.made == 2 and not saved.KEPT.exists()


def test_the_code_it_was_made_from():
    names = {f.stem for f in saved.sources("aquarium.service.world.sim")}
    assert {"sim", "settled", "shoal", "shoal_core", "watchman", "hawkfish", "perches", "kicks", "protocol", "window"} <= names
    assert not {"jellies", "kelp", "bigtank", "home_reef"} & names      # somebody at work on another scene does not cost this one its start
    files = {f.name for f in saved.scene_files(saved.sources("aquarium.service.world.sim"))}
    assert {"species.json", "day.yaml", "moray.json", "coral_tops.npz"} <= files
    assert not {"kelp.json", "big-tank.json", "home-reef.json", "open-ocean.json"} & files


def test_a_scene_that_says_so_is_kept_beside_the_reefs(scene):
    class Scene(Cold):
        kept = True

    globals()["Scene"], Scene.__qualname__ = Scene, "Scene"
    name = "aquarium.service.world.cast:World"
    for _ in range(2):                                              # read back the second time; it has no step(), so it does not live
        saved.world(name, Scene, scene, 1, None, 0.0)
    assert Tank.made == 2 and [f.name.rpartition("-")[0] for f in saved.KEPT.iterdir()] == ["scene-cast"]


def test_what_is_lacking_for_the_reef_and_for_one_never_kept(scene):
    assert saved.lacking("aquarium.service.world.cast:World", Cold, scene, 1, None, 0.0) is None
    assert saved.lacking("aquarium.service.world.sim:World", Tank, scene, 1, None, 0.0).name.startswith("world-")
