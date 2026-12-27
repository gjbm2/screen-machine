"""One record file a scene (aquarium/exhibits/): what the service reads from them, and that one scene's bad file never stops another."""
from __future__ import annotations

from aquarium.service import config, views
from aquarium.service.world import EVENTS
from aquarium.service.world import bigtank


def test_the_repo_s_own_records():
    found, left_out = config.load_exhibits()
    assert left_out == {} and list(found)[0] == config.DEFAULT and found == config.EXHIBITS
    reef, tank = found["reef"], found["big-tank"]
    assert reef == config._REEF                                     # the built-in one, used if the file is lost, says the same
    assert reef.events == EVENTS and reef.scale == views.SCALE and reef.day == "day.yaml" and reef.eye_back is None
    assert tank.world == "aquarium.service.world.bigtank:World" and tank.events == bigtank.EVENTS and tank.scale == 1.0 and tank.day is None
    assert (tank.eye_back, tank.eye_drop, tank.eye_strength) == (1.5, 0.065, 0.0)         # somebody just in front of each screen, not the room's one eye
    for e in found.values():                                         # every world and cast named is there to import
        for ref in (e.world, e.cast):
            module, name = ref.split(":")
            assert hasattr(__import__(module, fromlist=[name]), name), ref


def test_a_new_scene_is_a_file(tmp_path):
    (tmp_path / "pond.yaml").write_text("map: /Game/Aquarium/Pond\nlabel: the pond\nevents: [frog, heron]\nfiles: [pond.json]\nscale: 2\neye_back: 1.5\neye_drop: 0.1\neye_strength: 0.0\n")
    (tmp_path / "reef.yaml").write_text("map: /Game/Aquarium/Reef\nscale: aquarium.service.views:SCALE\nevents: aquarium.service.world:EVENTS\n")
    found, left_out = config.load_exhibits(tmp_path)
    assert left_out == {} and list(found) == ["reef", "pond"]
    pond = found["pond"]
    assert pond == config.Exhibit("pond", "/Game/Aquarium/Pond", "the pond", events=("frog", "heron"), files=("pond.json",), scale=2.0, eye_back=1.5, eye_drop=0.1, eye_strength=0.0)
    assert pond.world == config._REEF.world and pond.day is None
    assert found["reef"].scale == views.SCALE and found["reef"].events == EVENTS


def test_a_scene_may_be_seen_from_in_front_of_each_screen(monkeypatch):
    """eye_strength 0: each window's eye is square to its own middle; a scene that says nothing keeps the service's own setting."""
    from aquarium.service import __main__ as M, panes
    asked = []
    monkeypatch.setattr(M.views, "windows", lambda **k: asked.append(k["strength"]) or {})
    svc = M.Service(config.parse(["--port", "1", "--link-port", "1", "--engine", "fake", "--eye-strength", "0.7"]))
    svc.exhibit = config.Exhibit("pond", "/Game/Aquarium/Pond", eye_strength=0.0)
    svc.windows()
    svc.exhibit = config._REEF
    svc.windows()
    assert asked[-2:] == [0.0, 0.7]
    monkeypatch.undo()
    monkeypatch.setitem(config.EXHIBITS, "pond", config.Exhibit("pond", "/Game/Aquarium/Pond", scale=1.0, eye_back=1.5, eye_drop=0.065, eye_strength=0.0))
    for p in panes.panes("pond").values():
        off = p["eye"] - p["mid"]
        assert abs(off @ (p["lr"] - p["ll"])) < 1e-6 and abs((off @ off) ** 0.5 - (1.5 ** 2 + 0.065 ** 2) ** 0.5) < 1e-6


def test_a_scene_may_be_drawn_finer_than_the_others(tmp_path):
    from aquarium.service import __main__ as M
    (tmp_path / "fine.yaml").write_text("map: /Game/Aquarium/Fine\nlines: 1440\nsize: 3840x2160\nrender: {r.VolumetricFog: 0}\n")
    (tmp_path / "odd.yaml").write_text("map: /Game/Aquarium/Odd\nrender: {r.Nanite: 0}\n")           # nothing would put it back
    found, left_out = config.load_exhibits(tmp_path)
    assert list(left_out) == ["odd.yaml"] and found["fine"].render == {"r.VolumetricFog": 0}
    svc = M.Service(config.parse(["--port", "1", "--link-port", "1", "--engine", "fake"]))
    assert svc.resolution(1440) == svc.opts.resolution == 0.5
    svc.exhibit = found["fine"]
    assert [round(svc.resolution(h), 3) for h in (720, 1440, 2160)] == [1.0, 1.0, 0.667]


