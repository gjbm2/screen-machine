# The tank shell: the inside of the tank that five views share

24 Dec 2026. For `cichlid`, `goldfish`, `planted`, `home-reef`, and the `terrarium` with air above its water.

**The owner's two rules, which made this what it is** (24 Dec; full text at the top of `docs/AQUARIUM_VIEWS.md`):

- "We shouldn't show a PICTURE OF A TANK, the face of the screen should BE the front face of the tank." The front glass is the TV's whole picture, corner to corner, 1.65 x 0.93 m. Nothing in front of the glass or beside it is
  drawn: no rim, hood, lamp, stand, shelf, room wall, dry band over the water, or green glass edge.
- "The pov for indoor tank style should prob be 'standing in front of the screen'." Each TV has its own eye, square to the middle of its glass, 1.5 m back, at a standing eye's height.

**What the TV is:** the front pane of a full tank, seen by somebody standing at it. What says "container" is behind the glass: both end walls from the picture's edges, the two back corners, the dark line where the water meets the
back wall, the bed coming forward to the glass, the surface from below as a shivering mirror along the top, and the lamps' light coming down through it.

**It runs in Unreal** (24 Dec, 13:40): the six materials compiled at the first attempt, and the glass is the picture to the pixel. The rounds and the jobs: `aquarium/handover/wip/tank-shell/engine.md`.

| What | Where |
|---|---|
| The eye (written here and nowhere else) and what the shell's own grey pictures show | `aquarium/scene/tank-shell.json` |
| The settings (`Shell`, `Lamp`, `terrarium()`), `panes()`, `fit()`, `place()`, `squash()`, `room_for_animals()`, and the water (`Ripple`) | `aquarium/service/world/tank_shell.py` |
| The moving tracer: stills, a round's sheet beside the film, the 15 s films | `aquarium/tools/tank_shell_motion.py` |
| A view's shells as the record Unreal reads | `aquarium/tools/tank_shell_export.py` |
| The shell in Unreal: `shell(rec, screen, st)`, `squash(g, rec, moved)`, its own level and still | `aquarium/unreal/Python/aq_tank_shell.py` |
| Its shaders | `aquarium/unreal/Shaders/tank_shell*.hlsl` |
| Every shader through dxc; the shaders' water beside the world's, number for number; the table for the dry run | `aquarium/tools/tank_shell_check.py` |
| The mirror shader's own text on a colour and depth picture, beside the exact mirror image (a second or two) | `aquarium/tools/tank_shell_mirror_check.py` |
| Several stills of the shell in one turn of the Unreal queue | `aquarium/tools/tank_shell_still.py` |
| A still laid beside the photograph and the film's frame it should match | `aquarium/tools/tank_shell_rounds.py` |
| Tests | `aquarium/service/tests/test_tank_shell.py` |
| Pictures and films: `motion_tank.mp4`, `motion_terrarium.mp4`, `rounds/inside_*.jpg` | `<workspace>/renders/tank_shell/` |
| Photographs, the first film's frames, `SOURCES.md` | `<workspace>/assets/tank-shell/references/` |

`<workspace>` is `aquarium.tools.common.workspace()`. Nothing of it is in git.

## For the views

**1. Say what your tank is, and write it out.** In the view's own export tool:

```python
from aquarium.service.world import tank_shell as TS
from aquarium.tools import tank_shell_export as TE

TANK = TS.Shell(depth=0.60, back="black", ruffle=0.04, substrate=(0.014, 0.10),
                lamps=(TS.Lamp(above=0.18, z=-0.33),), loss=(0.35, 0.12, 0.20))          # a bar over the middle; see the settings below
SHELLS = {"south-screen": TANK, "north-screen": TS.with_(TANK, flow=1.0)}               # one enclosure for each TV; the filter at the outer ends
TE.write("cichlid", "Cichlid", SHELLS)                                                  # -> <workspace>/assets/cichlid/tank_shell.json
```

There is no width, height or place to give: every enclosure is made to its TV's pane, and every tank view is seen by the same eye.

**2. In Unreal the view's level module calls the shell once for each TV.**

