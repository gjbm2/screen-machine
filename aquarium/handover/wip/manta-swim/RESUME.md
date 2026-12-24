# State, 24 Dec afternoon (round 3: fit for the live tank). NOT ready to switch on

Files: `aquarium/tools/bigtank_manta_swim.py` (body, motor, its mind in the tank), `bigtank_open.py` (the way through open water), `bigtank_manta.py`
(feathering, FEATHER) with `aquarium/unreal/Shaders/bigtank_manta_move.hlsl` (same law; not yet built into the project's material), one line in
`aquarium/service/world/bigtank.py`. Checks in `checks/`, last results in `runs/`. All processor work: `BUILDER_SLOTS=7 aquarium/tools/builder_cpu.sh python ...`.

**Done**
- It wishes long straights and gentle turns, and rests now and then; the two mantas beat at different rates (3.0 m about .28 Hz, 2.4 m about .36).
- Lean: a turn asked at .18 rad/s turns .138 leaning 25 degrees (radius 5.6 m), at .14 it turns .103 leaning 18 (7.5 m): `turn_bank` .55, `lean_by` 1
  (`checks/leanturn.py`). Before, 40 degrees of lean gave no more turn. The body makes .77 of the turn it is asked (`ANSWERS`); the way-finder knows it.
- The side and back walls are walls for its wings now (before, a stuck one swam out of the side of the tank).

- Alone in the coming room (`SIZE=coming checks/lone.py lap 150`) all twelve swam well: never pressed, 5 to 11 cm off their level, 25 % of the time past 25
  degrees, never slow (`runs/lone-coming.txt`; before the last three rounds of changes, a later run had one slow one).
- What it can do is measured and the way-finder is told: it turns off a wall in 2 to 4 m from a level cruise and 5 to 11 m slow with its nose up
  (`checks/hardturn.py`), so it climbs gently (.13 to .18 rad); undoing a turn takes 4 to 6 s (`UNDO` in `bigtank_open.py`); a turn on the spot is one wing
  paddling, 121 degrees in 5 s (`checks/fromrest.py`). It turns to the open side of an animal beside it (`shun`).
- Stopped at the glass, 24 of 36 bad attitudes get away in 9 to 41 s (`checks/noseon.py`; at the start 2 of 36).

**What is wrong**
- In the whole tank, coming scene, 2.5 min (`runs/coming-seed3.txt`, `-seed5.txt`): one of the two is good (seed 3, the 2.4 m one: never pressed, rests 16 %, lean
  past 25 degrees 12 %, slide p95 .14), the 3.0 m one still gets caught at a wall or on the sand: pressed 41 and 29 % of the time. Nothing here may go live.

**Next**: 1. find what holds it at the glass and let it go; 2. two 30 s clips for the coordinator, from above and through the left TV
(`checks/clip.py seed from to above.mp4 tv.mp4`, written, never run); 3. aims in the coming scene: lean over 25 degrees under 25 % of the time, rests 10 to 20 %, wall
rule under 2 %, pressed under .5 %; 4. the sweep along the glass as its own wish; 5. the beat out of a rest no harder than a plain stroke (3.86 against
3.07 m/s2, before today's changes); 6. cost, `bigtank_meet`, `runner60`, `test_bigtank.py`; 7. the material through the Unreal queue.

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
