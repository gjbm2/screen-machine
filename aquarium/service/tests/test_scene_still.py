"""The picture step of a scene (aq_scene.Scene.still, tools/scene_still.py): what ended the Unreal session on 24 Dec, 21:57."""
import builtins
import io
import sys

import pytest

from aquarium.tools import scene_still, unreal_dry, unreal_jobs


TRIAL = "/Game/Aquarium/OpenOcean/SomeTrial"                      # a level whose name is not its scene's


@pytest.fixture
def ocean(monkeypatch):
    modules, path, opens = dict(sys.modules), list(sys.path), (builtins.open, io.open)
    u, rec = unreal_dry.stand_in()
    try:
        m = unreal_dry.load("aq_open_ocean", rec)
        monkeypatch.setattr(m, "TRIAL", TRIAL)
        yield u, u.get_editor_subsystem.return_value.get_editor_world.return_value, m, str(rec.tmp)
    finally:                                                                 # the stand-in guards every open() and answers for `unreal`: no other test may meet it
        builtins.open, io.open = opens
        sys.path[:] = path
        for k in [k for k in sys.modules if k not in modules or k == "unreal"]:
            sys.modules.pop(k)


def test_a_picture_names_the_level_that_is_open_not_the_scene(ocean):
    u, world, m, tmp = ocean
    world.get_path_name.return_value = TRIAL + ".SomeTrial"
    m.still(tmp)
    asked = [c.args[0] for c in u.SoftObjectPath.call_args_list if c.args and str(c.args[0]).startswith("/Game/Aquarium/OpenOcean/SomeTrial.")]
    assert asked == [TRIAL + ".SomeTrial"]


def test_no_render_begins_in_a_level_of_another_name(ocean):
    u, world, m, tmp = ocean
    world.get_path_name.return_value = TRIAL + ".OpenOcean"
    with pytest.raises(RuntimeError, match="no picture"):
        m.still(tmp)
    assert not u.MoviePipelinePIEExecutor.called


def test_no_level_is_opened_while_unreal_plays(monkeypatch, capsys):
    says = [False, False, True]
    monkeypatch.setattr(scene_still.us, "session", lambda body: says.pop(0))
    assert scene_still.at_rest(wait=0) and not says
    monkeypatch.setattr(scene_still.us, "session", lambda body: False)
    assert not scene_still.at_rest(tries=3, wait=0)
    assert unreal_jobs.STUCK in capsys.readouterr().out                      # by this line the queue's runner knows that the session must be started again
