# Bubbles: air in the water, from any animal or thing

**Ready** 24 Dec 2026, 12:41: the world part. **Drawn by Unreal** 24 Dec, 16:04: a still and a clip of its own test level, looked at beside the processor's film and the owner's picture; the engine shows the film's picture bubble for bubble.

**Parked 24 Dec, 19:22 (the PC restarts).** Everything is in the working tree, nothing committed; the shaders compile and the dry run is clean (18:17); `test_bubbles.py` 12 of 12 (16:22, before the last change to the ribbons' width and the specks: run it again).
- Seen from the engine so far: still `renders/unreal/bubbles_1` and clip `bubbles_clip_1` (+ `bubbles_none_1`, without bubbles), all in the workspace. The still matches the film. **The clip is not good:** each moving bubble was a row of dots, because the material wrote no velocity.
- Mended since, **not yet drawn by the engine**: velocity (`output_translucent_velocity`, clip value .06), specks in the haze, no square corners on ribbons, the test bird's shaded belly. Seen in the processor's stills (the velocity cannot be).
- Waiting in the Unreal queue (7 of my 10 jobs would then be 8): `24-161520-bubbles` (still in open water, moment 120 -> `renders/unreal/bubbles_open_1`; the first try failed on the water volume's false alarm) and `24-162216-bubbles` (the mended clip, 240 frames, with its cost -> `bubbles_clip_2`, and without bubbles -> `bubbles_none_2`).
- **Next:** `unreal_jobs list`; if the two are gone, add them again (their steps: `unreal/jobs/`, or as under "Its own test level" with `level(moment=-1)`, `still=still({out}, {w}, {h}, frames=240, fps=30, cost=True)`). Look at `bubbles_clip_2` frame by frame beside the owner's picture: are the rows of dots gone? `python aquarium/handover/wip/platform/bubbles/cost.py <clip_2>/cost.csv <none_2>/cost.csv` gives the milliseconds: put them in the table under "Cost".
  If the clip is good: `review/platform-2-bubbles-engine/` with the clip as mp4 (cut at the recording's jump back to its start) and card.json; if not, no card.
- `aquarium/handover/wip/platform/bubbles/`: `try.py` and `lk.sh` draw a moment on the processor with shaders from a scratch folder `sh/` beside `try.py` (`lk.sh` has the old scratch path in it), `q128.py` the lighter mesh.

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

## The scene file: `"bubbles"`

Every number has a default that is a Humboldt penguin's; write only what differs.

| Name | Default | Means |
|---|---|---|
| `rows`, `first_row`, `width` | 16, 0, 256 | rows of the SHAPE message this part may use, where they start, texels a row (at least 2 x `points`; the scene's own rows must have the same width). **A diving bird takes two rows** (back and shoulder) for as long as its air hangs, some 9 s after the last of it: 10 birds in 7 s used 20 to 24. `air.report()["lost"]` counts air that found none free |
| `points`, `gap_m`, `life_s` | 128, .06, 9 | points a trail remembers, metres of travel between two, the longest a point lasts |
| `coat_ml` | 750 | air a coat holds, millilitres, in an animal of .65 m (by its length cubed for others) |
| `rub`, `squeeze` | .17, 1.0 | share of the coat rubbed off for each body length swum; how much a change of depth presses out |
| `refill_s` | 25 | seconds for an empty coat to fill, out of the water |
| `entry` | .09 | share of the hole a body makes in the surface that is dragged under as air |
| `at` | [[0, .095, .12, .93, 1.0, .034], [.20, .02, -.12, .07, 1.8, .014]] | where the coat leaks, a row a stream: right, up, tail in body lengths; its share of the air; its bubbles' size against `radius_mm`; its width in body lengths. A stream takes a SHAPE row of its own while it lives |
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

- The mesh is shared and already in the project: `/Game/Aquarium/Bubbles/SM_Bubbles_Q256` (`_Q128`, `_Q64`: `Air(..., quads=128)`, for a small or far scene; each quad then stands for more bubbles). The material, `M_<Name>_Bubbles`, is the scene's own, because its water is.
- It reads the plug-in's points through an asset of its own, `T_<Name>_Points`: whatever the world sends as SHAPE rows is there. Nothing in the plug-in had to change.
- See-through, unlit, premultiplied (`AlphaComposite`), no shadow. It puts the water in front of the bubbles in by itself; the engine's fog on see-through things is off.
- `look=` = (haze, threads, a bubble's least size, brightness); `LOOK` in `aq_bubbles.py` and in `bubbles_film.py`.
- **The coat on a back**: `bubbles_coat.hlsl` in the animal's own skin, with `coat` as one more byte of its state: returns how much of the skin is covered by air. Its `P` is the point on the resting body as if it were 65 cm long, so give `P * 65 / length`. Example: `_bird` in `aq_bubbles.py`.
- In a tank that squashes (`tank=True`) the script adds the squash; it has not been tried there.

What is in the shaders, for whoever changes them:
- `bubbles.hlsl` + `bubbles_move.hlsl` (vertex): of a point's quads the first 24 (`BB_LINES`) are **haze ribbons**: 12, each in two pieces from point to point; the rest are bubbles, half of them close round the ribbons' lines. A ribbon is a line of the churned water itself, running the whole trail through the same folding as the bubbles, so an old cloud shows
  streaks and sheets, made of grain. Far away, where a bubble is much less than a pixel, down to half the bubbles are drawn, each for the more.
- `bubbles_light.hlsl` (pixel): needs `BB_ROOM(dir, depth)` and `BB_THROUGH(colour, dir, path)` before it: `ow.room` and `ow.through`, or `bubbles_water.hlsl`. Where bubbles stand thick their light loses its colour and keeps it longer through the water: that is the white of the rope.
- The haze has **specks of its own** (`speck` in `bubbles.hlsl`), or it reads as smoke beside the owner's picture.
- The material writes its **velocity** (`output_translucent_velocity`; the row 80 further on is the frame before). Without that the upscaler drew every moving bubble as a row of dots, its last few places: a still does not show it, only a clip.
- Quad: `UV0` its corner; `UV1.x` = slot + (k + 0.5) / quads, whole precision; the row is the instance's float 0. All ribbons come first in the index, so that they lie under the bubbles.

## Its own test level, and the film beside it

The film tool's birds, recorded: 8 s of the shot `sea` from its second 2, 30 moments a second, as textures (`T_Bubbles_Tape`: 256 texels x 24 rows a moment). Engine and processor draw the same moment from the same rows.

    CPU=aquarium/tools/builder_cpu.sh; JOBS="$HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs"
    $CPU python -m aquarium.tools.bubbles_engine                                             # mesh, recording, import rows: after a change of bubbles.py or the film's shot
    $CPU python -m aquarium.tools.bubbles_engine film OUT.jpg 120                            # the processor's picture of moment 120 (second 6 of the shot)
    $CPU python -m aquarium.tools.unreal_dry aq_bubbles "__import__('aq_materials').collection({'colour': [1, .97, .92], 'to_sun': [0, 0, 1]})" "bring()" "materials()" "level()" "level(water=True)" "leave()" --compile
    $JOBS add bubbles --minutes 4 --who "..." "scene_still --module aq_bubbles --name bubbles_1 --steps materials,level,still --size 1920x1080 --call \"level=level(moment=120)\""

`level(moment=120, birds=True, bubbles=True, water=False)`: `moment=-1` runs the recording round and round, for a clip; `water=True` puts it into `aq_open_water.py`'s water (the `water` block of `scene/bubbles.json`).

## Cost, as measured

Twelve birds diving within two seconds, 26 trails, 250,000 bubbles counted: 0.80 to 0.88 ms a tick at the median and 0.15 to pack the rows; 2.4 to 2.5 ms at the 99th. Read on the full, shared machine on 24 Dec, so not a true cost.
On the card (P4000, 1280x720 drawn whole, 24 trail rows, the recording's 8 s; one job with and without, 24 Dec, 16:17, **on a shared machine**):

| | without | with: at first (3 trails) | median | thickest |
|---|---|---|---|---|
| the see-through pass, ms | 0.01 | 1.3 | 2.4 | 3.2 |
| whole picture, ms | 7.9 | 9.0 | 10.0 | 10.9 |

That was before the velocity pass and the haze's specks. The haze ribbons cover the picture 2 times over at moment 120 and 3.7 at the thickest (the round puffs before them: 8); the bubbles alone .04.
To save: fewer `rows`; `quads=128` (looked at in the processor's picture only: the rope is clearly thinner and less white, so for a far or a small scene); `look`'s haze down.

## What it does not do

- The surface is flat: `surface` is one height. A scene with a swell of more than a few centimetres sees trails end at the calm level.
- Bubbles go through bodies, rocks and the floor. Air under an overhang does not collect.
- It is the air below the water only: no spray and no foam patch above, and the splash from beneath is the cloud the body drags down.
- It makes no sound. The scene can use `coats(...).dry` (0..1, just now in the air) with the bird's own depth for one.
- Not tried in the engine: the live rows (`T_<Name>_Points` with the plug-in's link up; the still and the clip read a recording through the same shader), a tank that squashes, a 4K picture.
- The engine's blue is deeper than the film's, because of its own tone curve: judge colour in the engine.
