# Breeze: where it stands (23 Dec, 23:05, sea builder)

One setting, 0 to 1 or "auto": 0 glassy (1 m/s), 0.5 today's look (7 m/s), 1 steep, peaked waves (11 m/s).

## Done
- `aquarium/service/breeze.py`, `tests/test_breeze.py`, and its lines in `service/__main__.py`. The service takes
  `{"op": "params", "breeze": 0..1 | "auto"}` and sends `sm.Sea.Wind/Fetch/Chop/Gust` through the `cvar` op. Until a scene
  says otherwise it stays at 0.5. Status shows it as `breeze`.
- `aquarium/service/world/water.py`: `Water.swell`, 1.0 by default, multiplies the swell's height. At 1.0 the numbers are
  identical to before (20,000 ticks compared).

## Not done: three patches in this folder, none applied, all passed `git apply --check` on 23 Dec
1. `runner.patch`: `WorldRunner.set_swell()`, so that the breeze reaches `Water.swell`. The lead wants it in only after the
   scene switch and the anemones' hooks, which touch the same file, are in order. Until then the service skips the swell.
   With it in, drop the `hasattr` guard in `_follow_breeze`.
2. `plugin_and_surface.patch`: near-zero waves in a calm (`Roused`), `SMSeaRough()`, softer or sharper glints with it, and foam
   on the crests. The plug-in and `surface.hlsl` parts belong together and need a plug-in build, then the materials
   `water` and `sun`. Never compiled. Apply it only while holding the lock, just before the build: a session's start copies
   all of `aquarium/unreal`, and shaders that the built DLL does not match stop the engine.
3. `scene_setting.patch`: "Breeze" and "Breeze changes by itself" on the Room page (`stream_service/plugins/sources/aquarium.py`
   and `aquarium.presets.yaml`). These files hot-load into live sessions. Never loaded; only the syntax was checked.

Also not done: bubbles under the crests; whether corals look right at 1.6 times the swell (reef builder). The swimming builder
said they would check the fish at 1.6 for rock, jumps and the surface; no result had come back.

## Next, in order
1. When the reef's level is built and the lock is free: patch 2, build, new session, materials.
2. Stills at 0, 0.5 and 1 through one window, 10 s of motion at 0 and 1, GPU cost at each.
3. From the published sea: motion at surface 2.0 has not been checked (the clip was at 3.0). In the right window the middle
   distance is still a little pale and milky live, compared with the still `sea_e_070_devtest-r` (lead's finding).
4. Patch 3 on a scratch copy with `stream_service/tests/test_scene_settings.py` and `test_aquarium_source.py`, then in place.
5. `sea.md`: its "Open" list still has Breeze and foam.

## Commands (from the repo; rules in `../../WORKING_ON_PC22.md`)
    PY="taskset -c 14-19 nice -n 19 env OMP_NUM_THREADS=1 $HOME/.venvs/sm-aquarium/bin/python -m"
    $PY pytest -q aquarium/service/tests/test_breeze.py aquarium/service/tests/test_service.py
    git apply --check aquarium/handover/wip/breeze/<name>.patch
    flock /tmp/aquarium-unreal.lock ...            # around everything below
    $PY aquarium.tools.unreal_build --jobs 1
    $PY aquarium.tools.unreal_server stop          # then start --adapter 1 (the P4000)
To try a wind without the service: `sm.Sea.Wind`, `.Fetch`, `.Chop`, `.Gust` through the `cvar` op; values in `breeze.py`, `SEA`.
