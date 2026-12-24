# Tank shell, Run 2, stage "build"

24 Dec 2026. One builder, on the processor only. **Nothing here has run in Unreal.** What follows is true of the processor's pictures, of dxc, of the dry run and of numbers; the first picture from the engine is the next stage's first job (the last section).

The view's note is `aquarium/handover/tank-shell.md`; its new section "For the views" says how a view calls the shell.

## 1. What was built

| What | File | Checked by |
|---|---|---|
| The settings and the water: `Shell`, `Lamp`, `terrarium()`, `eye()`, `panes()`, `place()`, `bed()`, `room_for_animals()`, `squash()`, `seam()`, `edge_glow()`, `Ripple` | `aquarium/service/world/tank_shell.py` | 11 tests |
| The moving tracer: `still`, `sheet`, `film`, `join`, `beside` | `aquarium/tools/tank_shell_motion.py` | looking, in rounds (section 3) |
| The record Unreal reads, and its own check | `aquarium/tools/tank_shell_export.py` | its rows drawn through the exported camera over the tracer's picture: the tank's corners agree to 0.000 px |
| The shell in Unreal | `aquarium/unreal/Python/aq_tank_shell.py` | `unreal_dry.py` clean |
| Seven shader files | `aquarium/unreal/Shaders/tank_shell*.hlsl` | all six nodes through dxc; the shared water against the world's, number for number |
| The shader check and the dry run's table | `aquarium/tools/tank_shell_check.py` | |
| Tests | `aquarium/service/tests/test_tank_shell.py` | 11 pass |
| Run 1's sketch, now importing the settings from the world module | `aquarium/tools/tank_shell_sketch.py` | used by the tracer and the export (section 5) |

**The water is one small field for each enclosure** (`Ripple`): a fixed table of 24 plane waves (8 that run away from the filter's return, each coming back once off the far end and once off the front or back glass), 5 to 16 cm long, 3.2 to 5.8 Hz, each at the rate real water gives its length (gravity and surface tension). A shell scales the table by its `ruffle` (the surface's slope) and turns it by its `flow`. The terrarium adds a dripper: each drop a packet of short rings that runs out at 22 cm/s, spreads, dies in under two seconds, and comes back off the front glass. The n-th drop falls at the dripper's own uneven rate: it is a tap, not a schedule.
The same table goes into the shaders as text, so the mirror, the waterline, the lamp's net and a view's world all hold the same water. `tank_shell_check.py numbers` compiles the shared shader as C++ and compares: height, slope and bend agree to 0.15%, the net to 0.0014, the squash to a hundred-thousandth of a centimetre.

