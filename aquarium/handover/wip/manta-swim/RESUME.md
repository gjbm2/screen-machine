# Manta swimming on its own wings: PARKED 25 Dec (coordinator)

The live mantas stay. They were clean on 12 of 12 fresh seeds (61-66, 71-76, HEAD ced004cbc); the best swimming set was not.

## The best set: frozen4/ (SHA256 inside)
- Fresh seeds: 61-66 2/6 clean; 71-76 3/6 clean. Seen seeds: 10/14 clean.
- All its faults are meetings (with the other manta or the turtle) or come from the start. None is a wall, ledge or bank fault.
- Bit-for-bit with its options off (ONLY=bigtank_ahead,bigtank): sharks, turtle and today's mantas match the repo exactly, wire messages
  4cdd1137 (checks/bits5.sh, bits6.sh).
- To use it, copy named files only: bigtank_manta_swim.py, bigtank_manta.py, bigtank_ahead.py and bigtank.py (the world: only my two `judges` guards
  differ). Run checks with checks/mine.py (READY=frozen4).

## What items 1 and 2 fixed, and why
1. **Over-bank** (body8, the `first` line in WingMotor._act). It was never asked for: on seed 8 the bank law asked -20 deg and the body lay at
   -75..-100 along a wall. When slow, the wing's twist budget (`both`, about .25) went to the pull first, which left the levelling twist about a tenth. On its side, the pull itself
   made the turn, so nothing brought the bank back. Now, when it lies further over than it wants, righting comes first: the pull fades and the twist gets the budget.
   Kept from body6: stroke and effort follow the asked climb, not the nose; pull_slow .4 (it had no nose-down authority when slow). A coordinated
   bank law (body1, body7) banked at most 45 deg and stalled: dropped.
2. **Which side to turn from a wall** (ROOMY 2.0, ROOMED .25 in _out). The walls' water counted only below `spared` (.06 m), while other animals'
   tracks counted in full. On seed 8 it turned into a corner with 0.6 m of water, not the open side with 3.7 m, to keep clear of a shark 9 m off,
   then lay along the wall (checks/out_why.py). Now water short of 2 m after a hard turn costs a quarter of SHORT a metre. On the 8 hardest seen seeds:
   7/8 clean (frozen3 2/8); sweeps still come off.

## Item 3, the meetings: what was tried
- Forecast from the body's rates (fc1): 5/14. `_track` already starts the other from its measured turn and eases to its ask over its measured lag;
  rates alone have it hold its turn for 9 s. Forecast from the turn the body is coming to (fc2, motor.due): worse. A deeper overlap costing more for both
  ranks (try5): 7/13.
- Why they meet (checks/pair_trace.py, seed 22): from 4.6 m apart both look-aheads forecast an overlap whatever they do. The meeting cost caps at about
  0.9 m of overlap, so every choice ties, and the higher rank flips its side.
- Reciprocal avoidance (RVO/ORCA, each takes half: checks/patch_rvo.py, patch_rvo_only.py, patch_rvo2.py with MIRROR as a number). Four versions, all worse:
  - rvo1: each takes half, pass to the right, RING start: much worse (42: 2.1 cm past the glass);
  - rvo2: each takes half, pass to the right: more manta-manta touches (10, 25, 32);
  - rh1: half the mirror: mixed, new ledge faults;
  - pr1: pass to the right only, as the fixed tie-break: 6 of 9 fail.
  **Why RVO fails here:** it assumes the other changes course almost at once. A swimming manta takes about 3 s to answer, and the wall rule can override
  its dodge, so each under-dodges, counting on a half the other does not make in time.