```python
import aq_level, aq_tank_shell

def level(screen="south-screen"):
    rec = aq_tank_shell.record("cichlid")                   # read before anything is opened
    ...                                                     # open and clear the view's OWN level, as aq_tank_shell.level() does
    st = aq_level.Stage()
    for tv in rec["screens"]:
        aq_tank_shell.shell(rec, tv, st)                    # what is behind that TV's glass
        ...                                                 # the view's rock, wood, plants, animals, at their true places in the box
    aq_tank_shell.fill(rec, st)                             # the weak light from all round, once a level (the record's "fill_light", else 0.25)
    aq_tank_shell.post(st)                                  # the shared post volume at the tanks' own exposure (EXPOSURE, 0), never aq_level.post(st)'s -0.75
    aq_level.camera(st, rec["cameras"][screen])             # a still's camera; live, the plug-in brings its own from the same panes

def rock(rec):                                              # every material of the view's that is seen under water:
    g = Graph("M_CichlidRock", ...)
    g.to(aq_tank_shell.squash(g, rec), "", "WORLD_POSITION_OFFSET")       # or squash(g, rec, moved) with the material's own movement
```

A scene that stands on `aq_scene.Scene` (`docs/AQUARIUM_PLATFORM.md`) does the same with `S.shells(st)`, and its materials take the squash in `g.moved(node, cm)`.
Its `dress(st, screen)` begins `made = S.shells(st); aq_tank_shell.post(st)`.
**The fill** (25 Dec; docs/AQUARIUM_PLATFORM.md "Light and tone"): one sky light a level, the reef's daylight map at 0.25, its lower half black, so that undersides near the glass go dark. `S.shells()` calls it
(the look's platform patch, in since 25 Dec 08:06); a level of a view's own calls `aq_tank_shell.fill(rec, st)` once. Calling it twice is safe: it sets the one "tank fill" it made before, it never makes a second.
**The exposure** (25 Dec): since the look's patch `aq_level.post(st)` gives every level without a number of its own -0.75 (`aq_quality.EXPOSURE`), set for the sun and sky of open water, and `aq_scene` adds
that post volume to any level that has none. A tank is lit by its lamps: at -0.75 the bar tank's middle was 109,128,128 sRGB beside B1's 192,198,166 and the spots tank's 17,21,15 beside the
film's 57,75,66; at 0, 150,167,168 and 30,36,27, nearer both from top to bottom (`wip/tank-shell/engine.md`, round 2). So the tanks have their own, `aq_tank_shell.EXPOSURE` (0), as the reef
has `aq_level.REEF_EXPOSURE`: a view calls `aq_tank_shell.post(st)` once, after the shell (it adds nothing if the level has a post volume already, and then aq_scene adds none).
A view that needs another number passes it, `post(st, -0.25)`, and says why in its note; it never changes the shared one.

`aq_tank_shell.materials()` must have run once in the project; a view never rebuilds or edits the shell's materials. `shell()` gives back
`{"solids", "mirrors", "water", "haze", "line", "lights", "squash", "materials"}`; it opens and saves nothing. A screen that stands in for a TV (`devtest-l`) gets that TV's enclosure.

**3. In the view's world** the shell is only numbers:

```python
pane = TS.panes()[screen]
s = TS.fit(TANK, pane)
origin = TS.place(pane)                    # the shell's origin in the world: an animal's world place is origin + its place in the tank
lo, hi = TS.room_for_animals(s)            # the box swimmers are kept in (shell frame); TS.bed(s, z) is the bed's height at depth z
water = TS.Ripple(s)                       # water.height(x, z, t), water.slope(x, z, t): the same surface the shaders draw, for a thing that floats or breaks it
```

The scene's record (`aquarium/exhibits/<view>.yaml`) takes `scale: 1.0`, `eye_back: 1.5`, `eye_drop: 0.065` and `eye_strength: 0.0` (without it the service's 0.5 for the room's eye rules).
The lamps' level for the day's clock is one live value, `mpc:TankShell.Lamp` (0 to 1, all lamps of all tank views).

**The frame.** Metres at life size. The origin is the middle of the picture's bottom edge, on the inside of the front glass. x to the viewer's right, y up, z towards the viewer. The inside is x -0.825 .. 0.825, y 0 .. 0.928, z -depth .. 0;
the water stands to `s.level` in the world (a full tank's 0.5 mm under the picture's top edge, `TS.TOP`), and Unreal draws it at `s.drawn`: a full tank's 4.5 mm higher (`TS.OVER`, 25 Dec), 4 mm over the picture's top edge as a real tank's stands behind its rim, so no waterline and no air are ever seen along the top (at 0.5 mm under it the engine's jitter showed a black row that came and went). Only the drawing moved: no world changed. The front-glass sheets stop at the picture; the walls and mirrors go up to the drawn water. Unreal's place of a shell point p is `C @ (origin + p) * 100` cm with `C` of `tank_shell_export.py`.
**A view places its things at their true places.** Under the water the picture is drawn nearer the glass by 1/1.36 (that is what looking into water does), and `squash()` in the material does it; a thing that crosses the terrarium's waterline shows the break a real one
shows (a mesh needs vertices near the line for that). The shell's own pieces are already written as drawn.

