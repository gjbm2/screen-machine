"""The reef by its hours: a still at each setting of the scene's daylight, lit as the service would light it.

    flock /tmp/aquarium-unreal.lock taskset -c 14-19 nice -n 19 ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.day_stills 0.7 0.45 0.2 0.1 0.0
    ... day_stills 0.0 --name try2 --size 1280x720 --t 20       # night_try2_000
    ... day_stills --hour 18.6 6.2                              # by the reef's own clock instead: night_h1860
    ... day_stills 0.7 --screen devtest-l                       # what that screen shows: night_070_devtest-l
    ... day_stills 0.45 --frames 120 --mp4                      # a clip, in renders/clips
    ... day_stills 0.7 --breeze 0 0.5 1                         # in a calm, as usual, in a stiff breeze: night_070_b100

The light is what daylight.py makes of day.yaml, put into the play world of the render only: the level and the map are not
touched. The animals are the service's own, in their night if it is one. Needs the running session (unreal_server start).
"""
from __future__ import annotations

import argparse
import json

import yaml

from aquarium.service import breeze, views
from aquarium.service.daylight import Day
from aquarium.tools import unreal_run as ur
from aquarium.tools import unreal_server as us
from aquarium.tools.common import AQ, renders

# What the plug-in's SMParams.cpp does with each path, in the editor's Python, once a frame while a play world is there
LIGHT = '''
import unreal
LIGHT = {light!r}
BUILT = {built!r}
if getattr(unreal, "_aq_day", None):
    unreal.unregister_slate_pre_tick_callback(unreal._aq_day)
    unreal._aq_day = None

m = unreal.load_asset("/Game/Aquarium/MPC_Aquarium")        # now: in play the editor's library loads nothing
names = [str(p.get_editor_property("parameter_name")) for p in m.get_editor_property("vector_parameters")]

def lit(dt, seen=dict(world=None), m=m, names=names):
    w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
    if not w:
        return
    of = lambda c: unreal.GameplayStatics.get_all_actors_of_class(w, c)
    if seen["world"] != w.get_path_name():
        suns, skies, grades = of(unreal.DirectionalLight), of(unreal.SkyLight), of(unreal.PostProcessVolume)
        if not (suns and skies and grades):
            return
        seen["world"] = w.get_path_name()
        sun, sky = suns[0].get_component_by_class(unreal.DirectionalLightComponent), skies[0].get_component_by_class(unreal.SkyLightComponent)
        sun.set_intensity(LIGHT["sun.intensity"])
        sun.set_volumetric_scattering_intensity(LIGHT.get("sun.shafts", 3.4))
        sun.set_light_color(unreal.LinearColor(*LIGHT["sun.color"], 1), True)
        x, y, z = LIGHT["sun.dir"]
        suns[0].set_actor_rotation(unreal.MathLibrary.make_rot_from_x(unreal.Vector(z, -x, -y)), False)
        sky.set_intensity(LIGHT["sky.intensity"])
        sky.set_light_color(unreal.LinearColor(*LIGHT.get("sky.color", (1, 1, 1)), 1))
        s = grades[0].get_editor_property("settings")
        s.set_editor_property("override_auto_exposure_bias", True)
        s.set_editor_property("auto_exposure_bias", LIGHT["exposure.bias"])
        grades[0].set_editor_property("settings", s)
        unreal.log("AQ: the light is set: %s" % LIGHT)
    x, y, z = LIGHT["sun.dir"]
    vec = dict(Sun=(-z, x, y, LIGHT["sun.intensity"] / BUILT["sun.intensity"]), SunColor=(*LIGHT["sun.color"], 1.0),
               Sky=(*(a * b for a, b in zip(LIGHT.get("sky.color", (1, 1, 1)), LIGHT.get("water.color", (1, 1, 1)))), LIGHT["sky.intensity"] / BUILT["sky.intensity"]))
    for n, v in vec.items():
        if n in names:
            unreal.MaterialLibrary.set_vector_parameter_value(w, m, n, unreal.LinearColor(*v))
    for p, v in LIGHT.items():
        if p.startswith("mpc."):
            unreal.MaterialLibrary.set_scalar_parameter_value(w, m, p[4:], v)

unreal._aq_day = unreal.register_slate_pre_tick_callback(lit)
'''
OPEN = '''
import unreal
if "Aquarium/Reef" not in unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name():
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Aquarium/Reef")      # a new session has none open
'''
VIEW = '''
import unreal
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
actors.destroy_actors([a for a in actors.get_all_level_actors() if isinstance(a, unreal.CineCameraActor)])
aq_level.camera(aq_level.Stage(), {cam!r})
'''
SEA = "import unreal\nfor k, v in {cvars!r}.items():\n    unreal.SystemLibrary.execute_console_command(None, '%s %s' % (k, v))"
DARK = '''
import unreal
if getattr(unreal, "_aq_day", None):
    unreal.unregister_slate_pre_tick_callback(unreal._aq_day)
    unreal._aq_day = None
'''


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("daylight", type=float, nargs="*", help="the scene's daylight, 0 to 1")
    ap.add_argument("--hour", type=float, nargs="*", default=[], help="the reef's hour, 0 to 24")
    ap.add_argument("--screen", help="through this live screen's window; default: straight on")
    ap.add_argument("--name", default="", help="goes into the folder's name")
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--percent", type=float, default=60)
    ap.add_argument("--quality", default="laptop")
    ap.add_argument("--frames", type=int, default=1)
    ap.add_argument("--warmup", type=int, default=60)
    ap.add_argument("--t", type=float, default=30, help="how long the animals have been swimming, seconds")
    ap.add_argument("--no-fish", action="store_true")
    ap.add_argument("--mp4", action="store_true")
    ap.add_argument("--breeze", type=float, nargs="*", default=[], help="0 glassy calm to 1 steep waves (service/breeze.py)")
    ap.add_argument("--day", default=str(AQ / "scene" / "day.yaml"), help="another day.yaml, to try numbers")
    a = ap.parse_args()
    if not us.running():
        raise SystemExit("the build session is not running")
    ur.sync_project()
    if not us.show(us.call(OPEN)):
        raise SystemExit(1)
    wanted = []
    for v in a.daylight:
        day = Day(yaml.safe_load(open(a.day)))
        day.follow(v)
        wanted.append((f"{round(v * 100):03d}", day.goal()))
    wanted += [(f"h{round(h * 100):04d}", h) for h in a.hour]
    if a.screen:
        view = {k: [float(x) for x in v] for k, v in views.windows()[a.screen].items()}
    else:
        view = ur.default_view()
    if not us.session(VIEW.format(cam=json.loads(json.dumps(ur.camera(view), default=float)))):
        raise SystemExit(1)
    for (tag, hour), wind in ((w, b) for w in wanted for b in a.breeze or [None]):
        day = Day(yaml.safe_load(open(a.day)))
        day.hour = hour
        light = day.light(hour)
        name = "night_" + (a.name + "_" if a.name else "") + tag + ("" if wind is None else f"_b{round(wind * 100):03d}") + (f"_{a.screen}" if a.screen else "")
        cvars, swell = breeze.settings(0.5 if wind is None else wind)
        print(f"{name}: hour {hour:g}, night {day.night}, {light}", flush=True)
        if not a.no_fish:
            ur.record_fish(a.frames + 2 * a.warmup + 30, a.t, view=view, night=day.night, swell=swell)
        if not us.show(us.call(LIGHT.format(light=light, built=day.built))):
            raise SystemExit(1)
        try:
            if wind is not None:                                # before the play world begins: a sea that begins goes straight to its wind
                us.call(SEA.format(cvars=cvars))
            out = us.render(name, tuple(int(x) for x in a.size.split("x")), a.frames, a.percent, a.quality, a.warmup, {}, not a.no_fish)
        finally:
            us.call(DARK)
            if wind is not None:
                us.call(SEA.format(cvars=breeze.settings(0.5)[0]))
        if a.mp4:
            us.film(out, renders() / "clips" / f"{name}.mp4")


if __name__ == "__main__":
    main()
