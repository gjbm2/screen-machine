# The school helper: state at 25 Dec, 01:30 (after the VS Code restart)

Nothing of mine is in the live tree, and nothing of mine is running. Sections 1 to 3 below are the 24 Dec 19:25 park, kept as history: out of date.

## 0. Now: the trevally and fusiliers against the big animals (coordinator's round, 24-25 Dec)
The coordinator's measure on the live tank: a school fish comes within the test's 5 cm of a big animal's outline, the spread passes 6 m and two fish
come within 3 cm, on some seeds; worse on each small change. Judge on fresh seeds (11 to 14), tune on 5 to 8 only, never move a limit.

The copy: `r7/copy/` (bigtank_school.py, bigtank_jack_swim.py, school_plain.py), on the school file of b316a95a7 (unchanged since a9c07df39).
Every new rule is behind a row key; a row without them acts as live. The keys, all tested (`r7/tools/v1.txt` is the version judged last):
- `berth.comes_s` (0.6): a fish sees how the skin near it moves (body, turn and beat: `School._moving`), looks that far ahead (`_comes`), and its
  chooser (`_ahead`) counts that skin as an obstacle. Also keeps to the side and the turn it has begun (`held`, `_round_to`) so it does not flip sides.
- `berth.steady_s` (0.3): its fright is what it has seen over a moment, not the last look.
- `berth.dart` (0.3 m): the fast start (`_dart`): skin closing to within that in 0.8 s: one choice of way out, hard bend and burst for 0.45 s, unsteered.
- `berth.aside_m` (1.2): pressed up against the surface or down into the sand, it peels off to the side instead.
- `gap` (m), `foresee_s`, `slowest`, `bend_ease`, `bank`, `sway`, `with_them`, `knows_body`, `wall_s`, `brake`: from the tighter-school round; see results.

Proven: in WIDE's near misses the fish asked for almost no turn for about a second with the wing half a metre off, then turned too late
(replays: `r7/results/p5.log`, `p7.log`). The fast start cleared every recorded moment run from its instant (`q5`, `q8`, `r7`, `r5`: 1-4 cm became 10-33 cm).
NOT proven: that it helps over whole runs. Fresh seeds 11-14, committed scene b316a95a7 (`r7/results/table.txt`, f_live and f_v1):
  trevally nearest animal / spread / pair, live vs fast start: 11: 3.3 / 5.9 / 7.0 vs 1.3 / 6.5 / 6.6; 12: 5.4 / 5.1 / 5.1 vs 30.0 / 7.2 / 4.0;
  13: 7.6 / 6.0 / 6.6 vs 7.5 / 5.5 / 1.4; 14: 3.5 / 6.0 / 8.0 vs 4.7 / 4.4 / 5.1 (and alone 12 %, 8.1 m).
  Trevally seeds passed: live 1 of 4, fast start 0 of 4. Fusiliers: live 2 of 4, fast start 1 of 4 (pairs at 2.3 cm).
So it is not better. Its costs, seen: fish scatter after a start (spread, alone) and a darting fish can meet a neighbour (pairs).

Open, in this order: why a start scatters the school and how it closes again (the regrouping fault, also the live school's on 13 and 14); a start
that minds its neighbours as well as the animal; the fusiliers' pairs (gap 0.3 helps a little, not enough).

How to run (scripts name `/tmp/claude-1000/s/509632751876/scratchpad/school/r7`; put `r7/tools/*` there, the copy as `n12/`, and a tree from
`git archive HEAD aquarium config deployments smconfig` as `tree3/`):
    $R/run3.sh NAME look.py n12 5 11,12,13,14 $(cat $R/v1.txt)     # 5 min a seed, every test limit; python3 $R/table.py NAME
    $R/run3.sh NAME moments.py n12 SEED T "'as+berth.dart=0.3'" $(cat $R/j1.txt)   # one moment, from 2 s before, under each variant
One job one slot (bigtank_cpu.sh); no graphics cards, no Unreal, no commit.

# (History) The school helper, parked 24 Dec, about 19:25 (PC restart)

Nothing of mine is half-made in the tree. The rock rule went live in 0a9c76ab4. The mend below is NOT begun: no file of the tree was changed for it.
Nothing of mine was running after the park (two jobs stopped: `held/2c_walls.job`, `held/3b_why.job`).

## 1. URGENT, first after the restart: the live school's test (coordinator, 24 Dec, after 19:14)
The new scene is live since 19:14 and its school fails a test the old one passed.
- `test_school_stays_a_school_and_its_fish_apart`, seed 5: "a fish that is no pilot was more than 4 m from any other 17% of the time, 7.1 m at most" (limit 10 %).
- `test_school_is_in_the_cast_and_on_the_wire`: 174 != 6 + 48: it counts one school and there are two now.

What was asked:
1. Mend the first in the world code or the trevally's row. From the copy, only what is needed and proven (the coordinator's guess: the stronger pull on a fish
   left out, the further off it is). Leave out the tighter spacing and the new startle unless finished and no worse on touching.