**What a viewer gets, in shares of the picture** (0.6 m deep, from the standing eye): each end wall 11 % of the width; the surface from below 13 % of the height; the bed about 15 % of the height; the open back wall about 55 % of the picture before anything is placed.
The mirror along the top shows the top 15 cm of the back wall and of whatever stands that high: something tall near the back gives it something to break up. The end mirrors repeat whatever stands within about 40 cm of an end.

**4. The commands that worked against the real engine** (24 Dec; the job queue's rules are in `docs/AQUARIUM_DAY.md`):

```bash
cd /home/gjbm2/dev/screen-machine; export PYTHONPATH=.
PY="$HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs"
$PY add cichlid --minutes 5 --who "Aquarium scenes" "scene_still --module aq_cichlid --shaders 'cichlid*.hlsl' --name cichlid_1 --steps bring,materials"
$PY add cichlid --minutes 5 --who "Aquarium scenes" "scene_still --module aq_cichlid --shaders 'cichlid*.hlsl' --name cichlid_2 --steps level,still"
$PY wait <id>                                   # the picture: <workspace>/renders/unreal/cichlid_2/0000.png
```

The common driver needs no copy and no change. What it takes, once a job's turn has come: six materials 58 s; three 60 to 90 s; a level 7 to 11 s on a quiet machine, 30 to 55 s on a busy one; a still at 1280 x 720 6 s, or up to 55; 90 frames 14 s;
leaving 3 to 22 s. On a quiet machine all six materials, six stills and three clips of 90 frames took 5.2 minutes; on a busy one, materials and one still, or two or three stills, fill a five-minute job.
The wait for a turn was 2 to 110 minutes: put into one job everything one look can judge, and see on the processor first what can be seen there.

**5. What a view must not do**

- **Judge moving water by a still.** The first frame is always clean. Our mirror smeared into grey speckle in the first clip and nobody had seen it. For a see-through material of your own that moves: noise that is each pixel's own and never changes (the engine's per-frame noise only helps what stands
  still), and ripples averaged over what one pixel covers (`slope(q, y, B)` in `tank_shell.hlsl`). Switching off the upscaler's old frames did nothing.
- **Leave a dark tank's mirror with nothing to show.** Under spots with a black back the surface is black unless something light and tall (15 cm from the top or higher) stands near the back: wood, a stem, a pipe.
- **Leave a thing near the back to the engine's own culling.** The engine decides whether a thing is hidden by its TRUE place, and the drawn back wall stands in front of the last quarter of the tank: a pipe at the back was not drawn at all, though its shadow was. For a plain instanced or static
  mesh set `bounds_scale=aq_tank_shell.bounds_scale(squash[0], nearest x, farthest x)`. `aq_scene.Scene` gives the material the squash as its limit, which is what the engine's own culling of Nanite meshes goes by; look for missing things at the back all the same.
