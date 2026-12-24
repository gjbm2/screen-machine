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
