# Big schools, step one: ready to land (24 Dec 2026)

**Not in the running code.** `changes.patch` is everything: rivers of 120 to 1,000 fusiliers, the far school that hangs and goes round, routes worked out beforehand, a cheaper step, the tests, the film and number
tools and the new `handover/schools.md` (read that for how it works, how often, and what was measured). Made against 3a336b902.

    cd /home/gjbm2/dev/screen-machine
    git apply --check aquarium/handover/wip/schools/changes.patch && git apply aquarium/handover/wip/schools/changes.patch
    taskset -c 14-19 nice -n 19 env SM_DEPLOYMENT=finsbury OMP_NUM_THREADS=1 ~/.venvs/sm-aquarium/bin/python -m aquarium.service.world.compiled     # BEFORE a restart: 3 to 5 minutes, or the tank stands still that long
    # commit, restart the aquarium service, then see it:  POST /api/v1/event {"name": "big_school"}
Then delete this folder. If HEAD has moved: `sim.py`, `streams.py`, `programme.py`, `school.py` and `test_world.py` are the ones that can clash.

## Left out on purpose
- The hunt and the shark that was sent to a school told to wait (in git: a878fac3b, `new/hunt.py`, and the `_act`, `_cue` of its patch): staged, against the owner's ruling of 23 Dec.
- Keeping, of several routes, the one that shows most in the windows: no animal knows where the TVs are (24 Dec).

## Step two
1. Clocks that do not wait for each other (`QUIET_S`, `quiet_from` in `programme.py`), so that sharks, trevally and schools meet by themselves; then `test_a_day_of_events` has to say something else. The school's answer to a shark works.
2. The reef's visitors still cross by places drawn in front of the windows (`streams.in_sight`, `open_water`), as before: the lead's call.
3. The picture: the 1,000 drawn by Unreal, the 4060's frame time with them, the check table of `kelp-and-school.md` section 7.

`scripts/`: my runners (`cost` best-of-6 step cost by part, `plans` and `bends` the routes, `seen` and `hours` how often and how many, `crash` every event twice). Paths in them point at the session's scratchpad.