- **Call a record `<view>.json` in `<workspace>/assets/<view>/`.** That name is the import's. The shell's is `tank_shell.json`, and `tank_shell_export.write` sees to it.
- **Draw a line where two panes meet, along the picture's edge, or along the waterline.** Each one looked like a frame round the picture.
- **Use a pale bed under a strong lamp.** The engine's bounced light comes on top: sand of 0.42 is as light as it goes.
- **Give a bar more than one `Lamp`,** or build its own lights: the shell cuts a bar into pieces (one long light casts a hard shadow from its middle) and mirrors its ends in the end panes.
- **Change the shell's level, materials or shared collection from a view's script.**
- **Leave its post volume to `aq_scene` or call `aq_level.post(st)`:** that is open water's -0.75, and the tank goes dim. `aq_tank_shell.post(st)` (above).
- **Pay for mirrors it does not have.** The surface mirror cost the cichlid tank 3 to 4 ms a window at 56 steps (the keeper, P4000). The count is in the built mirror since 25 Dec (`Mark.z`): a tank with painted ends sets `steps: 16` in its shell and writes its record again. What 16 saves on the P4000 is not read yet (25 Dec: the queue did not run the timing; `wip/tank-shell/engine.md`, "What the next stage does first", has the two jobs). A record made before `steps` existed means 56.

**The settings:**

| Setting | Means | Default |
|---|---|---|
| `depth` | front to back: 0.5 to 0.6 reads as a home tank | 0.60 |
| `water` | None: full, to the picture's top edge. A number: the level above the bottom edge, with air over it | None |
| `up` | with air: how far the walls go on above the picture | 0.45 |
| `ruffle`, `lively`, `flow` | the surface's slope (its waves are 4 to 30 cm long since 25 Dec, for every tank alike): 0.05 is a still tank, 0.15 a filter's return, 0.24 a strong one (B1); how much livelier at the filter's end; which end that is (-1 left, 1 right) | 0.045, 0.45, -1 |
| `back` | `painted`, `black`, `lit` (a lit panel), `none` (the view draws its own at z = -depth) | painted |
| `ends` | `glass` (from in front an end pane is a full mirror), `painted`, `black`, `none` | glass, glass |
| `paint`, `seam` | a painted wall's colour; the silicone in the back corners: width, lightness (0.03 is black silicone) | blue-grey; 7 mm, pale |
| `sand` | the plain bed's colour | pale sand; the terrarium's is brown |
| `substrate` | the bed's depth at the front glass and at the back; the first is a thin section against the glass at the picture's foot | 1.4 cm, 7 cm |
| `pebbles` | the share of the bed that is pebbles of 4 to 10 mm among the fine grains, each its own shade (gravel, B11, B12); 0 for sand or soil. Its top lies in low heaps either way, by its light only: `TS.bed()` stays the plane things stand on. A record written before 25 Dec has none | 0.3 |
| `patina` | how far a painted or black wall shows its weeks in water: soft mottling, algae dots where the light falls, the mulm's greenish band along the bed. 0 is pristine paint, which reads as felt or board. A record written before 25 Dec has none | 0.5 |
| `lamps` | each: `x`, `z`, `above` the water, `length` (None: a bar over 0.8 of the tank), `width`, `cone`, `colour`, `power`. Four at most | one open bar, half way back, 20 cm up |
| `loss`, `veil` | what a metre of the water takes of red, green, blue; what it throws towards the eye (haze, and the shafts under spots) | clear, faintly green |
| `mist`, `drip`, `stain`, `meniscus` | a dripper's place and seconds between drops; the mineral band over a line with air above; the line's height | none; 3 mm |
| `steps` | how many steps the mirrors follow a thrown-back line: the mirrors' cost. With glass ends keep 56; with painted, black or no ends (the surface is the only mirror) 16 looks the same and does about a third of the work (`wip/tank-shell/engine.md`, "The mirror's steps") | 56 |

**What a lamp does is physics, and a view should know it before it chooses:** a long bar gives even light and no rippling net; a small lamp (2 cm) 30 cm or more above the water gives a net of light on the bed. A spot's `cone` of 30 to 45 degrees gives pools, dark between
them, and visible shafts; no light runs flatter than 48.6 degrees under water, so the upper corners of a wall far from any lamp are dark. A bar near the back wall puts the brightest light high on it, as the empty tank's film shows; a bar half way back lights it lower down.

