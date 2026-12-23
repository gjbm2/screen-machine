# The sea: an FFT ocean for the surface, the caustics and the rays

Written on the laptop, 23 Dec 2026, evening. The plug-in half is in the repo, builds and draws its maps. **No material reads them yet, so the
picture still shows the old surface.** Nobody has seen this sea in the reef, or in motion.

## What was asked

The owner, watching the live reef: "ok. wave model is far too static -- go research that properly so we have something less linear." Then:
"don't do first principles research on how seas move. modelling this in unreal is a completely solved problem there are lots of mature
implementations". So it is a port of a finished ocean, not an invention: 2Retr0's GodotOceanWaves (MIT, https://github.com/2Retr0/GodotOceanWaves),
with caustics by the usual grid method (Evan Wallace's WebGL Water; Epic's Water plug-in does the same).

What it replaces: the surface is a flat plane (`aq_level.py`, `water()`) whose normals are 20 fixed sine waves (`aq_waves.py`). The caustics and
the shafts are computed from the same sines in `aq.hlsl` (`aq.slope`, `aq.caustic`). Nothing heaves, no crest is sharp, there are no gusts.

## Where things are

All in git, all this job's own:

| Path (under `aquarium/`) | What |
|---|---|
| `unreal/Plugins/SMAquarium/Source/SMAquarium/Private/SMSea.{h,cpp}` | the passes, the clock, the settings, the dump command |
| `.../Private/SMSeaTexture.{h,cpp}` | `USMSeaTexture`: an asset that only names one of the maps, so that a material can point at it |
| `unreal/Plugins/SMAquarium/Shaders/Private/SMSea.usf` | spectrum, FFT, maps, mips |
| `.../Shaders/Private/SMSeaCaustic.usf` | the light the surface focuses |
| `.../Shaders/Private/SMSeaSample.ush` | the functions a material calls |
| `.../Shaders/Private/SMSea.LICENSE.txt` | GodotOceanWaves' MIT notice: keep it beside the shaders |
| `unreal/Python/aq_sea.py` | makes the four assets, and wires them into a Custom node. **Never run** |
| `tools/sea_check.py` | runs the sea alone on an empty map: numbers, pictures, film, GPU time |

Two small edits in shared files: `SMAquariumModule.cpp` starts and stops the sea; `SMSubsystem.h` has `GetWorldTime()`.

Not started: every edit to `surface.hlsl`, `sun_light.hlsl`, `reef_end.hlsl`, `snow_light.hlsl`, `aq.hlsl`, `aq_materials.py`, `aq_level.py`. There is no
half-done version of them anywhere, so there is no `wip/sea/`.

## How it works

Once a frame, at the end of the world's tick and so before any view is drawn (`FWorldDelegates::OnWorldTickEnd`, game and play-in-editor worlds only):

1. **Spectrum**: TMA (JONSWAP with depth, 3.5 m) with Hasselmann spreading, on three square tiles of 23, 7.3 and 2.4 m, 256 x 256 each. Each tile has
   its own band of waves: 0.2 to 5.2, 5.2 to 16, 16 to 300 rad/m. Tiles two and three are turned by 37 and -21 degrees. The wind changes slowly, so one tile
   is redone each frame.
2. **Waves now**: each wave's frequency is a whole number of turns a day and its phase is counted in integers, so it is exact at any time.
3. **FFT**, then the maps, then mips.
4. **Caustics**: a 512 x 512 grid of the surface is carried down the refracted sunbeam to four depths and drawn additively. The map covers 12 x 12 m and
   repeats; its near left corner is at Unreal X -1.6, Y -4.5 m.

The low swell is not in the tiles. It is computed in the material from `Surge0` and `Surge1`, the same wave that moves the corals.

### The maps

Half-float arrays (RGBA). Metres, Unreal's axes (X into the scene, Y right, Z up).

| Asset (`/Game/Aquarium/Tex/`) | Size, slices | Holds |
|---|---|---|
| `T_SeaMove` | 256, 3 tiles | xyz: how far the calm point has moved, m. a: gusts (slices 0, 1); swell amplitude, m (slice 2) |
| `T_SeaMoveBefore` | same | the same one frame earlier, for motion vectors |
| `T_SeaSlope` | 256, 3 tiles, mips | xy: slope (m/m). z: fold, 1 = calm, towards 0 = pinched, below 0 = folded over. w: foam 0..1 |
| `T_SeaCaustic` | 1024, 4 depths, mips | rgb: refracted sunlight, 1 = calm water, at 0.8, 1.6, 2.8 and 4.2 m |

