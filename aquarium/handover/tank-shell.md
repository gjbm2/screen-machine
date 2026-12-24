# The tank shell: the glass tank that five views share

24 Dec 2026, Run 1 ("what are we making"). For `cichlid`, `goldfish`, `planted`, `home-reef`, and the `terrarium`'s variant with air above the water.
Nothing here has been in Unreal. The grey pictures come from a small ray tracer on the processor, and I judged them by eye beside the photographs.

**The owner's rule** (`docs/AQUARIUM_VIEWS.md`): "Indoor tanks look like real tanks. You can see it is a container: walls and corners, the lamps, the
water's surface, the edge of the glass. The TV should read as a window into a real space, not a screen."

**What the TV is:** a window in the wall. Behind it, in a recess, a real glass tank stands on a shelf under its own lamp, smaller than the window, at life size.

| What | Where |
|---|---|
| The grey shell and its settings (`Shell`, `Lamp`, `terrarium()`, `panes()`, `place()`, `draw()`) | `aquarium/tools/tank_shell_sketch.py` |
| Its pictures: `layout.jpg`, `eye.jpg`, `choices.jpg`, `terrarium.jpg`, the shares as `shares_*.json` | `<workspace>/renders/tank_shell/` |
| Reference sheets, the film's frames, `SOURCES.md`, the scripts that fetched them | `<workspace>/assets/tank-shell/references/` |
| The owner's card | `<workspace>/review/tank-shell-1-film/` |

`<workspace>` is `aquarium.tools.common.workspace()`. Nothing of it is in git.

## 1. What makes a tank read as a real container from 2 to 3 m

