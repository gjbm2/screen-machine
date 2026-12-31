# Swimming: where it stopped, 23 Dec 2026, about 23:00

The brief: the animals' step fast enough, and swimming that convinces. State and how-to: `../../single-fish.md`. Mine: animals, kicks, body, terrain, water, way, compiled, cast, window (`service/world/`),
`species.json`, `fish_move.hlsl`, the movement part of `fish()`, `tools/fish_clip.py`, `tools/reef_ways.py`. The schools builder owns school, streams, programme, sim, brain; the night builder night.py.
Nothing of mine is uncommitted in the tree except what is in this folder.

## In the repo and pushed
d1412c7db the grouper's jump, one compiled call; f120949fc the surface from `reef.json`; 1f5246655 `way.py`; 778e9561c the note.

## Tests on the new reef (a copy of `scene_next`, 22:41, surface 2.0, corals on), code of 8f3fc5593
- test_world [reef]: rock, glass, pops, jumps, full tank: 3 passed. Step time failed: 5.7 ms over whole cycles against 5, the PC crowded: **not judged**.
- test_night: 7 of 7, with the fast whole day on the new reef.
- test_world, the rest, on the stand-in reef: 18 passed, 2 failed, both on a crowded PC: step time (5.04 against 5), and test_the_runner (the child fell 0.74 s behind once, so time jumped). Run both again when it is quiet.
- `newreef_check.py`, seeds 1 and 2, 5.5 minutes each: no rock or surface touched, largest move in a tick 4.0 cm. Visits: every kind came whenever it was not there already. Beds for all groups;
  540 and 537 of 544 in their own beds after 130 s of night. Still up: seed 1 an anthias, chromis, dascyllus and parrotfish; seed 2 seven anthias, behind the reef near (2, 0.7..1.1, -11.5).
- **The parrotfish that could not reach its bed**: seed 1, which is the live one. About 160 s in mode 9 (TRAVEL), and once by day (t 100 s) stuck in mode 2 (MOVE) at (-2.05, -0.15, -5.55). Whether that is the same fish and
  the same place is not known. Seed 2 has a bannerfish stuck close by, once, at (-2.89, -0.17, -4.85). It touches nothing. `newreef_check.py` now prints which fish, where, its aim and its tries.
- Swell at 1.6 times today's (for the sea builder's Breeze): **not checked**, the run was stopped. The sea builder edits water.py with my agreement; runner.py they are to ask the lead about.
- That the step-time test fails on a made-up 10 ms in the neighbour search: **not shown yet** (`bite.py`).

## Left, in this order
1. The parrotfish. 2. Step time on a quiet PC, `bite.py`, and the limits (5 and 7 ms). 3. Swell at 1.6. 4. The bending bodies. 5. Clips of single fish, looked at. 6. test_night and test_world once more on what is live.
With the schools builder: calling `way.way()` when no drawn route is clear, `way.ready()` at the start, and "no_way" in the status. They also suspected two processes compiling into one cache folder of a crash; if a NaN
or an index is ruled out, `compiled.py` needs a file lock.

## The bending bodies: `bending.patch`
Three curvatures along the spine, through record, plug-in and shader, so that the head swings too (model.md 6.5); and a snapper that wanders about its place instead of hanging still (`ROVE` in animals.py).
Against HEAD of 23:00 (b80e124b8 or just after). It applies there, and its Python parses. The record's packing was checked field for field against protocol.records, and the snapper's wander ran 40 s without touching rock.
**Never done: the C++ compiled, the material built, a frame looked at.** Not tested since it was put on today's HEAD.
- Material and plug-in must go live together: the new material on the old plug-in gives stiff fish. The old plug-in with the new record does no harm (it never reads those bytes).
- Others have uncommitted lines in `aq_materials.py`, `unreal_run.py` and `water.py`: patch, never copy whole files.
- Tell the anemone builder when it lands (floats 12-17 are `k`), and the schools builder (their own flying rows must write `a.bends.K`; sim.py's packing line changes).

## Next commands
All with `export SM_DEPLOYMENT=finsbury OMP_NUM_THREADS=1`, `taskset -c 14-19 nice -n 19`, two processes at most. PY = `~/.venvs/sm-aquarium/bin/python`. ROOT = a copy of the repo (`git archive HEAD aquarium smconfig deployments config conftest.py pytest.ini`)
in a folder of its own, put on PYTHONPATH too; `PY -m aquarium.service.world.compiled` in it first (minutes on a busy PC).

    PY aquarium/handover/wip/swimming/newreef_check.py ROOT <folder with the new reef.json and reef_sdf.npz> 1      # the parrotfish
    PY aquarium/handover/wip/swimming/bite.py ROOT 0 20 ; the same with 10 12                                       # must say PASSES, then FAILS (set the path of test_world.py in it)
    PY aquarium/handover/wip/swimming/bench2.py ROOT 1 8 - shark                                                    # the step by part
    git apply --check aquarium/handover/wip/swimming/bending.patch                                                  # then apply it in ROOT, compile, test_protocol, test_world
    # with the lead's word that tree and lock are free, and both TVs not live (curl -s 127.0.0.1:8702/api/state):
    # apply in the tree, PY -m aquarium.service.world.compiled, then under flock /tmp/aquarium-unreal.lock:
    PY -m aquarium.tools.unreal_server materials fish                                                               # also brings the shark's 100 cm vertex limit
    PY -m aquarium.tools.fish_clip fish_after anthias,chromis,surgeonfish,parrotfish,wrasse,snapper --mp4 fish_after.mp4   # against renders/clips/fish_before.mp4
    PY -m aquarium.tools.unreal_build --project AquariumDev --jobs 2                                                # the plug-in; the session stopped before and started after