**The lamp's net is physics, and it says something a view must know.** The light that lands on a point came through the surface a little aside; where the surface bends it gathers or thins (`Ripple.caustic`). Two things kill the net: a long lamp (a 1.2 m bar gives none at all: the film's tanks, under bars, show none either) and a lamp close to the water (a spot 14 cm up over 60 cm of water gave 6%). A small source 20 cm or more above the water gives a real net (21% on the sand at ruffle 0.07; the terrarium's domes 62 cm up give a strong one). A view that wants shimmer hangs a small lamp high; a view under a bar gets even light, as it should.

**In Unreal** (designed and checked offline, not seen):
- Five materials for every tank view, built once under `/Game/Aquarium/TankShell` (`M_TankShellSolid`, `M_TankShellMirror`, `M_TankShellLine`, `M_TankShellWater`, `L_TankShellLamp`) and the collection `MPC_TankShell` (`Lamp`, 0 to 1). An enclosure is an instance of each with 20 numbers of its own, kept in the view's folder (`ROOT/<Folder>/Shell`).
- Geometry is the engine's own cube, cylinder and plane, instanced: nothing is imported. One enclosure is 5 or 6 draw calls and its lights: solids (27 to 29 cubes; 4 cylinders more for domes), mirrors (the surface and each glass end), the waterline strips, the water sheet; a rect light for each lamp and one for its light thrown back by the front glass.
- The mirrors (glass ends from inside, the surface from below, the pool from above) follow the thrown-back line of sight through the picture already drawn (16 steps and 4 halvings in the scene's depth) and take the colour they meet: `tank_shell_mirror.hlsl`. The engine's names it uses were read in the installed 5.9 source.
- The depth squash (1/1.36 under the waterline, the room's real eye kept): the shell's own pieces are written as drawn; a view's materials call `aq_tank_shell.squash(g, rec, moved)` (`tank_shell_squash.hlsl`).
- The water's colour is one sheet at the front glass that multiplies what is behind it by what its true stretch of water takes (`tank_shell_water.hlsl`); each view sets `loss` and `veil`.

## 2. How to run it

```bash
CPU=aquarium/tools/builder_cpu.sh        # every line below is a processor job: one at a time, detached, with a log (see "Faults")
$CPU python -m aquarium.tools.tank_shell_motion still --which tank --t 1 2              # --which terrarium; --size 480x270 --ss 1 for a quick one
$CPU python -m aquarium.tools.tank_shell_motion sheet --which tank                       # twelve panels -> <workspace>/renders/tank_shell/motion_tank_sheet.jpg
$CPU python -m aquarium.tools.tank_shell_motion beside --which tank --tag _r5            # the film's sheet over ours
$CPU python -m aquarium.tools.tank_shell_motion film --which tank --tv south --ss 1x2    # then --tv north, then `join --which tank`: one TV at a time keeps it under 1.5 GB
$CPU python -m aquarium.tools.tank_shell_export --which tank --check                     # writes <workspace>/assets/tank-shell/tank-shell.json; --which terrarium
$CPU python -m aquarium.tools.tank_shell_check                                           # dxc on every shader, then the numbers
$CPU python -m pytest -q aquarium/service/tests/test_tank_shell.py
L=/Game/Aquarium/TankShell/TankShell.TankShell
$CPU python -m aquarium.tools.unreal_dry aq_tank_shell "bring()" "materials()" "open=/Game/Aquarium/Reef.Reef" "!level('south-screen')" "open=$L" \
     "level('south-screen')" "level('north-screen', 'tank-shell-terrarium')" "still(TMP)" "live()" "leave()" --nodes aquarium.tools.tank_shell_check
```

A full sheet (960 x 540 each TV, 2 x 2 rays a pixel) is about a minute of set-up for each TV and 5 to 9 s a frame on today's loaded machine, 1.4 GB at its peak. The films were made at 1 x 2 rays a pixel (half the work; every edge of a tank seen square on is level or upright, so little is lost).

## 3. The rounds of looking

Each round: the twelve-panel sheet (both TVs whole at two moments, three close crops, one crop at steps of a thirtieth of a second, both whole four seconds on), read whole and in crops beside the film's sheet (`<workspace>/assets/tank-shell/references/film.jpg`), the photographs (`details.jpg`, B1 to B12) and, from round 2, frames I cut from the film itself (4:28: four frames in a row of its waterline). The sheets are kept in `<workspace>/renders/tank_shell/rounds/`.

**The tank**

| Round | Sheet | The three worst differences a viewer would see | What changed |
|---|---|---|---|
| 1 | `tank_round1.jpg` | 1. The band under the surface was static noise, not a mirror. 2. No net of light under the spots. 3. The grey solids were flat: no shadows, and the front glass's light as strong as the lamp's. | 1 was a bug: the rays that wait at the surface restarted a millionth of a metre short, the same size as the test for a hit, so some missed the water and went up into the air. 2 was physics (a 3 cm source 13 cm up smears the net away): smaller source. 3: the lamp's own light is now stopped by what stands in it; the glass's share 0.85 to 0.6. |
| 2 | `tank_round2.jpg` | 1. The net still could not be seen (6% on the sand). 2. Heavy black seams in the back corners, and their fat black wobbling image in the surface; the film's rimless tanks are glued clear and their glass edges glow pale green all round, where ours were dark. 3. The waterline read as a double band 2 cm thick, not one fine bright line. | The spots hang 20 cm up with a 6 mm source over a brisker surface (ruffle 0.07): 21% on the sand. `seam()`: pale in a rimless tank, black in a framed one. `edge_glow()`: cut glass edges carry the tank's light. The stain band at a little over half its strength. |
| 3 | `tank_round3.jpg` | 1. The sand seen in section against the front glass was a black band (film 4:48: a pale, lit band). 2. The net was clear on the back wall and still faint on the sand: the half of the sand's light that the front glass throws back was drawn smooth and filled the net in. 3. The meniscus on the back and end panes: ruled pale lines, brighter than any photograph shows. | The section is lit as grains standing in the water. The light off the front glass carries the lamp's net too, mirrored (it came through the same surface): in the tracer, in `tank_shell.hlsl` and in the lamp's light function. Those lines at half strength. |
| 4 | `tank_round4.jpg` | 1. In a still the net on the sand is still slight: the pale sand is near white under the spots, which flattens it. 2. The right TV's lamps are cut by the top of the picture (they must hang 20 cm up to make a net at all). 3. Grey blocks on a test grid: nothing of the film's colour and planting. That is this stage's brief, and it is what a viewer would notice first. | Spots from 0.6 to 0.5. Nothing for 2 and 3: they are the lamp's physics and the views' work. |
| 5 | frames of the 15 s film (section 4) | see section 4 | |

**The terrarium**

| Round | Sheet | The three worst differences | What changed |
|---|---|---|---|
| 0 | a small still | Every face in the air that the lamps do not reach was black. | Painted walls throw the lamps' light about the air inside (`_light`): no face in there is black. In Unreal that is Lumen's job. |
| 1 | `terrarium_round1.jpg` | 1. No drip rings: Run 1's nozzle hangs over the stand-in log, so the drops never reached water. 2. From the raised eye (20 cm, the terrarium builder's choice) the pool's surface is a strip about 12 pixels high at 540, most of it behind the log: it reads as a bright line with a mirror in it, hardly as a surface seen from above. 3. The stand-in log and block are dark slabs across the middle. | The clip's nozzle moved over open water near the front glass. 2 is the eye and the layout, not the shell: said in "Still wrong". |
| 2 | frames of the 15 s film (section 4) | see section 4 | |

What reads right, by the same looking: a lit glass box smaller than the window, its lamp over it and a glow on the wall; pale green glass edges all round; one fine bright waterline that rides the water; a band under the surface that repeats the back wall and wobbles; a mirrored far end repeating the nearest block; sand with a clean top line in section; the stand under it. In the terrarium: the waterline right across, the break of the log and block at it, and a lively net on the pool's floor.

## 4. The films

FILMS_PLACEHOLDER

## 5. Still wrong, and what to distrust

- **No picture from the engine.** The Unreal half is code that compiles and a dry run that is clean. The lamps' strength (`CANDELA`, `GAIN` in the export: a white card a metre under a lamp of power 1 should read 0.30) is reckoned, not seen. The mirror shader has never drawn a pixel.
- **The tracer is grey and has no bounced light** but a flat sum; it is a check of shapes, shares and motion, not of colour or brightness.
- **The net on the sand is slight under lamps near the water.** That is what the physics gives; if the owner wants the "swimming-pool" net in a tank view, that view hangs a small lamp higher. On the processor it is clear on the back wall and on the terrarium's pool floor.
- **The terrarium's pool from above is a thin strip** at the eye its builder chose. The shell draws it rightly (Fresnel mirror, rings); what a viewer gets is a line with ripples in it. More surface needs a higher eye or a lower waterline: the terrarium view's call, with Run 1's `terrarium.jpg`.
- **Under the pool's surface seen from above, things are drawn at their true depth.** A real pool looks a quarter shallower from above. Only what is seen through the front glass is squashed. Not built.
- **Rings from animals** are not in the shaders (only the dripper's). The dripper's rings are in the mirror and the waterline, not in the engine's net on the floor.
- **The films are 1 x 2 rays a pixel**: sloping edges (the bed's top line, block edges running into depth) are smoothed down the picture only.
- **Run 1's sketch** (`tank_shell_sketch.py`) keeps its own frozen ripple and black seams for its own pictures; only its settings moved out. SKETCH_PLACEHOLDER
- The film looked at shows rimless show tanks only. The framed, hooded home tank (cichlid, goldfish) is covered by photographs and by the export's rows (rim `trim`, lamp `hood`), which were not drawn in motion here.

## 6. Faults and things to know in the common tools (none edited)

- `aquarium/tools/builder_cpu.sh` with the keeper's governor: a job started in the foreground of a session's shell is lost when the governor pauses it (the shell reports exit 147 and the job dies). Every job here ran detached with its own log: `( aquarium/tools/builder_cpu.sh <command> > LOG 2>&1; echo "exit $?" >> LOG ) &`, then the log is read.
- The four shared slots: a job waited 10 to 19 minutes for one, several times. One chain of commands in one turn of the slot (a small script given to `builder_cpu.sh`) is the way to work.
- `aquarium/tools/unreal_dry.py`: the stand-in never changes which level is open, so a module whose `level()` checks that its own level did open (as `aq_bigtank.level` and `aq_tank_shell.level` do) fails in the dry run unless the call is preceded by `open=<that level's path>`. The header's first example (`"level('south-screen', 'none')"` with no `open=`) does not say so.

## 7. Next: in the engine

Single jobs for the queue, each under five minutes. The records must be fresh first (processor): `$CPU python -m aquarium.tools.tank_shell_export --which tank` and `--which terrarium`.

```bash
PY="$HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs"
S="scene_still --module aq_tank_shell --shaders 'tank_shell*.hlsl'"
# 1 to 5: the materials, one a job, the plainest first, so that a shader the engine refuses is known by name
$PY add tank-shell --minutes 4 --who "tank shell" "$S --name tank_shell_m1 --steps bring,materials --call \"materials=materials(['solid'])\""
$PY add tank-shell --minutes 4 --who "tank shell" "$S --name tank_shell_m2 --steps materials --call \"materials=materials(['lamp'])\""
$PY add tank-shell --minutes 4 --who "tank shell" "$S --name tank_shell_m3 --steps materials --call \"materials=materials(['line'])\""
$PY add tank-shell --minutes 4 --who "tank shell" "$S --name tank_shell_m4 --steps materials --call \"materials=materials(['water'])\""
$PY add tank-shell --minutes 4 --who "tank shell" "$S --name tank_shell_m5 --steps materials --call \"materials=materials(['mirror'])\""
# 6: the first picture: the brief's tank through the left TV, 1280 x 720
$PY add tank-shell --minutes 5 --who "tank shell" "$S --name tank_shell_south --size 1280x720 --steps level,still"
# 7: the right TV (the spots, the net)
$PY add tank-shell --minutes 5 --who "tank shell" "$S --name tank_shell_north --size 1280x720 --steps level,still --call \"level=level('north-screen')\""
# 8, 9: the terrarium's variant through each TV
$PY add tank-shell --minutes 5 --who "tank shell" "$S --name tank_shell_terr_south --size 1280x720 --steps level,still --call \"level=level('south-screen', 'tank-shell-terrarium')\""
$PY add tank-shell --minutes 5 --who "tank shell" "$S --name tank_shell_terr_north --size 1280x720 --steps level,still --call \"level=level('north-screen', 'tank-shell-terrarium')\""
```

Each `materials` job's log is the test: a material that the engine cannot compile shows there by name. Each picture is `<workspace>/renders/unreal/<name>/`.

**What the next stage does first, in this order:**
1. Jobs 1 to 5. If a material fails, the likeliest are the mirror (the engine's own names for the picture already drawn: `CalcSceneDepth`, `DecodeSceneColorForMaterialNode`, `ResolvedView.*`; they were read in the installed source but never compiled by the engine) and the solid's four numbers for each instance carried from the vertex stage.
2. Job 6, and lay its picture beside the tracer's left TV at the same moment (`tank_shell_motion still --which tank --t 0`; the engine's still starts its clock near 0, and the water is the same table). Look first at: the lamps' strength against the solids that are lit by sums (if the bed and blocks are far brighter or darker than the walls, scale `CANDELA` in the export; nothing else should need it); whether the mirrors show the back wall and blocks, and what they take where the thrown-back line leaves the picture; the order of the see-through pieces (mirror, then water, then waterline); whether 12 mm glass edges survive at 1.7 mm a pixel.
3. Jobs 7 to 9. In the terrarium: the pool from above (Fresnel), the rings, and the cylinders' turn (a dome's rim).
4. Then a 10 s clip from the engine (the scenes' own film drivers are the pattern: `aquarium/tools/bigtank_still.py`) beside the processor's film, frame for frame: the motion must be the same water.
5. Lumen's four settings (`LUMEN`) are in the still only; compare one still with and one without (`still(..., cvars={...})`).