Read them only through `SMSeaSample.ush` (it knows the tiles' angles): `SMSeaMove`, `SMSeaSlope`, `SMSeaSwell`, `SMSeaGust`, `SMSeaCaustic`. The two finer tiles are
multiplied by the gusts, so adding the slices up by hand gives a wrong surface. The point given is always the calm one, before the vertex moved.

### The settings

Console variables: `sm.Sea` (0 calm, 1 when a loaded material uses a map, 2 always), `.Wind` 7 m/s, `.Direction` 35 degrees (X towards Y), `.Fetch` 4 km, `.Chop` 1.4,
`.Swell` 1, `.Gust` 1, `.Wander` 1, `.Size` 256 (or 128), `.Time` -1 (0 or more holds the sea at that second), `.From` 0 (seconds added). Each has limits in
`SMSea.cpp`; changes ease in over about 3 s. `sm.Sea.Dump` writes the maps to files; `sea_check` uses it.

## What has been shown

**The repo's plug-in builds** (measured: 23 Dec 18:24, `unreal_build --project AquariumDev`, result Succeeded, "plug-in is up to date"). Then, from that build:

`sea_check --warp`, on Windows' software renderer, empty map, default settings, at 60 s (the wind had wandered to 6.14 m/s). In brackets: a week later (7.07 m/s).

| | |
|---|---|
| no NaN or infinity, also after a jump of 604,800 s | yes (yes) |
| height, rms; lowest to highest | 0.056 m; -0.20 to +0.22 m (0.059) |
| height rms by tile: 23, 7.3, 2.4 m | 0.055, 0.012, 0.0036 m |
| swell amplitude at the collection's default surge | 0.089 m |
| slope rms, all; by tile | 0.173 (0.182); 0.104, 0.096, 0.108 |
| fold: 0.1% point; share folded over | 0.39 (0.36); 0.000% |
| height skewness; slope kurtosis (3 = plain Gaussian waves) | +0.08 (-0.01); 3.47 (3.62) |
| gusts, times the fine tiles | 0.31 to 1.68 |
| foam above 0.5 | nowhere |
| caustics, mean of each colour, all depths | 0.98 to 1.00 |
| caustics contrast (std / mean) at 0.8, 1.6, 2.8, 4.2 m | 0.79, 1.05, 1.01, 0.90 |
| caustics, brightest 1% start at | 4.3, 5.2, 4.7, 4.2 times calm |

- Last frame's map equals the frame before, bit for bit (compared from the files).
- Seen in the still pictures: a crossed, gusty surface with rough and smooth patches; caustics that are a net of thin bright lines with real folds.
- An earlier build (chop 1.15, before the tiles were turned and the caustics redrawn) also ran on the graphics card, with finite maps.

**GPU: 2.69 ms a frame** (median of 400; 95% under 2.72 ms). `sea_check --bench` at 18:20 on the laptop's RTX PRO 1000 (8 GB, 60 W), 60 fps, 256 points, chop 1.4,
with the editor session also loaded. **The target was 1.2 ms, so it is more than twice too dear.** Only the total was measured.

## What is wrong, or not known

1. **Too slow**, as above. The profiler gives no split between waves and caustics. Suspects from reading the code, not measured: four additive draws of 262,144
   cells each, and the nine-tap resolve of four 1024 maps. Not tried: 128 points (`sm.Sea.Size=128` has never been run at all), a coarser grid, fewer depths,
   fewer updates.
2. **It is only mildly "less linear".** Skewness near 0 and kurtosis near 3.5 say the surface is still close to plain random waves; the pinching is in the
   fold (0.39 at the sharpest 0.1%). Whether it answers the owner's complaint can only be judged in the picture, moving.
3. **Never seen moving.** `sea_check --film` has not been run. One number to watch: from one frame to the next (1/60 s) the caustic map changes by 0.52 to 0.69 rms,
   against a spread of about 0.8 to 1.05. The lines are 1 to 2 texels wide (a texel is 1.2 cm), so they may shimmer.
4. **The 23 m tile repeats**: the height is 58% like itself 23 m aside, because that tile carries nearly all the height. The surface is seen out to 20 to 30 m.
   Nobody has looked for it from the camera.
5. **The caustic map's join shows as a faint denser band** in `caustics_2x2.png` if you look for it, at Y about -4.5 to -2.6 m and at X about -1.6 to +0.3 m, and
   every 12 m from there. The comment in `SMSeaSample.ush` says the seam is outside the front of the reef; that was never checked against the reef.
6. **The light function is clamped at 4 times calm** (`LF_GAIN` 4.0). 1.2 to 2.3% of the caustic texels are brighter, holding 1.2 to 3.4% of the light. The picture
   would lose the brightest hearts.
7. **A still is not quite the moment of a running sea.** Waves depend on time alone. The gusts' position and the foam depend on how the clock got there, so after a jump they
   are elsewhere.
8. **The sea's clock is not the materials' clock.** It takes the service's world time when the plug-in is linked, else the engine's; `MPC_Aquarium.Water` (which wraps at
   3000 s) is only for the old sines. Reasoned from the code; not checked in a linked run or in a Movie Render Queue render.
9. **Never tried at all**: creating a `T_Sea*` asset, a material reading one, the sea in the editor session, the sea with `-SMLink`, the maps in the light function's
   fog copy, moving a surface mesh.

With no `T_Sea*` asset loaded the passes should be skipped, so today's picture should cost and look the same (reasoned: `Maps.Users` is 0). As soon as any one of the four is
loaded, all of it is drawn, at full cost.

## Next, in order

`PY="$HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools"`, from the repo root, after `docs/PC22_AQUARIUM.md`.

1. **Build and repeat the numbers.** `$PY.unreal_build --project AquariumDev`, then `$PY.sea_check` (add `--warp` if the card is full). Right: "all finite: True" twice, and the table above
   to within a few per cent. Pictures land in `<workspace>/renders/sea/maps/`.
2. **Time it on PC22's card**: `$PY.sea_check --bench`. It prints `GPU/SMSea: median ... ms`. Then `--cvar sm.Sea.Size=128` for comparison, and split waves from caustics before
   changing anything.
3. **Watch it**: `$PY.sea_check --film --seconds 12` writes `<workspace>/renders/sea/film.mp4` (left the surface, 24 m; right the caustics 1.6 m down, 12 m). Look for shimmer (3),
   the swell, gusts that cross.
4. **Build it into the main project** (`$PY.unreal_build`), restart the session (`$PY.unreal_server stop`, `start`), then make the assets:
   `$PY.unreal_server py "import aq_sea; aq_sea.assets()"`. Right: four `T_Sea*` assets in `/Game/Aquarium/Tex`.
5. **Join the materials**, all together, or the ceiling and the light on the reef will disagree. The places that still use the old sines:
   - `surface.hlsl`: `aq.slope`, and the `@RIPPLES@` on top. It also needs a mesh with vertices to move: the plane has two triangles. Last frame's position comes from
     `MoveBefore` and the swell's previous phase (`Surge1.y`), through `Aq.was()`.
   - `sun_light.hlsl`: the caustics, and the separate branch for the fog's copy (`depth > 14`), which makes the shafts.
   - `reef_end.hlsl`: the coloured fringes. `snow_light.hlsl`: the light on the specks.
   - The swell's slope is left out of `SMSeaSlope`: add `SMSeaSwell(...).yz`. The caustic map has it already.
   - The surface material exaggerates today's slope (1.4, then 1.9). Those factors were tuned for the sines.
6. **Look and time in the reef**: `$PY.unreal_server push --name sea1`, a clip (`render --frames 600 --mp4 sea1.mp4`), `$PY.bench`. Right: no material falls back to the checkerboard,
   ceiling, caustics and corals heave together, and the frame budget holds.
7. Then `$PY.publish`, remove `aq_waves.py` and its tokens, and correct "One sea" and "The surface" in `aquarium/README.md`.

## Decided, and tried and dropped

- **Not Epic's own FFT ocean** (WaterAdvanced): one Phillips cascade and normals only, so nothing would heave or pinch.
- **Three tiles, not four**: a 0.8 m tile was in the first Python trial. It carried the most slope (0.17 rms) and would only have sparkled; it was left out of the plug-in.
- **Tiles turned against each other**, so that their common axes and repeats do not line up.
- **Waves under about 5 cm are smoothed away** (`Detail` 0.012 m): the 2.4 m tile's slope fell from 0.162 to 0.108.
- **Default wind 7 m/s and fetch 4 km**, up from 6.5 and 3, for more height. **Chop 1.4**, up from 1.15: fold 0.1% went from 0.47 to 0.39, still nothing folded over.
- **Caustics as plain triangles**: folded ones fell between the pixels, and the bright lines were dotted. **Conservative rasterisation**: the software renderer drew it wrong (mean light 0.31
  instead of 1), and no code for it was found in Unreal's D3D12 layer. Now each cell is drawn as a box and the pixel shader cuts out the parallelogram.
- **One draw for red, green and blue** with separate areas, not three draws. Red to blue differs by 0.03 on average: slight, as asked.
- **`tanh` of more than about 8 is NaN on the software renderer**: use `Tanh()` in `SMSea.usf`.
- **Plug-in shaders**: include `/Engine/Private/Common.ush`, not `Platform.ush`; declare one uniform a line and none that nothing uses (the engine
  died at start until both were put right; they were changed together). Any shader error in the plug-in is fatal at start, for every engine that loads it.

## Only true of the laptop

- The 2.69 ms, and everything about memory: `sea_check` will not start with more than 7250 MiB of the card in use and stops the engine above 7900 (`FULL_MIB`, `NEEDS_MIB`). It pins the engine to three
  cores. Set these for PC22's card.
- `--warp` exists because the laptop's card was full. It needs no card, but gives no timing.
- The project copy `C:\Users\Greg\sm-aquarium\unreal\AquariumDev` holds nothing that git lacks: `unreal_build --project AquariumDev` makes it again. Nor does `renders\sea` (dumps and
  pictures from the runs above): `sea_check` makes them again.
- The laptop's main project (`unreal\Aquarium`) was last built **without** the sea. Its sources are now newer than its DLL, so build before the next session or publish there.
