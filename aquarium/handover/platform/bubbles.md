# Bubbles: air in the water, from any animal or thing

**Ready, and drawn by Unreal** (24 Dec 2026, 20:02): the world part, the shaders, `aq_bubbles.py`. A still and four clips of its own test level looked at beside the processor's film and the owner's picture: the engine shows the film's picture bubble for bubble, and in the last clip every bubble is round and separate as it moves.
The clip is on the owner's page: `review/platform-2-bubbles-engine/`. **No scene has it yet, and it has not been drawn from the plug-in's live rows** (the test level reads a recording).

Interface out 24 Dec, late morning; it changes only by adding. Owner: "Aquarium scenes grind planning".
World: `aquarium/service/world/bubbles.py`. Drawing: `aquarium/unreal/Python/aq_bubbles.py`; `aquarium/unreal/Shaders/bubbles.hlsl`, `bubbles_move.hlsl`, `bubbles_light.hlsl` (`bubbles_coat.hlsl` for a skin). Mesh and recording: `aquarium/tools/bubbles_engine.py`. Film and checks: `aquarium/tools/bubbles_film.py`.

One idea serves a diving bird, a seal's breath, a filter's stream and one bubble from a fish. Air is given to the water at a place. The world remembers it as a line of **points** (where, how wide, how old, how much air),
moved by the water, by the eddies the body sheds and by the air's own lift. The shader scatters thousands of bubbles round those points. Nobody draws a puff.

## In a world

```python
from aquarium.service.world import bubbles as B

air = B.Bubbles(scene["bubbles"], surface=top, seed=seed)          # metres, y up, as everywhere; surface: the water's height
birds = air.coats(28, length=.65)                                  # 28 animals whose coat holds air; (n,) lengths may differ

# every tick
birds.follow(dt, X, R, V, work=None)     # X (n,3) the body's middle; R (n,3,3) columns right, up, tail (swim.py's); V (n,3) m/s in the world
                                         # work (n,) 0..1: how hard its wings beat now (rubs air off in pulses); None: none
air.step(dt, flow=None)                  # flow(P (m,3)) -> (m,3) m/s: the scene's moving water, or None
message = pr.pack_state(...) + shapes.pack_shapes(my_rows + air.rows(), seq=, time=, epoch=, width=air.width)

birds.coat        # (n,) 0..1: how much air its coat still holds. Send it to its skin (an extra byte)
```

The part finds out by itself when a body goes through the surface: it drags air under as it goes in, more the faster and the plumper, and from then on its coat leaks. Out of the water the coat fills again.
Nothing has to be told that "a dive" begins.

Other givers of air, any mixture of them on the same `air`:

```python
filter_ = air.stream(at=(.4, -.1, -.5), ml_s=6.0, radius=1.2, velocity=(0, 0, .2))      # runs until filter_.ml_s = 0
air.breath(at=mouth, ml=40.0, seconds=.8, radius=4.0, velocity=v)                       # a seal or turtle lets go of air
air.breath(at=mouth, ml=.03, seconds=0.0, radius=2.0)                                   # one bubble from a fish
```

`breath(..., at=function)` and `stream(at=function)`: a function of nothing that gives the place now, for a mouth that moves.

