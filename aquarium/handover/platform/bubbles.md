# Bubbles: air in the water, from any animal or thing

**Ready** 24 Dec 2026, 12:41: the world part (compiled, tested) and the shaders (compiled by Microsoft's compiler; not yet drawn by Unreal).

Interface out 24 Dec, late morning; it changes only by adding. Owner: "Aquarium scenes grind planning".
World: `aquarium/service/world/bubbles.py`. Drawing: `aquarium/unreal/Shaders/bubbles.hlsl`, `bubbles_move.hlsl`, `bubbles_light.hlsl` (`bubbles_coat.hlsl` for a skin). Film and checks: `aquarium/tools/bubbles_film.py`.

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
| `radius_mm` | 1.1 | a middling bubble; half the air is in those more than two and a half times as big |
| `kick`, `kink` | .60, .75 | the eddies a body sheds: their speed against its own, and body lengths between them. They make the zigzag: less for a body that glides |

## What is sent (SHAPE rows; `shapes.py`)

Row = `first_row` + the trail. Two texels a point, slot s of `points`: `2s` = (x, y, z, spread), centimetres, Unreal's axes, absolute; `2s+1` = (age x 50, amount, radius x 100, hold x 50): seconds, how many bubbles belong to the stretch to the next slot, millimetres, and the seconds the turning water keeps bubbles in the cloud before they rise out of it.
Slots are a ring in the order of birth. Slot s+1 is the air given just after slot s. A slot is empty (amount 0) for a tick before it is used again, so the plug-in's blending never draws a jump. Rows with nothing alive are not sent. About 2 kB a trail a tick at width 256.

## Drawing it (for the scene's Unreal script)

- **One mesh**, unlit, translucent, premultiplied (`AlphaComposite`: colour out of the light node is already times its cover), no shadow, bounds as large as the scene. A quad is four corners; `UV0` its corner 0..1; `UV1` = (slot + (k + 0.5) / quads, row), k = 0 .. quads - 1.
  `points` x `quads` quads a row: 128 x 256 = 32,768. Quads with no bubble shrink to nothing in the vertex shader. k 0 to 3 are haze, the rest bubbles. UV1 must be full precision.
  Fewer quads a point: each stands for more bubbles, so a far or small scene can have 64.
- **Vertex node** `bubbles.hlsl` + `bubbles_move.hlsl`: inputs `WP, Eye, Px, UV0, UV1, Old, Points, Right, Up, Near, Grid, Look`, output `float4 Tell` (to the pixel by interpolators). Returns the offset for World Position Offset; `Old` = 0 now and 80 for the frame before.
  `Points` is the SHAPE texture; `Px` the tangent of half a pixel; `Right`, `Up` the camera's; `Near` how near the eye bubbles fade (cm).
- **Pixel node** water + `bubbles.hlsl` + `bubbles_light.hlsl`: inputs `WP, Eye, Fwd, Near, UV0, Tell, Right, Up, Grid, Look`, output `float Cover`. The water is either the scene's own, two lines before it:
  `#define BB_ROOM(dir, depth) ow.room(dir, depth)` and `#define BB_THROUGH(colour, dir, path) ow.through(colour, dir, path)` after `open_water.hlsl`; or `bubbles_water.hlsl` with four colours (`Top, Side, Deep, Loss`), for a small tank.
  It puts the water in front of the bubbles in by itself (see-through things get no fog): switch "apply fogging" off in the material.
- `Grid` = (points, quads, the surface's height in cm, 0). `Look` = (haze, threads, least size, shine); the film's are (0.026, 1.1, 1.3, 1.7) and are where to start.
- **The coat on a back**: `bubbles_coat.hlsl` in the bird's own skin, with `coat` as one more byte of its state: returns how much of the skin is silver.
- `aquarium/tools/bubbles_film.py compile` puts all three nodes through Microsoft's shader compiler; `Lib().draw(...)` draws the same text on the processor, for a scene's own film.

## Cost, as measured

Twelve birds diving within two seconds, 26 trails, 250,000 bubbles counted: 0.80 to 0.88 ms a tick at the median and 0.15 to pack the rows; 2.4 to 2.5 ms at the 99th. Read on the full, shared machine on 24 Dec, so not a true cost.
On the card the thing to watch is overdraw: with ten birds' old clouds in view the film's quads covered the picture about eight times over, nearly all of it haze. `Look.x` down, or fewer rows, is the way back.

## What it does not do

- The surface is flat: `surface` is one height. A scene with a swell of more than a few centimetres sees trails end at the calm level.
- Bubbles go through bodies, rocks and the floor. Air under an overhang does not collect.
- It is the air below the water only: no spray and no foam patch above, and the splash from beneath is the cloud the body drags down.
- It makes no sound. The scene can use `coats(...).dry` (0..1, just now in the air) with the bird's own depth for one.
- Not yet drawn in Unreal: no script, no mesh file, and its cost on the card is not known.