def test_a_scene_may_be_looked_at_from_several_sides(tmp_path, monkeypatch):
    from aquarium.service import __main__ as M, panes
    (tmp_path / "ring.yaml").write_text("map: /Game/Aquarium/Ring\naround: {at: [0, 0, -4.5], turn: 90}\n")
    for k, bad in enumerate(("{at: [0, 0], turn: 90}", "{at: [0, 0, 2], turn: 90}", "{at: [0, 0, -4], turn: 0}", "{at: [0, 0, -4]}", "{at: [0, 0, -4], turn: 90, by: 2}", "90")):
        (tmp_path / f"bad{k}.yaml").write_text(f"map: /Game/Aquarium/Bad\naround: {bad}\n")
    found, left_out = config.load_exhibits(tmp_path)
    assert len(left_out) == 6 and all("around is" in why for why in left_out.values())
    assert found["ring"].around == {"at": [0.0, 0.0, -4.5], "turn": 90.0} and found["reef"].around is None
    svc = M.Service(config.parse(["--port", "1", "--link-port", "1", "--engine", "fake"]))
    asked = []
    monkeypatch.setattr(M.views, "windows", lambda **k: asked.append(k["around"]) or {})
    for name in ("ring", "reef"):
        svc.exhibit = found[name]
        svc.windows()
    assert asked == [found["ring"].around, None]
    monkeypatch.undo()
    monkeypatch.setitem(config.EXHIBITS, "ring", found["ring"])                  # a world's or a film's own windows are the service's
    p, w = panes.panes("ring"), views.windows(strength=0.5, scale=1.0, around=found["ring"].around)
    assert all(p[s]["eye"].tolist() == w[s]["eye"] for s in w)


def test_what_a_scene_changes_is_put_back_for_the_next():
    from aquarium.service import __main__ as M
    svc = M.Service(config.parse(["--port", "1", "--link-port", "1", "--engine", "fake"]))
    usual, own = config.quality()[svc.opts.quality], config.EXHIBITS["jellies"].render
    seen = []
    for name in ("reef", "big-tank", "jellies", "reef", "jellies"):
        svc.exhibit = config.EXHIBITS[name]
        seen.append(svc.engines[0]._render())
        if name != "jellies":
            assert svc.resolution(1440) == svc.opts.resolution
    assert seen[0] == seen[1] == usual and list(seen[0]) == list(usual)            # a scene that says nothing: just what it was
    assert own and all(seen[2][k] == seen[4][k] == v for k, v in own.items())
    assert seen[3] == {**usual, **{k: v for k, v in config.put_back().items() if k in own}}     # only what the scene before had changed


def test_a_bad_file_is_left_out_and_the_rest_stand(tmp_path, caplog):
    (tmp_path / "good.yaml").write_text("map: /Game/Aquarium/Good\n")
    (tmp_path / "typo.yaml").write_text("map: /Game/Aquarium/Typo\nscael: 2\n")
    (tmp_path / "nomap.yaml").write_text("label: nothing to open\n")
    (tmp_path / "broken.yaml").write_text("map: [unclosed\n")
    (tmp_path / "noname.yaml").write_text("map: /Game/Aquarium/X\nevents: aquarium.service.world:NOT_THERE\n")
    (tmp_path / "notes.txt").write_text("not a record")
    found, left_out = config.load_exhibits(tmp_path)
    assert list(found) == ["reef", "good"] and found["reef"] is config._REEF        # no reef file: the built-in one, first
    assert sorted(left_out) == ["broken.yaml", "nomap.yaml", "noname.yaml", "typo.yaml"]
    assert "scael" in left_out["typo.yaml"] and "map" in left_out["nomap.yaml"]
    assert sum("left out" in r.message for r in caplog.records) == 4