From 32 open photographs (sheets A, B and C) and one film of real tanks in a room (`film.jpg`:
[a private home gallery in Japan](https://www.youtube.com/watch?v=FWMNP9JKlRE), 3:10 to 3:20, 4:45 to 4:50, 6:04 to 6:34 and 14:26 to 14:30;
its tanks are 120 x 45 cm and 180 x 60 cm, nearly our small and brief sizes).

**What must be seen in the first ten seconds:** a box of lit water that is smaller than the window, with its lamp over it, standing on something, in front of a wall.

In the order they matter at that distance:

1. **The tank has its own light, and it comes from the lamp.** Bright at the top, falling off down the back wall, brightest on the sand under the lamp. The room around it is dimmer (A1, A8, A11, film 6:06).
2. **The lamp or its hood is in the picture,** with a glaring underside, and its light spills onto the wall behind and above (A1, A3, A4, film 3:12).
3. **The top edge is one of two things.** A black frame and hood that hide the waterline (A6 to A10), or bare glass with a pale green edge line all round and the waterline 2 to 3 cm below it (A1, B10, film 4:48).
4. **The waterline:** a thin bright line where the water climbs the glass, a pale stain just above it, and dry glass over that (B9, B11, A10).
5. **The underside of the surface is a mirror.** A band along the top of the water, 5 to 6 cm at our eye, that repeats the highest things upside down and is never still (B1, B2, B3).
6. **The end panes are mirrors from inside,** at every angle we can have. They repeat whatever stands near them. Each back corner is a dark vertical line of silicone (B5, B6, B8, B9).
7. **The substrate is seen in section against the front glass:** a band with a clean top line, a few cm deep, higher at the back (A3, A10, B11, film 4:48).
8. **It stands on something:** a cabinet's top edge straight under the bottom glass, never floating (A9, film 4:48, 14:28).
9. **It is not clean.** A pipe, a heater, a cable up the wall, a stain. One hint in an end is enough (A3, A4, B11).
10. **The back is a decision, and each kind is real:** painted or filmed blue or black (B5, B11), a lit screen (the film's; its owner makes them himself, 7:50), or clear glass onto the wall (A4, B8).

**What moves and what does not.** Nothing of the shell moves except the water: the surface mirror shivers, the bright meniscus line with it, and the lamp's light ripples on the sand and the back wall. Glass, rim, lamp, stand and wall are still.

**What gives a fake away**

- The picture's edge is the tank's edge, with nothing outside it: that reads as a video.
- Even light with no lamp to explain it, or light that does not fall off with depth.
- End walls that are see-through, or flat black cards, where a real tank has mirrors. Back corners with no seam.
- No surface, or a flat bright stripe that mirrors nothing and does not move.
- A waterline that is a ruled line: no bright edge, no stain, water exactly to the top of the glass.
- Glass with no thickness: no edge colour at the corners or along the top.
- A tank that floats: no shelf or cabinet edge under it. Black margins beside it.
- A wall with no glow above the tank.
- A painted reflection of a room in the front glass. The TV's own surface already reflects the real room (`engine-and-tank-optics.md`, A5).
- Perfect cleanliness.

## 2. The contract: what a view gives the shell, and what it gets

**Frame.** Metres at life size (the scene's record: scale 1.0). The origin is the middle of the inside of the front glass, on the tank's inside floor.
x to the viewer's right, y up, z towards the viewer. The inside is x -width/2 .. width/2, y 0 .. height, z -depth .. 0. Water stands from the floor to `water`.

**The settings** (`Shell` in `tank_shell_sketch.py`; the numbers are the brief tank's):

| Setting | Means | Brief tank |
|---|---|---|
| `width`, `height`, `depth` | the inside; `Shell.outside(w, h, d)` takes a shop's outside size | 1.536, 0.708, 0.55 |
| `glass` | thickness of every pane; it shows as the green edges | 0.012 |
| `rim`, `rim_top`, `rim_bottom` | `none` (bare glass), `trim` (black frame top and bottom), `brace` (glass strips inside the top) | none |
| `water` | level above the inside floor | 0.683 (25 mm under the top) |
| `ruffle` | the surface's slope; 0 is a perfect mirror | 0.035 |
| `stain`, `meniscus` | the pale band above the waterline; the bright line at it | 8 mm, 3 mm |
| `lamps` | each: `kind` (`bar` on brackets, `pendant` on wires, `hood`, `dome`), `x`, `z`, `above` the water, `length`, `width`, `colour`, `power` | one bar, 12 cm above |
| `back` | `glass`, `black`, `painted`, `lit`, `mirror` | painted |
| `ends` | left and right, the same kinds; `glass` is a mirror from inside, as in a real tank | glass, glass |
| `paint` | colour of a painted wall | blue-grey |
| `substrate` | depth at the front glass and at the back; (0, 0) is a bare floor | 4 cm, 9 cm |
| `sill` | the stand's top above the bottom edge of the TV's pane | 4 cm |
| `set_back` | the front glass behind the TV's plane | 3 cm |
| `offset` | the tank's middle to the right of the pane's middle | 0 |
| `wall_gap`, `wall`, `room` | the room's wall behind the tank; how light it is; the room's own light | 8 cm, 0.6, dim |
| `mist` | terrarium only: a pipe under the ceiling with a nozzle at (x, z) | none |

A view also gives, in Run 2: the water's tint, and a lamp clock (one for the view, shared by its enclosures).

**The shell draws:** the five panes and their green edges; the silicone in the corners; rim, frame, braces or hood; the lamps and their light; the water's surface, from below and from above;
the waterline on all four panes; a plain bed of substrate and its section against the front glass; the mirrors in the glass ends (it copies whatever stands within 25 cm of an end, by position:
the view marks nothing); the squash of everything under the waterline towards the glass by 1/1.36 (`gaps-and-answers.md`, section 2: the real eye stays, because air is in the picture);
the shelf it stands on; the wall behind with the lamp's glow; the dark round it.

**A view places, inside the box and nowhere else:** rock, wood, plants, animals, its own substrate over the shell's bed if it wants one, any pipe or heater it wants seen, a background in front of a painted back wall.
Its world keeps animals inside the box less a margin: above the substrate, below `water`, off the glass.

**A view does not:** put anything outside the box, move the eye, edit the shell's materials or settings in place (it passes its own `Shell`), or draw its own surface or glass.

**Two enclosures of one view.** One for each screen, each placed by `place(shell, pane)` under its own pane from `views.windows(scale=1.0)`. The panes' middles are 3.98 m apart on the wall here, so two brief tanks stand 2.4 m apart
with no further rule, each with its own wall, lamp and light (a lamp's light ends within 1.5 m, so neither lights the other). The view lists its layouts in order; the deployment says which screen has which; a screen keeps its enclosure;
a screen that stands in for a TV (the Lab's `devtest-l` for south) looks into that TV's enclosure. An animal's place in the world is its enclosure's origin plus its place in the tank.

**The eye** is the room's, at its real distance (2.5 m here) and height (6.5 cm below the pane's middle): `panes()` reads both through `views.windows()`, never from a typed number. See section 3 for what that does to the picture.

**The terrarium's variant** is the same shell with other settings (`terrarium()`): an enclosure bigger than the pane (2.0 m inside, so the TV's own edge is its frame); end walls and back `painted`, not glass;
`water` a third of the way up with air above it; `dome` lamps hung inside from above, their rims in view; `mist`. The same waterline, meniscus and stain; the same surface, now seen from above.
The land, the log through the waterline and the plants are the view's.

## 3. The grey shell, through both real windows

`PYTHONPATH=. ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.tank_shell_sketch` (through the processor wrapper: about 1.5 s of processor for a 480 x 270 picture; on tonight's loaded PC that was half a minute of waiting).
It bends light at the glass and the water as a real tank does, makes the glass ends and the surface's underside the mirrors they are, lights everything grey from the lamp, and prints each window's shares.
The grey blocks inside are stand-ins for a view's rocks, so the mirrors have something to repeat.

**The windows, as measured from `views.windows()`:** each pane is 1.65 x 0.93 m, its bottom edge 1.20 m above the floor. The eye is 2.5 m back and 1.60 m up.
Sideways it is not in front of either TV: it is 0.91 m to the right of the left TV's middle and 1.09 m to the left of the right TV's. So every line of sight through a pane leans the same way, by 2 to 37 degrees.

**Shares of each window's picture** (per cent; 800 x 450):

| Tank (outside size) | TV | Open water to the back wall | Surface band | End walls | Substrate | Stand-ins | Rim and glass edges | Lamp | Wall and stand outside |
|---|---|---|---|---|---|---|---|---|---|
| **1.56 x 0.72 m, the brief's** | left | 36.2 | 3.8 | 7.8 | 9.0 | 9.6 | 3.0 | 3.5 | 26.5 |
| | right | 35.5 | 3.7 | 9.4 | 9.1 | 9.7 | 3.0 | 3.5 | 25.4 |
| 1.20 x 0.60 m | left | 19.7 | 2.1 | 5.8 | 6.0 | 9.2 | 2.3 | 2.8 | 51.7 |
| | right | 19.2 | 2.1 | 7.2 | 6.1 | 9.2 | 2.4 | 2.8 | 50.5 |
| 1.80 x 1.10 m, fills the pane | left | 69.5 | 5.7 | 10.7 | 4.2 | 10.0 | 0 | 0 | 0 |
| | right | 68.6 | 5.6 | 11.8 | 4.3 | 9.7 | 0 | 0 | 0 |

**Which reads best as a tank: the brief's 1.56 x 0.72 m.** It is unmistakably a lit glass box: lamp, glass edges, waterline, surface band, one mirrored end, the back corner's seam, sand in section, shelf and wall.
The tank takes 74% of the picture (the research had reckoned 72%) and leaves the animals half of it. The small one reads as a tank just as clearly, perhaps more as "a tank in a room", but half the picture is wall and shelf.
The one that fills the pane fails the rule: no rim, lamp, waterline or wall, and what is left (the surface band and one mirrored end) reads as an underwater picture.

**What nobody had reckoned with: the eye is off to one side of both TVs.**
- Only the far end of each tank shows its inside: a mirror 8 to 9% of the picture wide. The near end is never seen from inside; it is a sliver of glass seen from outside.
- The two TVs come out as mirror images of each other, each tank seen from the room's middle. That is true to a real tank behind a real window.
- `gaps-and-answers.md` (section 1) wanted "its own nearly central eye" for each tank, which shows both ends and looks like a tank photograph. `eye.jpg` draws both. It is the owner's choice (section 4).
- Even the tank that fills the pane shows a broad mirrored end, for the same reason.

**The terrarium: the pool is a flat strip at the room's eye.** With the waterline a third of the way up the pane (1.51 m above the floor), the eye is only 8 cm above the water, and 0.8 m of pool is about 2 cm of picture.
The brief's own first test says: "If the pool looks like a flat strip, stop." Standing the same enclosure 24 cm lower (waterline 7 cm above the pane's bottom) puts the eye 32 cm above the water and gives the pool about 8 cm: a surface that mirrors the bank.
`terrarium.jpg` draws both. The terrarium's session decides between a lower waterline and a higher eye of its own.

**The other choices, drawn on the brief tank** (`choices.jpg`, left TV):
- **Back wall.** Painted reads as a tank at once. Clear glass onto the wall is the most real for a rimless tank and the least "tank" in grey. Black makes the water a dark box. A lit panel is the film's look and the brightest.
  A mirrored back would have to show the owner's own room, which we cannot draw: not offered.
- **Top.** A black frame with a closed hood is the classic home tank and the strongest container of all (it takes 9% each for rim and hood), but it hides the waterline and most of the surface band.
  Bare glass with a bar lamp shows them. Glass braces with a pendant lamp is the show tank of the film.
- **Black end walls** give a dark slab 8% wide where the mirror was: it reads as a box, less as glass.

## 4. Choices that are the owner's, and which one I went on with

| Choice | Went on with | The other, kept cheap |
|---|---|---|
| Size | 1.56 x 0.72 m | any size is three numbers |
| The eye | the room's middle, as the reef and the big tank have it | straight in front of each TV: `panes(0.0)` |
| Back wall | per view; painted in the grey pictures | one setting |
| Top and lamp | per view: bare glass and a lamp in view for `planted` and `home-reef`; black frame and hood for `cichlid` and `goldfish` | one setting each |
| Terrarium's waterline | for its session | `sill` |

A "no" to the size or the eye costs a re-run of the sketch (minutes) and nothing built.

## 5. Next: Run 2

**The shell as meshes and materials of its own for Unreal. A plain lit box first.**

1. `aquarium/unreal/Python/aq_tank.py`: builds one enclosure from a `Shell` at a given origin, under `/Game/Aquarium/Tank/`: panes as thin boxes, edge strips, rim pieces, the lamp's body, the shelf, the wall. All from boxes made in code; no import.
   A view's level module calls it once for each screen. **The plain box by noon is this with three materials:** grey, emissive lamp, clear glass.
   `aq_bigtank.py` is the pattern for a scene's own level module, and its scratch dry run against a stand-in `unreal` is the check before any hold.
2. **Move `Shell`, `Lamp`, `terrarium()`, `panes()` and `place()` out of the sketch** into `aquarium/service/tank.py`, so that worlds and level modules import the settings without the tracer. `panes()` is the same job as `bigtank_tank.panes()`: one of them should live beside `views.py` (the big tank session's and the lead's call).
3. **Its flat ruffled surface:** `tank_surface.hlsl`, a flat sheet at `water`, seen from below as a mirror that steps along the reflected ray through the picture already drawn, bent by a ripple slope
   (`engine-and-tank-optics.md`, A2), and from above for the terrarium (half mirror, half see-through). One ripple field drives the mirror, the meniscus line and the light on the sand: if those three disagree it looks fake.
4. **The lamp's light:** an Unreal light at 1.333 times its height above the water and 1.78 times its strength, and the ripple of light in the shell's own material (`tank_lamp.hlsl`), blurred by the lamp's size (A3).
5. **The end mirrors** as a mirrored strip 25 cm deep (A2), with positions folded back in the materials. The corner, where the surface mirrors a mirrored end, is unanswered: look at it in the first still.
6. **The squash under the waterline** as one shared vertex function (`tank_common.hlsl`), this frame and last frame alike, included by every material a view uses under water.
7. **Lumen at tank size:** the four settings of `gaps-and-answers.md`, section 3, tried on the plain box.
8. **Each view's Unreal job** then needs from the shell only `aq_tank.build(shell, origin)` and `tank_common.hlsl`.

**From the reef's and the big tank's shaders, to read and not to edit:**

| File | What to take |
|---|---|
| `Shaders/surface.hlsl`, `surface_move.hlsl` | how the reef paints its mirror and moves its surface; the tank's is flat and small |
| `Shaders/aq.hlsl`, `caustic()` | the net of light; replace the sun's direction by the ray from the lamp's raised place |
| `Shaders/sun_light.hlsl`, `water_volume.hlsl` | how light and water colour are tied; a tank uses almost no haze |
| `Shaders/sand.hlsl`, `rock.hlsl` | the substrate and stand-in rock, by name, as they are |
| `Shaders/bigtank_surface.hlsl`, `bigtank_lamp.hlsl`, `bigtank_wall.hlsl`, `bigtank_water.hlsl` | a scene's own surface, lamps, wall and water beside the reef's: the pattern to copy |
| `Python/aq_materials.py` (`LOOK`, `Graph`), `aq_bigtank.py` | how a scene compiles its own water numbers into its own materials |
| `aquarium/tools/bigtank_move_check.py`, `jellies_shader_check.py` | compiling a shader with dxc and checking it against the Python before any hold |

**What the shell needs from the shared work:** a lamp control (up to four lamps with place, colour and strength as live values: `gaps-and-answers.md`, section 6; there is none today), and a place in the job runner's queue for the plain box.

**Still open, to settle in the first still:** how the front glass meets the TV's plane (near plane on the glass, or 3 cm of shelf in front of it as drawn here); whether 12 mm glass edges survive the encode at 1.7 mm a pixel;
the brightness of the wall's glow beside the tank's own light.

## 6. Not done, and what to distrust

- No motion: the surface in these pictures is one frozen ripple. Card 2's clip is Run 2.
- Colour, brightness and how it reads on the wall are not judged. Grey only.
- The split of light at glass is all or nothing in the sketch (it follows the larger half), so faint reflections are missing.
- The stand-in blocks are mine, to feed the mirrors. They are not a layout.
- For the terrarium the six printed shares mislead: its dry walls are counted with the water. Go by `terrarium.jpg`.
- Only one film was looked at, and it shows rimless show tanks. The framed, hooded home tank and the zoo enclosure are covered by photographs only.
- No row was added to section 0 of `docs/AQUARIUM_NEW_SCENE.md`: this run adds files only.