## The start
- RING (the live ones' start) fixed 61-66's three early faults but added early faults on seen seeds (8 at 19 s, 25 at 31 s, 24 at 72 s; 7 against 4)
  and scored 2/6 on 71-76 (LAPS 3/6). So frozen4 keeps LAPS.
- The body needs about 5 s from rest to get a turn going. On seed 8, asked hard right at the start, it first swung 22 deg left and climbed 13 deg.
  The live manta is placed already moving along its lap. RING passes 2.9 m from the glass and 3.75 m from the side walls.
- A next attempt could start each manta with its stroke and turn already settled (a warm start), or start it where 5 s of straight swimming is clear.

## The one thing a next attempt should change
A meeting model that plans with the body's real answer time, rather than more look-ahead rules. For example, each manta commits to a short manoeuvre
(turn side and climb for a few seconds) and announces it. The other forecasts that announced manoeuvre, not a re-planned ask, and two mantas keep to what
they announced unless it becomes unsafe. Every look-ahead rule added here moved faults to other seeds rather than removing them.

Seeds used: seen 5-16, 21-26, 31-36, 41-46; judged (now spent) 61-66, 71-76. Next fresh: 81-86.

---
(The working log follows, oldest first.)

# 25 Dec, about 02:00: where it stood then (superseded: see the top)
**Frozen set: `frozen/` (SHA256 inside).** Judged on seeds 21-26, live `aquarium/scene/big-tank.json` (= `runs/glass/scene4.json`): `runs/glass/judge_*.txt`
(`sh judge.sh name seed`). Seeds 5-16 are tuned on; 21-26 are the coordinator's untouched test. Bit-for-bit with the options off: `checks/bits.py`
on the committed files vs `ONLY=bigtank_ahead,bigtank mine.py bits.py` (`runs/glass/bitsF_*.txt`).
- Files to hand over (from frozen/): `bigtank_manta_swim.py`, `bigtank_ahead.py` (adds `steady`, `deep`, `behind_yields`, each off unless an animal has it),
  `bigtank.py` (world: an animal with `judges` takes a wish whoever is at the glass), `bigtank_manta.py` + `bigtank_manta_move.hlsl` (rounded corner).
- What changed tonight, in order: STEADY 2.5; slant in to the glass from afar (`nearing`, FAR_FROM_GLASS 8, NEARING_TURN .12); `judges`; DEEP only
  for one it gives way to (it dived from a fast shark into the grouper); the wall rule's own weighing by rank (two rose side by side); the spiral
  guard after the lid only when banked over .9; RISES fades under the surface; OVER_ROCK 1.0; a climb ends by where it will carry it (CARRIES 3 s).
- Best rounds: 4-5 of 6 clean. **The faults left are the body's, not its choices**: banked past 90 along a wall and stalling nose up (seed 6),
  a stall nose-up in open water with no climb asked (seed 11), the lid rule taking a banked manta for one at the surface and diving it fast at a wall,
  two mantas meeting out of a turn (seed 8 at 44 s). Next: the motor's nose-up stall when slow, and a bank limit; the lid rule's reach.
- Checks added: `weighs.py` (what the look ahead weighed), `sizes.py`, `meet.py`, `wishes.py`, `ahead_of_turn.py`, `bits.py`; seeds20.py follows every wish
  (`NATURAL=1` keeps the world's own clock).

# Night of 24 to 25 Dec: where it stood then (superseded: see the top)
**Not ready to switch on.** The bar: seeds 5 to 10 for 4 minutes on the ledge scene (`runs/glass/scene2.json`), sharks, trevally, turtle and mantas all on their own bodies.
Best round so far (`runs/glass/e5_*`): 5 of 6 clean, seed 10 two mantas met at 201 s. Then the tail came into the repo (53a47320b) and everything was rebuilt on it.
- **Work only in `ready/`** (never the repo's copies): `bigtank_manta_swim.py`, `bigtank_ahead.py` (the coordinator's file: two additions, both off unless an animal asks for them),
  `bigtank_manta.py` and `bigtank_manta_move.hlsl` (the committed ones with one term, the rounded corner). `before-tail/`: the same before the tail came in.
- **Run every check through `checks/mine.py`** (it loads ready/); `SET=STEADY=1,EAGER=6` tries numbers. Six seeds: `sh six.sh name` -> `runs/glass/name_seed.txt`.
- What was found: the wall forecast is right, the choices were wrong. (1) It swam at a wall it was turning away from, for an animal it might have met 8 s later (SHORT, CHANGE).
  (2) `roll_first` swung the nose 15 degrees the wrong way: off. A hard turn with the nose a little up needs 2.5 m, level 3.3, going down 3.9 (`checks/ahead_of_turn.py`).
  (3) Its height over a ledge left out the lean of the turn it was about to make (LEANS, OVER_ROCK). (4) One came up on a slower one from behind and ran into it (`behind_yields`).
  (5) No sweeps: the liking for the glass reached 8 m of a 22 m tank; now an urge brings it nearer first (`nearing`).
- Being tried: STEADY (how firmly it keeps to a dodge): 8 was worse, 1 against 2.5 running (`runs/glass/f1k*`).
- To do after: sharks before/after for `bigtank_ahead.py`, smoothness, overshoot, hit, stress sets once, cost, wire test (needs the `x` field in the record: it fails on the committed files too).

# Mantas on their own wings: where it stands (24 Dec, 22:20; newest first)

## Evening of 24 Dec: the pin at the glass, the hard glass, smooth steering
Files: `aquarium/tools/bigtank_manta_swim.py`, `bigtank_open.py` (new arguments off by default: the live sharks import it), `bigtank_manta.py` (one term rounded),
`aquarium/unreal/Shaders/bigtank_manta_move.hlsl` (the same term), two lines of `aq_bigtank.manta()` (the two twists' code), `aquarium/service/tests/test_bigtank_manta_wire.py`.
Not committed by this helper. **The manta's material must be rebuilt (the coordinator, together with the tail) before `manta` goes into the scene's `propel`.**
- **The pin** (seed 9: a manta lay at the glass for minutes). Cause: dodging the other manta it was sent towards the glass, the wall rule judged only from where it was, and let go
  as soon as it just would have got out. Now, for 3 s after another animal has pushed it, the rule asks whether it could still get out after 2 s more of what it means to do,
  counts the late answer of its wings, a speed it is getting back to and the turn the tank really gives (0.26 rad/s), and lets go by and by. On its own way it may pass close by the glass.
- **The hard glass** (`Water._hard`): the drawn hull's points against every wall. 36 throws in every attitude: 35 within 4 mm, one 5.7 cm (rolled 80 degrees, nose up 35: it does not steer there).
- **The wire**: twists past half a radian wrapped round; new code both ends; the test holds the drawn wing to the body within 5 mm (measured 2.5).
- **Smooth steering** (owner, of the sharks: "abrupt / unsmooth"). Everything it asks and every control of its wings is moved by a push (`_follow`), nothing by a fixed rate. The rounded
  corner in the twist (`bigtank_manta._round`) took out the largest jerk: a wide wing's stroke shrinking through 1 into a glide. `due`: the turn it can have by now, held against
  what it feels; let go of at once, built up over 2 s.
- **What did not work**: `due` on the banked turn's pull with 3.5 s (the nose dropped, the turn faded after 8 s); `due` kept with the nose up (it stood up at the wall); the strict
  forecast on its own way as well (sweeps 8 to 3).
- Checks (run through `aquarium/tools/builder_cpu.sh python`, SM_DEPLOYMENT=finsbury PYTHONPATH=.): `checks/smooth.py`, `overshoot.py` (SETS=...), `jerks.py`, `stress.py 240 16 seed`
  (MANTA=file: another version), `sweeps.py 150 12`, `hit.py`, `seeds20.py 4 9,7,5 runs/glass/scene20.json`, `sharks_same.py`. Results in `runs/glass/`.
- **Left**: both stress sets at 240 s and the sweeps on the last version; seeds20 on 20 seeds; hit, sharks_same, test_bigtank.py and the wire test again; the tail's lines from the tail's helper.

# State, 24 Dec 19:20, parked for the PC's restart (round 3: fit for the live tank). NOT switched on

1. Files: `aquarium/tools/bigtank_manta_swim.py` (body, motor, mind), `bigtank_open.py` (way through open water), `bigtank_manta.py` (FEATHER) with `bigtank_manta_move.hlsl` (not
   built into the project's material yet), one line in `service/world/bigtank.py`. Checks in `checks/`, results in `runs/`. Run: `BUILDER_SLOTS=7 aquarium/tools/builder_cpu.sh python ...`
2. **Fresh seeds, coming scene with its rocks, 3 min** (`checks/seeds.py`, `runs/rocks1/`): seeds 11 and 12 (wishes as of 16:45): never stuck, never slower than .3 m/s, nothing out of the tank,
   nearest skins 26 and 68 cm, nearest rock 21 cm, pressed .54 % (13 N, a touch) and 0 %, lean over 25 degrees 39 and 28 %, wall rule 7.3 and 1.8 %. Three more to do with the new wishes.
3. **Getting off the glass: closed, agreed with the coordinator, 24 Dec.** 21 to 25 of 36 hand-set attitudes get away (`checks/noseon.py`, 45 s) whatever was tried (spin; sinking back; softer or
   folding wings; nose up and roll off, which is in; nose to 60 degrees first; rolling out in the spin: 15). Backing water does not exist for this body: 44 beats, run backwards or
   twisted against the stroke, all drive it on (`checks/backing.py`). **No tank run has entered it**; the seed report prints a line with `!!` if one ever does.
4. **Rounds** (`checks/circles.py`): left to the walls it goes round one way for ever, 8.3 times in ten minutes; a room of 23 m leaves about 5 m of straight to a body whose easy circle is
   11 m across. A liking for open water or for one side changed nothing. Now it feels like going across now and then (`CROSS`): 6 changes of side, 2.4 rounds, in points without bodies.
5. **Sweep: works** (`checks/sweeps.py`, `runs/sweeps.txt`): with the urge on, when it comes round close by the glass it lies over there and then, belly to the glass, holds that along it for 5 s and
   goes. 8 of 8: nearest skin .39 to 1.42 m, 45 to 56 degrees over; 2.7 in ten minutes for a manta that always wants to. It does not know where the TVs are (owner's ruling). Going on along the
   glass to a chosen spot first never worked: its closest moment is the turn it arrives on, and after that it is 1 to 2 m further off.
6. **Beat** after a rest: the rate comes back at .17 Hz/s (was .30); the wing's end 5.3 m/s2 is the harder stroke it takes to gain speed, as in any speeding up (4.9), plain stroke 3.1.
7. **Rocks**: they count as higher ground (`_ground`), so the walls' rule cannot steer it into one.
8. **Five seeds (11 to 15), coming scene, 3 min each.** First round (`runs/rocks2/`): passes of 5 cm (11: manta and blacktip), 2 cm (12: the two mantas) and 2 cm (14: manta and turtle).
   `checks/nearpass.py`: both saw each other in time and were content with 10 to 50 cm forecast; the oval round a body leaves out the beat and the tail's swing. So a manta counts itself
   `SPARE` = 20 cm larger to the look ahead. Second round, with it (`runs/spare/`, 18:42), the code as it stands:

   | Seed | Nearest pass of a manta | Pressed, each manta | Nearest rock | Changes of side in 10 min | Rounds one way in 10 min | Wall rule | Lean over 25 | Resting | In step (chance 20 %) |
   |---|---|---|---|---|---|---|---|---|---|
   | 11 | 41 cm | 0, 0 % | 27 cm | 13.3, 3.3 | 9.1, 7.5 | 2.9 % | 30 % | 11 % | 18 % |
   | 12 | 30 cm | 0, 0 % | 44 cm | 10.0, 30.0 | 0.9, 2.5 | 3.2 % | 31 % | 8 % | 20 % |
   | 13 | 24 cm | 0, 0 % | 44 cm | 10.0, 13.3 | 6.8, 0.1 | 5.7 % | 40 % | 7 % | 29 % |
   | 14 | 8 cm | .26, 0 % (5 N) | 41 cm | 6.7, 16.7 | 9.4, 1.4 | 5.7 % | 35 % | 10 % | 15 % |
   | 15 | 50 cm | 0, 0 % | 30 cm | 6.7, 20.0 | 9.1, 9.4 | 2.2 % | 32 % | 8 % | 18 % |

   Never stuck, never slower than .3 m/s, nothing out of the tank, `!!` never printed. In step for 10 s at the most. The 8 cm: a sand tiger passing behind a manta in the right front, wall and sand
   beside them; no touch. Four sweeps in the 15 min: 1.57, 1.03, .36, 1.11 m. **Over the aims:** wall rule (2 %), lean (25 %), resting mostly (10 to 20 %).
9. **Clip: done, whole** (40 s, seed 14, 66 to 106 s; stills looked at, not opened for the owner): `Pictures/Big tank/Mantas by their own wings 3 - a crossing and a sweep, from above.mp4` and
   `..., through the right TV.mp4`. The small manta crosses from the front left to the back right; the large one sweeps by at 1.03 m, its belly to the glass, the turtle under it.
   In the right TV it passes high: much of it is above the picture's top edge.
10. **Tests:** `test_bigtank.py` 10 of 10 with `SPARE` in (`runs/spare/pytest.txt`).
11. **Cost: NOT done.** Stopped by the coordinator at 19:19 after one run of five, on a busy machine (`runs/cost.txt`: both mantas p50 .66 ms old, 1.68 new; world 15.9 and 16.0). Not a result. Again, on a
   quiet machine, when the coordinator says so, from the repo's root:
   `BUILDER_SLOTS=7 aquarium/tools/builder_cpu.sh python aquarium/handover/wip/manta-swim/checks/costold.py 20 5 > aquarium/handover/wip/manta-swim/runs/cost.txt`
   Seeds again if needed: `SCENE=$PWD/aquarium/handover/wip/big-tank/publish/big-tank.json BUILDER_SLOTS=7 aquarium/tools/builder_cpu.sh python aquarium/handover/wip/manta-swim/checks/seeds.py <outdir> 3 11,12,13,14,15`
12. **Next:** the cost; then report to the coordinator. **Before the switch:** the manta's material built in the project through the Unreal queue (the feathering in `bigtank_manta_move.hlsl` is not in it):
   `~/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs add big-tank --minutes 8 --who "big tank manta swim" "bigtank_still --steps materials --only manta" "bigtank_still --steps live"`
   Then `manta` into the published scene's `propel`. The coordinator switches it, after the publish. Start nothing that computes until the coordinator writes. Old scratch scripts: `scratch/`.

---
Below: round 2's notes; where they differ from the above, the above holds.

# The mantas swim by their own wings: where it stands (24 Dec, 06:45)

Built, wired behind the switch, and drawn by the project's shader. **Not ready for the live tank:** keep `manta` out of the published scene's `propel` until the faults under "In the tank" are gone.

## What exists

- `aquarium/tools/bigtank_manta_swim.py`
  - `Wings`: the drawn stroke cut into 18 lifting strips a manta on the swim core.
  - `WingMotor`: steering by the stroke's own controls (sweep each side, pull, twist, beat rate, glide).
  - `SwimManta` (a `bigtank_behave.Manta`): its `think()` stays; its hand-written path, pitch and heave are gone.
  - `Water`: steps every manta, and gives them the glass, the sand and the surface.
  - `alone()`: mantas in open water, for the checks.
- `aquarium/service/world/bigtank.py` `_manta`: the branch under `_own_body(tank, "manta")`. `propel="manta"` is mantas alone, `"shark,manta"` both.
- `aquarium/tools/bigtank_manta.py` `stroke()`: `pitch_trim` and `roll_trim` (radians of steady twist at three quarters of the span). At zero it is the old stroke.
- `aquarium/unreal/Shaders/bigtank_manta_move.hlsl`: inputs `PitchTrim` and `RollTrim`. `aq_bigtank.py` `manta()` declares them. The material is built in the project (queue job `24-051615-big-tank`).
- `aquarium/tools/bigtank_move_check.py`: knows the two inputs. Typical 0.028 mm, worst 0.71 mm on a 3 m manta; all shaders compile.
- `checks/`: the scripts behind every number here. Run each as `aquarium/tools/bigtank_cpu.sh --sim python -u aquarium/handover/wip/manta-swim/checks/<name>.py`.
- `apply_shader.py`: already run. Do not run it again.

## The record

| What | Where | Meaning |
|---|---|---|
| Roll twist | `pect` (instance floats 6-7) | radians as turns; 0 = none |
| Pitch twist | third `k` (floats 16-17) | twist / 0.5 |
| Sweep difference | `bend` | full = 0.3 |

The old motion sends no `pect` and a zero third `k`, so the new shader draws old records exactly as before.

## Numbers (mass 157 kg at 3.0 m)

Mass is from a weighed reef manta (Marshall, Pierce & Bennett 2008, cited in the module). The drawn mesh's volume gives 130 kg and the strips 119 kg, because the drawn disc is thin and the strips leave out the belly's barrel.

| Beat Hz | m/s | Lengths a beat | Speed swing ±% | Pitch swing ° | Heave, lengths peak to peak |
|---|---|---|---|---|---|
| 0.22 | 0.74 | 2.11 | 19.0 | 16.0 | 0.119 |
| 0.26 | 0.90 | 2.17 | 16.3 | 12.6 | 0.100 |
| 0.30 | 1.05 | 2.19 | 14.0 | 11.5 | 0.085 |
| 0.36 | 1.26 | 2.21 | 12.0 | 10.7 | 0.081 |
| 0.45 | 1.59 | 2.22 | 10.4 | 10.2 | 0.071 |

- The nod is about ±5 to 6°. It is the stroke's own: the wings' lift acts 0.19 m ahead of the mass centre. A stronger reflex makes it worse (`checks/nod.py`).
- Pull authority is unequal: nose up to +7.5°/s, nose down only −1.6°/s (`checks/pull.py`).
- No control chatters (`checks/chatter.py`: reversals on at most 2.3% of steps).

## The steep bank

It works in open water by sweep and twist together, with the pull left at the cruise's. Extra pull makes it over-roll and dive.

| Asked | Held | Swing with the beat | Sinks |
|---|---|---|---|
| 45° | 43.7° | 28 to 56 | 0.16 m/s |
| 60° | 55.8° | 38 to 71 | 0.31 m/s |
| 75° | 65.8° | 43 to 85 | 0.39 m/s |

- It flies straight while banked (about 1°/s).
- It reaches 30° in 4.7 s and about 55° in 10 to 12 s.
- It levels about 8 s after the ask ends.
- It cannot hold a bank in a glide: the sweep difference needs a beating wing.
- A bank with a turn (45° and 10°/s) holds the bank but dives, nose −26°.
- It cannot loop. The steepest climb is about 64°, at 0.57 m/s.

## Other moves in open water (`checks/moves.py`)

| Asked | Got |
|---|---|
| Cruise | 0.82 m/s at 0.24 Hz |
| Turn 6 / 12 / 20 / 35°/s | 4.0 / 7.1 / 16.8 / 20.1°/s (tightest radius 1.9 m) |
| Climb 10 / 25 / 70° | 9.4 / 24.4 / 64.4° |
| Glide from 0.58 m/s | 0.40 m/s at 5 s, 0.17 at 10 s; sinks 0.08 m/s |
| Speed 0.40 m/s | 0.18: it will not swim slowly, it stops and starts |
| Speed 1.40 m/s | 1.42 |

## In the tank (4 minutes, seed 3)

| | Old motion | `propel="manta"` | `"shark,manta"` |
|---|---|---|---|
| World step, median | 3.07 ms | 5.00 ms | 5.27 ms |
| World step, 95% | 8.69 ms | 10.12 ms | 10.33 ms |
| Manta 0 speed | 0.74 (0.50 to 0.84) | 0.50 (0.05 to 1.07) | 0.63 (0.05 to 1.13) |
| Manta 0 off its level | 0.50 m | 1.14 m | 1.14 m |
| Manta 0 nearest the glass | 0.41 m | 4 cm through | 4 cm through |
| Hardest wall press | none | 2,051 N | 2,400 N |

Faults still there:

1. Manta 0 sometimes ends nose-on at the foot of the glass after a dive to the sand, and crawls there (one spell lasted from 42 to 112 s).
2. A wing tip goes 4 cm through the glass, and the soft tips go up to 0.5 m below the sand.
3. It follows its level worse than the old motion.
4. The belly-to-glass pass is rare. The manta gets on its line along the glass after it has passed the window, so the steep roll comes late or is dropped.

Traces: `checks/world_trace.py manta 22 90 1 manta manta_sweep@22,manta_sweep@23`.

## Worked round in the core (`swim.py` is not mine)

- A force cannot be read at one point and felt at another, so wing lift goes in through `push`.
- The core's added mass already gives a plate its ideal turning couple, so lift goes on at mid-chord.
- That couple stays at any angle, past the stall, and locks a stalled wing nose-up. `SEPARATES` cancels it strip by strip between 20° and 40°. The core's own fin lift probably needs the same.
- A step change of shape throws the body. Every control is slewed.
- Walls are the adapter's job. The pieces' mass points sit well inside the outline, so the wing's edges are tested.
- The surface as a lid wedges a flapping body. It is a loss of buoyancy here.

## What is left

- The four tank faults above, the first before anything else.
- The banked turn that dives, and the slow roll (about 5°/s).
- Guesses: `HEAVY` (weight in water, 2%), `SIDE` (sideways drag), `METACENTRE`.
- Head fins and tail carry no force. No current has been tried.
- The film in `C:\Users\Greg\Pictures\Big tank\` of the manta "from above and the side" was made before the mass and bank changes.
- The film "big tank, mantas swimming by their own wings, through the south TV" in the same folder is the final code: seed 3, 56 to 74 s, two forced sweeps at 22 and 23 s.

## 25 Dec, about 03:40: second freeze (frozen2/)
- Judged frozen/ on seeds 21-26 (live big-tank.json): 2 of 6 clean (21 F 8 s slow, 22 F 143 s mantas touch, 23 F 9 s slow, 24 F 119 s turtle, 25 and 26 clean). Reported to the coordinator.
- The start is not the cause. The live mantas on the same checks: 21 and 23 clean, 22 F 213 s ledge 13, 24 F 19 s ledge 2. Putting mine on the live ring (bigtank_behave.RING) didn't help, so LAPS is unchanged.
- Live ledge depths reported to the coordinator (checks/ledge_in.py; runs/glass/ledge_24.txt, ledge_22b.txt).
- Four mends, all in bigtank_manta_swim.py (frozen2/, SHA256 there):
  1. The stroke floor against `shy`, by speed: .45 at cruise, rising to 1.0 at 45 % of cruise (want[5]).
  2. `_best_out`: a side against the present turn waits |w|/UNDO longer.
  3. The "other side clearly better" flip is off while `_out` weighs the others (they fought).
  4. SHORT 20 -> 40: a wall shortfall was cheaper than a forecast meeting.
- On seen seeds after the mends: 21-25 clean, 26 F 149 s; 5, 6, 7 clean; 8 F 44 s; 10 F 24 s.
- Faults left:
  - The stall reversal, seed 26 at 127 s: pull -.7 and roll +.8 together on a .45 stroke beside another manta; the nose rises to 31 degrees and it ends at the surface.
  - Over-bank to 84 degrees, seed 10 at 20 s, and a sudden .34 m/s loss in manta1 under it.
- try1/ (a stroke floor when the nose is far off its ask) is untested; t1_26 is running.
- Judging now: seeds 31-36, frozen2 (runs/glass/j2_*) and the live mantas (lv_*), side by side. Runners: checks/judge2.sh, checks/live.sh.

## 25 Dec, about 04:45: frozen3/
- frozen2 judged on 31-36: mine 4/6, live 1/6 (all the live faults are ledges). Reported.
- The sudden stops are the world's last-resort press (Water.step BUMP .25, SOFT .8 m/s2) on two mantas within 25 cm, not the motor.
- BUG fixed: in bigtank_ahead._weigh my parameter `deep` collided with the wall loop's local `deep` (a distance in metres). It is now `deeper`.
  In effect the bug gave mantas DEEP of about 2, and switched the term on for every animal (only on a forecast overlap of more than 3x WATER).
  Reported. frozen/ and frozen2/ copies of bigtank_ahead.py have the bug.
- frozen3 = SPARE .45, DEEP 2.0, the bug fixed, plus frozen2's four mends. Seen seeds: 8 of 12 clean (fails 8, 11, 23, 24).
- Tried and dropped:
  - try1: a stroke floor for a nose far off its ask (untested).
  - rank +5 while walled (no help).
  - try3: SPLIT, the higher goes over in a meeting (worse: 3/9).
- Bit check of frozen3 (bigtank_ahead + bigtank) vs the repo: checks/bits3.sh -> runs/glass/bits3_*.txt.
- Next: judge frozen3 on 41-46 against the live code once the coordinator commits Manta._over. Note SwimManta inherits bigtank_behave.Manta.
- Bit check: identical (7 animals, wire messages), only the header line differs.
- Judged frozen3 on 41-46 on 7ecc0b006: mine 3/6 (41 F 38 s stall at a wall; 42 F 50 s on its side along the left wall, 6 cm in; 46 F 107 s mantas touch).
  Live, with Manta._over: 6/6. Bit check on 7ecc0b006: identical. Reported.
- My view: not good enough to replace the live mantas. Open design work:
  1. over-bank;
  2. the stall with pitch and roll both hard over;
  3. two mantas forecasting each other from changing asks.
  Seeds seen so far: 5-16, 21-26, 31-36, 41-46.

## 25 Dec, morning: design work (coordinator: 1 body, 2 wall side, 3 forecast from rates; judge at the end on 61-66)
- Research: Fish et al. 2018 (JEB 221 jeb166041): manta turns average 18 deg/s, up to 67; slow steady turns 43 deg/s; radii about 2 m. Batoids bank 15-70 deg.
- The over-bank is a control rule (nose-high "lie further over", capped at 86 deg), not physics.
- body1-body5 (coordinated bank, nose control kept in hard turns, more sweep, turn eased while nose-high): all worse on seeds. Runs: runs/glass/b1_-b5_*, hard_*.
- checks/pullslow.py: slow and nose up, the body has little nose-down authority. Its controller's nose-down limit when slow was 0, and it beat harder whenever the nose was up.
- body6 = ready + stroke and effort follow the asked climb, not the pitch, + pull_slow .4. On seeds frozen3 failed (8, 11, 24, 41, 42, 46) plus 10 and 26: 4/8 clean (frozen3 2/8). Now in ready/.
- Left from the body: on its side along a side wall (8, 11, 42): the wall rule plus the old bank law. Next: item 2.
- body7 = body6 + body1's coordinated bank (arctan of speed x turn over the weight in water, no nose-high term): banks at most 45 deg and stalls.
  Seeds 11, 41, 26, 10 fail "slower than .25". Dropped.
- Seed 8 traced (checks/seed_trace.sh, runs/glass/tr6_8.txt). The over-bank is not asked for. The bank law asked -20 deg; the body lay at -75..-100 deg.
  The roll twist only got what the pull left of the slow wing's budget (both_slow .25 minus a pull of .15), and on its side the pull itself
  made the turn, so nothing brought the bank back.
- body8 = body6 + when lying further over than it wants (|off| > .3 rad, more over than asked), the roll comes first: the pull fades, the twist gets the budget
  (the `first` line). Hard turn unchanged. Seeds: 5/8 clean (10, 11, 26, 41, 46); fails 8, 24, 42. body6 was 4/8.
- Item 2, checks/out_why.py (runs/glass/why_8.txt). On seed 8 at 15.9 s the wall rule chose left, into the back-left corner (0.6 m of water) over
  right (3.7 m), because the walls' water counted only below `spared` (.06 m) and five other animals' tracks did not. Without the others it chose right.
- try4 = body8 + ROOMY 2.0, ROOMED .25. Water short of 2 m after a hard turn costs a quarter of SHORT a metre in _out's choice.
  Seeds: 7/8 clean; only 8 fails, at 79 s, a touch with turtle5. Sweeps 3 (body8 2), wall-rule time down.
  Now in ready/ (bigtank_manta_swim.py sha 6b22457c57ee; the other files as frozen3).
- Item 3: checks/patch_rates.py. A swimming manta's `steering` (what every animal forecasts it by) is now set by the water after each stroke:
  the turn = its measured w (already blended with its bank); the climb = pitch + 1.2 s x pitch rate (e0). Before, it was the asked turn and climb.
  fc1 = ready + that. Queued: fc1 on 14 seen seeds (f1_*), ready on 21 22 23 25 31 32 (r2_*).
- fc1 (rates) on 14 seen seeds: 5/14 clean; ready 10/14 (its 4: 21 and 22 manta-manta, 8 turtle, 31 a sandtiger 1 mm past the glass). Dropped.
  Why: `_track` already starts the other from its measured w and eases to its ask over its measured lag; rates alone forecast it holding
  its turn for 9 s, wrong as soon as it dodges.
- checks/pair_trace.py (runs/glass/pair_22b.txt), seed 22. From 13 s (4.6 m apart) both look-aheads forecast an overlap of 0.3 to 1.6 m whatever they do.
  The meeting cost is capped at much 3 (about 0.9 m of overlap), so every choice ties, and the higher rank (no `deeper`, share .45) flips sides.
  manta0 asked 14-16 deg/s (flickering to 7) while its body held 7 for 3 s.
- try5 = ready + `deeper`/DEEP for both ranks (in bigtank_ahead._weigh and _best_out): 7/13, worse (new 32 at 9 s, 8, 11, 41). Dropped.
- fc2 = ready + others forecast a manta by _makes(motor.due), the turn its body is coming to: worse (new 11, 46, 23). Dropped.
- So item 3 is open: the forecast itself is sound; what fails is two slow turners each dodging the other's last plan (reciprocal avoidance;
  prior art: reciprocal velocity obstacles, van den Berg 2008, each taking half).
- frozen4 = ready (try4); SHA256 inside. Judging on 61-66: j4_* (mine), lv4_* (live on HEAD ced004cbc), bits5_* (bit check).
- JUDGED frozen4 on 61-66, HEAD ced004cbc: mine 2/6 clean (63, 65). Faults:
  61 F 12 s mantas touch; 62 F 66 s mantas touch; 64 F 8 s slow after the mantas touched at 8.2 s; 66 F 5 s manta1 touches blacktip3.
  Live: 5/6 (65 F 189 s mantas touch). Bit check (bits5_*): identical, wire messages 4cdd1137, header line only.
  Every fault of mine is a meeting; none is a wall, ledge or bank. Three come in the first 12 s: both mantas start 5-8 m from the glass heading at it,
  the wall rule turns each hard toward the middle, toward the other.
- Next (if the coordinator agrees): reciprocal avoidance between the two mantas. Each assumes the other takes half the dodge (RVO), so both don't
  choose the same side, and a meeting is weighed when the wall rule picks its side at the start. Unseen seeds after 61-66: 71-76.
- Coordinator: reciprocal avoidance (RVO, each takes half) with a fixed tie-break; start like live (RING); judge on 71-76.
  checks/patch_rvo.py (with start), patch_rvo_only.py, patch_rvo2.py (MIRROR as a number; mutual -1 = not a partner). All variants are bit-for-bit
  safe (bits6: identical, 4cdd1137).
  - rvo1 = RVO + pass right .3 + RING start: much worse (8, 42 glass 2.1 cm, 26, 23, 22, 10, 46, 32 fail).
  - rvo2 = RVO + pass right, old start: worse (more manta-manta touches: 10, 25, 32; 41 slow). Counting on the other for half fails when a body takes ~3 s to answer.
  - rh1 = half mirror: mixed, ledges (10, 25), turtle (61). pr1 = pass right only: worse (6 of 9 fail, 25 at 7 s).
  - ring1 = ready + RING start only: fixes 61, 64 (to 210 s), 66 early faults; new early faults on seen 8 (19 s), 25 (31 s), 24 (72 s).
    This body needs ~5 s from its start to get a turn going (seed 8: asked hard right, it went 22 deg left first), and RING passes 2.9 m from the glass.
- Live on 71-76 (HEAD ced004cbc): 6/6 clean. Judging frozen4 (j5_*) and ring1 (g1_71..76) on 71-76.
- ring1 on 14 seen seeds: 7 faults (8, 25, 24, 41, 22, 21, 42) + 26 (turtle past glass); ready 4 on the same. RING start is worse for this body.
- JUDGED on 71-76 (HEAD ced004cbc). Live 6/6.
  frozen4 (old LAPS start): 3/6 (71, 72, 75); F 73 45 s mantas touch, 74 11 s slow, 76 17 s turtle touch.
  ring1 (RING start): 2/6 (72, 73); F 71 74 s slow, 74 72 s mantas touch, 75 229 s slow at a wall, 76 47 s turtle touch.
- Nothing running. No variant of item 3 beats ready; the live mantas stay.
