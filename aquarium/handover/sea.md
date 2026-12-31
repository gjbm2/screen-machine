# The sea: one moving surface for the ceiling, the caustics and the beams

For whoever tunes it, or builds another scene with it. A finished ocean, ported, not invented: 2Retr0's GodotOceanWaves (MIT; its notice sits beside
the shaders), with caustics by the usual grid method (Evan Wallace's WebGL Water; Epic's Water plug-in does the same).

## What happens each frame

The plug-in (`SMSea.cpp`) draws four maps once a frame, before any view, so another window costs nothing more here:

1. **Waves**: a wind-sea spectrum (TMA: JONSWAP for shallow water) on three square tiles of 23, 7.3 and 2.4 m, 128 x 128 points each, turned against each other
   so that their repeats don't line up. Each wave turns a whole number of times a day, so any moment can be drawn directly.
2. **Caustics**: a grid of 288 x 288 beams is bent at the surface and followed down to three depths (1.2, 2.0, 3.3 m under the surface); where they crowd it is bright. The map is
   8 x 8 m and repeats.

| Asset (`/Game/Aquarium/Tex/`) | Holds |
|---|---|
| `T_SeaMove`, `T_SeaMoveBefore` | how far each point of the surface has moved, m, now and a frame ago; the gusts |
| `T_SeaSlope` | slope, how pinched the crest is, foam |
| `T_SeaCaustic` | refracted sunlight in three colours, 1 = calm water |

Read them only through `SMSeaSample.ush`, which knows the tiles' angles and gusts. The point you give is the calm one, before the waves moved it.
The long low swell is not in the maps: it is worked out from `Surge0` and `Surge1`, the wave that also moves the corals.

| Who reads them | For |
|---|---|
| `surface.hlsl`, `surface_move.hlsl` on the mesh `SM_Sea` (a fan, fine near the glass) | the ceiling: a mirror outside Snell's window, sky and sun inside it. Waves too fine for a pixel soften the glints |
| `sun_light.hlsl` (the sun's light function) | caustics on everything; and, in the fog's copy of it, the beams |
| `reef_end.hlsl`, `snow_light.hlsl` | the coloured fringes; the light on the specks |

Everything takes the sun's direction and colour from `MPC_Aquarium` (`Sun`, `SunColor`), every frame.

## Numbers a new scene would change

| What | Where |
|---|---|
| Height of the surface | `surface_y` in the scene (`scene/reef.yaml`, by way of `reef.json`): level, materials and world all read it. `WaterDepth` in `SMSea.cpp` shapes the waves |
| Depths of the caustic map | `Depths` in `SMSea.cpp` and the same list in `SMSeaSample.ush`. Set them where your bottom is |
| Its size and where its seam falls | `CausticTile`, `CausticCorner` in `SMSea.cpp`, and the tile in `SMSeaSample.ush`. The seam now runs in front of the glass and down the gap between two panes |
| Wind, and so roughness | `sm.Sea.Wind` (7 m/s), `.Direction`, `.Fetch` (4 km), `.Chop`, `.Swell`, `.Gust`, `.Wander`: console variables, eased in over about 3 s |
| Look of the ceiling and the light | `LOOK`: `STEEP`, `MIRROR`, `GLINT_SOFT`, `CAUSTIC`, `RAY_FROM`, `RAY_GAIN` |
| Cost | `sm.Sea.Size` (128 or 256), `sm.Sea.Grid` (128 to 512) |

**Breeze** (`service/breeze.py`; the Room page's "Breeze"): one value, 0 glassy (1 m/s), 0.5 as the sea was tuned (7 m/s), 1 steep and peaked (11 m/s), or `auto`. It sets Wind, Fetch, Chop and Gust, and
the height of the swell that moves fish and corals (`Water.swell`, 0.35 to 1.6), so the ceiling, glints, caustics, beams and the surge all come from one number. By itself it changes over hours, as wind does; the gusts of
a minute or two are the plug-in's own (`sm.Sea.Wander`). In a calm the waves carry next to no energy (`Roused` in `SMSea.cpp`), and the ceiling reads how steep they are from the map (`SeaMove`, point 1 of the third tile) to draw
sharper glints. In a stiff breeze crests that fold over carry foam. Stills: `day_stills 0.7 --breeze 0 0.5 1`.

`sm.Sea 0` gives calm water; `sm.Sea.Time 60` holds it still at 60 s.

A plug-in change needs a build and a new session; `LOOK` and the shaders only need `unreal_server materials water,sun`. The control link's `cvar` op sets any `sm.Sea.*` in the
running engine.

## Learnt the hard way

- **An asset that stands for a texture must not read `TextureReference` in its constructor.** The engine fills it in on the render thread; read early it is empty, and every material sees a blank map
  without a word in the log. `SMSeaTexture.cpp` uses what `UTexture::UpdateResource` hands over just before `InitRHI`.
- **The ceiling is drawn by what each facet mirrors.** It is seen 13 to 22 degrees above level, so nearly all of it is total reflection; a mirror of one colour is flat haze however rough the sea. Facets lying
  along the view mirror the lit water far off, those that lean to us the dark below.
- **The beams add light to all the water before them.** Strong beams hide the far reef and the ceiling: `RAY_FROM` and `RAY_GAIN` are kept low.
- **The light function is clamped at 1**, so it is carried at a quarter (`LF_GAIN`): caustics above 4 times calm lose their hearts.
- **In a still the sea stands where the clock says**, but gusts and foam depend on how it got there.
- Plug-in shaders: include `/Engine/Private/Common.ush`, not `Platform.ush`; one uniform a line, and none that nothing uses. An error in one stops every engine that loads the plug-in, at start.
- `tanh` of more than about 8 is NaN on the software renderer: use `Tanh()` in `SMSea.usf`.

## Open

- Bubbles under the crests at the top end of the wind.
- The reef's own materials still take their coloured fringes from the old sines until they are next built (`materials reef,soft`); then `aq_waves.py` and `aq.slope`, `aq.caustic` can go.
- Caustics on the pale sand near the glass are burnt out by its brightness rather than weak.

`tools/sea_check.py` runs the sea alone on an empty map: numbers, pictures, film.
