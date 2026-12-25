# Open water: `aq_open_water.py`, `Shaders/open_water*.hlsl`, `tools/open_water.py`

**Ready** Thu Dec 24 12:20:11 GMT 2026

Begun 24 Dec 2026, 11:20, by the "water" builder of "Aquarium scenes grind planning". Interface settled; it changes only by adding. Every shader compiles and the dry run is clean for all three waters. Unreal has drawn all three (24 Dec, `<workspace>/renders/unreal/open_water_5`, `open_water_4p`, `open_water_5k`, one still each and a 2 s clip of the ocean, `open_water_3c`); the drawing tool's colours came out as drawn.

The sea, or a big pool in daylight, for any scene but the reef, from one `water` block of numbers in the scene's file: colour and loss with distance for each colour, haze that is bright above and dark below,
the surface from beneath with the window and the broken sun, shafts, the moving light on whatever swims or stands there, drifting specks. Users now: the open ocean, kelp, the penguins' pool.
The waves are the plug-in's own sea, read through its maps. The reef keeps its own materials.

## A scene using it

```python
import aq_scene, aq_open_water
S = aq_scene.Scene("Kelp")
W = aq_open_water.Water(S)                                   # S.file["water"]

def blade():
    g = S.graph("Blade", shading_model=..., two_sided=True)
    c = g.custom("blade", S.code("kelp_blade"), {...}, 3, [("Rough", 1), ("Sss", 3)])
    W.wet(g, BASE_COLOR=(c, "return"), SUBSURFACE_COLOR=(c, "Sss"))     # THE ONE CALL: the thing's colours, as this water shows them
    g.outputs(c, ROUGHNESS="Rough")
    return g.done()

def dress(st, screen):
    W.dress(st)                                              # water, surface, sun, daylight, specks, exposure
    st.instanced(...)

# a still's wind: still(..., cvars=W.cvars). Live, the breeze says it
bring, materials, level, still, live, leave = S.steps(dress, {**W.materials, "blade": blade})
```

The haze in front of a thing is the engine's fog, and the caustics on it are in the sun's own light: a lit material needs nothing more than `wet`. A thing that is **unlit** (a sardine that is all formula) asks for the light itself:

```python
c = W.custom(g, "sardine", "open_ocean_fish_skin", {**g.place(), ...}, 3, sea=("Caustic", "Slope"))     # `ow` stands in front of the text
```

| In the shader | Is |
|---|---|
| `ow.veil(dir)` | the light of endless water from a direction |
| `ow.room(dir, depth)` | the same with what comes in through the surface, smeared: what a silver flank held that way shows. Depth in m under the surface |
| `ow.caustic(SeaCaustic, SeaCausticSampler, SeaSlope, SeaSlopeSampler, p, size)` | the moving light at p (m), 1 = calm water; `size`: metres a pixel covers there |
| `ow.daylight(depth)` | rgb: what is left of daylight down there, 1 at the middle of the TVs |
| `ow.tint(path)`, `ow.water_path(WP, Cam, Fwd, Near)` | the loss of colour on the way to the glass, beyond the fog's; that way, m |
| `ow.through(colour, dir, path)` | a colour through that much water, whole: **only** for what the fog does not reach (see-through things). A solid unlit fish multiplies by `ow.tint(path)` and no more: the fog adds the haze |
| `ow.carried(p, t)` | m: how far the swell has carried the water at p from its place of rest: all the world's trains, with depth. For plants. `t` from `W.clock(g)` (this frame's and the last one's) |
| `ow.lit(normal, depth, caustic)`, `ow.around(normal)` | light on a matt white thing, for what the engine does not light: sun and light from all round; or the second alone, at the height of the TVs' middle |
| `ow.above(dir, at)` | what is over the surface in that direction (in air), from the surface point `at` |
| `ow.sun`, `ow.sky`, `ow.to_sun()`, `ow.depth(p)`, `ow.hash`, `ow.lum3` | as the reef's `aq` |