**The shell draws:** the back wall and its corners, end walls or their mirrors, a plain bed, the surface from below (or from above, in the terrarium, with a dripper's rings), the line at the glass, the water's colour over everything behind
the glass (the view's things too), its haze and shafts, and the lamps' light as engine lights that cast shadows from whatever the view puts in.

**The view places, inside the box only:** rock, wood, plants, animals, its own substrate over the shell's bed, any pipe or heater, a backdrop. Its materials are lit by the shell's lamps (Default Lit), take `squash()`, and add nothing for the water.
It draws no glass, no surface, no lamp, and does not move the eye.

**What is not there yet**
- **A view's record must be written again** (`tank_shell_export.write`, after 25 Dec) to get `pebbles`, `patina` and the full tank's water drawn over the picture's top edge; an older record draws the plain bed, pristine walls and its water 0.5 mm under the edge, where the engine's jitter shows a black row. All six shell materials were built again on 25 Dec with the longer waves (`engine.md`, Run 5); the mirror without the dark blots in a lively surface and the patina's second form (no spots out of the water, soft green patches under it) were built at 20:15 (job `25-115219-tank-shell`): a view's still made before then shows blots that are gone now.
- The mirrors can only show what is in the picture. A thing's far side, which a real mirror would show, is taken from its near side.
- Rings from an animal that breaks the surface: the world can read `Ripple`, but only the dripper's rings are in the shaders. A small table of live ring centres would do it.
- The dripper's rings are in the surface and the line, not in the engine's net of light on the floor.
- The haze is broken by the ripples it came through, but is not shadowed by what stands in the tank.
- One level for all lamps; no colour by the hour.
- No bubbles, no surface film, no dirt or algae on the panes, no lid's reflection.
- In the terrarium, things seen down through the pool's surface are at their true depth; a real pool looks a quarter shallower that way.
- Lumen's four settings for a tank (`gaps-and-answers.md`, section 3) are given to the shell's own still only (`LUMEN`); a view going live puts them in its own quality numbers.

## The film to match

The first film (a gallery of show tanks from across a room) shows tanks as objects, which is what we no longer draw. The films that match the rule, all with the camera at the glass:

| What | Film (`<workspace>/assets/...`) | Where |
|---|---|---|
| **An empty tank that fills the picture edge to edge:** both mirrored ends, pale seams, the bed coming to the glass, the lamp's glare high on the back wall, the waterline along the top | `goldfish/references/film/ryukin_on_gravel_9TdfY9ys5a0.mp4` | 0:04 to 0:15 |
| **The surface from below under spots:** a dark mirror broken into level dashes, shafts, pools of light on pale sand | `planted/references/film/wild-discus-1120l_WLx_xAjcFWc.mp4` | 0:06 to 0:20 |
| The same, calmer, with a ruffled end near the return | `planted/references/film/jungle-river_pKf5hRhO_e8.mp4` | 0:08 to 0:14 |

And photographs B1, B2, B3, B5 and B12 of `references/details.jpg` (the surface from below, end mirrors), C1, C3, C4 and C7 of `references/enclosures.jpg` (air over water).

**What must be seen in the first ten seconds:** that you are looking into a box of lit water: two ends, a back, a floor, and a lid of moving mirror.

In the order they matter:
1. **The light comes from above and falls off.** Glare near the lamp, pools on the bed, a wall that darkens downwards and into the upper corners.
2. **The surface is a mirror that is never still:** level dashes, livelier at one end. It shows the back wall and tall things upside down; a post's reflection breaks into blobs.
3. **The ends are mirrors,** a little darker and greener than what they show, with a pale upright line of silicone at each back corner.
4. **The line where the water meets the glass is thin and dark, with short white glints** (the old bright band was wrong), where there is air in the picture (the terrarium). A full tank's is above the picture, hidden as a real one's is behind the rim: along the top the surface from below goes to the edge. Along the back wall it is a dark level line.
5. **The bed comes to the glass** and ends in a thin section of grains, darker than its top.
6. Haze enough to see the beams.

**What moves:** only the water, and with it the mirror, the glints and the light. Walls, seams and bed are still.

**What gives a fake away:** even light with no fall-off; end walls that are see-through or flat cards; a surface that mirrors nothing or does not move; a ruled bright line for a waterline; a bar lamp whose light comes in separate shafts; perfect clearness.
