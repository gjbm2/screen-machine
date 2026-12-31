# Big tank: the green turtle for Unreal (state at 24 Dec 2026; not committed)

The green turtle (1 m shell) is exported and its two shaders are written, checked against the film's stroke and compiled offline. Nothing has been run in Unreal. Three things are still to do, all outside this note's files: paste the new `Turtle.record()`, let the world send the turtle's own `k`, and build the material (section 6).

## 1. What exists

In `aquarium/tools/`:
- `bigtank_turtle.py`: shape and stroke, as before. New: `record()` (pose to wire record) and `posed()` (wire record back to `stroke()`'s arguments, the shader's twin), with `LOOK` and `RUDDER`, the scales of `k`.
- `bigtank_turtle_skin.py`: the maps. Changed: the hind flippers' undersides (section 7).
- `bigtank_export_turtle.py`: writes the mesh, three sheets and `bigtank_turtle.json`. `aquarium/tools/bigtank_cpu.sh python -m aquarium.tools.bigtank_export_turtle [mesh] [maps] [spec]`. The maps step takes about 110 s on the builders' cores.
- `bigtank_turtle_check.py`: runs the move shader itself, compiled as C++, beside `stroke()`, and gives both shaders to dxc. `... python -m aquarium.tools.bigtank_turtle_check [move] [compile]`.

In `aquarium/unreal/Shaders/`:
- `bigtank_turtle_move.hlsl`: vertex shader, the stroke as a closed form.
- `bigtank_turtle_skin.hlsl`: pixel shader. Needs `bigtank.hlsl` in front of it, as the manta's does.

