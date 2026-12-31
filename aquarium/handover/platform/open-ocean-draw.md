# The cheap fish that flashes (open ocean, part "draw")

**Ready** 11:30, 24 Dec 2026: the world's record, the pictures without Unreal, the material (every shader compiles, offline pictures looked at). 15:33: drawn by Unreal, 10,000 fish cost 0.6 ms of the P4000 and some 2.3 ms of the main thread (the note says how).

For schools of thousands: `aquarium/tools/open_ocean_fish.py` (its shape, its look on the processor), `Shaders/open_ocean_fish_*.hlsl`,
`unreal/Python/aq_open_ocean.py`. Owner: "Aquarium scenes grind planning". Stage note, with what it costs: `aquarium/handover/wip/open-ocean/draw.md`.

## What a world sends (the usual record, nothing extra)

| Field | Means |
|---|---|
| `p`, `q` | place and turn, by `protocol.records(...)`. **The bank in `q` is the flash:** send the fish's real roll. 10 degrees show; 30 to 50 light a whole flank |
| `phase`, `amp` | the tail's beat, turns; `amp` 1 = tail tip 0.10 body lengths to each side (cruising: 0.5 to 0.7) |
| `bend` | -1..1 of 1.3 rad from snout to tail, + = to the right (nose and tail to the right of the middle) |
| roster `scale` | the fish's length **/ 0.18** with the mesh `SM_OpenOcean_Sardine18` (0.83 to 1.1). `seed`: its own small difference in tilt and tone |
| `pamp` | **shade**, 0..1: how much of the light from above the school keeps off this fish. `O.overhead(p, size)` works it out for all of them at once (1.5 ms for 10,000 on a busy machine; it changes slowly, so ten times a second is plenty). It makes the dark underside that lets the flashes stand out; 0 is right for a lone fish |

`pect`, `k` are not read: send 0. Species row: `{"mesh": "/Game/Aquarium/OpenOcean/SM_OpenOcean_Sardine18", "wpo_cm": 6}`, no `extra`.
One species, one pool: the graphics card picks the detail level for each fish (three in the one mesh). Do not split a school by distance.

## The mesh

**Added 13:44: `SM_OpenOcean_Sardine18`, the same fish at its true size, 18 cm. Use it, with `scale` = length / 0.18.** The one of 1 m, `SM_OpenOcean_Sardine` (`scale` = length), still works and wears the same material, but the engine never simplifies it:
it offers a school only those levels of detail that a fish of scale 1 would need (SceneManagement.cpp:1167, its own "todo"). That goes for every school of metre-long meshes with levels on this platform (Nanite ones are not touched by it).

From snout (+X) to the tail's tips, Y its right, Z its back, origin at 0.42 of its length from the snout (where it turns about). Levels: near, middle, far.

## Seeing a school without Unreal

    from aquarium.tools import open_ocean_fish as O
    pic = O.picture(p, axes, size, eye, (width, height), tan_half=0.413)       # float image, linear, h x w x 3; about 10,000 fish in a second or two
    rgb = O.flank(p, axes, eye)                                                 # n x 3: how bright each fish's flank looks from there, no drawing

`p` n x 3 world metres (y up, view along -z); `axes` n x 3 x 3, rows: nose, its right, its back (unit, world frame); `size` n metres; `eye` 3.
`O.axes(yaw, pitch, roll)` makes them with `protocol.py`'s angles. Added since: `picture(..., phase=, amp=, bend=, seed=, shade=None, shift=, over=2)`; `shade=None` works the shade out.
`light=O.Sea("open-ocean")` draws them in a scene's own `water` block by the very shader text Unreal gets (the sea behind them is only its colour: no surface, no shafts); without it, the trial's own light, `O.Light()`.
`O.srgb(pic)` is the picture as it leaves Unreal, through the film curve. `python -m aquarium.tools.open_ocean_fish ball OUT.png open-ocean` lays 10,000 beside the owner's picture in ten seconds.
Both use the shader's own formula, so a wave that shows there will show on the TV.

**How alike neighbours must lie for patches to show** (measured by the picture's brightness against that of the seven nearest; 1 = quite alike, 0 = confetti). Random differences between neighbours, radians:

| | roll +-0 | 0.1 | 0.2 | 0.3 | 0.45 |
|---|---|---|---|---|---|
| heading +-0 | 0.95 | 0.92 | 0.83 | 0.72 | 0.54 |
| 0.3 | 0.87 | 0.84 | 0.75 | 0.65 | 0.48 |
| 0.5 | 0.76 | 0.73 | 0.63 | 0.54 | 0.39 |

Above 0.8 looks like the owner's picture. So: each fish's own rest roll within 0.1, its heading within 0.3 of its neighbours; the big rolls shared by a patch. (The school of 11:43, settled for 20 s, had 0.25 and looked like confetti: rolls of 0.3 to 0.5 at random. The school of 14:30, after a minute, 0.51, rolls within 0.34: when it turns together a whole side comes alight, by itself; between turns it is still a loose sprinkle.)
A flash: rolling a flank's back 28 degrees **away** from the viewer's side brings it from 0.24 to 1.2; it stays above half for 50 degrees of roll.

## In Unreal

    import aq_open_ocean, aq_open_water
    W = aq_open_water.Water(S)
    make = {**W.materials, "sardine": lambda: aq_open_ocean.sardine(name="Sardine", water=W)}        # M_<Scene>Sardine in the scene's own folder: the flanks mirror this scene's sea

It is unlit and opaque: its whole look is the formula. No lamp, no shadow, no texture, no Lumen. The haze before it is the engine's fog, so it takes only `ow.tint`.
The mesh is `aq_open_ocean.bring()` (its files: `open_ocean_fish export`): /Game/Aquarium/OpenOcean/SM_OpenOcean_Sardine18, one mesh with its three levels, wearing the trial's material; a scene puts its own on it (`sm.set_material(0, ...)`: the plug-in draws a school with the mesh's own material).
Without `water` the material is the trial's, with the light in `Shaders/open_ocean_light.hlsl`.