- `W.fish` (or `aq_open_water.fish_water(S)`) is what `aq_scene_fish.fish(..., water=...)` takes.
- `W.code(*files, sea=False, more="", **own)`: only the text. `W.light(g)`: its inputs (`Sun`, `Sky`, `Clock`).
- `Water(S, above="penguins_above")`: a shader file of the scene's own, the body of `float3 above(float3 dir, float2 at)`: rocks, trees and sky as seen from below. Without it, a plain sky.
- Two more places for a scene's own shader file, in the surface's shader: `Water(S, ripple="penguins_ripple")` adds to the slope `sl` at `p` (rings round a bird, a wake); `mirror="penguins_mirror"` changes `mirror`, the picture along the ray `r` (down) from `p`
  (a floating hull's upside-down double, which is what a level view of the surface shows). `surface_inputs=function(g) -> {name: node}`: what those two read.
- `W.materials`: `water backdrop surface sun specks`, for `S.steps`. Collections: a material that uses `ow` reads the reef's collection (the plug-in writes the sun, sky, swell and clock into it for whatever scene runs) and may read one more, the scene's own.
- The daylight from all round is a map made from the same numbers: `python -m aquarium.tools.open_water ambient kelp` writes `ambient.hdr` into the view's assets; bring it as `T_Kelp_Ambient`, kind `hdr`. Until then the reef's blue stands in, and says so.

## The numbers

Three blocks to copy into a scene's own file are in `aquarium/scene/open-water.json`, under `waters`: `open-ocean`, `kelp`, `penguins`. Each was drawn and laid beside its photograph. The moving part (`surface`, `bed`, `swell`, `tide`, `eddies`) is `flow.md`'s; one block holds both.
Colours are linear; Light is counted as on the reef: a white card facing the sun at the height of the TVs' middle has `sun.strength` (2.3) on it, and the light from all round. Only `surface`, `bed` and `loss` must be there; for the rest, `DEFAULTS` in `aq_open_water.py`.

| Name | Is |
|---|---|
| `loss` | [r, g, b] a metre, along the line of sight. The smallest is the fog's. Sight to 2 % is 3.9 / loss |
| `neutral` | metres at which colours are as painted (the reef has 2: its animals were painted as seen from there) |
| `haze` | `level`: the water's own light straight ahead; `up`: how fast it grows with height (e to the `up` times the sine of the height: 1.5 is 4.5 times straight up); `side`: more towards the sun's side; `glow`, `glow_tight`: a bright place round the sun, and how small |
| `down` | [r, g, b] daylight lost for each metre of depth |
| `sun` | `up`: degrees above level, **under water** (never under 41); `to`: degrees from straight ahead to the right; `colour`; `strength` |
| `above` | `horizon`, `zenith`: the sky through the surface; `sun`: the disc; `window` (default 1): times what is seen through the surface only (`zenith` also lights what swims) |
| `floor` | the floor's colour in sunlight, if the surface mirrors one. Left out in deep water |
| `surface_look` | `steep`: how much steeper its waves look than they are; `soft`: the least spread of a glint; `mirror`: its mirror against the water behind |
| `caustics` | `much` 0..1; `fade_m`: depth by which two thirds of the lines are gone |
| `shafts` | `colour`, `from` (how bright a line must be to make a beam), `gain`, `fine_m` (how fine), `strength`, `forward` (0..0.9: how much they shine towards you) |
| `specks` | `box` [deep, wide, high] m and `at` its middle, m, Unreal's axes; `size_mm` [finest, largest] radius; `few`: higher = fewer large; `sink_mm_s`, `stray_mm_s`, `colour`. `null`: none |
| `ambient`, `exposure` (stops), `bloom`, `far` (m, the fog's reach) | |
| `sea` | `wind` m/s, `fetch` km, `chop`, `gust`, `direction`, `swell`, `wander`: the plug-in's, for a still |

## The same water in the grey films

```python
from aquarium.tools import open_water
F.film("OUT.mp4", pane, things, 0, 12, water=open_water.water_of("kelp"))          # a view, a scene file's dict, or a `water` block
open_water.background("kelp")                                                       # its haze by direction, as scene_film takes a background
```

## Good to know

- **How the TV looks at it matters more than any number.** Below 41 degrees above level the surface is a mirror: a level view shows a dark rippling ceiling with a few bright facets. The blazing window needs a view that looks up: the open ocean's block goes with
  `"eye": {"back": 1.1, "drop": 0.30}` (the picture's top looks 32 degrees up) and a surface 2.2 m above the TVs' middle.
- The surface is opaque: a thing that stands above it is not seen through it, only what `above` draws. A bird that breaks the surface is seen up to the water line and, with `mirror`, doubled. The scene that needs more says so in `asks.md`.
- A bubble or a splash asks `ow.room`, `ow.through`, `ow.caustic` and `ow.daylight`; how high the water stands where a bird goes in is `flow.md`'s `surface()`.
- The plug-in follows the sun's beams down to 3.3 m; deeper, `ow.caustic` works them out from the waves' slopes, larger and softer.
- **The level to try a water in:** `/Game/Aquarium/OpenWater`, script `aq_open_water` itself: `level('south-screen', show='penguins', things=True, drop=0.02)` puts one of the three waters, its floor and four plain grey bodies before the camera; `materials(show=)` and `still(..., show=)` the same.
- With Lumen the engine's fog also scatters the light from all round, whatever the sky light's own setting says. So the water's scattering is thinned to a twentieth and the sun's beams are twenty times stronger (`THIN`). Don't give another light in the scene a fog share without knowing this.
- `W.cvars` also holds `r.VolumetricFog.LightFunction.DirectionalLightSupersampleScale` 12: the sheet on which the engine draws the beams' pattern. At the usual 4 the beams are a metre wide and blurred. **Live it has to come from the scene's own settings**; nothing sets it yet.
- `far` is the fog's reach. Shorter is sharper (beams, and haze near the glass); the surface and the backdrop go on with the haze beyond it, but a solid thing further than `far` gets no more. Keep animals inside it.
- `python -m aquarium.tools.open_water draw <view> --look 14 --fov 27 --things fish --photo p.jpg` draws a view's water in 5 s, without Unreal, from these shaders. `check`: its swell against `flow.py`.
- A dry run with `--compile` must make the reef's collection first, or most nodes are "NOT CHECKED": put `"__import__('aq_materials').collection({'colour': [1, .97, .92], 'to_sun': [0, 0, 1]})"` before the other calls.
- **Cost,** read once on the shared machine, so not a true cost: 6.6 ms a frame for the open ocean's empty water at 1280 x 720 and 60 % on the P4000, about 1.0 of it the plug-in's sea and 0.3 the fog. At a TV's size it has not been read.
- **Not good yet:** kelp's water is murkier and browner at the top than photograph 22. The penguins' floor in the test level ends in a hard line (a real pool has walls). Specks are hardly visible in the stills and nobody has judged them. Nothing has been seen live, with the breeze and the plug-in's own clock.

**24 Dec, 20:20, the clock.** `W.clock(g)` took a frame off twice in the pass that works out where things were, wherever the plug-in is not linked (test stills and clips; a live scene was right): everything `ow.carried` moves then told the upscaler twice its speed. Mended. A material made before that must be made again (`materials([...])`) before a clip is judged for smearing or fraying.