2. Bring the second test up to date for any number of schools without loosening it. The fixture should test every school of the scene or say which it takes;
   the fusiliers need the glass, sand and outline checks as well.
3. Do not move the 10 %, the 4 m or any other limit.
4. Check seeds 5, 6 and 7 in the live scene: that measure, touching, the glass, the rocks. Slots "6 5 1 2 3 4", up to three jobs in the line.
Then: mend in the tree, compile-check, tell the coordinator the files. The coordinator commits, the reef's lead restarts. The coordinator was editing
`bigtank.py` (an animal through the glass) when this was written: anything needed there goes to them.

Known so far: the live trevally row has weights together 0.5, round 0.9, apart 1.0, align 2; loose_m 6.0; reach 3.5; walls.turn_m 1.3; tank size 0.5 (22.5 m deep).
The pull on a fish left out is in `_flock`/`_wish` (`loose_m`; on the copy `cohere_m`, `catch_up`). To try first, not tested: `loose_m` smaller, then `cohere_m`/`catch_up`
alone, without `order`, `give`, `headway`, `pass_on`, `wall_s`.
The tests: `aquarium/service/tests/test_bigtank.py`, fixture `schooled` (line 92) takes `w.schools[0]` only; the tests are at lines 128 to 168.

## 2. The tighter, calmer school (on the copy, `new/`), not finished
Settings: `tools/bolt.txt` (all), `tools/before.txt` (today's rules, the same scene with rocks). Every new rule is behind a row key; without the keys a school is as before.
Touching = % of looks in which some two skins touch. The bar: no more than before (0.3 to 2.0 %).

Open water, seeds 1/5/6/7:
| | touching | mean | under 3 cm, mean |
|---|---|---|---|
| today | 1.97 / 0.68 / 0.30 / 0.76 | 0.93 | 0.31 |
| tighter, now | 2.80 / 1.14 / 0.98 / 1.36 | 1.57 | 0.12 |
Polarisation 0.95 to 0.96 where printed (0.92 to 0.96 today); nearest neighbour about 0.93 lengths (1.13 to 1.26 today; the real clip about 0.7). Seed 1 is over the bar.
Longest time apart: 64 s (seed 1), 27 s (5), 12 s (6), 106 s (7).

Walls coming in (`ROOMTEST=1`), seeds 3/4/5/6: NOT MET, more than twice as often
| | touching | mean |
|---|---|---|
| today | 1.93 / 2.21 / 1.38 / 4.14 | 2.4 |
| tighter, now | 3.31 / 6.63 / 4.14 / 8.01 | 5.5 |
| without `wall_s`, seeds 3/4/6 | 9.39 / 3.04 / 9.67 | 7.4 |
| without `order`, seeds 3/4 | 9.39 / 5.25 | 7.3 |
So neither rule is the cause; both seem to help (few seeds, much spread). Not tried: `headway` 1.8, `weights.apart` 2.2 (`held/2d_walls.job`). Nobody went outside or through the glass.

Low among the rocks (the hard case, 3 seeds x 3 min): NOT MET on seed 2. One trevally (no. 16) was 3 cm inside a rock's box for 21 looks (about 2 s) at t = 87.6 s, at
[-4.02, -0.75, -13.86]: in the inner corner between two boxes of one heap. Seeds 1 and 3: nearest 0.10 and 0.11 m, nobody in a box. Fusiliers fine (0.22 m and more).
My guess, not checked: in `_round`, a fish over a rock's foot goes out by that box's nearest side, which can point at the next box of the same heap. That code is live too.
`held/3b_why.job` replays it.

Not run: compiled against numpy (`4_agree`), cost (`5_cost`), film beside the real clip (`6_film`).

## 3. How to run
The scripts name their old home, `/tmp/claude-1000/s/509632751876/scratchpad/school/r4` (and the rocks scene `/tmp/claude-1000/s/509632751876/scratchpad/rocks/scene.json`).
/tmp may be empty after the restart; put them back there first:

    cd /home/gjbm2/dev/screen-machine
    P=aquarium/handover/wip/big-tank/parked/school; S=/tmp/claude-1000/s/509632751876/scratchpad/school/r4
    mkdir -p $S/new $S/held $S/film $S/clip $S/../../rocks
    cp $P/new/* $S/new/; cp $P/tools/*.py $P/tools/*.txt $S/; cp $P/held/* $S/held/; cp $P/film/* $S/film/; cp $P/clip/* $S/clip/; cp $P/tools/rocks_scene.json $S/../../rocks/scene.json
    aquarium/tools/bigtank_cpu.sh bash $S/held/3b_why.job        # any .job the same way; one job, one slot
    aquarium/tools/bigtank_cpu.sh python -m pytest -q -p no:cacheprovider aquarium/service/tests/test_bigtank.py      # the failing tests
Rules: slots "6 5 1 2 3 4" (the wrapper's default), no graphics cards, no Unreal, no restart, no commit.