**Where a diving bird's air leaves** (the owner, 24 Dec: from the whole of it, not the top). Settled from his picture and the BBC's emperors (`film/bubbles/snAvGxz7D04.mp4` in the penguins' references, 0:36 to 1:10: from the side, from behind, and one from right below at 0:54):
fresh from the surface the whole bird is silver, back, flanks, belly and wings, only the dark head bare; the air stands off it from the shoulders on and leaves as a band about as wide as the bird. It is thickest over the rump, because all of it gathers there. One wing's root often gives a string of larger bubbles beside the rope.
Ten seconds on, only a thread leaves at the tail. So: one trail is laid down at the neck and lies still while the body goes on through it, taking up what each part lets go of as it comes by; what is inside the body is hidden by it. That costs no more rows than one place on the back did. A point's age counts from the tail.

## The scene file: `"bubbles"`

Every number has a default that is a Humboldt penguin's; write only what differs.

| Name | Default | Means |
|---|---|---|
| `rows`, `first_row`, `width` | 16, 0, 256 | rows of the SHAPE message this part may use, where they start, texels a row (at least 2 x `points`; the scene's own rows must have the same width). **A diving bird takes two rows** (its body and a wing's root) for as long as its air hangs, some 9 s after the last of it: 10 birds in 7 s used 20 to 24. `air.report()["lost"]` counts air that found none free |
| `points`, `gap_m`, `life_s` | 128, .06, 9 | points a trail remembers, metres of travel between two, the longest a point lasts |
| `coat_ml` | 750 | air a coat holds, millilitres, in an animal of .65 m (by its length cubed for others) |
| `rub`, `squeeze` | .17, 1.0 | share of the coat rubbed off for each body length swum; how much a change of depth presses out |
| `refill_s` | 25 | seconds for an empty coat to fill, out of the water |
| `entry` | .09 | share of the hole a body makes in the surface that is dragged under as air |
| `body` | six rows, [-.30, .005, .050, .4] ... [.47, .024, .037, 1.0] | where a coat leaks: **the whole body**, neck to tail. A row a station: tail (from the body's middle), up (the middle of the air round it), width (1.6 of it is the edge, a little outside the feathers), how freely it leaks there; body lengths. `[]`: only at the places of `at` |
| `at` | [[.17, .01, -.13, .08, 1.8, .014]] | places that give a string of their own (a wing's root): right (left for every other animal), up, tail, body lengths; its share of the air (the body has the rest); its bubbles' size against `radius_mm`; its width. Each takes a SHAPE row of its own while it lives |
| `girth` | .26 | the body's greatest thickness, body lengths: how big a hole it makes going in |
| `radius_mm` | .85 | a middling bubble; half the air is in those more than two and a half times as big |
| `kick`, `kink` | .60, .75 | the eddies a body sheds: their speed against its own, and body lengths between them. They make the zigzag: less for a body that glides |

## What is sent (SHAPE rows; `shapes.py`)

Row = `first_row` + the trail. Two texels a point, slot s of `points`: `2s` = (x, y, z, spread), centimetres, Unreal's axes, absolute; `2s+1` = (age x 50, amount, radius x 100, hold x 50): seconds, how many bubbles belong to the stretch to the next slot, millimetres, and the seconds the turning water keeps bubbles in the cloud before they rise out of it.
Slots are a ring in the order of birth. Slot s+1 is the air given just after slot s. A slot is empty (amount 0) for a tick before it is used again, so the plug-in's blending never draws a jump. Rows with nothing alive are not sent. About 2 kB a trail a tick at width 256.

## In Unreal: a few lines in the scene's script

```python
import aq_scene, aq_open_water, aq_bubbles
S = aq_scene.Scene("Penguins")
W = aq_open_water.Water(S)
A = aq_bubbles.Air(S, water=W)                       # reads S.file["bubbles"] for its rows; the surface is the water's
# a tank without open water: aq_bubbles.Air(S, colours={"Top": .., "Side": .., "Deep": .., "Loss": ..}, surface=.40)      (bubbles_water.hlsl says what the four are)

def dress(st, screen):
    W.dress(st)
    A.dress(st)                                      # one instance a trail

bring, materials, level, still, live, leave = S.steps(dress, {**W.materials, **A.materials})
```

- The meshes are shared and already in the project, under `/Game/Aquarium/Bubbles/`: `SM_Bubbles_Haze`, and `SM_Bubbles_Q256` for the bubbles (`_Q128`, `_Q64`: `Air(..., quads=128)`, for a small or far scene; each quad then stands for more bubbles; the two lighter ones have not been drawn by the engine). The two materials, `M_<Name>_Bubbles` and `M_<Name>_BubblesHaze`, are the scene's own, because its water is.
- `dress` returns both components, the haze and the bubbles.
- It reads the plug-in's points through an asset of its own, `T_<Name>_Points`: whatever the world sends as SHAPE rows is there. Nothing in the plug-in had to change.
- See-through, unlit, premultiplied (`AlphaComposite`), no shadow. It puts the water in front of the bubbles in by itself; the engine's fog on see-through things is off.
- `look=` = (haze, threads, a bubble's least size, brightness); `LOOK` in `aq_bubbles.py` and in `bubbles_film.py`.
- **The coat on the skin**: `bubbles_coat.hlsl` in the animal's own skin (all over the body but the head, thickest on the back and rump, under half as much on the belly, torn into patches as it goes), with `coat` as one more byte of its state: returns how much of the skin is covered by air. Its `P` is the point on the resting body as if it were 65 cm long, so give `P * 65 / length`. Example: `_bird` in `aq_bubbles.py`.
- In a tank that squashes (`tank=True`) the script adds the squash; it has not been tried there.

What is in the shaders, for whoever changes them:
- `bubbles.hlsl` + `bubbles_move.hlsl` (vertex): of a point's quads the first 24 (`BB_LINES`) are **haze ribbons**: 12, each in two pieces from point to point; the rest are bubbles, half of them close round the ribbons' lines. A ribbon is a line of the churned water itself, running the whole trail through the same folding as the bubbles, so an old cloud shows
  streaks and sheets, made of grain. Far away, where a bubble is much less than a pixel, down to half the bubbles are drawn, each for the more.
- `bubbles_light.hlsl` (pixel): needs `BB_ROOM(dir, depth)` and `BB_THROUGH(colour, dir, path)` before it: `ow.room` and `ow.through`, or `bubbles_water.hlsl`. Where bubbles stand thick their light loses its colour and keeps it longer through the water: that is the white of the rope.
- The haze has **specks of its own** (`speck` in `bubbles.hlsl`), or it reads as smoke beside the owner's picture.
- The bubbles' material writes its **velocity** (`output_translucent_velocity`; the row 80 further on is the frame before). Without that the upscaler drew every moving bubble as a row of dots, its last few places: a still does not show it, only a clip. `enable_responsive_aa` instead costs nothing and does not cure it (tried, 19:54).
- **Haze and bubbles are two meshes** (`BB_PART` 2 and 1; 0 is both, the film's). The haze is smooth and writes no velocity: in that pass it cost as much as all the bubbles, and the picture is the same without.
- Quad: `UV0` its corner; `UV1.x` = slot + (k + 0.5) / quads, whole precision; the row is the instance's float 0. The haze's mesh counts 24 quads a point, the bubbles' 256 less those 24.

## Its own test level, and the film beside it

The film tool's birds, recorded: 8 s of the shot `sea` from its second 2, 30 moments a second, as textures (`T_Bubbles_Tape`: 256 texels x 24 rows a moment). Engine and processor draw the same moment from the same rows.

    CPU=aquarium/tools/builder_cpu.sh; JOBS="$HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs"
    $CPU python -m aquarium.tools.bubbles_engine                                             # mesh, recording, import rows: after a change of bubbles.py or the film's shot
    $CPU python -m aquarium.tools.bubbles_engine film OUT.jpg 120                            # the processor's picture of moment 120 (second 6 of the shot)
    $CPU python -m aquarium.tools.unreal_dry aq_bubbles "__import__('aq_materials').collection({'colour': [1, .97, .92], 'to_sun': [0, 0, 1]})" "bring()" "materials()" "level()" "level(water=True)" "leave()" --compile
    $JOBS add bubbles --minutes 4 --who "..." "scene_still --module aq_bubbles --name bubbles_1 --steps materials,level,still --size 1920x1080 --call \"level=level(moment=120)\""

    # a clip with its cost, and the same without bubbles, in one job:
    $JOBS add bubbles --minutes 5 --who "..." \
      "scene_still --module aq_bubbles --size 1280x720 --cost --name bubbles_clip_N --steps bring,materials,level,still --call \"materials=materials(['bubbles', 'haze', 'bird'])\" --call \"level=level(moment=-1)\" --call \"still=still({out}, {w}, {h}, frames=240, fps=30, cost=True)\"" \
      "scene_still --module aq_bubbles --size 1280x720 --cost --name bubbles_none_N --steps level,still --call \"level=level(moment=-1, bubbles=False)\" --call \"still=still({out}, {w}, {h}, frames=120, fps=30, cost=True)\""
    python aquarium/handover/wip/platform/bubbles/cost.py <renders>/bubbles_clip_N/cost.csv <renders>/bubbles_none_N/cost.csv

Leave `bring` out when neither the meshes nor the recording changed. The recording jumps back to its start once in such a clip (frame 223 of the last one): cut there.
`level(moment=120, birds=True, bubbles=True, water=False)`: `moment=-1` runs the recording round and round, for a clip; `water=True` puts it into `aq_open_water.py`'s water (the `water` block of `scene/bubbles.json`).

## Cost, as measured

The world part, twelve birds diving within two seconds, 24 trails, 475,000 bubbles counted: about 1.2 ms a tick at the median and 0.2 to pack the rows. The slowest one in a hundred took anything from 4 to 13 ms (load 13 on the machine, 24 Dec, 20:15): what they take on a quiet machine is not known.

On the card (P4000, 1280x720 drawn whole, 24 trail rows, the recording's 8 s, median over the clip and its worst frame), **on a shared machine**:

| ms | without bubbles | as it is now | haze in the velocity pass too |
|---|---|---|---|
| job, 24 Dec | 20:02 | 20:02 | 19:54 |
| see-through pass | 0.01 | 1.8, worst 2.3 | 2.4, worst 3.1 |
| velocity pass | 0.05 | 2.4, worst 3.3 | 4.6, worst 7.3 |
| whole picture | 7.8, worst 8.3 | 11.6, worst 13.1 | 14.0, worst 17.5 |

So bubbles add **3.9 ms** with the trails of the recording's ten birds across the picture, 2 with few. The first two columns are one job. The third is another job eight minutes earlier, whose picture without bubbles took 7.9; the two were not run turn about.
Most of it is the bubbles' corners (3 million, worked out once to draw and twice for the velocity), so it should grow little with the picture's size, and it falls with `rows` and `quads`: `quads=128` has half the corners, but in the processor's picture the rope is clearly thinner and less white, so only for a far or a small scene. Not measured: 4K, and the P4000 with a whole scene round it.

## What it does not do

- The surface is flat: `surface` is one height. A scene with a swell of more than a few centimetres sees trails end at the calm level.
- Bubbles go through bodies, rocks and the floor. Air under an overhang does not collect.
- It is the air below the water only: no spray and no foam patch above, and the splash from beneath is the cloud the body drags down.
- Now and then a thin row of beads shows in old, thin air (the core's thread, when the rest has gone from round it): seen in the last clip, lower left, at 4 to 5 s.
- The belly and the breast let go of few bubbles one can see; most stand off the back, the flanks and the wings. That is how the BBC's birds look once the first silver has gone, but in the first second after the surface theirs are thicker below than ours.
- It makes no sound. The scene can use `coats(...).dry` (0..1, just now in the air) with the bird's own depth for one.
- Not tried in the engine: the live rows (`T_<Name>_Points` with the plug-in's link up; the still and the clip read a recording through the same shader), a tank that squashes, a 4K picture.
- The engine's blue is deeper than the film's, because of its own tone curve: judge colour in the engine.
