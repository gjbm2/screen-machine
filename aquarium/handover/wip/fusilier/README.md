# The big tank's fusiliers (24 Dec)

A second, smaller school for the big tank: yellowback fusilier (Caesio xanthonota), with the blue-and-gold fusilier (C. caerulaurea) as
variant 1 on the same body. Built as the trevally is. Nothing here is in the live scene yet.

## To put it in the tank
1. The lead publishes `Content/Aquarium/BigTank/` (the fusilier's assets are in the build project: `SM_BigTankFusilier`, `SM_BigTankFusilier_v1`,
   `M_BigTankFusilier`, `MI_BigTankFusilierBluegold`, five `T_BigTankFusilier*` textures).
2. Then, and only then, add `row.json` here to `species` in `aquarium/scene/big-tank.json` (drop its `about` key or keep it: nothing reads it).
   A row before its mesh is published breaks the live tank.
3. `bigtank_still --steps live` checks the row's `wpo_cm` (13) against the material.

## Files
- `aquarium/tools/bigtank_fusilier.py`: the body (tables measured off photographs), swimming (its own travel along the body, Hunter and Zweifel's: the trevally's was made 1.4 times as large on 24 Dec for a
  body that swims by its own stroke, and the fusilier does not follow it).
- `aquarium/tools/bigtank_fusilier_skin.py`: both looks' colours, and where the skin is a mirror.
- `aquarium/tools/bigtank_export_fusilier.py`: mesh, textures and `bigtank_fusilier.json` into the workspace's `assets/big-tank/`.
- `aquarium/tools/bigtank_fusilier_check.py`: `wave move compile seam`, as the trevally's.
- `aquarium/unreal/Shaders/bigtank_fusilier_skin.hlsl`: its own skin. It is moved by `bigtank_shark_move.hlsl` with its own numbers.
- `aquarium/unreal/Python/aq_bigtank.py`: `fusilier_spec`, `fusilier`, and its lines in `bring`, `materials`, `posed`, `live`.
- `row.json`: the species row. `tank.py`: the whole tank with the row added, from a scratch copy of the scene.

## Stills
    bigtank_still --steps bring --only fusilier
    bigtank_still --steps materials --only fusilier
    bigtank_still --steps level,still --pose fusilier_side --name bigtank_fusilier_side --percent 100      (bluegold_side; fusilier_metre, one a metre behind the glass; fusilier_head, one at 12 cm, for a still at --size 3840x2160; fusilier_a .. _d, _turn; fusilier_g00 .. g39, a metre to seven behind the glass)

## The look (second round, 24 Dec)
- Body, head and eye traced from iNaturalist 262140489: 0.26 deep, the eye 0.052 across (from grown fish 40342549 and 10910118; the traced one is a young fish with a bigger eye). Widths are a guess (no picture from above).
- The colours were measured down the sides of the photographed school (iNaturalist 321915103): the flank has next to no red, so the blue is paint and
  the mirror begins under it, at the belly; the yellow's hue goes from 73 degrees at the stalk to green along the blue and over the nape. The numbers
  are at the head of `bigtank_fusilier_skin.py`. The lamps are cyan-white: they bring back twice an albedo's green and nine tenths of its red.
- `sheen` in the spec: x how much of a mirror, y its roughness, z how bright the lit water above is in it. The trevally's 6 took a fusilier above the
  eye past white over its whole flank.
- The sheet is 1024: at 512 a scale was under five texels, and what is finer than two texels shows as a seam where the maps join.

## State, 24 Dec 12:40
- Accepted, and in the Unreal build project as of job 24-114626 (cobalt band). The files here are one step ahead of the project: a bluer-green blue,
  and each map holds its own colour beyond its strip (the pale line behind the dorsal fin). Exported and checked, NOT yet built or seen in the engine.
- To build it, once the lead says the publish has been copied: `unreal_jobs add big-tank` with `bigtank_still --steps bring --only fusilier,sardine`,
  `--steps materials --only fusilier,sardine`, the stills, and last `--steps live`.
- Still wanted by the lead: the band more sky-blue, and shimmering as the fish turns (it has only 0.06 of mirror now); scales and the lateral line
  visible at a metre.

## Known
- The row names the trevally in `berth` and `fear`, so the fusiliers keep clear of the trevally (the school code of 24 Dec); the trevally's row does not
  name the fusilier, so they do not mind it.
- Its heights are what the TVs can see (0.2 to 2.2 m over the TVs' middle), not the upper water a fusilier keeps to: higher, it was above both
  pictures half the time.
- With `propel` "school" the school's bodies are the trevally's (`bigtank_jack_swim.py`): a fusilier would get the trevally's pieces at its own
  length. `bigtank_fusilier.DRAWN` and `mass()` are there for its own.
- The row's `golden` (0.25) is the share that wears variant 1: the school code's name for it.
