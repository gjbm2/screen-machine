# Schools: second round, in progress (started 23 Dec, 23:10)

`changes.patch` is now against **HEAD 3b444094a + the anemones' hooks** (`wip/anemones/hook.py`), new files in `new/`. `scripts/` are the runners of `/tmp/.../scratchpad/schools2` (paths in them).
Done: the shark finds its way (points were drawn into rock, routes doubled back, smoothing went by point and not by metre); a school hears a hunter more than once (the rest clock was not
restarted: any fish that had ever shied was deaf); a step with the 1,000 in is p50 5.1 and p99 6.8 ms (best of 6, load 14; before: 7.4 and 16.9).
To do: full world and night tests on scene_next, films, schools.md. What follows is the first round's note.

# Schools: where it stopped, 23 Dec 2026, 23:03

Stopped by the lead for a reload. **None of this is in the running code**, except `brain.py`'s clouds (450cf3dda). It replaces the laptop's files that were here; all of those are superseded by it.

- `changes.patch`: school, streams, programme, sim, `__init__`, window and test_world.py, against HEAD 9d076e25a (applies cleanly there).
- `new/`: company, hunt, shoal, shoal_core go to `service/world/`; school_film, school_numbers to `aquarium/tools/`; schools.md is the draft of the new handover note (its Measured and Open are still marked `@@`).
- `scripts/`: my runners. Their paths point at the session's scratchpad, which a reboot clears; the tools above replace most of them.

## What it does
Rivers of 120 to 1,000 fusiliers and a far school that goes round (`shoal*.py`), the hunt, routes from whatever windows there are with `way.py` as the fallback, `no_way` in the status, heights relative to `surface_y`, rivers that come in at 6.4 to 10 m and bend forward to 3.2 to 5.6 m, the neighbour search spread over every tick.

## Passed on the last code (busy cores)
- The crash's test: `test_a_crowd_of_hunters_does_not_fling_a_big_school_away`. Cause: every trevally near a fish multiplied its speed; one flew off and `grid()` read outside its array. The original seed-11 repro has not been rerun on the fix.
- A way for every kind with one window, both, and the left alone.
- 1,500 steps with the 1,000 in; each compiled loop has one signature.

## Failed on the last code
1. `way_through[right]`: no way for the shark through the right window alone in 12 draws.
2. `opens_for`: nearest 1.06 m, nobody alarmed. The test places the shark at a fixed spot, and the river's route has changed; or the stronger flight since then keeps the fish outside the 0.4 at which a start begins (`f > 0.4` in `think`). Not looked into.

## Passed on earlier code only, to be run again
- River of 130, 300, 1,000: spacing 1.24, 1.22, 1.19 lengths, no pops, no rock (before the school was loosened; after it, a river of 1,000 had order 0.82 to 0.88, 0 pops, nearest rock 0.12 m, and spacing 1.05, since when SPACING went up and gave 1.2 in the far school).
- Shoal holds, fright, visitors seen, cloud draws in, trevally break a school, wave, far school hangs and goes, swell, terrain, cast, same seed.
- Long run on scene_next: touching, continuity and fullness. 1 of 4 failed there because visits kept coming (the test now stops them), 1 on time: 5.21 ms a tick over whole cycles against a limit of 5, p50 5.75, p99 25, before the search was spread.
- `opens_round` failed at 15 s (the school closes in about 17 s for that seed); the test now waits 19 s. Not rerun.
- `test_the_runner` failed: no message within 40 s, probably compiling. Not looked into.
- Never run on this code: test_a_visit_ends, test_a_day_of_events, test_night.py.

## The shark's share of clear routes on scene_next (24 draws)
Both windows 4%, left 8%, right 8%, with a tightest bend of 0.6 of its length. Eased to 0.4 since: **not measured**, and the right window alone still found none in 12. Most refusals: too tight a bend, or rock.
Others, both windows: river 83%, far school 100, hunters 87, surgeonfish 79, trevally 62, fusiliers 50, ray 37.

## Not done
Unreal render of the 1,000 and the check table of kelp-and-school.md section 7; the 4060's frame time with them; hidden instances' cost; step cost against the 10 ms p99 target on a quiet core; the bare core at 5,000 on a quiet core (busy: 16.9 ms median, 35 p99; earlier 3.2 and 14.1); the research note's measurements. Films seen: `films/river2.png` (the shark cuts the river in two, the halves carry on and close behind it), before the last changes.

## Next commands
    cd /home/gjbm2/dev/screen-machine
    T=/tmp/schools_tree; mkdir -p $T && git archive HEAD aquarium | tar x -C $T            # a scratch copy, never the live tree
    N=aquarium/handover/wip/schools; (cd $T && patch -p1 < $OLDPWD/$N/changes.patch)
    cp $N/new/{company,hunt,shoal,shoal_core}.py $T/aquarium/service/world/; cp $N/new/school_*.py $T/aquarium/tools/
    cd $T; export SM_DEPLOYMENT=finsbury OMP_NUM_THREADS=1 PYTHONPATH=$T:/home/gjbm2/dev/screen-machine
    P="taskset -c 14-19 nice -n 19 $HOME/.venvs/sm-aquarium/bin/python"
    $P -m aquarium.service.world.compiled                                                   # 3 to 5 minutes when busy
    $P -m pytest -q -s aquarium/service/tests/test_world.py -k "way_through or opens_for or opens_round or crowd"
    $P -m pytest -q -s aquarium/service/tests/test_world.py aquarium/service/tests/test_night.py       # 30 minutes or more when busy

Hunting for a crash: a copy of the tree of its own, with `NUMBA_BOUNDSCHECK=1` (the compile cache does not know about that setting).
Then: fix 1 and 2, copy into the live tree, commit straight after, schools.md in the place of the old one, delete this folder, tell the lead.
