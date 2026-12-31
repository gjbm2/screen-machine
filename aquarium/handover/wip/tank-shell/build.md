# Tank shell, Run 2, stage "build"

24 Dec 2026, one builder, on the processor only. **Nothing here has run in Unreal.** What follows is true of the processor's pictures, of dxc, of the dry run and of numbers; the first picture from the engine is the next stage's first job (section 6).

The first design (a smaller tank seen inside a wall) was thrown out by the owner at 09:25 and is gone from the module, the tools, the shaders and the notes: no rim, hood, stand, shelf, wall, glass edge or dry band is left behind any setting. The eye changed at 09:35 to
one standing in front of each TV. Kept from it: the ripple field, the mirrors, the depth squash. Run 1's sketch (`tank_shell_sketch.py`), which could only draw the old design, is deleted. How a view uses all this: `aquarium/handover/tank-shell.md`, "For the views".

## 1. What was built

| What | File | Checked by |
|---|---|---|
| The eye, and what the shell's own grey pictures show | `aquarium/scene/tank-shell.json` | read by everything below |
| The settings, `panes()`, `fit()`, `place()`, `squash()`, and the water | `aquarium/service/world/tank_shell.py` | tests |
| The moving tracer: `still`, `sheet` (the film's frames over ours), `film` | `aquarium/tools/tank_shell_motion.py` | looking, in rounds (section 3) |
| The record Unreal reads | `aquarium/tools/tank_shell_export.py` | its rows drawn through the exported cameras over the tracer's picture (`export_check_*.jpg`): they sit on the edges; the front glass's corners are the picture's to 0.0000 px |
| The shell in Unreal | `aquarium/unreal/Python/aq_tank_shell.py` | `unreal_dry.py` clean |
| Eight shader files | `aquarium/unreal/Shaders/tank_shell*.hlsl` | all through dxc; their water, light and squash against the world's, number for number |
| Tests | `aquarium/service/tests/test_tank_shell.py` | 13 pass |

**The water** is one small field for each enclosure (`Ripple`): a fixed table of 33 plane waves (11 that run from the filter's return, each back once off the far end and once off the front or back), 2.6 to 16 cm long, each at the rate real water gives its length. `ruffle` is the surface's
slope, `lively` how much more at the filter's end. The terrarium's dripper adds rings: each drop a packet of short crests that runs out at 22 cm/s and dies in under two seconds, at the dripper's own uneven rate. The same table is compiled into the shaders.
**Its speed was measured against the film, not chosen:** the waterline of the empty tank (the goldfish film, 0:04 to 0:14, 30 frames a second) has its middle power at 4.8 Hz, half of it between 4.1 and 5.8; ours has 3.4 Hz in height and 4.3 Hz (half between 4.3 and 5.0) in slope.

**The light.** Each lamp gives straight light with its net (light gathered and spread by the surface above), the same again thrown back by the front glass, and a share with no direction. A long bar gives no net, a small lamp high up gives a clear one. The haze sums the lamps' light along the line of sight.

**In Unreal** (designed and checked offline, not seen):
- Six materials for all tank views, built once under `/Game/Aquarium/TankShell` (solid, mirror, line, water, haze, lamp), and the collection `MPC_TankShell` (`Lamp`, 0 to 1). An enclosure is an instance of each with its own numbers.
- The engine's own cube and plane, instanced: nothing to import. One tank is five draw calls: the solids (7 cubes), the mirrors (3), the water sheet (multiplies), the haze sheet (adds), the line. The terrarium: 13 cubes, 1 mirror.
- Two rect lights a lamp (under water; off the front glass, without shadows), three in the terrarium (and one in the air).
- The mirrors follow the thrown-back line of sight through the picture already drawn; the surface and the ends fold into each other at the upper corners, so one bounce shows two mirrors.

## 2. How to run it

```bash
CPU=aquarium/tools/builder_cpu.sh        # one job at a time; start it as the tool's own background job, never detached
$CPU python -m aquarium.tools.tank_shell_motion still --which tank --t 1 2 --ss 1x2       # --which terrarium
$CPU python -m aquarium.tools.tank_shell_motion sheet --which tank --ss 1x2 --tag _r3     # a round's sheet -> <workspace>/renders/tank_shell/rounds/inside_tank_r3.jpg
$CPU python -m aquarium.tools.tank_shell_motion film --which tank --ss 1x2                # 15 s, both TVs -> <workspace>/renders/tank_shell/motion_tank.mp4
$CPU python -m aquarium.tools.tank_shell_export --check                                   # the record, and its outlines over the picture; --which terrarium
$CPU python -m aquarium.tools.tank_shell_check                                            # dxc on every shader, then the numbers
$CPU python -m pytest -q aquarium/service/tests/test_tank_shell.py
L=/Game/Aquarium/TankShell/TankShell.TankShell
$CPU python -m aquarium.tools.unreal_dry aq_tank_shell "bring()" "materials()" "open=/Game/Aquarium/Reef.Reef" "!level('south-screen')" "open=$L" \
     "level('south-screen')" "level('north-screen', 'tank-shell-terrarium')" "still(TMP)" "live()" "leave()" --nodes aquarium.tools.tank_shell_check
```

A frame of both TVs at 960 x 540, 1 x 2 rays a pixel, takes 2 to 4 s on the loaded machine, so a 15 s film took 19 to 23 minutes and a round's sheet about one. The gate's queue costs more than the work: 80 minutes for one slot this morning. Put everything for a round in one script.

## 3. The rounds of looking

Each round's sheet lays the film's frames over ours, the same number at the same spacing: both tanks and both TVs whole, a second apart; then three telling parts at four moments a fifteenth of a second apart. The films: an empty tank that fills the picture (goldfish, `ryukin_on_gravel`), a tank under spots (planted,
`wild-discus-1120l`), and for the terrarium two zoo pools. Sheets: `<workspace>/renders/tank_shell/rounds/inside_<tank|terrarium>_r<n>.jpg`. (Void, the rejected design's: `tank_round*` and `terrarium_round*` there; `motion_*_north.mp4`, `motion_*_south.mp4`, `motion_*_sheet.jpg`, `layout`, `eye`, `choices` and `terrarium.jpg` a folder up; the folders `review/tank-shell-1-film` and `-2-build`.)

**The tank**

| Round | The three worst differences a viewer would see | What changed |
|---|---|---|
| 1 | 1. Flat, dim light: no fall-off, no pools. 2. The mirror under the surface was too smooth; the film's breaks into fine level dashes. 3. No rippling light on the bed. | The light with no direction goes by the share of each beam that lands on the water; shorter waves in the table (from 2.6 cm); glints by the line's true slope; softer edges to a cone. |
| 2 | 1. The bar's light came down as three separate shafts: a fault (the haze looked at the bar in three points). 2. Still duller than the film. 3. The mirror's picture changes wholly in a fifteenth of a second, the discus film's streaks do not. | 1: the exact sum for a line that glows, in the tracer and the shader. 2: lamp power 2.4 to 3.2. 3: measured (section 1): the empty tank's water is as quick as ours, so it stays; the discus tank is a calmer one. |
| 3, first still | 1. Milky: the haze lifted everything and hid the fall-off from bright at the top to dark below. | Haze halved for the default water; kept only under the spots, where the film shows shafts. |
| 3, the sheet | 1. The left tank's back wall was nearly one tone; the film's goes from almost white at the top to mid grey. 2. The mirror over it was blank for the same reason. 3. Grey solids, no planting (this stage's brief). | A bar had a spot's soft edge, which kept 7 % of its light on the wall near the surface. The softness now goes with the cone (`soft`, in the tracer and the shader), the default bar is open (80 degrees), and the light with no direction is down by a third. |
| 4 | 1. The band of wall just under the surface is a little darker than the wall below it; in the film it is the brightest. 2. Shadow sides are flat: no bounced light in the tracer. 3. The glints along the line are a little even in their spacing. | Nothing. 1 follows from light entering water never running flatter than 48.6 degrees; the film's lamp stands almost over its back wall, and a view that wants the glare moves its lamp back (`z`). 2 is Lumen's. |
| 5 | Frames of the 15 s film at 1/30, 1/10 and 2/15 s apart: the same three. The post, the fish and the pale seams break into blobs in the mirror as in the film; the net crawls over the sand under the spots and is absent under the bar. | |

**The terrarium**

| Round | The three worst differences | What changed |
|---|---|---|
| 1 | 1. The waterline glinted all along like white stitching. 2. Flat light. 3. Milky water. | Glints only where the line really leans; the light as above; less stray light under water. |
| 2 | 1. The dripper's rings can hardly be seen: from a standing eye the pool is a strip 3 cm high. 2. The bed too pale. 3. The stand-ins are plain lumps. | The nozzle over open water; 1 is the eye's geometry. |
| 3, first still | 1. The bed still near white. 2. The water pale rather than green and deep. | Lamps 5.0 and 3.6 to 4.0 and 3.0; haze halved. |
| 3, the sheet | 1. Bed still pale. 2. Water still thin and grey beside a zoo's pool. 3. Rings lost in the thin strip. | The water takes more (`loss` 0.60, 0.26, 0.55). |
| 4 | 1. The rings are still barely seen: what they would bend is a plain wall. 2. The pool's top is a strip 3 cm high. 3. Plain lumps, plain walls. The water now reads green and deep, the line is thin and dark, and things break at it. | Nothing: 1 and 2 are the eye's height, 3 is the terrarium view's work. |
| 5 | Frames of the 15 s film, and its pool strip enlarged three times at 1/6 s apart: the mounds and stone lie in the water as broken reflections that shiver, the line rides up and down with small dark crests, a drop's ripples pass along the log. The same three remain at life size. | |

## 4. Still wrong, and what to distrust

- **The bar tank's back wall is not brightest at the very top**, as the film's is (round 4). Move the lamp back to get it.
- **The terrarium's drip rings can hardly be seen** from the standing eye.
- **No picture from the engine.** The lamps' strength (`CANDELA`, `GAIN`, `FILL` in the export: a white card a metre under a lamp of power 1 should read 0.30) is reckoned. The mirror and haze shaders have never drawn a pixel.
- **The tracer is grey and has no bounced light** but a flat sum: it checks shape, share and motion, not colour or brightness.
- **From the standing eye the terrarium's pool is a strip about 3 cm high.** The shell draws it rightly; a viewer gets a line with ripples in it. More of it needs a lower waterline: the terrarium view's choice.
- Things seen down through the pool's surface are at their true depth; a real pool looks a quarter shallower that way.
- Rings from animals are not in the shaders, and the dripper's rings are not in the engine's net on the floor.

## 5. Faults and things to know in the common tools (none edited)

- `aquarium/tools/unreal_dry.py`: the stand-in never changes which level is open, so a module whose `level()` checks that its own level did open fails in the dry run unless the call is preceded by `open=<that level's path>`. The header's first example does not say so.
- A foreground job in the agent's shell ends at 600 s, and the gate alone can hold one longer: start jobs in the background.
- The service has one eye strength for all scenes (`--eye-strength`, 0.5 today). A tank view needs 0.0; an exhibit's record has no `strength` field to say it with (`aquarium/service/config.py`, `aquarium/service/__main__.py`). For the lead's session.

## 6. Next: in the engine

Single jobs for the queue, each under five minutes. The records must be fresh first (processor): `$CPU python -m aquarium.tools.tank_shell_export` and `--which terrarium`.

```bash
PY="$HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs"
S="scene_still --module aq_tank_shell --shaders 'tank_shell*.hlsl'"
# 1 to 6: the materials, one a job, the plainest first, so that a shader the engine refuses is known by name
$PY add tank-shell --minutes 4 --who "tank shell" "$S --name tank_shell_m1 --steps bring,materials --call \"materials=materials(['solid'])\""
$PY add tank-shell --minutes 4 --who "tank shell" "$S --name tank_shell_m2 --steps materials --call \"materials=materials(['lamp'])\""
$PY add tank-shell --minutes 4 --who "tank shell" "$S --name tank_shell_m3 --steps materials --call \"materials=materials(['line'])\""
$PY add tank-shell --minutes 4 --who "tank shell" "$S --name tank_shell_m4 --steps materials --call \"materials=materials(['water'])\""
$PY add tank-shell --minutes 4 --who "tank shell" "$S --name tank_shell_m5 --steps materials --call \"materials=materials(['haze'])\""
$PY add tank-shell --minutes 4 --who "tank shell" "$S --name tank_shell_m6 --steps materials --call \"materials=materials(['mirror'])\""
# 7: the first picture: the tank under a bar, the left TV
$PY add tank-shell --minutes 5 --who "tank shell" "$S --name tank_shell_south --size 1280x720 --steps level,still"
# 8: the right TV (spots: pools, shafts, the net)
$PY add tank-shell --minutes 5 --who "tank shell" "$S --name tank_shell_north --size 1280x720 --steps level,still --call \"level=level('north-screen')\""
# 9, 10: the terrarium's variant through each TV
$PY add tank-shell --minutes 5 --who "tank shell" "$S --name tank_shell_terr_south --size 1280x720 --steps level,still --call \"level=level('south-screen', 'tank-shell-terrarium')\""
$PY add tank-shell --minutes 5 --who "tank shell" "$S --name tank_shell_terr_north --size 1280x720 --steps level,still --call \"level=level('north-screen', 'tank-shell-terrarium')\""
```

Each `materials` job's log is the test: a material the engine cannot compile shows there by name. Each picture is under `<workspace>/renders/unreal/<name>/`.

**What the next stage does first, in this order:**
1. Jobs 1 to 6. If one fails, the likeliest is the mirror (the engine's own names for the picture already drawn: `CalcSceneDepth`, `DecodeSceneColorForMaterialNode`, `ResolvedView.*`: read in the installed source, never compiled by the engine), then the haze's dither (`Parameters.SvPosition`).
2. Job 7, laid beside the tracer's left TV at the same moment (`tank_shell_motion still --which tank --tv south --t 0`: the engine's still starts its clock near 0 and the water is the same table). Look first at the lamps' strength (if the bed and blocks are far brighter or darker than the walls, scale
   `CANDELA`; nothing else should need it); then whether the mirrors show the back wall and the post, and what they take where the thrown-back line leaves the picture; then the order of the see-through pieces.
3. Jobs 8 to 10.
4. Then ten seconds from the engine beside the processor's film: it must be the same water.
5. Lumen's four settings (`LUMEN`) are in the still only: compare one with and one without (`still(..., cvars={...})`).