In `/mnt/c/Users/Greg/sm-aquarium/assets/big-tank/`, beside the manta's and the sharks':
- `SM_BigTankTurtle.glb`: 101,986 points, 199,144 faces, 7.7 MB.
- `bigtank_turtle_colour.png`, `_normal.png`, `_surf.png`: one 4096 sheet each. A texel is 0.76 mm on the shell and flippers, 0.29 mm on the head.
- `bigtank_turtle.json`: `numbers` (the shaders' 25 `TU_` tokens), `wpo_cm`, `textures`, `meshes`, `mesh`, `material`, `metres`, three `poses` for stills, the layout of the instance floats, and the scales of `k`.

## 2. The record

The pose has ten numbers (beat, two efforts, two folds, the head's look right and up, rudder, lift, spread). The wire record carries the first five exactly in the fields it has today; the head and the rudder need `k`; lift and spread are worked out in the shader.

| field | wire form | the turtle puts in it | read back in the shader |
|---|---|---|---|
| `phase` | u16, turns | the beat's phase | as it is |
| `amp` | u8, 0..1 | the stronger front flipper's effort x (1 - held) | left = amp x (1 - max(bend, 0)); right = amp x (1 + min(bend, 0)) |
| `bend` | i8, -1..1 | (right effort - left effort) / the stronger | as above: both efforts come back exactly |
| `pamp` | u8, 0..1 | the more folded flipper's fold | left fold = pamp x (1 - max(b, 0)); right fold = pamp x (1 + min(b, 0)) |
| `pect` | u16, turns | 0.5 + 0.25 x (right fold - left fold) / the larger; 0.5 when the larger is under 0.02 | b = clamp((pect - 0.5) x 4, -1, 1) |
| `k[0]` | i8, -1..1 | the head's look to the right / 0.55 rad | x 0.55 |
| `k[1]` | i8, -1..1 | the head's look up / 0.5 rad | x 0.5 |
| `k[2]` | i8, -1..1 | the hind flippers' rudder / 0.75 rad | x 0.75 |

`pect` stays between 0.25 and 0.75 because the plug-in blends it as an angle that wraps: within half a turn it always takes the short way.

**A turtle that swims by its own flippers** (`bigtank_turtle_swim.py`, the tank's `propel` naming `turtle`; 24 Dec) says so in the other half of that circle: `pect` = 0 + 0.125 x the same balance, so between 0.875 and 0.125 through 0, and the shader reads b = clamp((frac(pect + 0.5) - 0.5) x 8, -1, 1); it takes a turtle for one of these when pect is more than 0.3125 from 0.5. For that turtle only, the front flippers follow the head (`bigtank_turtle.TRIM`): each leading edge turns up by 0.70 x the look up, and the two turn apart by 0.45 x the look aside, which is how it climbs, dives and banks. A down-turned trim is left out of the down stroke. The path-moved turtle's record and picture are unchanged.

Worked out in the shader, not sent:
- **flat** (lying on the sand) = min(left fold, right fold) ^ 1.5. The behaviour's own value settles over 1.5 s, so the guess runs a little ahead or behind while it lies down or gets up.
- **spread** of the hind flippers = 0.42 + 0.30 x flat.
- **lift** of the hind flippers = 0.45 x look up x (1 - flat) - 0.06 x flat. The true lift follows the climb, which the record does not carry; the head's look up goes with it most of the time.
- **With no `k`** (`HasK` 0): the head looks straight ahead, and the rudder is guessed from the bend (1.974 x bend x (1 - pamp)^2, kept within 0.75 rad). The guess is right while neither flipper is folded, because one lean drives both.

## 3. The mesh's data

Axes as the manta's: glb nose -Z, back +Y, right +X. The shell is 1 m at scale 1, so an instance's scale is its shell in metres. The mesh stands in the glide (the stroke at no effort). Box: 1.51 m across the flippers, 1.39 m snout to hind flipper tips.

- **UV0**: the sheet, in quarters: shell above top left, shell below top right, flippers bottom left, head bottom right, each 32 texels in from its edges.
- **UV1**: where the point is in its own part (the first and third numbers of `bigtank_turtle.shape`). Front flipper: side x distance along it, and across it. Hind flipper: side x (0.5 + across), and along it.
- **UV2**: x = the part's second number (out of the flipper's upper face). y = which face of its sheet the point is on, 1 or -1 (`facing()`): the relief needs it, because a flipper's two faces share one map.
- **Vertex colour**: alpha = KIND / 7: 0 shell, 1 front flipper, 2 hind flipper, 3 head above, 4 head's sides, 5 lids, 6 claw, 7 eyeball. Kinds 5, 6 and 7 are plain: rgb is their colour as its square root. On the others rgb is 1.

The move shader needs UV1, UV2 and the alpha; without them it cannot move the flippers. The mesh carries three UV sets; the manta proved two.

## 4. Checked (24 Dec)

`bigtank_turtle_check move`: 217 poses from one run of the behaviour (cruise, glide, a glass visit with the near flipper folded, breathing, resting on the sand), 14,482 points, a 1 m shell.

| mm | shell | front flippers | hind flippers | head |
|---|---|---|---|---|
| the shader against `stroke()`, same record: typical / worst | 0 / 0 | 0.09 / 1.4 | 0 / 0 | 0 / 0 |
| through the wire with `k`, against the behaviour's own pose | 0 / 0 | 0.30 / 3.9 | 1.9 / 37 | 0.22 / 0.8 |
| through the wire with no `k` | 0 / 0 | 0.30 / 3.9 | 22 / 233 | 35 / 164 |

- The shader is the film's stroke: 1.4 mm at worst, at the front flipper's tip (it sums the flipper's line in 12 steps; the film in 33).
- With `k` the only loss worth naming is the hind flippers while it breathes or rests: up to 37 mm at the tip, from the two guesses (spread and lift cost about the same). Cruising and at the glass it is 1 to 6 mm.
- With no `k` the head does not turn (164 mm at the snout) and the rudder is wrong whenever a flipper is folded (233 mm at the tip). The turtle should not go live without `k`.
- Normals against the posed mesh's own: 99 % within 5.4 degrees.
- The relief's two directions: exact over the shell's top and the flippers' faces; within about 8 degrees at the shell's steep rim; typically 8 degrees, in places more, on the very edge rows of the flippers, where the two faces meet. The last tenth of the neck has no map (the mesh's own; its coordinate stops there).
- **Largest movement: 85.8 cm** on a 1 m shell (a front flipper's tip, glide to the top of the beat). `bigtank_turtle.json` says `wpo_cm` 89. `aquarium/scene/big-tank.json` says 80: too small, the flipper tips would be cut.

`bigtank_turtle_check compile`: both shaders compile with dxc (shader model 6.6, HLSL 2021) inside a function of the shape the engine makes for a Custom node, with no warnings.

## 5. Two edits outside these files

Both are in (24 Dec 00:50): `Turtle.record()` returns `bigtank_turtle.record(...)`, and the world's `message()` sends each animal's own `k` (zeros for one that gives none; the manta's `k` is its tail's curve, the sharks give none). The turtle's `wpo_cm` in `aquarium/scene/big-tank.json` is 89.

## 6. What the Unreal build has to do

1. Get the two `.hlsl` files into the project's `Shaders` folder the way the manta's get there.
2. Merge `bigtank_turtle.json` into the spec as the sharks' json is merged: `numbers` into the spec's numbers (for `code()`), `textures` and `meshes` into the import.
3. In `bring()`: set `use_full_precision_u_vs` on `SM_BigTankTurtle` as on the manta, and log its coordinate sets. It must say 3.
4. Build `M_BigTankTurtle` as `manta(sp)` is built (same shading model and flags). The move node:
   - `LP` LocalPosition, `Nl` VertexNormalWS, `Ex Ey Ez` the instance's axes;
   - `Par` TextureCoordinate 1, `Par2` TextureCoordinate 2, `Kind` the vertex colour's alpha;
   - `Phase` pair(0), `Amp` pair(2) as it is (no `Full`), `Bend` pair(4), `Pect` pair(6, 0.5), `PAmp` pair(8);
   - `K` pair(12), pair(14), pair(16) appended to a float3; `HasK` a scalar parameter.
   - Outputs `V0 V1 V2` (float3 each) through vertex interpolators to the skin node; the return to World Position Offset.
5. The skin node: `bigtank` + `bigtank_turtle_skin`, wired as the manta's (`UV` TextureCoordinate 0, `VC` the vertex colour with its alpha, `ColourTex`, `NormalTex`, `SurfTex` the turtle's three, `GrainTex` the shared grain, `Skin` a vector, start at (1.0, 0.15, 0.35, 1.0)). Outputs as the manta's.
6. `max_world_position_offset_displacement` = `wpo_cm` x the shell in metres: 89 at 1 m.
7. `HasK`: 1 once the plug-in sends floats 12 to 17 for the turtle and the world sends its own `k` (section 5). Until both are true keep it 0, or the head reads the manta's numbers and looks hard right.
8. Stills: `poses` in the json has three moments of the behaviour's own glass visit at the south TV (`beat`, `turn`, `along` with the near flipper folded), each a row of placement and 18 floats, as the manta's.

## 7. The hind flippers' undersides

They were flat bone colour. Now as the front flippers': pale at the root with faint seams, grey plates parted by bone towards the tip and the margins. Judged on the map only.

## 8. Not checked

- Anything in Unreal: the import, the material, the look.
- Whether the glTF importer keeps a third coordinate set and the vertex colour's alpha. If either is lost the flippers will not move. A way round exists (the same numbers fit in the vertex colour's rgb on the parts that are not plain), but it is not built.
- Whether the plug-in gives this mesh's instances floats 12 to 17, and that they are `k` in that order.
- Which way the relief stands (out or in) in the engine. It follows the manta's convention; a still at a low light will show it.
- The skin shader's roughness and specular numbers: copied from the manta's, untuned for horn and scales.
- The film (`bigtank_film`) with the new undersides and with the pose taken through the record: no render was made.

## 9. The turtle on its own flippers (24 Dec)

`aquarium/tools/bigtank_turtle_swim.py`, switched on by naming `turtle` in the tank's `propel`. Nothing sets its place: the drawn pose is cut into 28 pieces (7 of shell, the head, 8 strips of each front flipper, 2 of each hind one), and it goes where they push it (`aquarium/service/world/swim.py`).

- **The loops are compiled** (`_shape`, `_place`, `_sense`, `_act`, `_push`). The same arithmetic in numpy is `aquarium/service/tests/turtle_plain.py`; `test_swim.py` holds the two together to 1e-8 over 600 steps. A change to what the turtle does is made in both. Numbers of the drawn turtle are handed in as arrays (`_K`): the compile is cached and would not see them change in `bigtank_turtle.py`.
- **From rest**: at no speed the down stroke of the outer front flippers pushes 24 N up for 10 N forward, ahead of its middle, and the nose goes up. So the flippers' front edges go down before the stroke (`FIRST`), and the strokes start at half size (`SOFT`) and grow to full by 0.8 of its cruise (`SWELL`). A beat from a full glide begins with the flippers raised (`START`).
- **The stroke** (`bigtank_turtle.TWIST`, second set): the blade is 44 degrees nose down in the down stroke and 22 nose up on the way back. As first drawn (72 and 28) it was like a propeller in too low a gear: 1.5 shell lengths a beat whatever the force. With the shell's drag at the measured glide loss (0.11 of its speed a metre) it now makes about 2.4 beating without a pause in open water, and up to 3.3 with glides.
- **It weighs nothing in the water**: its lungs trim out a drift up or down with no more than 6 newtons (`NEUTRAL`). Going more slowly it takes fewer and smaller strokes; it does not hold itself up by them.
- **Its hind feet** trail close together with their outer edges turned 40 degrees down (`bigtank_turtle.FEET`; the angle is a GUESS). They are its fin and its rudder: without them a slide of 0.1 m/s swung its head 26 degrees off in 3 s, and it had to stroke all the time to go straight. With them it steers in the glide.
- **A turn** needs a force to the side, and it comes from lift: it leans into the turn (`BANK`, `ROLL`), looks up into it (`PULL`), and the flippers' lift pulls it round. Its corrections are resolved in the leaned body's own axes (`flat`, `over`). Only a turn harder than `INNER` takes a one-sided stroke. For this the down stroke has to be the strong one: when the up stroke pushed harder, the faster outer flipper rolled it outwards. The hardest turn it can hold is about 12 degrees a second, leaning 48 degrees, a circle some two shells in radius. **The hardest turns** (all three grow with the square of the wish) also beat the outer flipper quicker (`HURRY`), hold the inner one out, and lean less (`UPRIGHT`).
- **Beats and glides**: a beat's rate and its size fade together, over about a second, out of a stroke and into one (`HOLD`). Nothing stops in one frame.
- **Nothing it wants or strokes with is set; it is moved by an acceleration** (owner, 24 Dec: all animals' movements smooth). The turn, the climb and the speed it wants (`MIND`), its beat's rate (`QUICKEN`), its hind feet's swing (`SWING`), its look (`LOOKS`) and its flippers' folding go to their goal as a well damped spring does (`_come`), as the sharks' do. A new wish goes in before `_come`, never after it: one switch after it (no turn while it lies on the sand) was a jump. `QUICKEN` slower than about 0.45 s costs the hard turn (28.9 degrees a second at 0.5), `LOOKS` slower than about 0.2 the level start.
- **What it does is its own** (owner, 24 Dec: no paths, no turns, no timetable). `SwimTurtle` has air that runs down (faster when it works, slowly when it lies still) and fills while its nostrils are out; a tiredness that grows as it swims and goes as it lies on the sand; an interest in the glass that comes and goes by chance and is used up there; a turn, a depth and a pace that wander. From those it breathes, rests and noses along the glass. The world's timetable leaves it alone (`has_wishes`, `bigtank._urges`); an event from the Room page only changes how it feels (`tell`). Its numbers are `HABITS`; `aquarium/tools/bigtank_turtle_life.py` measures what they lead to. How often it is in a window is told, not tuned for.
- **Its room** is `room = (left, right, back)`, an attribute the world may set at any time. It is read each step. Made smaller round the turtle, the turtle swims back in.
- **Others**: it steers clear with the tank's shared look-ahead (`bigtank_ahead.Ahead`, given to it as `ahead`). Only a touch (4 cm, `BUMP`) presses on its shell.
- **The breath**: short of air, it first turns to where it has 9 m of open water ahead (`OPEN`), because the way up, the breath and the way down are nearly straight. It comes up at 0.35 radians, stops beating when its nostrils are out, holds its nose up by the neck and its lungs, and goes down when its air is full. If it comes up badly and lies there with its nose under, it dips a metre and comes up again.
- **The dive** (`PLUNGE`): quick strokes, one a second, for 3.5 s at most. The up stroke is whole and the down stroke 0.4 of it (`DOWNS`), with the flippers' front edges held down until its nose is down (`FRONT_DOWN`). Down strokes of full size throw its nose up at no speed. Both flippers beat alike and no turn is asked for: with a turn, the roll correction used up the flippers' reach and it skimmed along under the surface. Going faster than it wants to, it strokes smaller. Do not shift the big half earlier in the beat (`LEAD`): it was tried, and the nose stays up.
- **The glass**: it goes along it 1.25 shell lengths off (`PASS`). It begins its turns early, because its body answers two seconds late (`_walls`). Closer than about one shell length it draws its flippers in.
- **Walls** are forces: the sand carries it, the glass gives 2 cm, what is out of the water weighs what it weighs. It lies on the sand with its flippers folded to 0.6 (`LAID`): folded right back, the drawn tips hang 2 cm below its belly.
- **It rests on open sand only** (`_ground`): tired over a rock, it swims on over it and settles beyond. In passing, the shared look-ahead takes it round rocks (it is given the scene's boxes).
- **The shader is behind** until `aquarium/handover/wip/big-tank/turtle-twist.patch` is applied (`git apply`): the new blade angle, the hind feet, and `TRIM`'s 0.70 aside. All three are for a turtle on its own flippers only; the one that is carried along looks and moves as before. Until then `bigtank_turtle_check move` disagrees for such a turtle.
- **Guesses**: the metacentre, the lungs' place, the hind feet's angle. The drag is set so that its glide loses what the notes say.

### Measured (24 Dec, evening)

`bigtank_turtle_life`, four lives of 15 minutes, room as the scene has it (11.75 m to each side, 22.5 m deep):

| | m/s | strokes a minute | nose up | off level | lengths a stroke | gliding |
|---|---|---|---|---|---|---|
| straight | 0.49 | 8.0 | -2.5 | 4.9 | 3.65 | 57% |
| wandering, all of it | 0.49 | 11.2 | -1.6 | 5.2 | 2.65 | 43% |
| turning hard | 0.50 | 20.2 | 1.3 | 5.7 | 1.48 | 8% |
| going to the glass and along it | 0.40 | 8.7 | -1.2 | 3.7 | 2.76 | 46% |
| close to it | 0.27 | 7.7 | -1.6 | 2.9 | 2.12 | 43% |
| up to breathe and down | 0.61 | 21.0 | 5.9 | 12.1 | 1.75 | 28% |
| all but rest | 0.48 | 11.8 | -0.8 | 5.8 | 2.45 | 42% |

- In that room and in the largest (13 m, 30 m deep): in a window 71% and 76% of the time, longest gap 54 s and 62 s (means of the four lives), close passes 3.5 and 2.8 in ten minutes, breaths 3.0 and 2.8.
- "Off level" is the mean angle of the shell from level, degrees; it nods with each stroke.
- (The table and the visibility are from before the wishes were eased. After it, the same four lives: 0.50 m/s, 12.7 strokes a minute, 2.35 lengths a stroke, gliding 40%. That is within what one life differs from another.)
- **From rest**: nose -5 to +8 degrees, 0.41 m/s after nine seconds.
- **Asked for 35 degrees a second** it makes 30.0 to 31.7, depending on where in a beat it is asked, on a radius of 0.88 m, sideways 0.15 m/s at most. The test's limit is 30: there is no slack in it.
- **Dives**, eight from different places: nose 15 to 21 degrees down within 5 s, 1 m further down after 5.4 to 8.4 s, 0.87 m/s at most. The real ones tip to about 40 degrees and let their flippers hang while they breathe (film: REpcvnGY958 at 28 s, 53gHd3N8m-o at 5 s).
- It slides sideways faster than 0.10 m/s 3 to 4% of the time. The rare fast slides (up to 0.58 m/s, once in two hours) were all, where traced, a front flipper pressing on the glass as it turned within a metre of it.
- One life in eight went 1.3 m past the edge of its room, once.
- Asked to rest far more often than it would, it stood with a flipper up to 20 cm inside a rock's box for 1.5% of one life in four. The boxes are larger than the rocks.
- **Smoothness** (`smooth.py`, four lives): the turn, climb and speed it asks of its body never jump by more than 0.02 in a step (before: 3.8 times a minute together). Front flippers as it settles on the sand 170 degrees a second a second (before 1270), leaving it 120 (1430).
- **The dive's strokes are the hardest thing it does** (the flipper 5700 degrees a second a second, the nose 610, at the top of each stroke): it is the quick stroke itself, not a switch. Slower ones are softer and miss the dive's limit, nose 12 degrees down within 5 s in all eight dives: at 0.9 a second 4500 and 11 degrees, at 0.8 3500 and 9 degrees (`dives.py`).
- What knocks are left are touches: a flank meeting the sand as it lands (roll 530 to 580), and once in an hour a bad surfacing close to the glass.
- `STRIDE` sets its beat: at 2.0 a cruise is beaten at the film's 3.6 s. At 2.4 it was slower than the film and made 0.38 m/s.
- The scripts and their results are in `aquarium/handover/wip/big-tank/parked/turtle/` (the last in `results/round5/`) and `turtle-round4/`. `mkpatch.py` writes `turtle-twist.patch`.
